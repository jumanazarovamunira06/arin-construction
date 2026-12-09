"""12.6: the company's own applications over HTTP — new site, view, resubmit — and the decision history for the admin."""
import pytest
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test.client import MULTIPART_CONTENT, encode_multipart, BOUNDARY

from accounts.serializers import RegistrationSerializer
from registration_payload import PDF, registration_data
from sites.models import ConstructionSite

pytestmark = pytest.mark.django_db
COMPANY_PASSWORD = "Qurilish#2026"   # registration_data() default
ADMIN_PASSWORD = "Str0ngPass!"
RIVAL = {"username": "rival", "company_name": "Rival Build", "company_tin": "111222333",
         "site_permit_number": "RX-RIVAL-1"}
REASON = "Kadastr hujjati o'qilmaydi"
NEW = "/api/sites/"


@pytest.fixture(autouse=True)
def temp_media(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path


def stored_files(root):
    return sorted(p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file())


def app_url(site_id):
    return f"/api/sites/{site_id}/application/"


def register(**overrides) -> ConstructionSite:
    serializer = RegistrationSerializer(data=registration_data(**overrides))
    assert serializer.is_valid(), serializer.errors
    return serializer.save()


@pytest.fixture
def admin_user():
    return get_user_model().objects.create_superuser(username="boss", password=ADMIN_PASSWORD)


@pytest.fixture
def site():
    return register()


@pytest.fixture
def rejected_site(site, admin_user):
    return ConstructionSite.review(site.id, admin_user, approve=False, reason=REASON)


def auth(client, username, password) -> dict:
    response = client.post("/api/auth/login/", {"username": username, "password": password},
                           content_type="application/json")
    return {"HTTP_AUTHORIZATION": f"Bearer {response.json()['access']}"}


@pytest.fixture
def owner(client, site):
    return auth(client, "goldenhouse", COMPANY_PASSWORD)


def new_site_data(**overrides):
    data = {k: v for k, v in registration_data().items() if k.startswith("site_")}
    data.update({"site_name": "Chilonzor Park — Blok B", "site_permit_number": "RX-2026-000777",
                 "site_cadastral_document": SimpleUploadedFile("kadastr.pdf", PDF + b"k2"),
                 "site_permit_document": SimpleUploadedFile("ruxsatnoma.pdf", PDF + b"r2")})
    data.update(overrides)
    return data


def fixed_data(**overrides):
    data = {k: v for k, v in registration_data().items() if k.startswith("site_") and not k.endswith("_document")}
    data["site_name"] = "Yunusobod Siti — Blok A (tuzatilgan)"
    data.update(overrides)
    return data


def put(client, site_id, data, headers):
    return client.put(app_url(site_id), encode_multipart(BOUNDARY, data), content_type=MULTIPART_CONTENT, **headers)


# --- access ---

@pytest.mark.parametrize("method, path", [("post", NEW), ("get", app_url(1)), ("put", app_url(1))])
def test_no_token_is_401(client, method, path):
    assert getattr(client, method)(path).status_code == 401


@pytest.mark.parametrize("method", ["post", "get", "put"])
def test_platform_admin_is_not_a_company(client, site, admin_user, method):
    headers = auth(client, "boss", ADMIN_PASSWORD)
    path = NEW if method == "post" else app_url(site.id)
    assert getattr(client, method)(path, **headers).status_code == 403


def test_company_account_without_a_company_profile_is_403(client):
    get_user_model().objects.create_user(username="orphan", password=COMPANY_PASSWORD, role="company")
    headers = auth(client, "orphan", COMPANY_PASSWORD)
    assert client.post(NEW, new_site_data(), **headers).status_code == 403


@pytest.mark.parametrize("method", ["get", "put"])
def test_another_companys_application_is_404_and_stays(client, owner, rejected_site, admin_user, method):
    rival = ConstructionSite.review(register(**RIVAL).id, admin_user, approve=False, reason=REASON)
    response = put(client, rival.id, fixed_data(), owner) if method == "put" else client.get(app_url(rival.id), **owner)
    assert response.status_code == 404
    assert "Rival" not in response.content.decode()
    rival.refresh_from_db()
    assert rival.status == "rejected"


def test_unknown_application_is_404(client, owner):
    assert client.get(app_url(99999), **owner).status_code == 404


# --- new site ---

def test_new_site_is_201_pending_and_shows_in_me(client, owner, site):
    response = client.post(NEW, new_site_data(), **owner)
    assert response.status_code == 201, response.json()
    body = response.json()
    created = ConstructionSite.objects.get(pk=body["id"])
    assert body == {"id": created.id, "name": "Chilonzor Park — Blok B", "status": "pending", "rejection_reason": ""}
    assert created.company == site.company
    me = client.get("/api/auth/me/", **owner).json()
    assert body in me["sites"] and len(me["sites"]) == 2


def test_bad_new_site_is_400_with_field_errors_and_nothing_stored(client, owner, tmp_path):
    before = stored_files(tmp_path)
    response = client.post(NEW, new_site_data(site_floors=0, site_permit_number="RX-2026-000123"), **owner)
    assert response.status_code == 400
    assert {"site_floors", "site_permit_number"} <= set(response.json())
    assert ConstructionSite.objects.count() == 1 and stored_files(tmp_path) == before


def test_new_site_needs_multipart(client, owner):
    response = client.post(NEW, {"site_name": "x"}, content_type="application/json", **owner)
    assert response.status_code == 415


def test_oversized_new_site_is_413_before_reading(client, owner, settings, tmp_path):
    before = stored_files(tmp_path)
    response = client.post(NEW, new_site_data(), CONTENT_LENGTH=str(settings.MAX_REQUEST_BYTES + 1), **owner)
    assert response.status_code == 413
    assert ConstructionSite.objects.count() == 1 and stored_files(tmp_path) == before


def test_company_cannot_choose_the_owner_or_the_status(client, owner, admin_user):
    rival = register(**RIVAL)
    response = client.post(NEW, new_site_data(company=rival.company.id, status="approved"), **owner)
    created = ConstructionSite.objects.get(pk=response.json()["id"])
    assert (created.company.name, created.status) == ("Golden House", "pending")


# --- view ---

def test_pending_application_is_shown_with_its_fields_and_no_file_paths(client, owner, site):
    body = client.get(app_url(site.id), **owner).json()
    assert body["status"] == "pending" and body["can_resubmit"] is False and body["history"] == []
    assert body["fields"]["site_name"] == "Yunusobod Siti — Blok A"
    assert body["fields"]["site_floors"] == 12 and body["fields"]["site_budget_usd"] == "4500000.00"
    assert body["documents"] == {"site_cadastral_document": True, "site_permit_document": True,
                                 "site_project_document": False}
    assert "documents/" not in str(body)


def test_rejected_application_shows_the_reason_and_the_history(client, owner, rejected_site):
    body = client.get(app_url(rejected_site.id), **owner).json()
    assert (body["status"], body["rejection_reason"], body["can_resubmit"]) == ("rejected", REASON, True)
    assert [(h["decision"], h["reason"]) for h in body["history"]] == [("rejected", REASON)]
    assert "reviewed_by" not in body["history"][0]          # the admin's account is not the company's business


# --- resubmit ---

def test_resubmit_is_200_pending_and_keeps_the_history(client, owner, rejected_site, tmp_path):
    before = stored_files(tmp_path)
    response = put(client, rejected_site.id, fixed_data(site_floors=14), owner)
    assert response.status_code == 200, response.json()
    body = response.json()
    assert (body["status"], body["rejection_reason"], body["can_resubmit"]) == ("pending", "", False)
    assert body["fields"]["site_floors"] == 14
    assert [h["decision"] for h in body["history"]] == ["rejected"]
    assert stored_files(tmp_path) == before                       # documents not sent: unchanged


def test_resubmit_with_a_new_document_replaces_the_old_file(client, owner, rejected_site, tmp_path,
                                                            django_capture_on_commit_callbacks):
    old = rejected_site.permit_document.name
    with django_capture_on_commit_callbacks(execute=True):     # the old file goes only after the commit
        response = put(client, rejected_site.id, fixed_data(
            site_permit_document=SimpleUploadedFile("yangi.pdf", PDF + b"new")), owner)
    assert response.status_code == 200
    rejected_site.refresh_from_db()
    assert rejected_site.permit_document.name != old
    assert not (tmp_path / old).exists() and (tmp_path / rejected_site.permit_document.name).exists()


def test_bad_resubmission_is_400_and_changes_nothing(client, owner, rejected_site):
    response = put(client, rejected_site.id, fixed_data(site_floors=0), owner)
    assert response.status_code == 400 and "site_floors" in response.json()
    rejected_site.refresh_from_db()
    assert (rejected_site.status, rejected_site.floors) == ("rejected", 12)


@pytest.mark.parametrize("approve, label", [(None, "Tekshiruvda"), (True, "Tasdiqlangan")])
def test_resubmitting_a_pending_or_approved_application_is_409(client, owner, site, admin_user, approve, label):
    if approve:
        ConstructionSite.review(site.id, admin_user, approve=True)
    response = put(client, site.id, fixed_data(), owner)
    assert response.status_code == 409
    assert response.json() == {"detail": f"Faqat rad etilgan arizani tuzatib yuborish mumkin (holati: {label})."}
    site.refresh_from_db()
    assert site.name == "Yunusobod Siti — Blok A"


def test_resubmitted_twice_the_second_is_409(client, owner, rejected_site):
    assert put(client, rejected_site.id, fixed_data(), owner).status_code == 200
    assert put(client, rejected_site.id, fixed_data(), owner).status_code == 409


def test_oversized_resubmission_is_413(client, owner, rejected_site, settings):
    response = client.put(app_url(rejected_site.id), encode_multipart(BOUNDARY, fixed_data()),
                          content_type=MULTIPART_CONTENT, CONTENT_LENGTH=str(settings.MAX_REQUEST_BYTES + 1), **owner)
    assert response.status_code == 413
    rejected_site.refresh_from_db()
    assert rejected_site.status == "rejected"


# --- admin ---

def test_admin_detail_lists_every_decision_with_the_reviewer(client, owner, rejected_site, admin_user):
    put(client, rejected_site.id, fixed_data(), owner)
    ConstructionSite.review(rejected_site.id, admin_user, approve=True)
    headers = auth(client, "boss", ADMIN_PASSWORD)
    reviews = client.get(f"/api/admin/sites/{rejected_site.id}/", **headers).json()["reviews"]
    assert [(r["decision"], r["reason"], r["reviewed_by"]) for r in reviews] == [
        ("rejected", REASON, "boss"), ("approved", "", "boss")]
    assert reviews[0]["reviewed_at"] <= reviews[1]["reviewed_at"]


def test_admin_detail_of_a_new_application_has_no_history(client, site, admin_user):
    headers = auth(client, "boss", ADMIN_PASSWORD)
    assert client.get(f"/api/admin/sites/{site.id}/", **headers).json()["reviews"] == []


def test_site_work_pages_still_route_to_management(client, owner, site, admin_user):
    ConstructionSite.review(site.id, admin_user, approve=True)
    assert client.get(f"/api/sites/{site.id}/floors/", **owner).status_code == 200


# --- throttle: each request may upload files, so a company gets 20 per hour (new + resubmitted together) ---

def test_the_21st_application_within_an_hour_is_429(client, owner):
    codes = [client.post(NEW, {}, **owner).status_code for _ in range(21)]
    assert codes == [400] * 20 + [429]


def test_new_and_resubmitted_applications_share_the_limit_and_reading_is_free(client, owner, rejected_site):
    for _ in range(15):                     # 15 + 5: no other limit (e.g. registration's 10) gives the same answer
        assert client.post(NEW, {}, **owner).status_code == 400
    for _ in range(5):
        assert put(client, rejected_site.id, fixed_data(site_floors=0), owner).status_code == 400
    assert put(client, rejected_site.id, fixed_data(), owner).status_code == 429
    rejected_site.refresh_from_db()
    assert rejected_site.status == "rejected"                                 # refused before anything ran
    assert all(client.get(app_url(rejected_site.id), **owner).status_code == 200 for _ in range(25))


def test_the_limit_is_per_company(client, owner):
    for _ in range(20):
        client.post(NEW, {}, **owner)
    assert client.post(NEW, {}, **owner).status_code == 429
    register(**RIVAL)
    rival = auth(client, "rival", COMPANY_PASSWORD)
    assert client.post(NEW, {}, **rival).status_code == 400
