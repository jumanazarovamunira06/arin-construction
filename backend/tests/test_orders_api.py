"""16.4: suppliers and purchase orders API — access, isolation between companies, response shape, errors."""
from datetime import timedelta
from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model

from accounts.serializers import RegistrationSerializer
from management.models import Material, PurchaseOrder, Supplier
from registration_payload import TODAY, registration_data
from sites.models import ConstructionSite

pytestmark = pytest.mark.django_db
COMPANY_PASSWORD = "Qurilish#2026"   # registration_data() default
ADMIN_PASSWORD = "Str0ngPass!"
RIVAL = {"username": "rival", "company_name": "Rival Build", "company_tin": "111222333",
         "site_permit_number": "RX-RIVAL-1"}
SECRET_SUPPLIER = "Maxfiy Savdo"     # a rival's records: must never appear in our responses
SECRET_MATERIAL = "Maxfiy sement"


def days(n):
    return (TODAY + timedelta(days=n)).isoformat()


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
    """A rival's supplier, material and open order."""
    supplier = Supplier.objects.create(company=rival_site.company, name=SECRET_SUPPLIER)
    material = Material.objects.create(site=rival_site, name=SECRET_MATERIAL, unit="t")
    order = PurchaseOrder.objects.create(material=material, supplier=supplier, quantity=5, price_usd=10,
                                         expected_date=TODAY)
    return {"supplier": supplier, "material": material, "order": order}


@pytest.fixture
def cement(site):
    return Material.objects.create(site=site, name="Sement M400", unit="t", price_usd=Decimal("95"))


@pytest.fixture
def seller(site):
    return Supplier.objects.create(company=site.company, name="Sement Savdo", phone="+998901234567")


def auth(client, username, password) -> dict:
    response = client.post("/api/auth/login/", {"username": username, "password": password},
                           content_type="application/json")
    return {"HTTP_AUTHORIZATION": f"Bearer {response.json()['access']}"}


@pytest.fixture
def me(client, site):
    return auth(client, "goldenhouse", COMPANY_PASSWORD)


def post(client, url, data, headers):
    return client.post(url, data, content_type="application/json", **headers)


def order_body(supplier, **overrides):
    return {"supplier": supplier.pk, "quantity": 20, "price_usd": 92.5, "expected_date": days(3)} | overrides


def place(client, me, site, material, supplier, **overrides):
    return post(client, f"/api/sites/{site.pk}/materials/{material.pk}/orders/", order_body(supplier, **overrides), me)


# --- suppliers ------------------------------------------------------------------------------

def test_supplier_list_add_edit_archive(client, me, seller):
    created = post(client, "/api/suppliers/", {"name": "Temir Savdo", "note": "naqd"}, me)
    assert created.status_code == 201
    assert created.json() == {"id": created.json()["id"], "name": "Temir Savdo", "phone": "", "note": "naqd",
                              "is_active": True}
    edited = client.patch(f"/api/suppliers/{seller.pk}/", {"note": "2 kunda"}, content_type="application/json", **me)
    assert edited.status_code == 200 and edited.json()["note"] == "2 kunda"
    archived = post(client, f"/api/suppliers/{seller.pk}/archive/", {}, me)
    assert archived.status_code == 200 and archived.json()["is_active"] is False
    names = lambda query: [s["name"] for s in client.get(f"/api/suppliers/{query}", **me).json()]
    assert names("") == ["Sement Savdo", "Temir Savdo"]
    assert names("?active=1") == ["Temir Savdo"] and names("?active=0") == ["Sement Savdo"]
    assert post(client, f"/api/suppliers/{seller.pk}/restore/", {}, me).json()["is_active"] is True


def test_supplier_errors_are_400_under_fields(client, me, seller):
    response = post(client, "/api/suppliers/", {"name": "SEMENT SAVDO", "phone": "123"}, me)
    assert response.status_code == 400
    assert response.json()["name"] == ["Bu nomli yetkazib beruvchi bor."] and "phone" in response.json()


def test_unknown_supplier_action_is_404(client, me, seller):
    assert post(client, f"/api/suppliers/{seller.pk}/delete/", {}, me).status_code == 404


def test_rival_suppliers_are_invisible_and_untouchable(client, me, secret):
    assert SECRET_SUPPLIER not in client.get("/api/suppliers/", **me).content.decode()
    rival_id = secret["supplier"].pk
    assert client.patch(f"/api/suppliers/{rival_id}/", {"name": "x"}, content_type="application/json",
                        **me).status_code == 404
    assert post(client, f"/api/suppliers/{rival_id}/archive/", {}, me).status_code == 404
    secret["supplier"].refresh_from_db()
    assert secret["supplier"].name == SECRET_SUPPLIER and secret["supplier"].is_active


# --- orders -----------------------------------------------------------------------------------

def test_place_order_returns_its_row(client, me, site, cement, seller):
    response = place(client, me, site, cement, seller, note="tez")
    assert response.status_code == 201
    row = response.json()
    assert row["material"] == {"id": cement.pk, "name": "Sement M400", "unit": "t", "unit_label": "t"}
    assert row["supplier"] == {"id": seller.pk, "name": "Sement Savdo"}
    assert (row["quantity"], row["price_usd"], row["total_usd"]) == (20, 92.5, 1850)
    assert (row["status"], row["status_label"], row["note"]) == ("ordered", "Buyurtma qilindi", "tez")
    assert (row["received_on"], row["cancelled_at"], row["overdue"]) == (None, None, False)
    assert row["expected_date"] == days(3)


def test_order_errors_are_400_under_fields(client, me, site, cement, seller):
    response = place(client, me, site, cement, seller, quantity=0, expected_date=days(-1))
    assert response.status_code == 400
    assert set(response.json()) == {"quantity", "expected_date"}


def test_list_filter_and_overdue(client, me, site, cement, seller):
    late = PurchaseOrder.objects.create(material=cement, supplier=seller, quantity=1, price_usd=1,
                                        expected_date=TODAY - timedelta(days=2))
    on_time = place(client, me, site, cement, seller).json()
    post(client, f"/api/sites/{site.pk}/orders/{on_time['id']}/cancel/", {}, me)
    data = client.get(f"/api/sites/{site.pk}/orders/", **me).json()
    assert data["today"] == TODAY.isoformat()
    assert [(o["id"], o["overdue"]) for o in data["orders"]] == [(on_time["id"], False), (late.pk, True)]
    only_open = client.get(f"/api/sites/{site.pk}/orders/?status=ordered", **me).json()["orders"]
    assert [o["id"] for o in only_open] == [late.pk]
    unknown = client.get(f"/api/sites/{site.pk}/orders/?status=lost", **me).json()["orders"]
    assert len(unknown) == 2                                   # an unknown filter is ignored


def test_receive_then_409(client, me, site, cement, seller):
    order = place(client, me, site, cement, seller).json()
    url = f"/api/sites/{site.pk}/orders/{order['id']}"
    received = post(client, f"{url}/receive/", {"date": TODAY.isoformat()}, me)
    assert received.status_code == 200
    assert received.json()["status"] == "received" and received.json()["received_on"] == TODAY.isoformat()
    history = client.get(f"/api/sites/{site.pk}/materials/{cement.pk}/movements/", **me).json()
    assert history["material"]["stock"] == 20 and history["movements"][0]["from_order"] == order["id"]
    again = post(client, f"{url}/cancel/", {}, me)
    assert again.status_code == 409 and again.json() == {"detail": "Buyurtma «Keldi» holatida: uni o'zgartirib bo'lmaydi."}


def test_receipt_of_an_order_cannot_be_deleted_via_api(client, me, site, cement, seller):
    order = place(client, me, site, cement, seller).json()
    post(client, f"/api/sites/{site.pk}/orders/{order['id']}/receive/", {}, me)
    movement_id = client.get(f"/api/sites/{site.pk}/materials/{cement.pk}/movements/", **me).json()["movements"][0]["id"]
    response = client.delete(f"/api/sites/{site.pk}/movements/{movement_id}/", **me)
    assert response.status_code == 400
    assert response.json() == {"movement": ["Bu yozuv buyurtmadan kelgan, uni o'chirib bo'lmaydi."]}


def test_manual_movement_is_not_from_an_order(client, me, site, cement):
    post(client, f"/api/sites/{site.pk}/materials/{cement.pk}/movements/", {"kind": "receipt", "quantity": 3}, me)
    history = client.get(f"/api/sites/{site.pk}/materials/{cement.pk}/movements/", **me).json()
    assert history["movements"][0]["from_order"] is None


def test_bad_receive_date_is_400(client, me, site, cement, seller):
    order = place(client, me, site, cement, seller).json()
    response = post(client, f"/api/sites/{site.pk}/orders/{order['id']}/receive/", {"date": days(1)}, me)
    assert response.status_code == 400 and response.json() == {"date": ["Kelajakdagi kun uchun yozib bo'lmaydi."]}


def test_unknown_order_action_is_404(client, me, site, cement, seller):
    order = place(client, me, site, cement, seller).json()
    assert post(client, f"/api/sites/{site.pk}/orders/{order['id']}/delete/", {}, me).status_code == 404


# --- access -----------------------------------------------------------------------------------

def test_rival_records_are_404_and_never_shown(client, me, site, cement, seller, secret, rival_site):
    rival = secret["order"]
    # through our own site: the rival's order / material are simply not there
    assert post(client, f"/api/sites/{site.pk}/orders/{rival.pk}/receive/", {}, me).status_code == 404
    assert post(client, f"/api/sites/{site.pk}/orders/{rival.pk}/cancel/", {}, me).status_code == 404
    assert place(client, me, site, secret["material"], seller).status_code == 404
    # through the rival's site: 404 too (not even 403)
    assert client.get(f"/api/sites/{rival_site.pk}/orders/", **me).status_code == 404
    assert place(client, me, rival_site, secret["material"], seller).status_code == 404
    # the rival's supplier on our material: refused like any unknown supplier, and its name never leaks
    response = place(client, me, site, cement, secret["supplier"])
    assert response.status_code == 400 and response.json() == {"supplier": ["Yetkazib beruvchini tanlang."]}
    listing = client.get(f"/api/sites/{site.pk}/orders/", **me).content.decode()
    assert SECRET_SUPPLIER not in listing and SECRET_MATERIAL not in listing
    rival.refresh_from_db()
    assert rival.status == "ordered"


def test_without_token_401(client, site):
    assert client.get("/api/suppliers/").status_code == 401
    assert client.get(f"/api/sites/{site.pk}/orders/").status_code == 401


def test_admin_403(client, site, admin_user):
    admin = auth(client, "boss", ADMIN_PASSWORD)
    assert client.get("/api/suppliers/", **admin).status_code == 403
    assert client.get(f"/api/sites/{site.pk}/orders/", **admin).status_code == 403


def test_own_pending_site_403(client, admin_user):
    pending = register()
    me = auth(client, "goldenhouse", COMPANY_PASSWORD)
    assert client.get(f"/api/sites/{pending.pk}/orders/", **me).status_code == 403
