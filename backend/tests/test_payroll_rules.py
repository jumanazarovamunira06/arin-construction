"""10.5: payroll rules — salary history, month settings, live pay, closing a month, and the lock on closed months."""
import threading
import time
from datetime import date, timedelta
from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import connection, transaction
from django.utils import timezone

from accounts.serializers import RegistrationSerializer
from management.models import (
    Attendance, PayrollClosedError, PayrollLine, PayrollMonth, Worker, WorkerSalary, close_month, month_end,
    month_pay, month_start, parse_month, payroll_sheet, salaries_in_effect, save_day, save_month_settings,
    set_salary, suggested_work_days,
)
from management.payroll import Day, worker_pay
from registration_payload import registration_data
from sites.models import ConstructionSite

pytestmark = pytest.mark.django_db
TODAY = timezone.localdate()
LAST = month_start(month_start(TODAY) - timedelta(days=1))      # the previous month: every day of it is in the past
BEFORE = month_start(LAST - timedelta(days=1))                  # the month before that
RIVAL = {"username": "rival", "company_name": "Rival Build", "company_tin": "111222333",
         "site_permit_number": "RX-RIVAL-1"}
D = Decimal


def register(**overrides):
    serializer = RegistrationSerializer(data=registration_data(**overrides))
    assert serializer.is_valid(), serializer.errors
    site = serializer.save()
    admin = get_user_model().objects.filter(is_superuser=True).first() or \
        get_user_model().objects.create_superuser(username="boss", password="Str0ngPass!")
    site = ConstructionSite.review(site.id, admin, approve=True)
    # the site has been running since BEFORE: attendance of past months is allowed only after the start (14.4)
    ConstructionSite.objects.filter(pk=site.pk).update(start_date=BEFORE)
    site.refresh_from_db()
    return site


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
def vali(company):
    return Worker.objects.create(company=company, full_name="Vali Aliyev", trade="mason")


def mark(site, worker, day, status="present", hours=8):
    """Write one attendance row directly (save_day writes a whole sheet; these tests need single days)."""
    return Attendance.objects.create(site=site, worker=worker, date=day, status=status,
                                     hours=D(str(hours)) if status == "present" else D("0"))


def days_of(month, count):
    return [month + timedelta(days=i) for i in range(count)]


def salary(worker, month, amount):
    return WorkerSalary.objects.create(worker=worker, month=month, monthly_uzs=D(amount))


def open_sheet(company, month=LAST, work_days=26, coefficient="1"):
    return save_month_settings(company, month, {"work_days": work_days, "overtime_coefficient": coefficient})


# --- small helpers -----------------------------------------------------------------------------

@pytest.mark.parametrize("month, days", [(date(2026, 1, 1), 27), (date(2026, 2, 1), 24), (date(2026, 3, 1), 26),
                                         (date(2028, 2, 1), 25)])
def test_suggested_work_days_are_monday_to_saturday(month, days):
    assert suggested_work_days(month) == days


def test_month_end_handles_leap_years():
    assert (month_end(date(2028, 2, 1)), month_end(date(2026, 2, 1)), month_end(date(2026, 12, 1))) == (
        date(2028, 2, 29), date(2026, 2, 28), date(2026, 12, 31))


@pytest.mark.parametrize("raw, ok", [("2026-01", True), ("2026-1", True), ("2026-13", False), ("01-2026", False),
                                     ("", False), (None, False), (202601, False), ("1999-12", False)])
def test_parse_month(raw, ok):
    if ok:
        assert parse_month(raw) == date(2026, 1, 1)
    else:
        with pytest.raises(ValidationError) as error:
            parse_month(raw)
        assert list(error.value.message_dict) == ["month"]


# --- salary --------------------------------------------------------------------------------------

def test_salary_in_effect_follows_the_history(company, ali, vali):
    salary(ali, date(2026, 1, 1), "6000000")
    salary(ali, date(2026, 4, 1), "7000000")
    salary(vali, date(2026, 3, 1), "5000000")
    assert salaries_in_effect(company, date(2025, 12, 1)) == {}
    assert salaries_in_effect(company, date(2026, 3, 1)) == {ali.pk: D("6000000"), vali.pk: D("5000000")}
    assert salaries_in_effect(company, date(2026, 5, 1)) == {ali.pk: D("7000000"), vali.pk: D("5000000")}


def test_salaries_of_another_company_are_not_mixed_in(company, ali):
    rival = Worker.objects.create(company=register(**RIVAL).company, full_name="Begona", trade="welder")
    salary(rival, LAST, "9000000")
    assert salaries_in_effect(company, LAST) == {}


def test_set_salary_creates_then_replaces_the_months_record(company, ali):
    set_salary(company, ali.pk, {"month": f"{LAST:%Y-%m}", "monthly_uzs": 6000000})
    set_salary(company, ali.pk, {"month": f"{LAST:%Y-%m}", "monthly_uzs": "6500000.50"})
    assert list(ali.salaries.values_list("month", "monthly_uzs")) == [(LAST, D("6500000.50"))]


@pytest.mark.parametrize("data, field", [
    ({"month": "2026-01", "monthly_uzs": 0}, "monthly_uzs"),
    ({"month": "2026-01", "monthly_uzs": "1000000000.01"}, "monthly_uzs"),
    ({"month": "2026-01", "monthly_uzs": "olti million"}, "monthly_uzs"),
    ({"month": "2026-01", "monthly_uzs": True}, "monthly_uzs"),
    ({"month": "2026-01", "monthly_uzs": "1.005"}, "monthly_uzs"),
    ({"month": "yanvar", "monthly_uzs": 6000000}, "month"),
    ({"monthly_uzs": 6000000}, "month"),
    ([], "month"),
])
def test_bad_salary_data_is_refused(company, ali, data, field):
    with pytest.raises(ValidationError) as error:
        set_salary(company, ali.pk, data)
    assert list(error.value.message_dict) == [field]
    assert not WorkerSalary.objects.exists()


@pytest.mark.parametrize("amount", ["olti million", True, None, [6000000]])
def test_salary_that_is_not_a_number_gets_a_clear_message(company, ali, amount):
    with pytest.raises(ValidationError) as error:
        set_salary(company, ali.pk, {"month": "2026-01", "monthly_uzs": amount})
    assert error.value.message_dict == {"monthly_uzs": ["Oylikni son ko'rinishida yozing."]}


def test_another_companys_worker_is_not_found(company):
    rival = Worker.objects.create(company=register(**RIVAL).company, full_name="Begona", trade="welder")
    with pytest.raises(Worker.DoesNotExist):
        set_salary(company, rival.pk, {"month": "2026-01", "monthly_uzs": 6000000})


def test_salary_cannot_reach_a_closed_month(company, ali):
    sheet = open_sheet(company)
    sheet.closed_at = timezone.now()
    sheet.save()
    for month in (LAST, BEFORE):          # the closed month itself, and any month before it
        with pytest.raises(PayrollClosedError) as error:
            set_salary(company, ali.pk, {"month": f"{month:%Y-%m}", "monthly_uzs": 6000000})
        assert str(error.value) == f"{LAST:%m.%Y} oyi yopilgan: undan oldingi oylarning oyligini o'zgartirib bo'lmaydi."
    set_salary(company, ali.pk, {"month": f"{month_start(TODAY):%Y-%m}", "monthly_uzs": 6000000})   # later: fine
    assert list(ali.salaries.values_list("month", flat=True)) == [month_start(TODAY)]


# --- month settings ------------------------------------------------------------------------------

def test_unsaved_month_suggests_values_without_writing(company):
    sheet = payroll_sheet(company, date(2026, 1, 1))
    assert (sheet.pk, sheet.work_days, sheet.overtime_coefficient, sheet.is_closed) == (None, 27, D("1"), False)
    assert not PayrollMonth.objects.exists()


def test_unsaved_month_takes_the_coefficient_of_the_latest_earlier_month(company):
    open_sheet(company, date(2026, 1, 1), coefficient="1.5")
    open_sheet(company, date(2026, 2, 1), coefficient="2")
    open_sheet(company, date(2026, 6, 1), coefficient="3")
    assert payroll_sheet(company, date(2026, 4, 1)).overtime_coefficient == D("2")


def test_saved_month_is_returned_as_saved(company):
    saved = open_sheet(company, work_days=25, coefficient="1.25")
    assert payroll_sheet(company, LAST) == saved
    assert (saved.work_days, saved.overtime_coefficient) == (25, D("1.25"))


def test_settings_are_updated_not_duplicated(company):
    open_sheet(company, work_days=25)
    open_sheet(company, work_days=24)
    assert list(PayrollMonth.objects.values_list("work_days", flat=True)) == [24]


@pytest.mark.parametrize("data, field", [
    ({"work_days": 32}, "work_days"), ({"work_days": 0}, "work_days"), ({"work_days": True}, "work_days"),
    ({"work_days": "26"}, "work_days"), ({}, "work_days"),
    ({"work_days": 26, "overtime_coefficient": "0.5"}, "overtime_coefficient"),
    ({"work_days": 26, "overtime_coefficient": "ikki"}, "overtime_coefficient"),
])
def test_bad_settings_are_refused(company, data, field):
    with pytest.raises(ValidationError) as error:
        save_month_settings(company, LAST, data)
    assert list(error.value.message_dict) == [field]
    assert not PayrollMonth.objects.exists()


def test_work_days_above_the_days_of_the_month_are_refused(company):
    with pytest.raises(ValidationError) as error:
        save_month_settings(company, date(2026, 2, 1), {"work_days": 30})
    assert error.value.message_dict == {"work_days": ["Bu oyda 28 kun bor: ish kunlari undan ko'p bo'lolmaydi."]}


def test_settings_of_a_closed_month_cannot_change(company):
    sheet = open_sheet(company)
    sheet.closed_at = timezone.now()
    sheet.save()
    with pytest.raises(PayrollClosedError):
        save_month_settings(company, LAST, {"work_days": 20})
    assert PayrollMonth.objects.get().work_days == 26


# --- live pay ------------------------------------------------------------------------------------

def test_month_pay_matches_the_calculation_for_each_worker(site, company, ali, vali):
    salary(ali, BEFORE, "6000000")
    for day in days_of(LAST, 20):
        mark(site, ali, day, hours=10 if day == LAST else 8)
    mark(site, ali, LAST + timedelta(days=20), status="sick")
    mark(site, vali, LAST, hours=8)                                     # vali: no salary yet
    pays = dict(month_pay(company, open_sheet(company, coefficient="1.5")))
    expected = worker_pay(D("6000000"), 26, D("1.5"), [Day(site.pk, "present", D("10"))]
                          + [Day(site.pk, "present", D("8"))] * 19 + [Day(site.pk, "sick", D("0"))])
    assert pays[ali] == expected and pays[ali].present_days == 20 and pays[ali].overtime_hours == D("2")
    assert pays[vali].salary_missing and pays[vali].present_days == 1


def test_month_pay_lists_active_salaried_workers_and_anyone_who_has_attendance(site, company, ali, vali):
    idle = Worker.objects.create(company=company, full_name="Idle Ishchi", trade="helper")            # nothing
    archived = Worker.objects.create(company=company, full_name="Arxiv Ishchi", trade="helper", is_active=False)
    salary(archived, BEFORE, "5000000")                                 # archived, no attendance: left out
    old = Worker.objects.create(company=company, full_name="Eski Ishchi", trade="helper")
    mark(site, old, LAST)
    old.is_active = False
    old.save()                                                          # archived later, but worked: listed
    salary(vali, BEFORE, "5000000")                                     # active with salary, no attendance: listed
    names = [w.full_name for w, _ in month_pay(company, open_sheet(company))]
    assert names == ["Eski Ishchi", "Vali Aliyev"] and idle and ali


def test_attendance_outside_the_month_is_not_counted(site, company, ali):
    salary(ali, BEFORE, "6000000")
    mark(site, ali, LAST - timedelta(days=1))
    mark(site, ali, month_end(LAST))
    [(_, pay)] = month_pay(company, open_sheet(company))
    assert pay.present_days == 1


# --- closing -------------------------------------------------------------------------------------

def test_close_stores_exactly_the_live_amounts_and_locks_the_month(site, company, ali, vali):
    salary(ali, BEFORE, "6000000")
    salary(vali, LAST, "4500000")
    for day in days_of(LAST, 24):
        mark(site, ali, day, hours=14.5 if day == LAST else 8)
    for day in days_of(LAST, 10):
        mark(site, vali, day)
    sheet = open_sheet(company)
    live = dict(month_pay(company, sheet))
    closed = close_month(company, LAST, today=TODAY)
    assert closed.is_closed and PayrollMonth.objects.get().closed_at is not None
    lines = {line.worker: line for line in PayrollLine.objects.filter(payroll_month=closed)}
    assert set(lines) == {ali, vali}
    for worker, line in lines.items():
        pay = live[worker]
        assert (line.monthly_uzs, line.present_days, line.overtime_hours, line.base_uzs, line.overtime_uzs,
                line.total_uzs) == (pay.monthly_uzs, pay.present_days, pay.overtime_hours, pay.base_uzs,
                                    pay.overtime_uzs, pay.total_uzs)
    assert lines[ali].total_uzs == D("5725961.54")


def test_a_month_closes_only_once(company):
    open_sheet(company)
    close_month(company, LAST, today=TODAY)
    with pytest.raises(PayrollClosedError) as error:
        close_month(company, LAST, today=TODAY)
    assert str(error.value) == f"{LAST:%m.%Y} oyi allaqachon yopilgan."


def test_a_month_closes_only_after_it_has_ended(company):
    open_sheet(company)
    for today in (month_end(LAST), LAST):
        with pytest.raises(ValidationError) as error:
            close_month(company, LAST, today=today)
        assert error.value.message_dict == {"month": ["Oy tugamaguncha uni yopib bo'lmaydi."]}
    close_month(company, LAST, today=month_end(LAST) + timedelta(days=1))


def test_work_days_must_be_saved_before_closing(company):
    with pytest.raises(ValidationError) as error:
        close_month(company, LAST, today=TODAY)
    assert error.value.message_dict == {"work_days": ["Avval oyning ish kunlarini saqlang."]}
    assert not PayrollMonth.objects.exists()


def test_closing_is_refused_while_someone_who_came_has_no_salary(site, company, ali, vali):
    mark(site, ali, LAST)
    mark(site, vali, LAST)
    salary(vali, BEFORE, "5000000")
    open_sheet(company)
    with pytest.raises(ValidationError) as error:
        close_month(company, LAST, today=TODAY)
    assert error.value.message_dict == {"salary": ["Oylik kiritilmagan: Ali Valiyev."]}
    assert not PayrollMonth.objects.get().is_closed and not PayrollLine.objects.exists()


def test_worker_without_salary_who_never_came_gets_no_line(site, company, ali):
    mark(site, ali, LAST, status="sick")
    open_sheet(company)
    close_month(company, LAST, today=TODAY)
    assert not PayrollLine.objects.exists()


def test_a_salaried_worker_with_no_days_gets_a_zero_line(company, ali):
    salary(ali, BEFORE, "6000000")
    open_sheet(company)
    close_month(company, LAST, today=TODAY)
    line = PayrollLine.objects.get()
    assert (line.worker, line.present_days, line.total_uzs) == (ali, 0, D("0.00"))


def test_closed_amounts_do_not_follow_later_salary_changes(site, company, ali):
    salary(ali, BEFORE, "6000000")
    mark(site, ali, LAST)
    open_sheet(company)
    close_month(company, LAST, today=TODAY)
    set_salary(company, ali.pk, {"month": f"{month_start(TODAY):%Y-%m}", "monthly_uzs": 9000000})
    assert PayrollLine.objects.get().monthly_uzs == D("6000000")


# --- the lock on attendance ------------------------------------------------------------------------

def test_attendance_of_a_closed_month_cannot_change(site, company, ali):
    mark(site, ali, LAST, status="sick")
    open_sheet(company)
    close_month(company, LAST, today=TODAY)
    with pytest.raises(PayrollClosedError) as error:
        save_day(site, LAST, [{"worker": ali.pk, "status": "present", "hours": 8}])
    assert str(error.value) == f"{LAST:%m.%Y} oyi yopilgan: davomatni o'zgartirib bo'lmaydi."
    with pytest.raises(PayrollClosedError):
        save_day(site, LAST, [])                                       # removing a mark is a change too
    assert list(Attendance.objects.values_list("status", flat=True)) == ["sick"]


def test_open_months_and_other_companies_are_not_locked(site, company, ali):
    open_sheet(company)                                                # saved but not closed
    save_day(site, LAST, [{"worker": ali.pk, "status": "present", "hours": 8}])
    rival_site = register(**RIVAL)
    rival = open_sheet(rival_site.company)
    rival.closed_at = timezone.now()
    rival.save()
    save_day(site, LAST + timedelta(days=1), [{"worker": ali.pk, "status": "present", "hours": 8}])
    save_day(site, TODAY, [{"worker": ali.pk, "status": "present", "hours": 8}])
    assert Attendance.objects.count() == 3


@pytest.mark.django_db(transaction=True)   # real commits, so two connections can see each other
def test_attendance_saved_while_the_month_is_being_closed_waits_and_is_refused(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path
    site = register()
    ali = Worker.objects.create(company=site.company, full_name="Ali Valiyev", trade="concrete")
    open_sheet(site.company)
    closing = threading.Barrier(2)
    results = {}

    def close():
        try:
            with transaction.atomic():
                close_month(site.company, LAST, today=TODAY)
                closing.wait()
                time.sleep(0.5)                       # not committed yet: the attendance save runs meanwhile
            results["close"] = "closed"
        finally:
            connection.close()

    def attend():
        try:
            closing.wait()
            save_day(site, LAST, [{"worker": ali.pk, "status": "present", "hours": 8}])
            results["attend"] = "saved"
        except PayrollClosedError:
            results["attend"] = "refused"
        finally:
            connection.close()

    threads = [threading.Thread(target=close), threading.Thread(target=attend)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=10)
    assert results == {"close": "closed", "attend": "refused"}
    assert not Attendance.objects.exists()


def test_attendance_api_answers_409_for_a_closed_month(client, site, company, ali):
    open_sheet(company)
    close_month(company, LAST, today=TODAY)
    login = client.post("/api/auth/login/", {"username": "goldenhouse", "password": "Qurilish#2026"},
                        content_type="application/json")
    response = client.put(f"/api/sites/{site.pk}/attendance/?date={LAST:%Y-%m-%d}",
                          {"rows": [{"worker": ali.pk, "status": "present", "hours": 8}]},
                          content_type="application/json", HTTP_AUTHORIZATION=f"Bearer {login.json()['access']}")
    assert response.status_code == 409
    assert response.json() == {"detail": f"{LAST:%m.%Y} oyi yopilgan: davomatni o'zgartirib bo'lmaydi."}
    assert not Attendance.objects.exists()


@pytest.mark.django_db(transaction=True)
def test_closing_waits_for_an_attendance_save_in_progress_and_counts_it(settings, tmp_path):
    """The other order: attendance is being saved (not committed yet) when the month is closed. Closing must wait
    and include that day — without its own lock it would compute the lines first and miss the day."""
    settings.MEDIA_ROOT = tmp_path
    site = register()
    ali = Worker.objects.create(company=site.company, full_name="Ali Valiyev", trade="concrete")
    salary(ali, BEFORE, "6000000")
    open_sheet(site.company)
    saving = threading.Barrier(2)
    results = {}

    def attend():
        try:
            with transaction.atomic():
                save_day(site, LAST, [{"worker": ali.pk, "status": "present", "hours": 8}])
                saving.wait()
                time.sleep(0.5)                       # not committed yet: closing starts meanwhile
            results["attend"] = "saved"
        finally:
            connection.close()

    def close():
        try:
            saving.wait()
            close_month(site.company, LAST, today=TODAY)
            results["close"] = "closed"
        finally:
            connection.close()

    threads = [threading.Thread(target=attend), threading.Thread(target=close)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=10)
    assert results == {"attend": "saved", "close": "closed"}
    assert PayrollLine.objects.get().present_days == 1
