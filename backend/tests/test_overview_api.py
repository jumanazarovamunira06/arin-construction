"""7E.4: delay cost, tips and cost rates API — access, isolation between companies, shape, errors."""
from datetime import timedelta
from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.utils import timezone

from accounts.serializers import RegistrationSerializer
from management.models import Attendance, Floor, Material, MaterialMovement, SiteCostRates, Worker
from registration_payload import TODAY, registration_data
from sites.models import ConstructionSite

pytestmark = pytest.mark.django_db
COMPANY_PASSWORD = "Qurilish#2026"
ADMIN_PASSWORD = "Str0ngPass!"
RIVAL = {"username": "rival", "company_name": "Rival Build", "company_tin": "111222333",
         "site_permit_number": "RX-RIVAL-1"}
SECRET = "Maxfiy sement"
RATES = {"labor_usd_hour": 5, "machinery_usd_day": "300", "penalty_usd_day": 500.5}


@pytest.fixture(autouse=True)
def temp_media(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path


def register(**overrides) -> ConstructionSite:
    serializer = RegistrationSerializer(data=registration_data(**overrides))
    assert serializer.is_valid(), serializer.errors
    return serializer.save()


@pytest.fixture
def admin_user():
    return get_user_model().objects.create_superuser(username="boss", password=ADMIN_PASSWORD)


@pytest.fixture
def site(admin_user):
    return ConstructionSite.review(register().id, admin_user, approve=True)


@pytest.fixture
def rival_site(admin_user):
    rival = ConstructionSite.review(register(**RIVAL).id, admin_user, approve=True)
    SiteCostRates.objects.create(site=rival, machinery_usd_day=Decimal("777"))
    secret = Material.objects.create(site=rival, name=SECRET, unit="t")
    MaterialMovement.objects.create(material=secret, kind="receipt", quantity=1, date=TODAY - timedelta(days=1))
    MaterialMovement.objects.create(material=secret, kind="usage", quantity=1, date=TODAY)
    return rival


def auth(client, username, password) -> dict:
    response = client.post("/api/auth/login/", {"username": username, "password": password},
                           content_type="application/json")
    return {"HTTP_AUTHORIZATION": f"Bearer {response.json()['access']}"}


@pytest.fixture
def owner(client, site):
    return auth(client, "goldenhouse", COMPANY_PASSWORD)


def send(client, method, path, headers, data=None):
    return getattr(client, method)(path, data, content_type="application/json", **headers)


def urls(site_id):
    return [("get", f"/api/sites/{site_id}/overview/"), ("get", f"/api/sites/{site_id}/cost-rates/"),
            ("put", f"/api/sites/{site_id}/cost-rates/")]


def make_late(site):
    now = timezone.now()
    Floor.objects.filter(site=site, number=1).update(
        status="done", progress=100, started_at=now - timedelta(days=100), accepted_at=now - timedelta(days=1))


# --- who may call ------------------------------------------------------------------------------------

@pytest.mark.parametrize("method, path", urls(1))
def test_no_token_is_401(client, method, path):
    assert send(client, method, path, {}).status_code == 401


def test_platform_admin_is_not_a_company(client, site, admin_user):
    headers = auth(client, "boss", ADMIN_PASSWORD)
    for method, path in urls(site.id):
        assert send(client, method, path, headers, RATES).status_code == 403


def test_own_pending_site_is_403(client, owner, site):
    twin = ConstructionSite.objects.get(pk=site.pk)
    twin.pk = twin.id = None
    twin._state.adding = True
    twin.name, twin.permit_number, twin.status, twin.reviewed_by, twin.reviewed_at = (
        "Ikkinchi", "RX-TWIN-2", "pending", None, None)
    twin.save()
    for method, path in urls(twin.id):
        assert send(client, method, path, owner, RATES).status_code == 403
    assert not SiteCostRates.objects.filter(site=twin).exists()


def test_rival_site_is_404_and_untouched(client, owner, rival_site):
    for method, path in urls(rival_site.id):
        response = send(client, method, path, owner, RATES)
        assert response.status_code == 404 and SECRET not in response.content.decode()
    assert SiteCostRates.objects.get(site=rival_site).machinery_usd_day == Decimal("777")


# --- overview ------------------------------------------------------------------------------------------

def test_overview_of_a_fresh_site(client, owner, site, rival_site):
    response = send(client, "get", f"/api/sites/{site.id}/overview/", owner)
    assert response.status_code == 200
    assert response.json() == {
        "site": {"id": site.id, "name": site.name},
        "cost": {"status": "no_forecast", "delay_days": 0,
                 "per_day": {"labor": None, "machinery": None, "penalty": None},
                 "parts": {"labor": None, "machinery": None, "penalty": None}, "total_usd": None, "missing": []},
        "labor_hours_per_day": None,
        "rates": {"labor_usd_hour": None, "machinery_usd_day": None, "penalty_usd_day": None},
        "tips": [
            {"level": "info", "code": "rates_missing", "link": "#rates",
             "text": "Kechikish narxini hisoblash uchun narxlarni kiriting: ishchi soati, texnika ijarasi, jarima."},
            {"level": "ok", "code": "all_good", "link": None, "text": "Jiddiy muammo topilmadi."},
        ],
    }
    body = response.content.decode()
    assert SECRET not in body and "777" not in body


def test_overview_of_a_late_site(client, owner, site):
    make_late(site)
    SiteCostRates.objects.create(site=site, labor_usd_hour=Decimal("5"), penalty_usd_day=Decimal("500"))
    w = Worker.objects.create(company=site.company, full_name="Ali Valiyev", trade="concrete")
    Attendance.objects.create(worker=w, site=site, date=TODAY - timedelta(days=1), status="present", hours=8)
    body = send(client, "get", f"/api/sites/{site.id}/overview/", owner).json()
    assert body["cost"] == {"status": "late", "delay_days": 600,
                            "per_day": {"labor": 40.0, "machinery": None, "penalty": 500.0},
                            "parts": {"labor": 24000.0, "machinery": None, "penalty": 300000.0},
                            "total_usd": 324000.0, "missing": ["machinery"]}
    assert body["labor_hours_per_day"] == 8.0
    assert body["tips"][0]["code"] == "late" and "$324 000 (hisoblanmagan: texnika)" in body["tips"][0]["text"]


# --- cost rates ------------------------------------------------------------------------------------------

def test_put_rates_returns_the_new_overview(client, owner, site):
    make_late(site)
    response = send(client, "put", f"/api/sites/{site.id}/cost-rates/", owner, {**RATES, "site": 999})
    assert response.status_code == 200
    body = response.json()
    assert body["rates"] == {"labor_usd_hour": 5.0, "machinery_usd_day": 300.0, "penalty_usd_day": 500.5}
    assert body["cost"]["parts"]["machinery"] == 180000.0 and body["cost"]["missing"] == ["labor"]  # no attendance
    assert "rates_missing" not in [t["code"] for t in body["tips"]]
    assert send(client, "get", f"/api/sites/{site.id}/cost-rates/", owner).json() == body["rates"]
    assert SiteCostRates.objects.get().site == site


def test_put_is_a_full_replace_and_empty_clears(client, owner, site):
    send(client, "put", f"/api/sites/{site.id}/cost-rates/", owner, RATES)
    send(client, "put", f"/api/sites/{site.id}/cost-rates/", owner, {"labor_usd_hour": "6.25", "penalty_usd_day": ""})
    assert send(client, "get", f"/api/sites/{site.id}/cost-rates/", owner).json() == {
        "labor_usd_hour": 6.25, "machinery_usd_day": None, "penalty_usd_day": None}
    assert SiteCostRates.objects.count() == 1


@pytest.mark.parametrize("data, errors", [
    ({"labor_usd_hour": -1}, {"labor_usd_hour": ["0 yoki undan katta, ko'pi bilan 2 xonali kasr bo'lsin."]}),
    ({"machinery_usd_day": "1.234"}, {"machinery_usd_day": ["0 yoki undan katta, ko'pi bilan 2 xonali kasr bo'lsin."]}),
    ({"penalty_usd_day": "1e11"}, {"penalty_usd_day": ["0 yoki undan katta, ko'pi bilan 2 xonali kasr bo'lsin."]}),
    ({"penalty_usd_day": "ko'p"}, {"penalty_usd_day": ["Son ko'rinishida yozilsin."]}),
    ({"labor_usd_hour": True, "machinery_usd_day": [1]}, {"labor_usd_hour": ["Son ko'rinishida yozilsin."],
                                                           "machinery_usd_day": ["Son ko'rinishida yozilsin."]}),
    ([1, 2, 3], {"rates": ["Ma'lumot obyekt ko'rinishida yuborilsin."]}),
])
def test_bad_rates_are_400_and_nothing_changes(client, owner, site, data, errors):
    send(client, "put", f"/api/sites/{site.id}/cost-rates/", owner, RATES)
    response = send(client, "put", f"/api/sites/{site.id}/cost-rates/", owner, data)
    assert response.status_code == 400 and response.json() == errors
    assert SiteCostRates.objects.get(site=site).machinery_usd_day == Decimal("300")
