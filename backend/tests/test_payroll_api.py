"""10.7: payroll API — access, isolation between companies, month sheet (open / closed), salary, closing, payments."""
from datetime import timedelta
from decimal import ROUND_HALF_UP, Decimal

import pytest
from django.contrib.auth import get_user_model
from django.utils import timezone

from accounts.serializers import RegistrationSerializer
from management.models import (
    Attendance, PayrollLine, PayrollMonth, PayrollPayment, Worker, WorkerSalary, month_end, month_start,
    suggested_work_days,
)
from management.serializers import payroll_payload
from registration_payload import registration_data
from sites.models import ConstructionSite

pytestmark = pytest.mark.django_db
TODAY = timezone.localdate()
LAST = month_start(month_start(TODAY) - timedelta(days=1))      # the previous month: it can be closed
BEFORE = month_start(LAST - timedelta(days=1))
COMPANY_PASSWORD = "Qurilish#2026"   # registration_data() default
ADMIN_PASSWORD = "Str0ngPass!"
RIVAL = {"username": "rival", "company_name": "Rival Build", "company_tin": "111222333",
         "site_permit_number": "RX-RIVAL-1"}
SECRET_NAME = "Maxfiy Begonayev"      # a rival's worker: must never appear in our responses
D = Decimal


@pytest.fixture(autouse=True)
def temp_media(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path


def register(admin_user, **overrides) -> ConstructionSite:
    serializer = RegistrationSerializer(data=registration_data(**overrides))
    assert serializer.is_valid(), serializer.errors
    site = ConstructionSite.review(serializer.save().id, admin_user, approve=True)
    # running since BEFORE: past months' attendance is after the start (14.4)
    ConstructionSite.objects.filter(pk=site.pk).update(start_date=BEFORE)
    site.refresh_from_db()
    return site


@pytest.fixture
def admin_user():
    return get_user_model().objects.create_superuser(username="boss", password=ADMIN_PASSWORD)


@pytest.fixture
def site(admin_user):
    return register(admin_user)


@pytest.fixture
def ali(site):
    """6 000 000 a month from BEFORE; present 4 days of LAST, one of them 10 h (2 h overtime)."""
    worker = Worker.objects.create(company=site.company, full_name="Ali Valiyev", trade="concrete")
    WorkerSalary.objects.create(worker=worker, month=BEFORE, monthly_uzs=D("6000000"))
    for i, hours in enumerate(["8", "8", "8", "10"]):
        Attendance.objects.create(site=site, worker=worker, date=LAST + timedelta(days=i), status="present",
                                  hours=D(hours))
    return worker


@pytest.fixture
def rival(admin_user):
    site = register(admin_user, **RIVAL)
    worker = Worker.objects.create(company=site.company, full_name=SECRET_NAME, trade="helper")
    WorkerSalary.objects.create(worker=worker, month=BEFORE, monthly_uzs=D("9000000"))
    Attendance.objects.create(site=site, worker=worker, date=LAST, status="present", hours=D("8"))
    return worker


def auth(client, username, password) -> dict:
    response = client.post("/api/auth/login/", {"username": username, "password": password},
                           content_type="application/json")
    return {"HTTP_AUTHORIZATION": f"Bearer {response.json()['access']}"}


@pytest.fixture
def owner(client, site):
    return auth(client, "goldenhouse", COMPANY_PASSWORD)


def send(client, method, path, headers, data=None):
    return getattr(client, method)(path, data, content_type="application/json", **headers)


def month_url(month=LAST, close=False):
    return f"/api/payroll/{month:%Y-%m}/" + ("close/" if close else "")


def close_last(client, owner):
    assert send(client, "put", month_url(), owner, {"work_days": 20, "overtime_coefficient": 1.5}).status_code == 200
    response = send(client, "post", month_url(close=True), owner)
    assert response.status_code == 200, response.json()
    return response.json()


# --- who may call -----------------------------------------------------------------------

ENDPOINTS = [("get", "/api/payroll/2026-01/"), ("put", "/api/payroll/2026-01/"), ("post", "/api/payroll/2026-01/close/"),
             ("get", "/api/payroll/lines/1/payments/"), ("post", "/api/payroll/lines/1/payments/"),
             ("get", "/api/workers/1/salary/"), ("put", "/api/workers/1/salary/")]


@pytest.mark.parametrize("method, path", ENDPOINTS)
def test_no_token_is_401(client, method, path):
    assert send(client, method, path, {}).status_code == 401


@pytest.mark.parametrize("method, path", ENDPOINTS)
def test_platform_admin_is_not_a_company(client, admin_user, method, path):
    headers = auth(client, "boss", ADMIN_PASSWORD)
    assert send(client, method, path, headers, {}).status_code == 403


# --- the month sheet ----------------------------------------------------------------------

def test_open_month_shows_live_amounts_with_suggested_settings(client, owner, site, ali, rival):
    vali = Worker.objects.create(company=site.company, full_name="Vali Aliyev", trade="rebar")
    Attendance.objects.create(site=site, worker=vali, date=LAST, status="present", hours=D("8"))
    response = send(client, "get", month_url(), owner)
    assert response.status_code == 200
    data = response.json()
    work_days = suggested_work_days(LAST)
    base = float((D("6000000") * 4 / work_days).quantize(D("0.01"), rounding=ROUND_HALF_UP))
    overtime = float((D("2") * D("6000000") / (work_days * 8)).quantize(D("0.01"), rounding=ROUND_HALF_UP))
    assert {k: data[k] for k in ("month", "work_days", "suggested_work_days", "overtime_coefficient", "saved",
                                 "closed", "closed_at", "month_ended")} == {
        "month": f"{LAST:%Y-%m}", "work_days": work_days, "suggested_work_days": work_days,
        "overtime_coefficient": 1.0, "saved": False, "closed": False, "closed_at": None, "month_ended": True}
    rows = {row["worker"]["full_name"]: row for row in data["rows"]}
    assert set(rows) == {"Ali Valiyev", "Vali Aliyev"}
    assert rows["Ali Valiyev"] == {
        "worker": rows["Ali Valiyev"]["worker"], "line": None, "salary_missing": False, "monthly_uzs": 6000000.0,
        "present_days": 4, "overtime_hours": 2.0, "base_uzs": base, "overtime_uzs": overtime,
        "total_uzs": round(base + overtime, 2), "paid_uzs": None, "balance_uzs": None}
    assert (rows["Vali Aliyev"]["salary_missing"], rows["Vali Aliyev"]["total_uzs"],
            rows["Vali Aliyev"]["present_days"]) == (True, None, 1)
    assert data["totals"] == {"total_uzs": round(base + overtime, 2), "paid_uzs": None, "balance_uzs": None}
    assert SECRET_NAME not in response.content.decode()


def test_current_month_has_not_ended(client, owner):
    assert send(client, "get", month_url(month_start(TODAY)), owner).json()["month_ended"] is False


def test_month_has_ended_only_after_its_last_day(site):
    assert payroll_payload(site.company, LAST, today=month_end(LAST))["month_ended"] is False
    assert payroll_payload(site.company, LAST, today=month_end(LAST) + timedelta(days=1))["month_ended"] is True


@pytest.mark.parametrize("month", ["2026-13", "2026", "1999-12", "yanvar"])
def test_bad_month_is_400(client, owner, month):
    for method, path in (("get", f"/api/payroll/{month}/"), ("put", f"/api/payroll/{month}/"),
                         ("post", f"/api/payroll/{month}/close/")):
        response = send(client, method, path, owner, {"work_days": 20})
        assert (response.status_code, list(response.json())) == (400, ["month"])


def test_settings_are_saved_and_recalculate(client, owner, ali):
    response = send(client, "put", month_url(), owner, {"work_days": 20, "overtime_coefficient": 1.5})
    assert response.status_code == 200
    data = response.json()
    assert (data["saved"], data["work_days"], data["overtime_coefficient"]) == (True, 20, 1.5)
    # base 6 000 000 × 4 ÷ 20 = 1 200 000; overtime 2 h × 37 500 × 1.5 = 112 500
    assert (data["rows"][0]["base_uzs"], data["rows"][0]["overtime_uzs"], data["totals"]["total_uzs"]) == (
        1200000.0, 112500.0, 1312500.0)
    assert PayrollMonth.objects.get().work_days == 20


@pytest.mark.parametrize("payload, keys", [({"work_days": "yigirma"}, ["work_days"]),
                                           ({"work_days": 40}, ["work_days"]),
                                           ({"work_days": 20, "overtime_coefficient": 9}, ["overtime_coefficient"])])
def test_bad_settings_are_400_under_the_field(client, owner, payload, keys):
    response = send(client, "put", month_url(), owner, payload)
    assert (response.status_code, list(response.json())) == (400, keys)
    assert not PayrollMonth.objects.exists()


# --- closing ------------------------------------------------------------------------------

def test_closing_stores_lines_and_locks_the_month(client, owner, ali, rival):
    data = close_last(client, owner)
    line = PayrollLine.objects.get(payroll_month__company=ali.company)
    assert (data["closed"], data["closed_at"] is not None) == (True, True)
    assert data["rows"] == [{
        "worker": data["rows"][0]["worker"], "line": line.pk, "salary_missing": False, "monthly_uzs": 6000000.0,
        "present_days": 4, "overtime_hours": 2.0, "base_uzs": 1200000.0, "overtime_uzs": 112500.0,
        "total_uzs": 1312500.0, "paid_uzs": 0.0, "balance_uzs": 1312500.0}]
    assert data["totals"] == {"total_uzs": 1312500.0, "paid_uzs": 0.0, "balance_uzs": 1312500.0}
    assert send(client, "get", month_url(), owner).json() == data
    assert not PayrollMonth.objects.filter(company=rival.company).exists()    # the rival's month is untouched


def test_closed_month_refuses_changes_with_409(client, owner, site, ali):
    close_last(client, owner)
    again = send(client, "post", month_url(close=True), owner)
    settings = send(client, "put", month_url(), owner, {"work_days": 21})
    salary = send(client, "put", f"/api/workers/{ali.pk}/salary/", owner, {"month": f"{LAST:%Y-%m}",
                                                                          "monthly_uzs": 7000000})
    attendance = send(client, "put", f"/api/sites/{site.pk}/attendance/?date={LAST:%Y-%m-%d}", owner, {"rows": []})
    for response in (again, settings, salary, attendance):
        assert response.status_code == 409
        assert response.json()["detail"].startswith(f"{LAST:%m.%Y} oyi")
    assert PayrollMonth.objects.get().work_days == 20


def test_closing_is_refused_before_the_month_ends_or_without_settings(client, owner, ali):
    early = send(client, "post", month_url(month_start(TODAY), close=True), owner)
    unsaved = send(client, "post", month_url(close=True), owner)
    assert (early.status_code, list(early.json())) == (400, ["month"])
    assert (unsaved.status_code, unsaved.json()) == (400, {"work_days": ["Avval oyning ish kunlarini saqlang."]})


def test_closing_is_refused_when_a_present_worker_has_no_salary(client, owner, site, ali):
    vali = Worker.objects.create(company=site.company, full_name="Vali Aliyev", trade="rebar")
    Attendance.objects.create(site=site, worker=vali, date=LAST, status="present", hours=D("8"))
    send(client, "put", month_url(), owner, {"work_days": 20})
    response = send(client, "post", month_url(close=True), owner)
    assert (response.status_code, response.json()) == (400, {"salary": ["Oylik kiritilmagan: Vali Aliyev."]})
    assert not PayrollLine.objects.exists()


# --- salary -------------------------------------------------------------------------------

def test_salary_history_and_setting_it(client, owner, ali):
    response = send(client, "put", f"/api/workers/{ali.pk}/salary/", owner,
                    {"month": f"{month_start(TODAY):%Y-%m}", "monthly_uzs": "7000000.50"})
    assert response.status_code == 200
    expected = [{"month": f"{month_start(TODAY):%Y-%m}", "monthly_uzs": 7000000.5},
                {"month": f"{BEFORE:%Y-%m}", "monthly_uzs": 6000000.0}]
    assert (response.json()["worker"]["id"], response.json()["salaries"]) == (ali.pk, expected)
    assert send(client, "get", f"/api/workers/{ali.pk}/salary/", owner).json()["salaries"] == expected


@pytest.mark.parametrize("payload, key", [({"month": "2026-01", "monthly_uzs": "olti"}, "monthly_uzs"),
                                          ({"month": "2026-01", "monthly_uzs": 0}, "monthly_uzs"),
                                          ({"month": "13-2026", "monthly_uzs": 1000}, "month")])
def test_bad_salary_is_400_under_the_field(client, owner, ali, payload, key):
    response = send(client, "put", f"/api/workers/{ali.pk}/salary/", owner, payload)
    assert (response.status_code, list(response.json())) == (400, [key])
    assert WorkerSalary.objects.count() == 1


def test_salary_route_keeps_archive_working(client, owner, ali):
    assert send(client, "post", f"/api/workers/{ali.pk}/archive/", owner).json()["is_active"] is False


# --- payments -----------------------------------------------------------------------------

def test_payment_is_201_and_shows_the_balance(client, owner, ali):
    line_id = close_last(client, owner)["rows"][0]["line"]
    url = f"/api/payroll/lines/{line_id}/payments/"
    response = send(client, "post", url, owner, {"amount_uzs": 1000000, "paid_on": f"{TODAY:%Y-%m-%d}"})
    assert response.status_code == 201
    payment = PayrollPayment.objects.get()
    data = response.json()
    assert (data["month"], data["payments"]) == (
        f"{LAST:%Y-%m}", [{"id": payment.pk, "amount_uzs": 1000000.0, "paid_on": f"{TODAY:%Y-%m-%d}"}])
    assert (data["line"]["line"], data["line"]["paid_uzs"], data["line"]["balance_uzs"]) == (line_id, 1000000.0, 312500.0)
    assert send(client, "get", url, owner).json() == data
    month = send(client, "get", month_url(), owner).json()
    assert month["totals"] == {"total_uzs": 1312500.0, "paid_uzs": 1000000.0, "balance_uzs": 312500.0}


def test_payments_list_shows_only_that_lines_payments(client, owner, site, ali):
    vali = Worker.objects.create(company=site.company, full_name="Vali Aliyev", trade="rebar")
    WorkerSalary.objects.create(worker=vali, month=BEFORE, monthly_uzs=D("3000000"))
    Attendance.objects.create(site=site, worker=vali, date=LAST, status="present", hours=D("8"))
    rows = {row["worker"]["full_name"]: row["line"] for row in close_last(client, owner)["rows"]}
    send(client, "post", f"/api/payroll/lines/{rows['Vali Aliyev']}/payments/", owner, {"amount_uzs": 150000})
    response = send(client, "post", f"/api/payroll/lines/{rows['Ali Valiyev']}/payments/", owner, {"amount_uzs": 1000})
    assert [p["amount_uzs"] for p in response.json()["payments"]] == [1000.0]
    vali_data = send(client, "get", f"/api/payroll/lines/{rows['Vali Aliyev']}/payments/", owner).json()
    assert ([p["amount_uzs"] for p in vali_data["payments"]], vali_data["line"]["balance_uzs"]) == ([150000.0], 0.0)


def test_overpaying_is_400_with_the_balance(client, owner, ali):
    line_id = close_last(client, owner)["rows"][0]["line"]
    response = send(client, "post", f"/api/payroll/lines/{line_id}/payments/", owner, {"amount_uzs": 1312501})
    assert (response.status_code, response.json()) == (
        400, {"amount_uzs": ["Qoldiq 1312500.00 so'm: undan ko'p to'lab bo'lmaydi."]})
    assert not PayrollPayment.objects.exists()


# --- isolation ----------------------------------------------------------------------------

def test_another_companys_records_are_404(client, owner, admin_user, ali, rival):
    rival_headers = auth(client, "rival", COMPANY_PASSWORD)
    send(client, "put", month_url(), rival_headers, {"work_days": 20})
    rival_line = send(client, "post", month_url(close=True), rival_headers).json()["rows"][0]["line"]
    for method, path, data in (
        ("get", f"/api/workers/{rival.pk}/salary/", None),
        ("put", f"/api/workers/{rival.pk}/salary/", {"month": f"{TODAY:%Y-%m}", "monthly_uzs": 1}),
        ("get", f"/api/payroll/lines/{rival_line}/payments/", None),
        ("post", f"/api/payroll/lines/{rival_line}/payments/", {"amount_uzs": 1}),
        ("get", "/api/payroll/lines/999999/payments/", None),
    ):
        response = send(client, method, path, owner, data)
        assert response.status_code == 404, path
        assert SECRET_NAME not in response.content.decode()
    assert not PayrollPayment.objects.exists()
    assert WorkerSalary.objects.filter(worker=rival).count() == 1
    ours = send(client, "get", month_url(), owner).json()       # the rival's closed month does not close ours
    assert (ours["closed"], ours["saved"]) == (False, False)
