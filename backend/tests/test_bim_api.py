"""9.6: BIM API — upload / replace, read, download, storeys on /floors/; access and isolation between companies."""
from pathlib import Path

import pytest
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test.client import BOUNDARY, MULTIPART_CONTENT, encode_multipart

from accounts.serializers import RegistrationSerializer
from management.models import BimModel, save_bim
from registration_payload import registration_data
from sites.models import ConstructionSite

pytestmark = pytest.mark.django_db
SAMPLES = Path(__file__).resolve().parents[2] / "samples"
NAMUNA = (SAMPLES / "namuna_bino.ifc").read_bytes()      # 1 building, 9 storeys
NAVROZ = (SAMPLES / "navroz_majmuasi.ifc").read_bytes()   # 4 buildings
SCHOOL_KEY = "3A0016eSchool000000000"
COMPANY_PASSWORD = "Qurilish#2026"
ADMIN_PASSWORD = "Str0ngPass!"
RIVAL = {"username": "rival", "company_name": "Rival Build", "company_tin": "111222333",
         "site_permit_number": "RX-RIVAL-1"}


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
    return ConstructionSite.review(register(site_floors=9).id, admin_user, approve=True)


def auth(client, username, password) -> dict:
    response = client.post("/api/auth/login/", {"username": username, "password": password},
                           content_type="application/json")
    return {"HTTP_AUTHORIZATION": f"Bearer {response.json()['access']}"}


@pytest.fixture
def owner(client, site):
    return auth(client, "goldenhouse", COMPANY_PASSWORD)


def put_model(client, site_id, headers, content=NAMUNA, name="model.ifc", **fields):
    data = {**fields}
    if content is not None:
        data["file"] = SimpleUploadedFile(name, content)
    return client.put(f"/api/sites/{site_id}/bim/", encode_multipart(BOUNDARY, data),
                      content_type=MULTIPART_CONTENT, **headers)


def urls(site_id):
    return [("get", f"/api/sites/{site_id}/bim/"), ("put", f"/api/sites/{site_id}/bim/"),
            ("get", f"/api/sites/{site_id}/bim/file/")]


# --- access --------------------------------------------------------------------------------------

def test_anonymous_gets_401(client, site):
    for method, url in urls(site.id):
        assert getattr(client, method)(url).status_code == 401, url


def test_admin_gets_403(client, site, admin_user):
    headers = auth(client, "boss", ADMIN_PASSWORD)
    for method, url in urls(site.id):
        assert getattr(client, method)(url, **headers).status_code == 403, url


def test_own_site_not_approved_yet_gets_403(client):
    pending = register(site_floors=9)
    headers = auth(client, "goldenhouse", COMPANY_PASSWORD)
    for method, url in urls(pending.id):
        assert getattr(client, method)(url, **headers).status_code == 403, url
    assert put_model(client, pending.id, headers).status_code == 403
    assert not BimModel.objects.exists()


def test_other_companys_site_is_404_and_its_model_stays_hidden(client, site, admin_user, owner):
    rival = ConstructionSite.review(register(site_floors=9, **RIVAL).id, admin_user, approve=True)
    save_bim(rival, SimpleUploadedFile("rival.ifc", NAMUNA.replace(b"'Blok A'", b"'Maxfiy blok'")))
    for method, url in urls(rival.id):
        response = getattr(client, method)(url, **owner)
        assert response.status_code == 404, url
        assert b"Maxfiy" not in b"".join(getattr(response, "streaming_content", [response.content]))
    assert put_model(client, rival.id, owner).status_code == 404
    assert BimModel.objects.get(site=rival).building_name == "Maxfiy blok"


def test_unknown_site_is_404(client, owner):
    assert client.get("/api/sites/999999/bim/", **owner).status_code == 404


# --- reading and uploading -------------------------------------------------------------------------

def test_no_model_yet(client, site, owner):
    response = client.get(f"/api/sites/{site.id}/bim/", **owner)
    assert response.status_code == 200 and response.json() == {"model": None}
    assert client.get(f"/api/sites/{site.id}/bim/file/", **owner).status_code == 404


def test_upload_returns_the_model_and_get_returns_the_same(client, site, owner):
    response = put_model(client, site.id, owner)
    assert response.status_code == 200
    model = response.json()["model"]
    assert (model["schema"], model["building_name"]) == ("IFC2X3", "Blok A")
    assert [s["number"] for s in model["storeys"]] == list(range(1, 10))
    assert model["storeys"][0] == {"number": 1, "name": "1-qavat: avtoturargoh", "elevation": 0.0, "step_id": 101,
                                   "elements": {"column": 24, "slab": 1, "wall": 4, "beam": 20}}
    assert client.get(f"/api/sites/{site.id}/bim/", **owner).json() == response.json()
    assert "documents/" not in response.content.decode()   # the stored path is never sent


def test_uploaded_file_can_be_downloaded(client, site, owner):
    put_model(client, site.id, owner)
    response = client.get(f"/api/sites/{site.id}/bim/file/", **owner)
    assert response.status_code == 200
    assert b"".join(response.streaming_content) == NAMUNA
    assert response["Content-Disposition"] == f'attachment; filename="bim-{site.id}.ifc"'
    assert response["X-Content-Type-Options"] == "nosniff"
    assert response["Cache-Control"] == "private, no-store"


def test_wrong_storey_count_is_400_under_file(client, admin_user, owner):
    twelve = ConstructionSite.review(register(site_floors=12, site_permit_number="RX-12", username="o12",
                                              company_tin="222333444").id, admin_user, approve=True)
    headers = auth(client, "o12", COMPANY_PASSWORD)
    response = put_model(client, twelve.id, headers)
    assert response.status_code == 400
    assert response.json() == {"file": [
        "\"Blok A\" modelida 9 ta qavat, ob'ektda esa 12 ta. Qavatlar soni bir xil bo'lishi kerak."]}


@pytest.mark.parametrize("content, name, message", [
    (None, None, "IFC faylni tanlang."),
    (b"%PDF-1.7\nbody", "chizma.pdf", "Faqat IFC fayl yuklash mumkin."),
])
def test_bad_upload_is_400(client, site, owner, content, name, message):
    response = put_model(client, site.id, owner, content=content, name=name or "x")
    assert response.status_code == 400 and response.json() == {"file": [message]}


def test_json_body_without_a_file_is_400_not_500(client, site, owner):
    response = client.put(f"/api/sites/{site.id}/bim/", {"building": ["x"]}, content_type="application/json",
                          **owner)
    assert response.status_code == 400 and response.json() == {"file": ["IFC faylni tanlang."]}


def test_file_with_several_buildings_asks_for_a_choice(client, admin_user):
    three = ConstructionSite.review(register(site_floors=3).id, admin_user, approve=True)
    headers = auth(client, "goldenhouse", COMPANY_PASSWORD)
    response = put_model(client, three.id, headers, content=NAVROZ)
    assert response.status_code == 400
    assert response.json() == {
        "building": ["Faylda 4 ta bino bor: shu ob'ekt qaysi biri ekanini tanlang."],
        "buildings": [
            {"key": "3A00002Main00000000000", "name": "Navroz turar-joy binosi", "storeys": 8},
            {"key": SCHOOL_KEY, "name": "Maktab", "storeys": 3},
            {"key": "3A001d2Kinder000000000", "name": "Bog'cha", "storeys": 2},
            {"key": "3A00206Shops0000000000", "name": "Do'konlar", "storeys": 1},
        ]}
    assert not BimModel.objects.exists()
    chosen = put_model(client, three.id, headers, content=NAVROZ, building=SCHOOL_KEY)
    assert chosen.status_code == 200 and chosen.json()["model"]["building_name"] == "Maktab"


def test_replacing_keeps_one_model(client, site, owner):
    put_model(client, site.id, owner)
    response = put_model(client, site.id, owner, content=NAMUNA.replace(b"'Blok A'", b"'Blok A v2'"))
    assert response.status_code == 200 and response.json()["model"]["building_name"] == "Blok A v2"
    assert BimModel.objects.count() == 1


# --- storeys on the floors page ---------------------------------------------------------------------

def test_floors_carry_their_storey_once_a_model_exists(client, site, owner):
    before = client.get(f"/api/sites/{site.id}/floors/", **owner).json()
    assert before["bim"] is None and all(f["bim"] is None for f in before["floors"])
    put_model(client, site.id, owner)
    after = client.get(f"/api/sites/{site.id}/floors/", **owner).json()
    assert after["bim"]["building_name"] == "Blok A" and after["bim"]["uploaded_at"]
    assert after["floors"][0]["bim"] == {"name": "1-qavat: avtoturargoh",
                                         "elements": {"column": 24, "slab": 1, "wall": 4, "beam": 20}}
    assert after["floors"][8]["bim"]["name"] == "9-qavat: penthaus"


def test_floor_actions_keep_the_storeys_in_their_answer(client, site, owner):
    put_model(client, site.id, owner)
    response = client.post(f"/api/sites/{site.id}/floors/1/start/", **owner)
    assert response.status_code == 200
    assert response.json()["floors"][0]["bim"]["name"] == "1-qavat: avtoturargoh"
