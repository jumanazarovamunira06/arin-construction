"""11.4: other site expenses (machinery, subcontract, transport, other) — model, database rules, add / delete."""
from datetime import date, timedelta
from decimal import Decimal

import pytest
from django.contrib.admin.sites import site as admin_site
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import RequestFactory
from django.utils import timezone

from accounts.serializers import RegistrationSerializer
from management.models import SiteExpense, add_expense, delete_expense
from registration_payload import registration_data
from sites.models import ConstructionSite

pytestmark = pytest.mark.django_db
TODAY = timezone.localdate()
RIVAL = {"username": "rival", "company_name": "Rival Build", "company_tin": "111222333",
         "site_permit_number": "RX-RIVAL-1"}
D = Decimal


def register(approve=True, **overrides):
    serializer = RegistrationSerializer(data=registration_data(**overrides))
    assert serializer.is_valid(), serializer.errors
    site = serializer.save()
    if not approve:
        return site
    admin = get_user_model().objects.filter(is_superuser=True).first() or \
        get_user_model().objects.create_superuser(username="boss", password="Str0ngPass!")
    return ConstructionSite.review(site.id, admin, approve=True)


@pytest.fixture(autouse=True)
def temp_media(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path


@pytest.fixture
def site():
    return register()


def entry(site, **fields):
    data = {"site": site, "date": TODAY, "kind": "equipment", "amount_uzs": D("1000"), **fields}
    return SiteExpense.objects.create(**data)


# --- database -------------------------------------------------------------------------------

def test_expense_is_saved_exactly(site):
    entry(site, amount_uzs=D("2500000.75"), note="Kran, 2 kun")
    saved = SiteExpense.objects.get()
    assert (saved.kind, saved.amount_uzs, saved.note, saved.date) == ("equipment", D("2500000.75"), "Kran, 2 kun", TODAY)


def test_database_refuses_an_unknown_kind(site):
    with pytest.raises(IntegrityError), transaction.atomic():
        entry(site, kind="food")


@pytest.mark.parametrize("amount", [D("0"), D("-1"), D("100000000000.01")])
def test_database_refuses_an_amount_out_of_range(site, amount):
    with pytest.raises(IntegrityError), transaction.atomic():
        entry(site, amount_uzs=amount)


@pytest.mark.parametrize("amount", [D("0.01"), D("100000000000")])
def test_amount_edges_are_allowed(site, amount):
    entry(site, amount_uzs=amount)


def test_newest_first(site):
    old, new = entry(site, date=TODAY - timedelta(days=3)), entry(site, date=TODAY)
    same_day = entry(site, date=TODAY)
    assert list(SiteExpense.objects.all()) == [same_day, new, old]


def test_expenses_go_with_the_site_and_the_company_account(site):
    entry(site)
    site.company.user.delete()
    assert not SiteExpense.objects.exists()


def test_admin_sees_expenses_but_cannot_change_them(site):
    expense = entry(site)
    request = RequestFactory().get("/")
    request.user = get_user_model().objects.filter(is_superuser=True).first()
    model_admin = admin_site._registry[SiteExpense]
    assert model_admin.has_view_permission(request)
    assert not (model_admin.has_add_permission(request) or model_admin.has_change_permission(request, expense)
                or model_admin.has_delete_permission(request, expense))


# --- add_expense ------------------------------------------------------------------------------

@pytest.mark.parametrize("kind", ["equipment", "subcontract", "transport", "other"])
def test_every_kind_can_be_added(site, kind):
    assert add_expense(site, {"kind": kind, "amount_uzs": 1000}).kind == kind


def test_add_with_date_and_note(site):
    expense = add_expense(site, {"kind": "subcontract", "amount_uzs": "15000000.50", "date": "2026-11-20",
                                 "note": "  Elektr   ishlari  "})
    expense.refresh_from_db()
    assert (expense.amount_uzs, expense.date, expense.note) == (D("15000000.50"), date(2026, 11, 20), "Elektr ishlari")


def test_date_defaults_to_today(site):
    assert add_expense(site, {"kind": "transport", "amount_uzs": 500000}).date == TODAY


@pytest.mark.parametrize("data, errors", [
    ({"kind": "food", "amount_uzs": 1000}, {"kind": ["Turini tanlang: texnika, subpudrat, transport yoki boshqa."]}),
    ({"amount_uzs": 1000}, {"kind": ["Turini tanlang: texnika, subpudrat, transport yoki boshqa."]}),
    ({"kind": "other", "amount_uzs": "ikki million"}, {"amount_uzs": ["Summani son ko'rinishida yozing."]}),
    ({"kind": "other", "amount_uzs": True}, {"amount_uzs": ["Summani son ko'rinishida yozing."]}),
    ({"kind": "other"}, {"amount_uzs": ["Summani son ko'rinishida yozing."]}),
    ({"kind": "other", "amount_uzs": 1000, "note": 5}, {"note": ["Matn ko'rinishida yozing."]}),
    ({"kind": "x", "amount_uzs": "y"}, {"kind": ["Turini tanlang: texnika, subpudrat, transport yoki boshqa."],
                                        "amount_uzs": ["Summani son ko'rinishida yozing."]}),
])
def test_bad_data_gets_clear_messages(site, data, errors):
    with pytest.raises(ValidationError) as error:
        add_expense(site, data)
    assert error.value.message_dict == errors
    assert not SiteExpense.objects.exists()


@pytest.mark.parametrize("amount", [0, -5, "0.001", "100000000000.01"])
def test_amount_out_of_range_or_too_precise_is_refused_under_the_field(site, amount):
    with pytest.raises(ValidationError) as error:
        add_expense(site, {"kind": "other", "amount_uzs": amount})
    assert list(error.value.message_dict) == ["amount_uzs"]
    assert not SiteExpense.objects.exists()


def test_future_date_is_refused(site):
    with pytest.raises(ValidationError) as error:
        add_expense(site, {"kind": "other", "amount_uzs": 1000, "date": f"{TODAY + timedelta(days=1):%Y-%m-%d}"})
    assert error.value.message_dict == {"date": ["Kelajakdagi kun uchun xarajat yozib bo'lmaydi."]}


@pytest.mark.parametrize("raw", ["05.12.2026", "2026-13-01", 20261205])
def test_bad_date_is_refused(site, raw):
    with pytest.raises(ValidationError) as error:
        add_expense(site, {"kind": "other", "amount_uzs": 1000, "date": raw})
    assert list(error.value.message_dict) == ["date"]


def test_long_note_is_refused(site):
    with pytest.raises(ValidationError) as error:
        add_expense(site, {"kind": "other", "amount_uzs": 1000, "note": "x" * 301})
    assert list(error.value.message_dict) == ["note"]


def test_data_must_be_an_object(site):
    with pytest.raises(ValidationError) as error:
        add_expense(site, ["other", 1000])
    assert list(error.value.message_dict) == ["kind"]


def test_pending_site_cannot_keep_expenses():
    pending = register(approve=False)
    with pytest.raises(ValidationError) as error:
        add_expense(pending, {"kind": "other", "amount_uzs": 1000})
    assert error.value.message_dict == {"site": ["Xarajatlar faqat tasdiqlangan ob'ekt uchun yoziladi."]}
    assert not SiteExpense.objects.exists()


# --- delete_expense ---------------------------------------------------------------------------

def test_delete_removes_only_that_entry(site):
    wrong, right = add_expense(site, {"kind": "other", "amount_uzs": 1000}), add_expense(site, {"kind": "other", "amount_uzs": 2000})
    delete_expense(site, wrong.pk)
    assert list(SiteExpense.objects.all()) == [right]


def test_another_sites_entry_is_not_found_and_kept(site):
    rival = register(**RIVAL)
    theirs = add_expense(rival, {"kind": "other", "amount_uzs": 1000})
    with pytest.raises(SiteExpense.DoesNotExist):
        delete_expense(site, theirs.pk)
    assert SiteExpense.objects.filter(pk=theirs.pk).exists()


def test_missing_entry_is_not_found(site):
    with pytest.raises(SiteExpense.DoesNotExist):
        delete_expense(site, 999999)


def test_pending_site_cannot_delete():
    pending = register(approve=False)
    with pytest.raises(ValidationError):
        delete_expense(pending, 1)
