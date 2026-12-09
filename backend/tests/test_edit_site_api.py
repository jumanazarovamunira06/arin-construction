"""13.6: editing an approved site over HTTP — details, edit, history; access rules; the admin sees the history."""
import pytest
from django.contrib.auth import get_user_model

from accounts.serializers import RegistrationSerializer
from management.models import Floor
from registration_payload import TODAY, registration_data
from sites.models import ConstructionSite, SiteChange

pytestmark = pytest.mark.django_db
COMPANY_PASSWORD = "Qurilish#2026"
ADMIN_PASSWORD = "Str0ngPass!"
RIVAL = {"username": "rival", "company_name": "Rival Build", "company_tin": "111222333",
         "site_permit_number": "RX-RIVAL-1"}
REASON = "Investor qo'shimcha mablag' ajratdi"


@pytest.fixture(autouse=True)
def temp_media(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path


@pytest.fixture
def admin_user():
    return get_user_model().objects.create_superuser(username="boss", password=ADMIN_PASSWORD)


def register(admin_user, approve=True, **overrides) -> ConstructionSite:
    serializer = RegistrationSerializer(data=registration_data(**overrides))
    assert serializer.is_valid(), serializer.errors
    site = serializer.save()
    return ConstructionSite.review(site.id, admin_user, approve=True) if approve else site


@pytest.fixture
def site(admin_user):
    return register(admin_user)


def auth(client, username, password) -> dict:
    response = client.post("/api/auth/login/", {"username": username, "password": password},
                           content_type="application/json")
    return {"HTTP_AUTHORIZATION": f"Bearer {response.json()['access']}"}


@pytest.fixture
def owner(client, site):
    return auth(client, "goldenhouse", COMPANY_PASSWORD)


def details(site_id):
    return f"/api/sites/{site_id}/details/"


def changes(site_id):
    return f"/api/sites/{site_id}/changes/"


def patch(client, site_id, data, headers):
    return client.patch(details(site_id), data, content_type="application/json", **headers)


# --- access ---

@pytest.mark.parametrize("method, path", [("get", details(1)), ("patch", details(1)), ("get", changes(1))])
def test_no_token_is_401(client, method, path):
    assert getattr(client, method)(path).status_code == 401


@pytest.mark.parametrize("method, path_of", [("get", details), ("patch", details), ("get", changes)])
def test_platform_admin_is_403(client, site, admin_user, method, path_of):
    headers = auth(client, "boss", ADMIN_PASSWORD)
    assert getattr(client, method)(path_of(site.id), **headers).status_code == 403


@pytest.mark.parametrize("method, path_of", [("get", details), ("patch", details), ("get", changes)])
def test_another_companys_site_is_404_and_stays(client, owner, admin_user, method, path_of):
    rival = register(admin_user, **RIVAL)
    response = getattr(client, method)(path_of(rival.id), {"budget_usd": "1", "reason": REASON},
                                       content_type="application/json", **owner)
    assert response.status_code == 404 and "Rival" not in response.content.decode()
    rival.refresh_from_db()
    assert str(rival.budget_usd) == "4500000.00"


@pytest.mark.parametrize("decision", [None, "rejected"])
def test_own_site_not_approved_is_403(client, admin_user, decision):
    site = register(admin_user, approve=False)
    if decision:
        ConstructionSite.review(site.id, admin_user, approve=False, reason="Ruxsatnoma o'qilmaydi")
    headers = auth(client, "goldenhouse", COMPANY_PASSWORD)
    assert client.get(details(site.id), **headers).status_code == 403
    assert patch(client, site.id, {"budget_usd": "1", "reason": REASON}, headers).status_code == 403
    assert not SiteChange.objects.exists()


# --- details ---

def test_details_show_the_editable_values_and_what_stays_fixed(client, owner, site):
    body = client.get(details(site.id), **owner).json()
    assert body["values"] == {
        "name": "Yunusobod Siti — Blok A", "budget_usd": "4500000.00", "deadline": site.deadline.isoformat(),
        "start_date": TODAY.isoformat(), "floors": 12, "total_area_m2": "14500.00"}
    assert body["fixed"]["permit_number"] == "RX-2026-000123" and body["status"] == "approved"
    assert "documents/" not in str(body)


# --- edit ---

def test_an_edit_is_200_with_the_fresh_values_and_is_listed(client, owner, site):
    response = patch(client, site.id, {"budget_usd": "5000000", "floors": 14, "reason": REASON}, owner)
    assert response.status_code == 200, response.json()
    assert response.json()["values"]["budget_usd"] == "5000000.00" and response.json()["values"]["floors"] == 14
    assert Floor.objects.filter(site=site).count() == 14
    (entry,) = client.get(changes(site.id), **owner).json()
    assert entry["changes"] == {"budget_usd": ["4500000.00", "5000000.00"], "floors": [12, 14]}
    assert (entry["reason"], entry["changed_by"]) == (REASON, "goldenhouse")


def test_history_is_newest_first(client, owner, site):
    patch(client, site.id, {"budget_usd": "5000000", "reason": REASON}, owner)
    patch(client, site.id, {"budget_usd": "5500000", "reason": "Narxlar oshdi"}, owner)
    assert [e["reason"] for e in client.get(changes(site.id), **owner).json()] == ["Narxlar oshdi", REASON]


@pytest.mark.parametrize("data, field", [
    ({"budget_usd": "0", "reason": REASON}, "budget_usd"),
    ({"deadline": TODAY.isoformat(), "reason": REASON}, "deadline"),
    ({"budget_usd": "5000000"}, "reason"),
    ({"permit_number": "RX-9", "reason": REASON}, "permit_number"),
    ({"budget_usd": "4500000.00", "reason": REASON}, "non_field_errors"),
])
def test_bad_edit_is_400_under_the_field_and_nothing_changes(client, owner, site, data, field):
    response = patch(client, site.id, data, owner)
    assert response.status_code == 400 and field in response.json()
    site.refresh_from_db()
    assert str(site.budget_usd) == "4500000.00" and not SiteChange.objects.exists()


def test_a_started_floor_blocks_lowering_the_count_with_a_clear_message(client, owner, site):
    Floor.start(site.id, 1)
    Floor.set_progress(site.id, 1, 100)
    Floor.accept(site.id, 1)
    Floor.start(site.id, 2)
    response = patch(client, site.id, {"floors": 1, "reason": REASON}, owner)
    assert response.status_code == 400
    assert response.json() == {"floors": ["2-qavatda ish boshlangan: qavatlar sonini 2 tadan kam qilib bo'lmaydi."]}
    response = patch(client, site.id, {"start_date": TODAY.replace(day=1).isoformat(), "reason": REASON}, owner)
    assert response.status_code == 400 and "start_date" in response.json()


def test_put_and_post_are_not_allowed(client, owner, site):
    assert client.put(details(site.id), {}, content_type="application/json", **owner).status_code == 405
    assert client.post(changes(site.id), {}, content_type="application/json", **owner).status_code == 405


# --- admin ---

def test_admin_detail_lists_the_edits_with_their_author(client, owner, site):
    patch(client, site.id, {"deadline": (TODAY.replace(year=TODAY.year + 2)).isoformat(), "reason": REASON}, owner)
    headers = auth(client, "boss", ADMIN_PASSWORD)
    body = client.get(f"/api/admin/sites/{site.id}/", **headers).json()
    (entry,) = body["changes"]
    assert list(entry["changes"]) == ["deadline"] and entry["changed_by"] == "goldenhouse"


def test_admin_detail_of_an_unedited_site_has_no_changes(client, site, admin_user):
    headers = auth(client, "boss", ADMIN_PASSWORD)
    assert client.get(f"/api/admin/sites/{site.id}/", **headers).json()["changes"] == []
