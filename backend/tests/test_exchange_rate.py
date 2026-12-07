"""11.2: the company's monthly exchange rate (1 $ = N so'm) — model, database rules, set_rate and the closed-month lock."""
import threading
import time
from datetime import date, timedelta
from decimal import Decimal

import pytest
from django.contrib.admin.sites import site as admin_site
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError, connection, transaction
from django.test import RequestFactory
from django.utils import timezone

from accounts.serializers import RegistrationSerializer
from management.models import (
    ExchangeRate, PayrollClosedError, PayrollMonth, close_month, month_start, save_month_settings, set_rate,
)
from registration_payload import registration_data
from sites.models import ConstructionSite

pytestmark = pytest.mark.django_db
TODAY = timezone.localdate()
LAST = month_start(month_start(TODAY) - timedelta(days=1))      # the previous month: it can be closed
BEFORE = month_start(LAST - timedelta(days=1))
RIVAL = {"username": "rival", "company_name": "Rival Build", "company_tin": "111222333",
         "site_permit_number": "RX-RIVAL-1"}
D = Decimal


def register(**overrides):
    serializer = RegistrationSerializer(data=registration_data(**overrides))
    assert serializer.is_valid(), serializer.errors
    site = serializer.save()
    admin = get_user_model().objects.filter(is_superuser=True).first() or \
        get_user_model().objects.create_superuser(username="boss", password="Str0ngPass!")
    return ConstructionSite.review(site.id, admin, approve=True)


@pytest.fixture(autouse=True)
def temp_media(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path


@pytest.fixture
def company():
    return register().company


def close(company, month=LAST):
    save_month_settings(company, month, {"work_days": 20})
    return close_month(company, month, today=TODAY)


# --- model and database -------------------------------------------------------------------

def test_rate_is_saved_exactly(company):
    ExchangeRate.objects.create(company=company, month=date(2026, 11, 1), uzs_per_usd=D("12850.55"))
    rate = ExchangeRate.objects.get()
    assert (rate.month, rate.uzs_per_usd) == (date(2026, 11, 1), D("12850.55"))


def test_database_allows_one_rate_per_company_and_month(company):
    ExchangeRate.objects.create(company=company, month=date(2026, 11, 1), uzs_per_usd=D("12800"))
    with pytest.raises(IntegrityError), transaction.atomic():
        ExchangeRate.objects.create(company=company, month=date(2026, 11, 1), uzs_per_usd=D("12900"))
    ExchangeRate.objects.create(company=register(**RIVAL).company, month=date(2026, 11, 1), uzs_per_usd=D("12900"))
    assert ExchangeRate.objects.count() == 2


def test_database_refuses_a_month_not_on_the_first_day(company):
    with pytest.raises(IntegrityError), transaction.atomic():
        ExchangeRate.objects.create(company=company, month=date(2026, 11, 2), uzs_per_usd=D("12800"))


@pytest.mark.parametrize("value", [D("0.99"), D("0"), D("-5"), D("1000000.01")])
def test_database_refuses_a_rate_out_of_range(company, value):
    with pytest.raises(IntegrityError), transaction.atomic():
        ExchangeRate.objects.create(company=company, month=date(2026, 11, 1), uzs_per_usd=value)


@pytest.mark.parametrize("value", [D("1"), D("1000000")])
def test_range_edges_are_allowed(company, value):
    ExchangeRate.objects.create(company=company, month=date(2026, 11, 1), uzs_per_usd=value)


def test_clean_explains_the_first_day_rule(company):
    rate = ExchangeRate(company=company, month=date(2026, 11, 15), uzs_per_usd=D("12800"))
    with pytest.raises(ValidationError) as error:
        rate.full_clean()
    assert error.value.message_dict == {"month": ["Kurs oy uchun kiritiladi: sana oyning 1-kuni bo'lishi kerak."]}


def test_rates_go_with_the_company_account(company):
    ExchangeRate.objects.create(company=company, month=date(2026, 11, 1), uzs_per_usd=D("12800"))
    company.user.delete()
    assert not ExchangeRate.objects.exists()


def test_admin_sees_rates_but_cannot_change_them(company):
    rate = ExchangeRate.objects.create(company=company, month=date(2026, 11, 1), uzs_per_usd=D("12800"))
    request = RequestFactory().get("/")
    request.user = get_user_model().objects.filter(is_superuser=True).first()
    model_admin = admin_site._registry[ExchangeRate]
    assert model_admin.has_view_permission(request)
    assert not (model_admin.has_add_permission(request) or model_admin.has_change_permission(request, rate)
                or model_admin.has_delete_permission(request, rate))


# --- set_rate -------------------------------------------------------------------------------

def test_set_rate_creates_then_replaces(company):
    first = set_rate(company, LAST, {"uzs_per_usd": 12800})
    second = set_rate(company, LAST, {"uzs_per_usd": "12950.5"})
    assert first.pk == second.pk
    assert [(r.month, r.uzs_per_usd) for r in ExchangeRate.objects.all()] == [(LAST, D("12950.50"))]


def test_each_month_and_company_has_its_own_rate(company):
    rival = register(**RIVAL).company
    set_rate(company, LAST, {"uzs_per_usd": 12800})
    set_rate(company, BEFORE, {"uzs_per_usd": 12700})
    set_rate(rival, LAST, {"uzs_per_usd": 13000})
    assert {(r.company_id, r.month): r.uzs_per_usd for r in ExchangeRate.objects.all()} == {
        (company.pk, LAST): D("12800.00"), (company.pk, BEFORE): D("12700.00"), (rival.pk, LAST): D("13000.00")}


@pytest.mark.parametrize("value", ["o'n ikki ming", True, None, [12800], "NaN", "Infinity"])
def test_rate_that_is_not_a_number_gets_a_clear_message(company, value):
    with pytest.raises(ValidationError) as error:
        set_rate(company, LAST, {"uzs_per_usd": value})
    assert error.value.message_dict == {"uzs_per_usd": ["Kursni son ko'rinishida yozing."]}
    assert not ExchangeRate.objects.exists()


@pytest.mark.parametrize("value", [0, -1, "0.5", 1000001, "12800.123"])
def test_rate_out_of_range_or_too_precise_is_refused_under_the_field(company, value):
    with pytest.raises(ValidationError) as error:
        set_rate(company, LAST, {"uzs_per_usd": value})
    assert list(error.value.message_dict) == ["uzs_per_usd"]
    assert not ExchangeRate.objects.exists()


def test_data_must_be_an_object(company):
    with pytest.raises(ValidationError) as error:
        set_rate(company, LAST, ["12800"])
    assert list(error.value.message_dict) == ["uzs_per_usd"]


def test_closed_month_rate_is_refused_and_kept(company):
    set_rate(company, LAST, {"uzs_per_usd": 12800})
    close(company)
    with pytest.raises(PayrollClosedError) as error:
        set_rate(company, LAST, {"uzs_per_usd": 13000})
    assert str(error.value) == f"{LAST:%m.%Y} oyi yopilgan: kursni o'zgartirib bo'lmaydi."
    assert ExchangeRate.objects.get().uzs_per_usd == D("12800.00")


def test_a_closed_month_without_a_rate_also_refuses_a_new_one(company):
    close(company)
    with pytest.raises(PayrollClosedError):
        set_rate(company, LAST, {"uzs_per_usd": 12800})
    assert not ExchangeRate.objects.exists()


def test_other_months_stay_open_when_one_is_closed(company):
    close(company)
    set_rate(company, BEFORE, {"uzs_per_usd": 12700})
    set_rate(company, month_start(TODAY), {"uzs_per_usd": 12900})
    assert ExchangeRate.objects.count() == 2


def test_another_companys_closed_month_does_not_block_ours(company):
    close(register(**RIVAL).company)
    assert set_rate(company, LAST, {"uzs_per_usd": 12800}).company == company


def test_an_open_sheet_does_not_block_the_rate(company):
    save_month_settings(company, LAST, {"work_days": 20})
    assert set_rate(company, LAST, {"uzs_per_usd": 12800}).uzs_per_usd == D("12800")
    assert not PayrollMonth.objects.get().is_closed


@pytest.mark.django_db(transaction=True)   # real commits, so two connections can see each other
def test_rate_saved_while_the_month_is_being_closed_waits_and_is_refused(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path
    company = register().company
    save_month_settings(company, LAST, {"work_days": 20})
    closing = threading.Barrier(2)
    results = {}

    def close_it():
        try:
            with transaction.atomic():
                close_month(company, LAST, today=TODAY)
                closing.wait()
                time.sleep(0.5)                       # not committed yet: the rate save runs meanwhile
            results["close"] = "closed"
        finally:
            connection.close()

    def rate_it():
        try:
            closing.wait()
            set_rate(company, LAST, {"uzs_per_usd": 12800})
            results["rate"] = "saved"
        except PayrollClosedError:
            results["rate"] = "refused"
        finally:
            connection.close()

    threads = [threading.Thread(target=close_it), threading.Thread(target=rate_it)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=10)
    assert results == {"close": "closed", "rate": "refused"}
    assert not ExchangeRate.objects.exists()
