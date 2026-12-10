"""Authentication: API defaults, JWT login/refresh/logout, roles, permissions, throttling."""
import base64
import json

import pytest
from rest_framework.response import Response
from rest_framework_simplejwt.tokens import AccessToken, RefreshToken
from rest_framework.test import APIRequestFactory
from rest_framework.views import APIView

from accounts.permissions import IsCompany, IsPlatformAdmin
from accounts.serializers import RegistrationSerializer
from registration_payload import registration_data
from sites.models import ConstructionSite


class ProtectedProbeView(APIView):
    """Test-only view with no permission settings of its own: shows what the project defaults are."""

    def get(self, request):
        return Response({"user": request.user.username})


# --- 4.1: defaults ----------------------------------------------------------------

def test_api_requires_authentication_by_default():
    request = APIRequestFactory().get("/probe/")
    response = ProtectedProbeView.as_view()(request)
    assert response.status_code == 401


def test_session_login_does_not_authenticate_api_requests(db, django_user_model):
    # Only JWT counts for the API; an admin-panel session cookie must not.
    user = django_user_model.objects.create_user(username="goldenhouse", password="Str0ngPass!")
    request = APIRequestFactory().get("/probe/")
    request.user = user
    request.session = {}
    response = ProtectedProbeView.as_view()(request)
    assert response.status_code == 401


@pytest.mark.django_db
def test_registration_stays_open(client, settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path
    assert client.post("/api/auth/register/", registration_data()).status_code == 201


# --- 4.2: login -------------------------------------------------------------------

LOGIN_URL = "/api/auth/login/"
PASSWORD = "Str0ngPass!"


@pytest.fixture
def company_user(db, django_user_model):
    return django_user_model.objects.create_user(username="goldenhouse", password=PASSWORD)


@pytest.fixture
def admin_user(db, django_user_model):
    return django_user_model.objects.create_superuser(username="platform_admin", password=PASSWORD)


def login(client, username, password):
    return client.post(LOGIN_URL, {"username": username, "password": password}, content_type="application/json")


@pytest.mark.parametrize("user_fixture, role", [("company_user", "company"), ("admin_user", "admin")])
def test_login_returns_tokens_and_role(client, request, user_fixture, role):
    user = request.getfixturevalue(user_fixture)
    response = login(client, user.username, PASSWORD)
    assert response.status_code == 200
    body = response.json()
    assert set(body) == {"access", "refresh", "role"}
    assert body["role"] == role


def test_role_inside_token_matches_response(client, company_user):
    body = login(client, "goldenhouse", PASSWORD).json()
    access = AccessToken(body["access"])
    assert access["role"] == body["role"] == "company"
    assert access["user_id"] == str(company_user.id)
    assert RefreshToken(body["refresh"])["role"] == "company"


def test_access_token_works_on_protected_api(client, company_user):
    access = login(client, "goldenhouse", PASSWORD).json()["access"]
    request = APIRequestFactory().get("/probe/", HTTP_AUTHORIZATION=f"Bearer {access}")
    response = ProtectedProbeView.as_view()(request)
    assert response.status_code == 200
    assert response.data == {"user": "goldenhouse"}


def test_wrong_unknown_and_inactive_all_get_same_401(client, company_user, django_user_model):
    django_user_model.objects.create_user(username="blocked", password=PASSWORD, is_active=False)
    responses = [
        login(client, "goldenhouse", "wrong-password"),
        login(client, "no_such_user", PASSWORD),
        login(client, "blocked", PASSWORD),
    ]
    assert [r.status_code for r in responses] == [401, 401, 401]
    assert len({r.content for r in responses}) == 1  # identical body: no hint which part was wrong
    assert responses[0].json() == {"detail": "Login yoki parol noto'g'ri."}


def test_password_is_never_echoed(client, company_user):
    response = login(client, "goldenhouse", PASSWORD)
    assert PASSWORD.encode() not in response.content


def test_missing_fields_return_400(client, db):
    response = client.post(LOGIN_URL, {}, content_type="application/json")
    assert response.status_code == 400
    assert {"username", "password"} <= set(response.json())


# --- 4.3: refresh with rotation ---------------------------------------------------

REFRESH_URL = "/api/auth/token/refresh/"


def refresh(client, token):
    return client.post(REFRESH_URL, {"refresh": token}, content_type="application/json")


def test_refresh_returns_new_access_and_new_refresh(client, company_user):
    old = login(client, "goldenhouse", PASSWORD).json()
    response = refresh(client, old["refresh"])
    assert response.status_code == 200
    body = response.json()
    assert set(body) == {"access", "refresh"}
    assert body["refresh"] != old["refresh"]
    assert AccessToken(body["access"])["user_id"] == str(company_user.id)


def test_role_survives_refresh(client, company_user):
    old = login(client, "goldenhouse", PASSWORD).json()
    body = refresh(client, old["refresh"]).json()
    assert AccessToken(body["access"])["role"] == "company"
    assert RefreshToken(body["refresh"])["role"] == "company"


def test_used_refresh_token_cannot_be_reused(client, company_user):
    old_refresh = login(client, "goldenhouse", PASSWORD).json()["refresh"]
    assert refresh(client, old_refresh).status_code == 200
    second = refresh(client, old_refresh)
    assert second.status_code == 401


def test_rotated_refresh_token_keeps_working(client, company_user):
    token = login(client, "goldenhouse", PASSWORD).json()["refresh"]
    for _ in range(3):
        response = refresh(client, token)
        assert response.status_code == 200
        token = response.json()["refresh"]


@pytest.mark.parametrize("bad", ["not-a-token", "eyJhbGciOiJIUzI1NiJ9.e30.invalidsignature"])
def test_garbage_refresh_token_returns_401(client, db, bad):
    assert refresh(client, bad).status_code == 401


def test_access_token_cannot_be_used_as_refresh(client, company_user):
    access = login(client, "goldenhouse", PASSWORD).json()["access"]
    assert refresh(client, access).status_code == 401


def test_tampered_role_in_token_is_rejected(client, company_user):
    """Changing "company" to "admin" inside the token breaks the signature."""
    access = login(client, "goldenhouse", PASSWORD).json()["access"]
    header, payload, signature = access.split(".")
    claims = json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))
    claims["role"] = "admin"
    forged_payload = base64.urlsafe_b64encode(json.dumps(claims).encode()).rstrip(b"=").decode()
    forged = f"{header}.{forged_payload}.{signature}"
    request = APIRequestFactory().get("/probe/", HTTP_AUTHORIZATION=f"Bearer {forged}")
    assert ProtectedProbeView.as_view()(request).status_code == 401


# --- 4.4: logout ------------------------------------------------------------------

LOGOUT_URL = "/api/auth/logout/"


def logout(client, token):
    return client.post(LOGOUT_URL, {"refresh": token}, content_type="application/json")


def test_logout_succeeds(client, company_user):
    token = login(client, "goldenhouse", PASSWORD).json()["refresh"]
    assert logout(client, token).status_code == 200


def test_refresh_token_is_dead_after_logout(client, company_user):
    token = login(client, "goldenhouse", PASSWORD).json()["refresh"]
    logout(client, token)
    assert refresh(client, token).status_code == 401


def test_logging_out_twice_returns_401(client, company_user):
    token = login(client, "goldenhouse", PASSWORD).json()["refresh"]
    logout(client, token)
    assert logout(client, token).status_code == 401


def test_logout_with_garbage_token_returns_401(client, db):
    assert logout(client, "not-a-token").status_code == 401


def test_other_device_session_survives_logout(client, company_user):
    phone = login(client, "goldenhouse", PASSWORD).json()["refresh"]
    laptop = login(client, "goldenhouse", PASSWORD).json()["refresh"]
    logout(client, phone)
    assert refresh(client, laptop).status_code == 200


def test_access_token_still_works_until_expiry_after_logout(client, company_user):
    """Documented JWT limitation: logout cannot recall an access token; it expires within 15 minutes."""
    body = login(client, "goldenhouse", PASSWORD).json()
    logout(client, body["refresh"])
    request = APIRequestFactory().get("/probe/", HTTP_AUTHORIZATION=f"Bearer {body['access']}")
    assert ProtectedProbeView.as_view()(request).status_code == 200


# --- 4.5: /me ---------------------------------------------------------------------


ME_URL = "/api/auth/me/"
COMPANY_PASSWORD = "Qurilish#2026"  # password used in registration_payload


@pytest.fixture
def two_companies(db, settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path
    for overrides in ({}, {"username": "rival", "company_name": "Rival Build", "company_tin": "111222333",
                           "site_name": "Rival Tower", "site_permit_number": "RX-2026-000999"}):
        serializer = RegistrationSerializer(data=registration_data(**overrides))
        assert serializer.is_valid(), serializer.errors
        serializer.save()


def me(client, username, password):
    access = login(client, username, password).json()["access"]
    return client.get(ME_URL, HTTP_AUTHORIZATION=f"Bearer {access}")


def test_me_requires_token(client, db):
    assert client.get(ME_URL).status_code == 401


def test_company_sees_own_company_and_pending_site(client, two_companies):
    response = me(client, "goldenhouse", COMPANY_PASSWORD)
    assert response.status_code == 200
    body = response.json()
    assert body["username"] == "goldenhouse"
    assert body["role"] == "company"
    assert body["company"] == {"name": "Golden House", "tin": "305123456"}
    assert [(s["name"], s["status"]) for s in body["sites"]] == [("Yunusobod Siti — Blok A", "pending")]


def test_company_never_sees_other_companies_sites(client, two_companies):
    body = me(client, "goldenhouse", COMPANY_PASSWORD).json()
    assert "Rival" not in json.dumps(body)


def test_rejected_site_shows_reason(client, two_companies, admin_user):
    site_id = ConstructionSite.objects.get(company__tin="305123456").id
    ConstructionSite.review(site_id, admin_user, approve=False, reason="Ruxsatnoma raqami reyestrda topilmadi.")
    site = me(client, "goldenhouse", COMPANY_PASSWORD).json()["sites"][0]
    assert site["status"] == "rejected"
    assert site["rejection_reason"] == "Ruxsatnoma raqami reyestrda topilmadi."


def test_admin_has_no_company(client, admin_user):
    body = me(client, "platform_admin", PASSWORD).json()
    assert body == {"username": "platform_admin", "role": "admin", "team_role": None, "must_change_credentials": False, "company": None, "sites": []}


def test_me_hides_sensitive_data(client, two_companies):
    raw = me(client, "goldenhouse", COMPANY_PASSWORD).content.decode()
    for secret in ("Qurilish#2026", "documents/", "+998901234567", "4500000", "password"):
        assert secret not in raw


# --- 4.6: role permissions --------------------------------------------------------

class AdminOnlyProbeView(APIView):
    permission_classes = [IsPlatformAdmin]

    def get(self, request):
        return Response({"ok": True})


class CompanyOnlyProbeView(APIView):
    permission_classes = [IsCompany]

    def get(self, request):
        return Response({"ok": True})


def call_probe(view_class, access=None):
    headers = {"HTTP_AUTHORIZATION": f"Bearer {access}"} if access else {}
    return view_class.as_view()(APIRequestFactory().get("/probe/", **headers))


def access_for(client, username, password):
    return login(client, username, password).json()["access"]


def test_admin_passes_admin_permission(client, admin_user):
    assert call_probe(AdminOnlyProbeView, access_for(client, "platform_admin", PASSWORD)).status_code == 200


def test_admin_is_blocked_from_company_endpoints(client, admin_user):
    assert call_probe(CompanyOnlyProbeView, access_for(client, "platform_admin", PASSWORD)).status_code == 403


def test_company_passes_company_permission(client, two_companies):
    assert call_probe(CompanyOnlyProbeView, access_for(client, "goldenhouse", COMPANY_PASSWORD)).status_code == 200


def test_company_is_blocked_from_admin_endpoints(client, two_companies):
    response = call_probe(AdminOnlyProbeView, access_for(client, "goldenhouse", COMPANY_PASSWORD))
    assert response.status_code == 403
    assert str(response.data["detail"]) == "Bu amal faqat platforma administratori uchun."


def test_company_role_without_profile_is_blocked_everywhere(client, company_user):
    access = access_for(client, "goldenhouse", PASSWORD)  # company_user has no Company row
    assert call_probe(CompanyOnlyProbeView, access).status_code == 403
    assert call_probe(AdminOnlyProbeView, access).status_code == 403


def test_staff_flag_alone_does_not_make_platform_admin(client, django_user_model, db):
    django_user_model.objects.create_user(username="staffer", password=PASSWORD, is_staff=True)  # role=company
    assert call_probe(AdminOnlyProbeView, access_for(client, "staffer", PASSWORD)).status_code == 403


@pytest.mark.parametrize("view_class", [AdminOnlyProbeView, CompanyOnlyProbeView])
def test_no_token_gets_401(db, view_class):
    assert call_probe(view_class).status_code == 401


def test_deactivated_admin_loses_access_with_old_token(client, admin_user):
    access = access_for(client, "platform_admin", PASSWORD)
    admin_user.is_active = False
    admin_user.save()
    assert call_probe(AdminOnlyProbeView, access).status_code in (401, 403)


# --- 4.7: throttling ----------------------------------------------------------------

def test_sixth_login_attempt_within_a_minute_is_throttled(client, company_user):
    codes = [login(client, "goldenhouse", "wrong-password").status_code for _ in range(6)]
    assert codes == [401] * 5 + [429]


def test_throttle_blocks_even_the_correct_password(client, company_user):
    for _ in range(5):
        login(client, "goldenhouse", "wrong-password")
    assert login(client, "goldenhouse", PASSWORD).status_code == 429


def test_login_counter_is_per_ip(client, company_user):
    for _ in range(5):
        login(client, "goldenhouse", "wrong-password")
    other_ip = client.post(LOGIN_URL, {"username": "goldenhouse", "password": PASSWORD},
                           content_type="application/json", REMOTE_ADDR="10.0.0.2")
    assert other_ip.status_code == 200


def test_eleventh_registration_within_an_hour_is_throttled(client, settings, tmp_path, db):
    settings.MEDIA_ROOT = tmp_path
    codes = [client.post("/api/auth/register/", {}).status_code for _ in range(11)]
    assert codes == [400] * 10 + [429]


def test_throttle_does_not_affect_refresh_or_me(client, company_user):
    tokens = login(client, "goldenhouse", PASSWORD).json()
    for _ in range(4):
        login(client, "goldenhouse", PASSWORD)
    assert login(client, "goldenhouse", PASSWORD).status_code == 429
    assert client.get(ME_URL, HTTP_AUTHORIZATION=f"Bearer {tokens['access']}").status_code == 200
    assert refresh(client, tokens["refresh"]).status_code == 200
