"""10.6: payments on a closed month's payroll line — only up to the line's total, the balance is computed."""
import threading
import time
from datetime import timedelta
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
    Attendance, PayrollLine, PayrollMonth, PayrollPayment, Worker, WorkerSalary, add_payment, close_month,
    lines_with_balance, month_start, save_month_settings,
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


def closed_month_with(site, workers):
    """Each (worker, present days) gets 6 000 000 a month; 20 work days -> 300 000 a day. The month is closed."""
    for worker, present in workers:
        WorkerSalary.objects.create(worker=worker, month=BEFORE, monthly_uzs=D("6000000"))
        for i in range(present):
            Attendance.objects.create(site=site, worker=worker, date=LAST + timedelta(days=i), status="present",
                                      hours=D("8"))
    save_month_settings(site.company, LAST, {"work_days": 20, "overtime_coefficient": 1})
    return close_month(site.company, LAST, today=TODAY)


@pytest.fixture(autouse=True)
def temp_media(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path


@pytest.fixture
def site():
    return register()


@pytest.fixture
def company(site):
    return site.company


@pytest.fixture
def ali(company):
    return Worker.objects.create(company=company, full_name="Ali Valiyev", trade="concrete")


@pytest.fixture
def line(site, ali):
    closed_month_with(site, [(ali, 4)])
    line = PayrollLine.objects.get(worker=ali)
    assert line.total_uzs == D("1200000.00")
    return line


def pay(company, line, amount, paid_on=None):
    data = {"amount_uzs": amount} if paid_on is None else {"amount_uzs": amount, "paid_on": paid_on}
    return add_payment(company, line.pk, data, today=TODAY)


def refused(company, line, data):
    with pytest.raises(ValidationError) as error:
        add_payment(company, line.pk, data, today=TODAY)
    assert not PayrollPayment.objects.exists()
    return error.value.message_dict


# --- paying --------------------------------------------------------------------------------------

def test_full_payment_defaults_to_today(company, line):
    payment = pay(company, line, "1200000")
    payment.refresh_from_db()
    assert (payment.line, payment.amount_uzs, payment.paid_on) == (line, D("1200000.00"), TODAY)


def test_balance_follows_the_payments(site, company, ali):
    vali = Worker.objects.create(company=company, full_name="Vali Aliyev", trade="mason")
    sheet = closed_month_with(site, [(ali, 4), (vali, 2)])
    ali_line, vali_line = PayrollLine.objects.get(worker=ali), PayrollLine.objects.get(worker=vali)
    pay(company, ali_line, 500000, f"{LAST:%Y-%m-%d}")
    pay(company, ali_line, "200000.50")
    rows = {row.worker_id: (row.total_uzs, row.paid_uzs, row.balance_uzs) for row in lines_with_balance(sheet)}
    assert rows == {ali.pk: (D("1200000.00"), D("700000.50"), D("499999.50")),
                    vali.pk: (D("600000.00"), D("0"), D("600000.00"))}
    pay(company, ali_line, "499999.50")                                    # exactly the rest
    assert lines_with_balance(sheet).get(worker=ali).balance_uzs == D("0")


def test_balance_counts_only_the_lines_own_payments(site, company, ali):
    """A second closed month: its payments must not leak into the first month's balance."""
    first = closed_month_with(site, [(ali, 4)])
    pay(company, PayrollLine.objects.get(payroll_month=first), 100000)
    other = PayrollMonth.objects.create(company=company, month=BEFORE, work_days=20, closed_at=timezone.now())
    other_line = PayrollLine.objects.create(payroll_month=other, worker=ali, monthly_uzs=D("6000000"), present_days=1,
                                            overtime_hours=D("0"), base_uzs=D("300000"), overtime_uzs=D("0"),
                                            total_uzs=D("300000"))
    pay(company, other_line, 300000)
    assert [(r.paid_uzs, r.balance_uzs) for r in lines_with_balance(first)] == [(D("100000.00"), D("1100000.00"))]
    assert [(r.paid_uzs, r.balance_uzs) for r in lines_with_balance(other)] == [(D("300000.00"), D("0.00"))]


def test_more_than_the_balance_is_refused_with_the_balance_shown(company, line):
    pay(company, line, 1000000)
    with pytest.raises(ValidationError) as error:
        pay(company, line, "200000.01")
    assert error.value.message_dict == {"amount_uzs": ["Qoldiq 200000.00 so'm: undan ko'p to'lab bo'lmaydi."]}
    pay(company, line, 200000)
    with pytest.raises(ValidationError) as error:
        pay(company, line, "0.01")
    assert error.value.message_dict == {"amount_uzs": ["To'liq to'langan."]}
    assert PayrollPayment.objects.count() == 2


def test_first_payment_above_the_total_is_refused(company, line):
    assert refused(company, line, {"amount_uzs": "1200000.01"}) == {
        "amount_uzs": ["Qoldiq 1200000.00 so'm: undan ko'p to'lab bo'lmaydi."]}


@pytest.mark.parametrize("amount", ["bir million", True, None, [100], "NaN", "Infinity"])
def test_amount_that_is_not_a_number_gets_a_clear_message(company, line, amount):
    assert refused(company, line, {"amount_uzs": amount}) == {"amount_uzs": ["Summani son ko'rinishida yozing."]}


@pytest.mark.parametrize("amount", [0, -5, "0.001", "100.123"])
def test_amount_must_be_positive_whole_tiyin(company, line, amount):
    assert list(refused(company, line, {"amount_uzs": amount})) == ["amount_uzs"]


def test_data_must_be_an_object(company, line):
    assert list(refused(company, line, ["1000"])) == ["amount_uzs"]


# --- the date -------------------------------------------------------------------------------------

def test_first_day_of_the_month_is_allowed(company, line):
    assert pay(company, line, 1000, f"{LAST:%Y-%m-%d}").paid_on == LAST


@pytest.mark.parametrize("paid_on, message", [
    ("tomorrow", "To'lov sanasi kelajakda bo'lolmaydi."),
    ("day before", "To'lov sanasi ish haqi oyidan oldin bo'lolmaydi."),
    ("2026/01/05", "Sana YYYY-MM-DD formatida bo'lsin."),
    ("2026-02-30", "Sana YYYY-MM-DD formatida bo'lsin."),
    (20260105, "Sana YYYY-MM-DD formatida bo'lsin."),
])
def test_bad_dates_are_refused(company, line, paid_on, message):
    paid_on = {"tomorrow": f"{TODAY + timedelta(days=1):%Y-%m-%d}",
               "day before": f"{LAST - timedelta(days=1):%Y-%m-%d}"}.get(paid_on, paid_on)
    assert refused(company, line, {"amount_uzs": 1000, "paid_on": paid_on}) == {"paid_on": [message]}


# --- whose line, which month ---------------------------------------------------------------------

def test_another_companys_line_is_not_found(company, line):
    rival = register(**RIVAL).company
    with pytest.raises(PayrollLine.DoesNotExist):
        add_payment(rival, line.pk, {"amount_uzs": 1000}, today=TODAY)
    assert not PayrollPayment.objects.exists()


def test_line_of_an_open_month_is_refused(company, ali):
    """Lines are written only when a month closes; this guards against a line appearing on an open month."""
    sheet = PayrollMonth.objects.create(company=company, month=LAST, work_days=20)
    open_line = PayrollLine.objects.create(payroll_month=sheet, worker=ali, monthly_uzs=D("6000000"), present_days=1,
                                           overtime_hours=D("0"), base_uzs=D("300000"), overtime_uzs=D("0"),
                                           total_uzs=D("300000"))
    assert refused(company, open_line, {"amount_uzs": 1000}) == {"line": ["To'lov faqat yopilgan oy uchun yoziladi."]}


# --- database --------------------------------------------------------------------------------------

def test_database_refuses_a_zero_payment(line):
    with pytest.raises(IntegrityError), transaction.atomic():
        PayrollPayment.objects.create(line=line, amount_uzs=D("0"), paid_on=TODAY)


def test_admin_sees_payments_but_cannot_change_them(company, line):
    payment = pay(company, line, 1000)
    request = RequestFactory().get("/")
    request.user = get_user_model().objects.filter(is_superuser=True).first()
    model_admin = admin_site._registry[PayrollPayment]
    assert model_admin.has_view_permission(request)
    assert not (model_admin.has_add_permission(request) or model_admin.has_change_permission(request, payment)
                or model_admin.has_delete_permission(request, payment))


def test_payments_go_with_the_company_account(company, line):
    pay(company, line, 1000)
    company.delete()
    assert not PayrollPayment.objects.exists()


@pytest.mark.django_db(transaction=True)
def test_two_payments_at_once_cannot_overpay(settings, tmp_path):
    """Both see a balance of 1 200 000 and pay 700 000; the line lock makes the second one see 500 000."""
    settings.MEDIA_ROOT = tmp_path
    site = register()
    ali = Worker.objects.create(company=site.company, full_name="Ali Valiyev", trade="concrete")
    closed_month_with(site, [(ali, 4)])
    line = PayrollLine.objects.get()
    start = threading.Barrier(2)
    results = []

    def attempt():
        try:
            start.wait()
            with transaction.atomic():
                add_payment(site.company, line.pk, {"amount_uzs": 700000}, today=TODAY)
                time.sleep(0.5)                       # hold the transaction: the other one must wait, not pass
            results.append("paid")
        except ValidationError as error:
            results.append(error.message_dict["amount_uzs"][0])
        finally:
            connection.close()

    threads = [threading.Thread(target=attempt) for _ in range(2)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=10)
    assert sorted(results) == ["Qoldiq 500000.00 so'm: undan ko'p to'lab bo'lmaydi.", "paid"]
    assert [p.amount_uzs for p in PayrollPayment.objects.all()] == [D("700000.00")]
