"""7D.3: materials API — access, isolation between companies and sites, response shape, errors."""
from datetime import timedelta
from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model

from accounts.serializers import RegistrationSerializer
from management.models import Material, MaterialMovement
from registration_payload import TODAY, registration_data
from sites.models import ConstructionSite

pytestmark = pytest.mark.django_db
COMPANY_PASSWORD = "Qurilish#2026"   # registration_data() default
ADMIN_PASSWORD = "Str0ngPass!"
RIVAL = {"username": "rival", "company_name": "Rival Build", "company_tin": "111222333",
         "site_permit_number": "RX-RIVAL-1"}
SECRET_NAME = "Maxfiy sement"        # a rival's material: must never appear in our responses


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
    return ConstructionSite.review(register(**RIVAL).id, admin_user, approve=True)


@pytest.fixture
def secret(rival_site):
    material = Material.objects.create(site=rival_site, name=SECRET_NAME, unit="t", price_usd=Decimal("99"))
    MaterialMovement.objects.create(material=material, kind="receipt", quantity=50, date=TODAY, note="maxfiy yuk")
    return material


@pytest.fixture
def cement(site):
    return Material.objects.create(site=site, name="Sement M400", unit="t", price_usd=Decimal("95"))


def second_site(site, status="approved"):
    twin = ConstructionSite.objects.get(pk=site.pk)
    twin.pk = twin.id = None
    twin._state.adding = True
    twin.name, twin.permit_number = "Ikkinchi ob'ekt", "RX-TWIN-2"
    if status == "pending":
        twin.status, twin.reviewed_by, twin.reviewed_at = status, None, None
    twin.save()
    return twin


def auth(client, username, password) -> dict:
    response = client.post("/api/auth/login/", {"username": username, "password": password},
                           content_type="application/json")
    return {"HTTP_AUTHORIZATION": f"Bearer {response.json()['access']}"}


@pytest.fixture
def owner(client, site):
    return auth(client, "goldenhouse", COMPANY_PASSWORD)


def send(client, method, path, headers, data=None):
    return getattr(client, method)(path, data, content_type="application/json", **headers)


def urls(site_id, material_id=1, movement_id=1):
    base = f"/api/sites/{site_id}"
    return [("get", f"{base}/materials/"), ("post", f"{base}/materials/"),
            ("patch", f"{base}/materials/{material_id}/"), ("delete", f"{base}/materials/{material_id}/"),
            ("get", f"{base}/materials/{material_id}/movements/"), ("post", f"{base}/materials/{material_id}/movements/"),
            ("delete", f"{base}/movements/{movement_id}/")]


# --- who may call -----------------------------------------------------------------------

@pytest.mark.parametrize("method, path", urls(1))
def test_no_token_is_401(client, method, path):
    assert send(client, method, path, {}).status_code == 401


def test_platform_admin_is_not_a_company(client, site, admin_user, cement):
    headers = auth(client, "boss", ADMIN_PASSWORD)
    for method, path in urls(site.id, cement.id):
        assert send(client, method, path, headers, {}).status_code == 403, path


def test_own_pending_site_is_403(client, owner, site):
    pending = second_site(site, status="pending")
    for method, path in urls(pending.id):
        assert send(client, method, path, owner, {}).status_code == 403, path


def test_rival_site_is_404_and_says_nothing(client, owner, rival_site, secret):
    entry = secret.movements.get()
    for method, path in urls(rival_site.id, secret.id, entry.id):
        response = send(client, method, path, owner, {"name": "X", "unit": "t", "kind": "usage", "quantity": 1})
        assert response.status_code == 404, path
        assert SECRET_NAME not in response.content.decode()
    secret.refresh_from_db()
    assert secret.name == SECRET_NAME and secret.movements.count() == 1


def test_rival_material_through_our_site_is_404(client, owner, site, secret):
    entry = secret.movements.get()
    for method, path in urls(site.id, secret.id, entry.id)[2:]:      # every call that names a material / entry
        response = send(client, method, path, owner, {"name": "X", "kind": "usage", "quantity": 1})
        assert response.status_code == 404, path
        assert SECRET_NAME not in response.content.decode() and "maxfiy yuk" not in response.content.decode()
    assert MaterialMovement.objects.filter(material=secret).count() == 1


def test_material_of_our_other_site_is_404_through_this_site(client, owner, site):
    other = second_site(site)
    sand = Material.objects.create(site=other, name="Qum", unit="m3")
    assert send(client, "get", f"/api/sites/{site.id}/materials/{sand.id}/movements/", owner).status_code == 404
    assert send(client, "get", f"/api/sites/{other.id}/materials/{sand.id}/movements/", owner).status_code == 200
    names = [m["name"] for m in send(client, "get", f"/api/sites/{site.id}/materials/", owner).json()["materials"]]
    assert names == []


# --- list -------------------------------------------------------------------------------

def test_empty_list(client, owner, site, secret):
    response = send(client, "get", f"/api/sites/{site.id}/materials/", owner)
    assert response.status_code == 200
    assert response.json() == {"site": {"id": site.id, "name": site.name}, "low_stock_days": 3.0,
                               "window_days": 7, "materials": []}
    assert SECRET_NAME not in response.content.decode()


def test_list_shape_with_stock_and_days_left(client, owner, site, cement, secret):
    MaterialMovement.objects.create(material=cement, kind="receipt", quantity=10, date=TODAY - timedelta(days=1))
    MaterialMovement.objects.create(material=cement, kind="usage", quantity=Decimal("5.5"), date=TODAY)
    Material.objects.create(site=site, name="Qum", unit="m3")
    response = send(client, "get", f"/api/sites/{site.id}/materials/", owner)
    assert response.json()["materials"] == [
        {"id": Material.objects.get(name="Qum").id, "name": "Qum", "unit": "m3", "unit_label": "m³",
         "price_usd": None, "stock": 0.0, "daily_use": None, "days_left": None, "low": False, "has_movements": False},
        {"id": cement.id, "name": "Sement M400", "unit": "t", "unit_label": "t", "price_usd": 95.0,
         "stock": 4.5, "daily_use": 2.75, "days_left": 1.6, "low": True, "has_movements": True},
    ]
    assert SECRET_NAME not in response.content.decode()


# --- add / edit / delete ------------------------------------------------------------------

def test_add_material(client, owner, site, rival_site):
    response = send(client, "post", f"/api/sites/{site.id}/materials/", owner,
                    {"name": "  Armatura  A500C ", "unit": "t", "price_usd": 780, "site": rival_site.id})
    assert response.status_code == 201
    body = response.json()
    assert (body["name"], body["stock"], body["price_usd"], body["has_movements"]) == ("Armatura A500C", 0.0, 780.0, False)
    assert Material.objects.get(pk=body["id"]).site == site          # "site" in the body is ignored


@pytest.mark.parametrize("data, field", [
    ({"name": "sement m400", "unit": "kg"}, "name"),
    ({"name": "Bo'yoq", "unit": "bucket"}, "unit"),
    ({"name": "Bo'yoq", "unit": "litre", "price_usd": "-1"}, "price_usd"),
    (["not", "a", "dict"], "material"),
])
def test_add_material_errors(client, owner, site, cement, data, field):
    response = send(client, "post", f"/api/sites/{site.id}/materials/", owner, data)
    assert response.status_code == 400 and field in response.json()
    assert Material.objects.count() == 1


def test_edit_material(client, owner, site, cement):
    response = send(client, "patch", f"/api/sites/{site.id}/materials/{cement.id}/", owner, {"price_usd": "101.5"})
    assert response.status_code == 200
    assert (response.json()["name"], response.json()["price_usd"]) == ("Sement M400", 101.5)


def test_unit_with_history_cannot_change(client, owner, site, cement):
    MaterialMovement.objects.create(material=cement, kind="receipt", quantity=1, date=TODAY)
    response = send(client, "patch", f"/api/sites/{site.id}/materials/{cement.id}/", owner, {"unit": "kg"})
    assert response.status_code == 400
    assert response.json() == {"unit": ["Yozuvlari bor materialning birligini o'zgartirib bo'lmaydi."]}


def test_delete_material(client, owner, site, cement):
    sand = Material.objects.create(site=site, name="Qum", unit="m3")
    assert send(client, "delete", f"/api/sites/{site.id}/materials/{sand.id}/", owner).status_code == 204
    MaterialMovement.objects.create(material=cement, kind="receipt", quantity=1, date=TODAY)
    response = send(client, "delete", f"/api/sites/{site.id}/materials/{cement.id}/", owner)
    assert response.status_code == 400
    assert response.json() == {"material": ["Yozuvlari bor materialni o'chirib bo'lmaydi."]}
    assert list(Material.objects.values_list("name", flat=True)) == ["Sement M400"]


# --- the book -----------------------------------------------------------------------------

def test_record_and_read_the_book(client, owner, site, cement):
    url = f"/api/sites/{site.id}/materials/{cement.id}/movements/"
    yesterday = (TODAY - timedelta(days=1)).isoformat()
    first = send(client, "post", url, owner, {"kind": "receipt", "quantity": 40, "date": yesterday, "note": " 2 ta mashina "})
    assert first.status_code == 201
    second = send(client, "post", url, owner, {"kind": "usage", "quantity": "6.25"})
    assert second.status_code == 201
    body = send(client, "get", url, owner).json()
    assert body == second.json()
    assert body["site"] == {"id": site.id, "name": site.name}
    assert (body["today"], body["low_stock_days"]) == (TODAY.isoformat(), 3.0)
    assert (body["material"]["stock"], body["material"]["has_movements"]) == (33.75, True)
    assert [{k: m[k] for k in ("kind", "kind_label", "quantity", "date", "note")} for m in body["movements"]] == [
        {"kind": "usage", "kind_label": "Ishlatildi", "quantity": 6.25, "date": TODAY.isoformat(), "note": ""},
        {"kind": "receipt", "kind_label": "Keldi", "quantity": 40.0, "date": yesterday, "note": "2 ta mashina"},
    ]


def test_usage_over_stock_is_400_with_the_limit(client, owner, site, cement):
    MaterialMovement.objects.create(material=cement, kind="receipt", quantity=3, date=TODAY)
    response = send(client, "post", f"/api/sites/{site.id}/materials/{cement.id}/movements/", owner,
                    {"kind": "usage", "quantity": 4})
    assert response.status_code == 400
    assert response.json() == {"quantity": [f"Omborda yetarli emas: {TODAY:%d.%m.%Y} sanasida ko'pi bilan 3 t ishlatish mumkin."]}


@pytest.mark.parametrize("data, field", [
    ({"kind": "gift", "quantity": 1}, "kind"),
    ({"kind": "receipt", "quantity": "abc"}, "quantity"),
    ({"kind": "receipt", "quantity": 1, "date": "ertaga"}, "date"),
    ({"kind": "receipt", "quantity": 1, "date": (TODAY + timedelta(days=1)).isoformat()}, "date"),
    ([1, 2], "material"),
])
def test_record_errors(client, owner, site, cement, data, field):
    response = send(client, "post", f"/api/sites/{site.id}/materials/{cement.id}/movements/", owner, data)
    assert response.status_code == 400 and list(response.json()) == [field]
    assert not cement.movements.exists()


def test_delete_entry_returns_the_updated_book(client, owner, site, cement):
    arrived = MaterialMovement.objects.create(material=cement, kind="receipt", quantity=10, date=TODAY - timedelta(days=1))
    used = MaterialMovement.objects.create(material=cement, kind="usage", quantity=4, date=TODAY)
    refused = send(client, "delete", f"/api/sites/{site.id}/movements/{arrived.id}/", owner)
    assert refused.status_code == 400 and list(refused.json()) == ["movement"]
    response = send(client, "delete", f"/api/sites/{site.id}/movements/{used.id}/", owner)
    assert response.status_code == 200
    assert response.json()["material"]["stock"] == 10.0
    assert [m["id"] for m in response.json()["movements"]] == [arrived.id]
    assert send(client, "delete", f"/api/sites/{site.id}/movements/{used.id}/", owner).status_code == 404
