"""10.3: PayrollMonth (a company's month: work days, overtime coefficient, closed or not) and PayrollLine (one worker's
amounts stored at closing), and their database rules."""
from datetime import date
from decimal import Decimal

import pytest
from django.contrib.admin.sites import site as admin_site
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import RestrictedError
from django.test import RequestFactory
from django.utils import timezone

from accounts.models import User
from accounts.serializers import RegistrationSerializer
from management.models import PayrollLine, PayrollMonth, Worker
from registration_payload import registration_data

pytestmark = pytest.mark.django_db
JAN, FEB = date(2026, 1, 1), date(2026, 2, 1)
RIVAL = {"username": "rival", "company_name": "Rival Build", "company_tin": "111222333",
         "site_permit_number": "RX-RIVAL-1"}
LINE = {"monthly_uzs": Decimal("6000000"), "present_days": 24, "overtime_hours": Decimal("6.5"),
        "base_uzs": Decimal("5538461.54"), "overtime_uzs": Decimal("187500.00"), "total_uzs": Decimal("5725961.54")}


@pytest.fixture(autouse=True)
def temp_media(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path


def register(**overrides):
    serializer = RegistrationSerializer(data=registration_data(**overrides))
    assert serializer.is_valid(), serializer.errors
    return serializer.save().company


@pytest.fixture
def company():
    return register()


@pytest.fixture
def worker(company):
    return Worker.objects.create(company=company, full_name="Akmal Karimov", trade="concrete")


@pytest.fixture
def january(company):
    return PayrollMonth.objects.create(company=company, month=JAN, work_days=26)


def rejected_by_db(model, **fields):
    try:
        with transaction.atomic():
            model.objects.create(**fields)
    except IntegrityError:
        return True
    return False


def errors_of(obj) -> dict:
    with pytest.raises(ValidationError) as error:
        obj.full_clean()
    return error.value.message_dict


# --- PayrollMonth ----------------------------------------------------------------------------

def test_new_month_is_open_with_coefficient_one(january):
    month = PayrollMonth.objects.get()
    assert (month.work_days, month.overtime_coefficient, month.closed_at, month.is_closed) == (26, Decimal("1.00"), None, False)
    assert str(month).endswith("— 01.2026")


def test_a_month_with_closed_at_is_closed(january):
    january.closed_at = timezone.now()
    january.save()
    assert PayrollMonth.objects.get().is_closed


def test_one_sheet_per_company_per_month(company, january):
    assert rejected_by_db(PayrollMonth, company=company, month=JAN, work_days=25)


def test_another_company_may_have_the_same_month(january):
    assert not rejected_by_db(PayrollMonth, company=register(**RIVAL), month=JAN, work_days=26)


def test_months_are_listed_newest_first(company, january):
    PayrollMonth.objects.create(company=company, month=FEB, work_days=24)
    assert [m.month for m in company.payroll_months.all()] == [FEB, JAN]


def test_month_must_be_its_first_day(company):
    assert rejected_by_db(PayrollMonth, company=company, month=date(2026, 1, 2), work_days=26)
    assert errors_of(PayrollMonth(company=company, month=date(2026, 1, 2), work_days=26)) == {
        "month": ["Oy sanasi oyning 1-kuni bo'lishi kerak."]}


@pytest.mark.parametrize("days", [0, 32])
def test_work_days_outside_1_to_31_are_refused_by_the_database(company, days):
    assert rejected_by_db(PayrollMonth, company=company, month=JAN, work_days=days)


@pytest.mark.parametrize("month, days, ok", [(JAN, 31, True), (FEB, 28, True), (FEB, 29, False),
                                             (date(2028, 2, 1), 29, True), (date(2026, 4, 1), 31, False)])
def test_work_days_cannot_exceed_the_days_of_that_month(company, month, days, ok):
    sheet = PayrollMonth(company=company, month=month, work_days=days)
    if ok:
        sheet.full_clean()
    else:
        assert errors_of(sheet) == {"work_days": [f"Bu oyda {days - 1} kun bor: ish kunlari undan ko'p bo'lolmaydi."]}


@pytest.mark.parametrize("value, ok", [("1", True), ("2.5", True), ("5", True), ("0.99", False), ("5.01", False)])
def test_overtime_coefficient_is_from_1_to_5(company, value, ok):
    fields = {"company": company, "month": JAN, "work_days": 26, "overtime_coefficient": Decimal(value)}
    if ok:
        PayrollMonth(**fields).full_clean()
        assert not rejected_by_db(PayrollMonth, **fields)
    else:
        assert list(errors_of(PayrollMonth(**fields))) == ["overtime_coefficient"]
        assert rejected_by_db(PayrollMonth, **fields)


# --- PayrollLine -----------------------------------------------------------------------------

def test_line_keeps_the_amounts_exactly(january, worker):
    PayrollLine.objects.create(payroll_month=january, worker=worker, **LINE)
    line = PayrollLine.objects.get()
    assert {k: getattr(line, k) for k in LINE} == LINE
    assert january.lines.get() == line and str(line).endswith("Akmal Karimov — 5725961.54 so'm")


def test_one_line_per_worker_per_month(january, worker):
    PayrollLine.objects.create(payroll_month=january, worker=worker, **LINE)
    other_amounts = {**LINE, "present_days": 20, "overtime_hours": Decimal("0"), "base_uzs": Decimal("4615384.62"),
                     "overtime_uzs": Decimal("0"), "total_uzs": Decimal("4615384.62")}
    assert rejected_by_db(PayrollLine, payroll_month=january, worker=worker, **other_amounts)


def test_total_must_be_base_plus_overtime(january, worker):
    assert rejected_by_db(PayrollLine, payroll_month=january, worker=worker, **{**LINE, "total_uzs": Decimal("5725961.55")})


@pytest.mark.parametrize("field, value", [("monthly_uzs", "0"), ("present_days", 32), ("overtime_hours", "-0.5"),
                                          ("base_uzs", "-0.01"), ("overtime_uzs", "-0.01")])
def test_impossible_line_values_are_refused_by_the_database(january, worker, field, value):
    fields = {**LINE, field: Decimal(value) if isinstance(value, str) else value}
    if field in ("base_uzs", "overtime_uzs"):     # keep the total consistent: only the sign is tested
        fields["total_uzs"] = fields["base_uzs"] + fields["overtime_uzs"]
    assert rejected_by_db(PayrollLine, payroll_month=january, worker=worker, **fields)


def test_zero_days_and_no_overtime_is_a_valid_line(january, worker):
    zero = {**LINE, "present_days": 0, "overtime_hours": Decimal("0"), "base_uzs": Decimal("0"),
            "overtime_uzs": Decimal("0"), "total_uzs": Decimal("0")}
    assert not rejected_by_db(PayrollLine, payroll_month=january, worker=worker, **zero)


# --- deletion --------------------------------------------------------------------------------

def test_a_worker_with_a_payroll_line_cannot_be_deleted(january, worker):
    PayrollLine.objects.create(payroll_month=january, worker=worker, **LINE)
    with pytest.raises(RestrictedError):
        worker.delete()


def test_deleting_the_company_account_removes_months_and_lines(company, january, worker):
    PayrollLine.objects.create(payroll_month=january, worker=worker, **LINE)
    company.user.delete()
    assert not PayrollMonth.objects.exists() and not PayrollLine.objects.exists()


@pytest.mark.parametrize("model", [PayrollMonth, PayrollLine])
def test_admin_sees_payroll_but_cannot_change_it(model):
    admin = User.objects.create_superuser(username="boss", password="Boss-parol-2026!")
    request = RequestFactory().get("/")
    request.user = admin
    model_admin = admin_site._registry[model]
    assert model_admin.has_view_permission(request)
    assert not (model_admin.has_add_permission(request) or model_admin.has_change_permission(request)
                or model_admin.has_delete_permission(request))
