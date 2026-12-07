"""11.7: budget, rate and expense API — access, isolation between companies, payloads, errors."""
from datetime import timedelta
from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.utils import timezone

from accounts.serializers import RegistrationSerializer
from management.models import (
    Attendance, ExchangeRate, Material, MaterialMovement, SiteExpense, Worker, WorkerSalary, month_start,
)
from registration_payload import registration_data
from sites.models import ConstructionSite

pytestmark = pytest.mark.django_db
TODAY = timezone.localdate()
LAST = month_start(month_start(TODAY) - timedelta(days=1))      # the previous month: it can be closed
COMPANY_PASSWORD = "Qurilish#2026"   # registration_data() default
ADMIN_PASSWORD = "Str0ngPass!"
RIVAL = {"username": "rival", "company_name": "Rival Build", "company_tin": "111222333",
         "site_permit_number": "RX-RIVAL-1"}
SECRET_NOTE = "maxfiy kran ijarasi"   # a rival's expense note: must never appear in our responses
D = Decimal


@pytest.fixture(autouse=True)
def temp_media(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path


def register(admin_user, **overrides) -> ConstructionSite:
    serializer = RegistrationSerializer(data=registration_data(**overrides))
    assert serializer.is_valid(), serializer.errors
    return ConstructionSite.review(serializer.save().id, admin_user, approve=True)


def second_site(site, status="approved"):
    twin = ConstructionSite.objects.get(pk=site.pk)
    twin.pk = twin.id = None
    twin._state.adding = True
    twin.name, twin.permit_number = "Ikkinchi ob'ekt", "RX-TWIN-2"
    if status == "pending":
        twin.status, twin.reviewed_by, twin.reviewed_at = status, None, None
    twin.save()
    return twin


@pytest.fixture
def admin_user():
    return get_user_model().objects.create_superuser(username="boss", password=ADMIN_PASSWORD)


@pytest.fixture
def site(admin_user):
    return register(admin_user)


@pytest.fixture
def rival_site(admin_user):
    site = register(admin_user, **RIVAL)
    SiteExpense.objects.create(site=site, date=LAST, kind="equipment", amount_uzs=D("7777777"), note=SECRET_NOTE)
    ExchangeRate.objects.create(company=site.company, month=LAST, uzs_per_usd=D("11111"))
    return site


def auth(client, username, password) -> dict:
    response = client.post("/api/auth/login/", {"username": username, "password": password},
                           content_type="application/json")
    return {"HTTP_AUTHORIZATION": f"Bearer {response.json()['access']}"}


@pytest.fixture
def owner(client, site):
    return auth(client, "goldenhouse", COMPANY_PASSWORD)


def send(client, method, path, headers, data=None):
    return getattr(client, method)(path, data, content_type="application/json", **headers)


def rate_url(month=LAST):
    return f"/api/rates/{month:%Y-%m}/"


def close_last(client, owner, site):
    worker = Worker.objects.create(company=site.company, full_name="Ali Valiyev", trade="concrete")
    WorkerSalary.objects.create(worker=worker, month=LAST, monthly_uzs=D("2600000"))
    Attendance.objects.create(site=site, worker=worker, date=LAST, status="present", hours=D("8"))
    url = f"/api/payroll/{LAST:%Y-%m}/"
    assert send(client, "put", url, owner, {"work_days": 26, "overtime_coefficient": 1}).status_code == 200
    assert send(client, "post", url + "close/", owner).status_code == 200


# --- who may call -----------------------------------------------------------------------

ENDPOINTS = [("get", "/api/sites/1/budget/"), ("get", "/api/sites/1/expenses/"), ("post", "/api/sites/1/expenses/"),
             ("delete", "/api/sites/1/expenses/1/"), ("get", "/api/rates/2026-01/"), ("put", "/api/rates/2026-01/")]


@pytest.mark.parametrize("method, path", ENDPOINTS)
def test_no_token_is_401(client, method, path):
    assert send(client, method, path, {}).status_code == 401


@pytest.mark.parametrize("method, path", ENDPOINTS)
def test_platform_admin_is_not_a_company(client, admin_user, method, path):
    headers = auth(client, "boss", ADMIN_PASSWORD)
    assert send(client, method, path, headers, {}).status_code == 403


@pytest.mark.parametrize("method, suffix", [("get", "budget/"), ("get", "expenses/"), ("post", "expenses/")])
def test_another_companys_site_is_404_and_reveals_nothing(client, owner, rival_site, method, suffix):
    response = send(client, method, f"/api/sites/{rival_site.pk}/{suffix}", owner,
                    {"kind": "other", "amount_uzs": 1000})
    assert response.status_code == 404
    assert SECRET_NOTE not in response.content.decode()
    assert SiteExpense.objects.filter(site=rival_site).count() == 1


@pytest.mark.parametrize("method, suffix", [("get", "budget/"), ("get", "expenses/"), ("post", "expenses/")])
def test_own_site_not_approved_yet_is_403(client, owner, site, method, suffix):
    pending = second_site(site, status="pending")
    response = send(client, method, f"/api/sites/{pending.pk}/{suffix}", owner, {"kind": "other", "amount_uzs": 1})
    assert response.status_code == 403
    assert not SiteExpense.objects.filter(site=pending).exists()


# --- budget -------------------------------------------------------------------------------

def test_empty_budget(client, owner, site):
    data = send(client, "get", f"/api/sites/{site.pk}/budget/", owner).json()
    assert data["site"] == {"id": site.pk, "name": site.name}
    assert data["budget_usd"] == float(site.budget_usd)
    assert (data["spent_usd"], data["remaining_usd"], data["spent_percent"]) == (0.0, float(site.budget_usd), 0.0)
    assert data["by_kind"] == {k: 0.0 for k in ("materials", "payroll", "equipment", "subcontract", "transport",
                                                "other")}
    assert (data["months"], data["warnings"], data["missing_rate_months"]) == ([], [], [])
    assert (data["unpriced_receipts"], data["unpriced_materials"], data["estimate_usd"]) == (0, [], 0.0)


def test_budget_adds_up_materials_closed_payroll_and_expenses_entered_through_the_api(client, owner, site, rival_site):
    base = f"/api/sites/{site.pk}/"
    assert send(client, "put", rate_url(), owner, {"uzs_per_usd": 13000}).status_code == 200
    material = send(client, "post", base + "materials/", owner,
                    {"name": "Sement", "unit": "t", "price_usd": 95}).json()
    movements = base + f"materials/{material['id']}/movements/"
    day = LAST.isoformat()
    assert send(client, "post", movements, owner, {"kind": "receipt", "quantity": 2, "date": day,
                                                   "price_usd": 90}).status_code == 201
    assert send(client, "post", movements, owner, {"kind": "receipt", "quantity": 1, "date": day,
                                                   "price_usd": None}).status_code == 201
    assert send(client, "post", base + "expenses/", owner, {"kind": "transport", "amount_uzs": 1300000,
                                                            "date": day}).status_code == 201
    close_last(client, owner, site)

    data = send(client, "get", base + "budget/", owner).json()
    (month,) = data["months"]
    assert month == {"month": f"{LAST:%Y-%m}", "uzs_per_usd": 13000.0, "rate_locked": True,
                     "kinds": {"materials": 180.0, "payroll": 7.69, "transport": 100.0}, "total_usd": 287.69,
                     "payroll_open": False, "payroll_estimate_usd": None, "missing_rate": False}
    assert data["spent_usd"] == 287.69
    assert data["by_kind"]["payroll"] == 7.69
    assert (data["unpriced_receipts"], data["unpriced_materials"]) == (1, ["Sement"])
    assert SECRET_NOTE not in str(data)


def test_month_without_rate_is_listed_with_null_amounts(client, owner, site):
    SiteExpense.objects.create(site=site, date=LAST, kind="equipment", amount_uzs=D("500000"))
    data = send(client, "get", f"/api/sites/{site.pk}/budget/", owner).json()
    assert data["missing_rate_months"] == [f"{LAST:%Y-%m}"]
    assert data["months"][0]["kinds"] == {"equipment": None}
    assert (data["months"][0]["missing_rate"], data["months"][0]["uzs_per_usd"]) == (True, None)
    assert data["spent_usd"] == 0.0


def test_open_payroll_is_an_estimate_and_warnings_are_listed(client, owner, site):
    worker = Worker.objects.create(company=site.company, full_name="Vali", trade="mason")
    Attendance.objects.create(site=site, worker=worker, date=LAST, status="present", hours=D("8"))   # no salary
    ExchangeRate.objects.create(company=site.company, month=LAST, uzs_per_usd=D("12000"))
    cement = Material.objects.create(site=site, name="Sement", unit="t", price_usd=D("1"))
    MaterialMovement.objects.create(material=cement, kind="receipt", quantity=D("1"), date=LAST,
                                    price_usd=site.budget_usd)
    data = send(client, "get", f"/api/sites/{site.pk}/budget/", owner).json()
    assert (data["months"][0]["payroll_open"], data["months"][0]["rate_locked"]) == (True, False)
    assert (data["salary_missing"], data["estimate_usd"]) == (1, 0.0)
    assert data["warnings"] == ["over_budget", "ahead_of_progress"]
    assert data["remaining_usd"] == 0.0


# --- rates --------------------------------------------------------------------------------

def test_rate_not_entered_is_null(client, owner, rival_site):
    data = send(client, "get", rate_url(), owner).json()
    assert data == {"month": f"{LAST:%Y-%m}", "uzs_per_usd": None, "locked": False}   # the rival's rate is not ours


def test_rate_is_saved_then_replaced(client, owner, site):
    first = send(client, "put", rate_url(), owner, {"uzs_per_usd": "12800.50"})
    assert first.status_code == 200 and first.json()["uzs_per_usd"] == 12800.5
    assert send(client, "put", rate_url(), owner, {"uzs_per_usd": 12900}).json()["uzs_per_usd"] == 12900.0
    assert send(client, "get", rate_url(), owner).json()["uzs_per_usd"] == 12900.0
    assert ExchangeRate.objects.filter(company=site.company).count() == 1


@pytest.mark.parametrize("data", [{"uzs_per_usd": "abc"}, {"uzs_per_usd": 0}, {}, {"uzs_per_usd": 2000000}])
def test_bad_rate_is_400_under_the_field(client, owner, site, data):
    response = send(client, "put", rate_url(), owner, data)
    assert response.status_code == 400 and "uzs_per_usd" in response.json()
    assert not ExchangeRate.objects.exists()


@pytest.mark.parametrize("month", ["2026-13", "1999-05", "abc"])
def test_bad_month_is_400(client, owner, month):
    assert send(client, "get", f"/api/rates/{month}/", owner).status_code == 400
    assert send(client, "put", f"/api/rates/{month}/", owner, {"uzs_per_usd": 1}).status_code == 400


def test_rate_of_a_closed_month_is_409_and_unchanged(client, owner, site):
    send(client, "put", rate_url(), owner, {"uzs_per_usd": 12800})
    close_last(client, owner, site)
    response = send(client, "put", rate_url(), owner, {"uzs_per_usd": 99999})
    assert response.status_code == 409 and response.json()["detail"]
    assert send(client, "get", rate_url(), owner).json() == {"month": f"{LAST:%Y-%m}", "uzs_per_usd": 12800.0,
                                                             "locked": True}


# --- expenses -----------------------------------------------------------------------------

def test_expense_is_added_and_listed_newest_first(client, owner, site, rival_site):
    url = f"/api/sites/{site.pk}/expenses/"
    send(client, "post", url, owner, {"kind": "equipment", "amount_uzs": 2500000, "date": LAST.isoformat(),
                                      "note": "  kran,   2 kun "})
    response = send(client, "post", url, owner, {"kind": "subcontract", "amount_uzs": "1000000.50"})
    assert response.status_code == 201
    data = response.json()
    assert [e["kind"] for e in data["expenses"]] == ["subcontract", "equipment"]
    newest, older = data["expenses"]
    assert (newest["date"], newest["kind_label"], newest["amount_uzs"]) == (TODAY.isoformat(), "Subpudrat", 1000000.5)
    assert (older["note"], older["kind_label"]) == ("kran, 2 kun", "Texnika")
    assert data["total_uzs"] == 3500000.5
    assert data["today"] == TODAY.isoformat()
    assert [k["value"] for k in data["kinds"]] == ["equipment", "subcontract", "transport", "other"]
    assert send(client, "get", url, owner).json() == data
    assert SECRET_NOTE not in str(data)


def test_bad_expense_is_400_with_every_field_error(client, owner, site):
    response = send(client, "post", f"/api/sites/{site.pk}/expenses/", owner, {"kind": "fuel", "amount_uzs": "x"})
    assert response.status_code == 400
    assert set(response.json()) == {"kind", "amount_uzs"}
    future = (TODAY + timedelta(days=1)).isoformat()
    response = send(client, "post", f"/api/sites/{site.pk}/expenses/", owner,
                    {"kind": "other", "amount_uzs": 1, "date": future})
    assert response.status_code == 400 and "date" in response.json()
    assert not SiteExpense.objects.exists()


def test_expense_is_deleted_once(client, owner, site):
    expense = SiteExpense.objects.create(site=site, date=LAST, kind="other", amount_uzs=D("1000"))
    url = f"/api/sites/{site.pk}/expenses/{expense.pk}/"
    response = send(client, "delete", url, owner)
    assert response.status_code == 200 and response.json()["expenses"] == []
    assert send(client, "delete", url, owner).status_code == 404


def test_expense_of_another_site_or_company_is_404_and_stays(client, owner, site, rival_site):
    twin = second_site(site)
    own_other = SiteExpense.objects.create(site=twin, date=LAST, kind="other", amount_uzs=D("1000"))
    rival_expense = SiteExpense.objects.get(site=rival_site)
    for expense in (own_other, rival_expense):
        response = send(client, "delete", f"/api/sites/{site.pk}/expenses/{expense.pk}/", owner)
        assert response.status_code == 404
        assert SECRET_NOTE not in response.content.decode()
    assert SiteExpense.objects.count() == 2


# --- receipt price in the material book -------------------------------------------------------

def test_material_book_shows_the_receipt_price(client, owner, site):
    material = send(client, "post", f"/api/sites/{site.pk}/materials/", owner,
                    {"name": "Sement", "unit": "t", "price_usd": 95}).json()
    url = f"/api/sites/{site.pk}/materials/{material['id']}/movements/"
    send(client, "post", url, owner, {"kind": "receipt", "quantity": 3, "price_usd": "88.5"})
    send(client, "post", url, owner, {"kind": "receipt", "quantity": 1})
    send(client, "post", url, owner, {"kind": "usage", "quantity": 1})
    prices = sorted((m["kind"], m["price_usd"]) for m in send(client, "get", url, owner).json()["movements"])
    assert prices == [("receipt", 88.5), ("receipt", 95.0), ("usage", None)]


def test_price_on_usage_is_400_under_the_field(client, owner, site):
    material = send(client, "post", f"/api/sites/{site.pk}/materials/", owner,
                    {"name": "Sement", "unit": "t", "price_usd": 95}).json()
    url = f"/api/sites/{site.pk}/materials/{material['id']}/movements/"
    send(client, "post", url, owner, {"kind": "receipt", "quantity": 3})
    response = send(client, "post", url, owner, {"kind": "usage", "quantity": 1, "price_usd": 10})
    assert response.status_code == 400 and "price_usd" in response.json()
