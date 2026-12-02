"""Admin review API: list, detail, protected documents, approve/reject, concurrency, approved-only access."""
import threading
import time
from datetime import timedelta
from unittest.mock import patch

import pytest
from django.contrib.auth import get_user_model
from django.core.files.storage import FileSystemStorage
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connection, transaction
from rest_framework.response import Response
from rest_framework.test import APIRequestFactory
from rest_framework.views import APIView

from accounts.serializers import RegistrationSerializer
from registration_payload import PDF, TODAY, registration_data
from sites.models import ConstructionSite, SiteAlreadyReviewed
from sites.permissions import HasApprovedSite

User = get_user_model()
ADMIN_PASSWORD = "Str0ngPass!"
COMPANY_PASSWORD = "Qurilish#2026"
BASE = "/api/admin/sites/"

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def temp_media(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path


def register(**overrides) -> ConstructionSite:
    serializer = RegistrationSerializer(data=registration_data(**overrides))
    assert serializer.is_valid(), serializer.errors
    return serializer.save()


RIVAL = {"username": "rival", "company_name": "Rival Build", "company_tin": "111222333",
         "site_name": "Rival Tower", "site_permit_number": "RX-2026-000999", "site_region": "samarkand"}


@pytest.fixture
def site():
    return register()


@pytest.fixture
def admin_user():
    return User.objects.create_superuser(username="platform_admin", password=ADMIN_PASSWORD)


def bearer(client, username, password) -> dict:
    access = client.post("/api/auth/login/", {"username": username, "password": password},
                         content_type="application/json").json()["access"]
    return {"HTTP_AUTHORIZATION": f"Bearer {access}"}


@pytest.fixture
def as_admin(client, admin_user):
    return bearer(client, "platform_admin", ADMIN_PASSWORD)


@pytest.fixture
def as_company(client, site):
    return bearer(client, "goldenhouse", COMPANY_PASSWORD)


def approve(client, site_id, auth):
    return client.post(f"{BASE}{site_id}/approve/", **auth)


def reject(client, site_id, auth, reason="Ruxsatnoma raqami reyestrda topilmadi."):
    return client.post(f"{BASE}{site_id}/reject/", {"reason": reason}, content_type="application/json", **auth)


# --- access control on every endpoint ----------------------------------------------

def every_endpoint(site_id):
    return [("get", f"{BASE}"), ("get", f"{BASE}{site_id}/"), ("get", f"{BASE}{site_id}/documents/permit/"),
            ("post", f"{BASE}{site_id}/approve/"), ("post", f"{BASE}{site_id}/reject/")]


def test_every_admin_endpoint_rejects_anonymous_with_401(client, site):
    for method, url in every_endpoint(site.id):
        assert getattr(client, method)(url).status_code == 401, url


def test_every_admin_endpoint_rejects_company_with_403(client, site, as_company):
    for method, url in every_endpoint(site.id):
        assert getattr(client, method)(url, **as_company).status_code == 403, url
    site.refresh_from_db()
    assert site.status == "pending"


# --- 5.2 list -------------------------------------------------------------------------

def test_list_returns_paginated_summary(client, site, as_admin):
    body = client.get(BASE, **as_admin).json()
    assert body["count"] == 1
    item = body["results"][0]
    assert item == {"id": site.id, "name": "Yunusobod Siti — Blok A", "company_name": "Golden House",
                    "company_tin": "305123456", "site_type": "residential", "region": "tashkent_city",
                    "status": "pending", "created_at": item["created_at"]}


def test_list_filters_by_status_and_region(client, site, admin_user, as_admin):
    rival = register(**RIVAL)
    ConstructionSite.review(rival.id, admin_user, approve=True)
    names = lambda url: [r["name"] for r in client.get(url, **as_admin).json()["results"]]  # noqa: E731
    assert names(f"{BASE}?status=pending") == ["Yunusobod Siti — Blok A"]
    assert names(f"{BASE}?status=approved") == ["Rival Tower"]
    assert names(f"{BASE}?region=samarkand") == ["Rival Tower"]


@pytest.mark.parametrize("term", ["305123456", "RX-2026-000123", "golden", "Yunusobod"])
def test_list_search(client, site, as_admin, term):
    register(**RIVAL)
    results = client.get(f"{BASE}?search={term}", **as_admin).json()["results"]
    assert [r["name"] for r in results] == ["Yunusobod Siti — Blok A"]


def test_list_is_paginated_by_20(client, as_admin):
    for i in range(21):
        register(username=f"co{i}", company_tin=f"{100000000 + i}", site_permit_number=f"P-{i}")
    body = client.get(BASE, **as_admin).json()
    assert body["count"] == 21 and len(body["results"]) == 20 and body["next"]


def test_list_order_is_stable_when_created_at_ties(client, as_admin):
    """Equal timestamps must not let a site appear on two pages or on none (tie broken by id)."""
    for i in range(21):
        register(username=f"co{i}", company_tin=f"{100000000 + i}", site_permit_number=f"P-{i}")
    ConstructionSite.objects.update(created_at=ConstructionSite.objects.first().created_at)
    page1 = [s["id"] for s in client.get(BASE, **as_admin).json()["results"]]
    page2 = [s["id"] for s in client.get(BASE + "?page=2", **as_admin).json()["results"]]
    all_ids = sorted(ConstructionSite.objects.values_list("id", flat=True), reverse=True)
    assert page1 + page2 == all_ids


# --- 5.3 detail -----------------------------------------------------------------------

def test_detail_has_company_and_document_links_but_no_storage_paths(client, site, as_admin):
    response = client.get(f"{BASE}{site.id}/", **as_admin)
    assert response.status_code == 200
    body = response.json()
    assert body["company"]["tin"] == "305123456"
    assert body["company"]["phone"] == "+998901234567"
    assert body["latitude"] == "41.364500"
    assert body["reviewed_by"] is None
    assert set(body["documents"]) == {"permit", "cadastre", "certificate", "license", "project"}
    assert body["documents"]["permit"].endswith(f"{BASE}{site.id}/documents/permit/")
    assert "documents/permits/" not in response.content.decode()  # raw file path never leaks


def test_detail_includes_satellite_view_of_the_site(client, site, as_admin):
    satellite = client.get(f"{BASE}{site.id}/", **as_admin).json()["satellite"]
    assert satellite["latitude"] == 41.3645 and satellite["longitude"] == 69.2887
    assert satellite["image_url"].startswith("https://server.arcgisonline.com/")
    assert "bbox=69.28" in satellite["image_url"]
    assert satellite["map_url"].startswith("https://www.openstreetmap.org/?mlat=41.3645")
    assert "Esri" in satellite["attribution"]


def test_satellite_view_is_not_available_to_companies(client, site, as_company):
    assert client.get(f"{BASE}{site.id}/", **as_company).status_code == 403


def test_detail_unknown_id_is_404(client, as_admin):
    assert client.get(f"{BASE}999999/", **as_admin).status_code == 404


# --- 5.4 documents --------------------------------------------------------------------

@pytest.mark.parametrize("kind, content_type", [
    ("permit", "application/pdf"), ("cadastre", "application/pdf"), ("certificate", "application/pdf"),
])
def test_admin_downloads_document(client, site, as_admin, kind, content_type):
    response = client.get(f"{BASE}{site.id}/documents/{kind}/", **as_admin)
    assert response.status_code == 200
    assert b"".join(response.streaming_content).startswith(PDF)
    assert response["Content-Type"] == content_type
    assert response["X-Content-Type-Options"] == "nosniff"
    assert response["Content-Disposition"].startswith("attachment")
    assert f"{kind}-{site.id}.pdf" in response["Content-Disposition"]


@pytest.mark.parametrize("kind", ["passport", "..", "permit_document"])
def test_unknown_document_kind_is_404(client, site, as_admin, kind):
    assert client.get(f"{BASE}{site.id}/documents/{kind}/", **as_admin).status_code == 404


def test_missing_file_on_disk_is_404(client, site, as_admin):
    site.permit_document.storage.delete(site.permit_document.name)
    assert client.get(f"{BASE}{site.id}/documents/permit/", **as_admin).status_code == 404


# --- 8.6 optional documents: licence and project drawings ------------------------------

def with_extras():
    return register(
        company_license_number="LIC-2026-0001",
        company_license_document=SimpleUploadedFile("litsenziya.pdf", PDF + b"l"),
        company_license_valid_until=(TODAY + timedelta(days=365)).isoformat(),
        site_project_document=SimpleUploadedFile("chizma.pdf", PDF + b"p"),
    )


def test_detail_shows_licence_and_drawing_links(client, as_admin):
    site = with_extras()
    body = client.get(f"{BASE}{site.id}/", **as_admin).json()
    assert body["company"]["license_number"] == "LIC-2026-0001"
    assert body["company"]["license_valid_until"] == (TODAY + timedelta(days=365)).isoformat()
    assert body["documents"]["license"].endswith(f"{BASE}{site.id}/documents/license/")
    assert body["documents"]["project"].endswith(f"{BASE}{site.id}/documents/project/")
    text = client.get(f"{BASE}{site.id}/", **as_admin).content.decode()
    assert "documents/licenses/" not in text and "documents/projects/" not in text
    assert "license_document" not in text and "project_document" not in text


def test_application_without_optional_documents_marks_them_not_submitted(client, site, as_admin):
    body = client.get(f"{BASE}{site.id}/", **as_admin).json()
    assert body["documents"]["license"] is None
    assert body["documents"]["project"] is None
    assert body["company"]["license_number"] == ""
    assert body["company"]["license_valid_until"] is None
    assert body["documents"]["permit"] is not None   # required ones are still links


@pytest.mark.parametrize("kind, content", [("license", PDF + b"l"), ("project", PDF + b"p")])
def test_admin_downloads_optional_document(client, as_admin, kind, content):
    site = with_extras()
    response = client.get(f"{BASE}{site.id}/documents/{kind}/", **as_admin)
    assert response.status_code == 200
    assert b"".join(response.streaming_content) == content
    assert response["Content-Type"] == "application/pdf"
    assert response["X-Content-Type-Options"] == "nosniff"
    assert f"{kind}-{site.id}.pdf" in response["Content-Disposition"]


@pytest.mark.parametrize("kind", ["license", "project"])
def test_not_submitted_document_is_404(client, site, as_admin, kind):
    assert client.get(f"{BASE}{site.id}/documents/{kind}/", **as_admin).status_code == 404


@pytest.mark.parametrize("approve", [True, False])
def test_decision_does_not_open_stored_files(admin_user, approve):
    """Regression: review() re-validated the drawings, opening the stored file and never closing it."""
    site = with_extras()
    with patch.object(FileSystemStorage, "open", side_effect=AssertionError("stored file was opened")):
        ConstructionSite.review(site.pk, admin_user, approve=approve, reason="Ruxsatnoma reyestrda topilmadi.")
    site.refresh_from_db()
    assert site.status == ("approved" if approve else "rejected")


@pytest.mark.parametrize("kind", ["license", "project"])
def test_optional_documents_are_admin_only(client, kind):
    site = with_extras()
    url = f"{BASE}{site.id}/documents/{kind}/"
    assert client.get(url).status_code == 401
    owner = bearer(client, "goldenhouse", COMPANY_PASSWORD)
    assert client.get(url, **owner).status_code == 403


# --- 5.5 approve / 5.6 reject ----------------------------------------------------------

def test_approve_records_reviewer_and_time(client, site, admin_user, as_admin):
    response = approve(client, site.id, as_admin)
    assert response.status_code == 200
    assert response.json()["status"] == "approved"
    assert response.json()["reviewed_by"] == "platform_admin"
    site.refresh_from_db()
    assert site.status == "approved" and site.reviewed_by == admin_user and site.reviewed_at is not None


def test_reject_records_reason(client, site, as_admin):
    response = reject(client, site.id, as_admin, reason="  Kadastr hujjati boshqa yer uchastkasiga tegishli.  ")
    assert response.status_code == 200
    site.refresh_from_db()
    assert site.status == "rejected"
    assert site.rejection_reason == "Kadastr hujjati boshqa yer uchastkasiga tegishli."


@pytest.mark.parametrize("reason", ["", "qisqa", "123456789"])
def test_reject_requires_reason_of_at_least_10_chars(client, site, as_admin, reason):
    response = reject(client, site.id, as_admin, reason=reason)
    assert response.status_code == 400
    assert "reason" in response.json()
    site.refresh_from_db()
    assert site.status == "pending"


def test_reason_of_exactly_10_chars_is_accepted(client, site, as_admin):
    assert reject(client, site.id, as_admin, reason="1234567890").status_code == 200


@pytest.mark.parametrize("first, second", [("approve", "approve"), ("approve", "reject"),
                                           ("reject", "approve"), ("reject", "reject")])
def test_second_decision_is_409_and_first_is_kept(client, site, as_admin, first, second):
    actions = {"approve": approve, "reject": reject}
    assert actions[first](client, site.id, as_admin).status_code == 200
    response = actions[second](client, site.id, as_admin)
    assert response.status_code == 409
    label = "Tasdiqlangan" if first == "approve" else "Rad etilgan"
    assert response.json()["detail"] == f"Ariza allaqachon ko'rib chiqilgan (holati: {label})."
    site.refresh_from_db()
    assert site.status == ("approved" if first == "approve" else "rejected")


def test_decision_on_unknown_site_is_404(client, as_admin):
    assert approve(client, 999999, as_admin).status_code == 404


def test_company_sees_decision_in_me(client, site, as_admin):
    reject(client, site.id, as_admin)
    me = client.get("/api/auth/me/", **bearer(client, "goldenhouse", COMPANY_PASSWORD)).json()
    assert me["sites"][0]["status"] == "rejected"
    assert me["sites"][0]["rejection_reason"] == "Ruxsatnoma raqami reyestrda topilmadi."


# --- 5.7 two admins at the same moment -------------------------------------------------

@pytest.mark.django_db(transaction=True)  # real commits, so two connections can see each other
def test_concurrent_decisions_only_first_wins(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path
    site_id = register().id
    alice = User.objects.create_superuser(username="alice", password=ADMIN_PASSWORD)
    bob = User.objects.create_superuser(username="bob", password=ADMIN_PASSWORD)
    alice_has_lock = threading.Barrier(2)
    results = {}

    def alice_approves():
        try:
            with transaction.atomic():
                ConstructionSite.objects.select_for_update().get(pk=site_id)  # Alice holds the row lock...
                alice_has_lock.wait()
                time.sleep(0.5)                                              # ...while Bob is already waiting
                ConstructionSite.review(site_id, alice, approve=True)
            results["alice"] = "approved"
        finally:
            connection.close()

    def bob_rejects():
        try:
            alice_has_lock.wait()
            ConstructionSite.review(site_id, bob, approve=False, reason="Hujjatlar to'liq emas, qayta yuboring.")
            results["bob"] = "rejected"
        except SiteAlreadyReviewed as exc:
            results["bob"] = f"409:{exc.status}"
        finally:
            connection.close()

    threads = [threading.Thread(target=alice_approves), threading.Thread(target=bob_rejects)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=10)

    assert results == {"alice": "approved", "bob": "409:approved"}
    site = ConstructionSite.objects.get(pk=site_id)
    assert site.status == "approved" and site.reviewed_by.username == "alice" and site.rejection_reason == ""


# --- 5.8 approved-only access for future project APIs ----------------------------------

class SiteProbeView(APIView):
    permission_classes = [HasApprovedSite]

    def get(self, request, pk):
        site = ConstructionSite.objects.get(pk=pk)
        self.check_object_permissions(request, site)
        return Response({"ok": True})


def probe(client, site_id, username, password):
    auth = bearer(client, username, password)
    return SiteProbeView.as_view()(APIRequestFactory().get("/probe/", **auth), pk=site_id)


def test_pending_site_is_locked_for_its_owner(client, site):
    assert probe(client, site.id, "goldenhouse", COMPANY_PASSWORD).status_code == 403


def test_rejected_site_is_locked_for_its_owner(client, site, admin_user):
    ConstructionSite.review(site.id, admin_user, approve=False, reason="Ruxsatnoma muddati o'tgan.")
    assert probe(client, site.id, "goldenhouse", COMPANY_PASSWORD).status_code == 403


def test_approved_site_opens_for_its_owner(client, site, admin_user):
    ConstructionSite.review(site.id, admin_user, approve=True)
    assert probe(client, site.id, "goldenhouse", COMPANY_PASSWORD).status_code == 200


def test_approved_site_stays_locked_for_other_companies(client, site, admin_user):
    register(**RIVAL)
    ConstructionSite.review(site.id, admin_user, approve=True)
    assert probe(client, site.id, "rival", COMPANY_PASSWORD).status_code == 403


def test_admin_cannot_use_company_project_api(client, site, admin_user):
    ConstructionSite.review(site.id, admin_user, approve=True)
    assert probe(client, site.id, "platform_admin", ADMIN_PASSWORD).status_code == 403
