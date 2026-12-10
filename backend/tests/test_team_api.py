"""18.4: the owner's team API — add, edit, archive, restore, reset a password; rules and isolation."""
import json

import pytest
from django.contrib.auth import get_user_model
from rest_framework_simplejwt.tokens import AccessToken

from accounts.serializers import RegistrationSerializer
from registration_payload import registration_data
from sites.application import NewSiteSerializer
from sites.models import CompanyMember, ConstructionSite

pytestmark = pytest.mark.django_db
User = get_user_model()


@pytest.fixture(autouse=True)
def temp_media(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path


def register(**overrides) -> ConstructionSite:
    serializer = RegistrationSerializer(data=registration_data(**overrides))
    assert serializer.is_valid(), serializer.errors
    return serializer.save()


@pytest.fixture
def admin_user():
    return User.objects.create_superuser(username="boss", password="Str0ngPass!")


@pytest.fixture
def site(admin_user):
    return ConstructionSite.review(register().id, admin_user, approve=True)


@pytest.fixture
def pending_site(site):
    data = {k: v for k, v in registration_data().items() if k.startswith("site_")}
    data |= {"site_name": "Blok C", "site_permit_number": "RX-2026-000777", "site_cadastral_number": "10:01:05:01:02:0777"}
    serializer = NewSiteSerializer(data=data)
    assert serializer.is_valid(), serializer.errors
    return serializer.save(company=site.company)


@pytest.fixture
def rival_site(admin_user):
    return ConstructionSite.review(register(username="rival", company_tin="111222333",
                                            site_permit_number="RX-RIVAL-1").id, admin_user, approve=True)


def bearer(user) -> dict:
    return {"HTTP_AUTHORIZATION": f"Bearer {AccessToken.for_user(user)}"}


@pytest.fixture
def owner(site):
    return bearer(site.company.user)


def post(client, url, data, headers):
    return client.post(url, data, content_type="application/json", **headers)


def foreman_body(site, **overrides):
    return {"username": "prorab_ali", "full_name": "Ali Valiyev", "role": "foreman", "sites": [site.pk]} | overrides


def login(client, username, password):
    return client.post("/api/auth/login/", {"username": username, "password": password}, content_type="application/json")


def test_owner_adds_a_foreman_who_can_log_in_with_the_temporary_password(client, site, owner):
    created = post(client, "/api/team/", foreman_body(site), owner)
    assert created.status_code == 201
    body = created.json()
    password = body.pop("temporary_password")
    assert len(password) == 12
    assert body == {"id": body["id"], "username": "prorab_ali", "full_name": "Ali Valiyev", "role": "foreman",
                    "role_label": "Prorab", "sites": [{"id": site.pk, "name": site.name}], "is_active": True,
                    "must_change_password": True, "created_at": body["created_at"]}
    user = User.objects.get(username="prorab_ali")
    assert user.role == "company" and user.check_password(password) and password not in user.password
    assert login(client, "prorab_ali", password).status_code == 200
    listed = client.get("/api/team/", **owner).json()
    assert [m["username"] for m in listed] == ["prorab_ali"] and "temporary_password" not in listed[0]


def test_accountant_gets_no_sites(client, site, owner):
    created = post(client, "/api/team/", {"username": "hisobchi", "full_name": "Olima Karimova", "role": "accountant"},
                   owner)
    assert created.status_code == 201 and created.json()["sites"] == []
    refused = post(client, "/api/team/", {"username": "hisobchi2", "full_name": "Bek", "role": "accountant",
                                          "sites": [site.pk]}, owner)
    assert refused.status_code == 400 and "sites" in refused.json()


def test_all_field_errors_come_at_once(client, site, owner):
    response = post(client, "/api/team/", {"username": "bad login!", "full_name": "  ", "role": "director"}, owner)
    assert response.status_code == 400
    assert set(response.json()) == {"username", "full_name", "role"}


@pytest.mark.parametrize("sites", [[], "1", [True], None])
def test_foreman_needs_real_sites(client, site, owner, sites):
    response = post(client, "/api/team/", foreman_body(site, sites=sites), owner)
    assert response.status_code == 400 and "sites" in response.json()


def test_pending_and_other_companys_sites_cannot_be_assigned(client, site, pending_site, rival_site, owner):
    for wrong in (pending_site.pk, rival_site.pk, 999999):
        response = post(client, "/api/team/", foreman_body(site, sites=[site.pk, wrong]), owner)
        assert response.json() == {"sites": ["Ob'ektlarni ro'yxatdan tanlang."]}


def test_login_must_be_free_ignoring_case(client, site, owner):
    response = post(client, "/api/team/", foreman_body(site, username="GoldenHouse"), owner)   # the owner's login
    assert response.json() == {"username": ["Bu login band — boshqasini tanlang."]}


def test_name_with_markup_is_refused(client, site, owner):
    response = post(client, "/api/team/", foreman_body(site, full_name="<b>Ali</b>"), owner)
    assert response.status_code == 400 and "full_name" in response.json()


def test_edit_name_role_and_sites(client, site, owner):
    member_id = post(client, "/api/team/", foreman_body(site), owner).json()["id"]
    url = f"/api/team/{member_id}/"
    renamed = client.patch(url, {"full_name": "Ali Valiyev (katta)"}, content_type="application/json", **owner)
    assert renamed.status_code == 200 and renamed.json()["sites"] == [{"id": site.pk, "name": site.name}]
    accountant = client.patch(url, {"role": "accountant"}, content_type="application/json", **owner).json()
    assert accountant["role"] == "accountant" and accountant["sites"] == []      # the sites go with the role
    no_site = client.patch(url, {"role": "foreman"}, content_type="application/json", **owner)
    assert no_site.status_code == 400 and "sites" in no_site.json()
    foreman = client.patch(url, {"role": "foreman", "sites": [site.pk]}, content_type="application/json", **owner)
    assert foreman.json()["role"] == "foreman" and foreman.json()["sites"][0]["id"] == site.pk


def test_archived_member_is_locked_out_and_can_be_restored(client, site, owner):
    created = post(client, "/api/team/", foreman_body(site), owner).json()
    tokens = login(client, "prorab_ali", created["temporary_password"]).json()
    archived = post(client, f"/api/team/{created['id']}/archive/", {}, owner)
    assert archived.status_code == 200 and archived.json()["is_active"] is False
    headers = {"HTTP_AUTHORIZATION": f"Bearer {tokens['access']}"}
    assert client.get(f"/api/sites/{site.pk}/floors/", **headers).status_code == 401
    assert post(client, "/api/auth/token/refresh/", {"refresh": tokens["refresh"]}, {}).status_code == 401
    assert login(client, "prorab_ali", created["temporary_password"]).status_code == 401
    assert CompanyMember.objects.filter(pk=created["id"]).exists()                # the history stays
    restored = post(client, f"/api/team/{created['id']}/restore/", {}, owner)
    assert restored.json()["is_active"] is True
    assert login(client, "prorab_ali", created["temporary_password"]).status_code == 200


def test_reset_password_gives_a_new_one_and_ends_sessions(client, site, owner):
    created = post(client, "/api/team/", foreman_body(site), owner).json()
    old = created["temporary_password"]
    tokens = login(client, "prorab_ali", old).json()
    CompanyMember.objects.filter(pk=created["id"]).update(must_change_password=False)
    reset = post(client, f"/api/team/{created['id']}/reset-password/", {}, owner)
    assert reset.status_code == 200
    new = reset.json()["temporary_password"]
    assert new != old and reset.json()["must_change_password"] is True
    assert login(client, "prorab_ali", old).status_code == 401
    assert login(client, "prorab_ali", new).status_code == 200
    assert post(client, "/api/auth/token/refresh/", {"refresh": tokens["refresh"]}, {}).status_code == 401


def test_another_companys_member_is_404(client, site, rival_site, owner):
    rival_owner = bearer(rival_site.company.user)
    rival_member = post(client, "/api/team/", foreman_body(rival_site), rival_owner).json()
    url = f"/api/team/{rival_member['id']}/"
    assert client.patch(url, {"full_name": "X"}, content_type="application/json", **owner).status_code == 404
    for action in ("archive", "restore", "reset-password"):
        assert post(client, f"{url}{action}/", {}, owner).status_code == 404
    assert "prorab_ali" not in json.dumps(client.get("/api/team/", **owner).json())
    assert post(client, f"/api/team/{rival_member['id']}/unknown/", {}, rival_owner).status_code == 404
