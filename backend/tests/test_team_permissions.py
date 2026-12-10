"""18.3: what the owner, a foreman and an accountant may do — every company API, checked on the server."""
import pytest
from django.contrib.auth import get_user_model
from django.urls import get_resolver
from rest_framework_simplejwt.tokens import AccessToken

from accounts.serializers import RegistrationSerializer
from registration_payload import registration_data
from sites.application import NewSiteSerializer
from sites.models import CompanyMember, ConstructionSite
from sites.permissions import NOT_COMPANY, ROLE_FORBIDDEN, CompanyRole

pytestmark = pytest.mark.django_db
User = get_user_model()
NONE = 999999          # an id that does not exist: an allowed call ends in 404/400 and changes nothing
O, F, A = "owner", "foreman", "accountant"
EVERYONE, SITE_STAFF, OFFICE, OWNER = {O, F, A}, {O, F}, {O, A}, {O}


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
def second_site(site, admin_user):
    """Another approved site of the same company, not assigned to the foreman."""
    data = {k: v for k, v in registration_data().items() if k.startswith("site_")}
    data |= {"site_name": "Blok B", "site_permit_number": "RX-2026-000999", "site_cadastral_number": "10:01:05:01:02:0999"}
    serializer = NewSiteSerializer(data=data)
    assert serializer.is_valid(), serializer.errors
    return ConstructionSite.review(serializer.save(company=site.company).id, admin_user, approve=True)


@pytest.fixture
def rival_site(admin_user):
    return ConstructionSite.review(register(username="rival", company_tin="111222333",
                                            site_permit_number="RX-RIVAL-1").id, admin_user, approve=True)


def member(site, role, username, sites=()):
    user = User.objects.create_user(username=username, password="Qurilish#2026")
    m = CompanyMember.objects.create(user=user, company=site.company, role=role, full_name=username.title(),
                                     must_change_password=False)
    m.sites.set(sites)
    return user


@pytest.fixture
def users(site):
    return {O: site.company.user, F: member(site, F, "prorab", [site]), A: member(site, A, "hisobchi")}


def bearer(user) -> dict:
    return {"HTTP_AUTHORIZATION": f"Bearer {AccessToken.for_user(user)}"}


def call(client, method, url, user):
    return getattr(client, method.lower())(url, {}, content_type="application/json", **bearer(user))


def routes(site):
    s = f"/api/sites/{site.pk}"
    return [
        ("GET", f"{s}/floors/", EVERYONE), ("PATCH", f"{s}/floors/1/", SITE_STAFF),
        ("POST", f"{s}/floors/{NONE}/start/", SITE_STAFF),
        ("GET", f"{s}/attendance/", EVERYONE), ("PUT", f"{s}/attendance/", SITE_STAFF),
        ("GET", f"{s}/attendance/week/", EVERYONE),
        ("GET", f"{s}/materials/", EVERYONE), ("POST", f"{s}/materials/", SITE_STAFF),
        ("PATCH", f"{s}/materials/{NONE}/", SITE_STAFF), ("DELETE", f"{s}/materials/{NONE}/", SITE_STAFF),
        ("GET", f"{s}/materials/{NONE}/movements/", EVERYONE), ("POST", f"{s}/materials/{NONE}/movements/", SITE_STAFF),
        ("DELETE", f"{s}/movements/{NONE}/", SITE_STAFF),
        ("POST", f"{s}/materials/{NONE}/orders/", OFFICE), ("GET", f"{s}/orders/", EVERYONE),
        ("POST", f"{s}/orders/{NONE}/receive/", EVERYONE), ("POST", f"{s}/orders/{NONE}/cancel/", OFFICE),
        ("GET", f"{s}/overview/", OFFICE), ("GET", f"{s}/cost-rates/", OFFICE), ("PUT", f"{s}/cost-rates/", OFFICE),
        ("GET", f"{s}/bim/", EVERYONE), ("PUT", f"{s}/bim/", OWNER), ("GET", f"{s}/bim/file/", EVERYONE),
        ("GET", f"{s}/bim/elements/", EVERYONE), ("GET", f"{s}/bim/elements/NOPE/", EVERYONE),
        ("POST", f"{s}/bim/inspections/", SITE_STAFF), ("GET", f"{s}/bim/evidence/{NONE}/", EVERYONE),
        ("GET", f"{s}/bim/versions/", EVERYONE), ("GET", f"{s}/bim/versions/{NONE}/file/", EVERYONE),
        ("POST", f"{s}/bim/versions/{NONE}/restore/", OWNER), ("GET", f"{s}/bim/compare/", EVERYONE),
        ("GET", f"{s}/budget/", OFFICE), ("GET", f"{s}/expenses/", OFFICE), ("POST", f"{s}/expenses/", OFFICE),
        ("DELETE", f"{s}/expenses/{NONE}/", OFFICE),
        ("GET", "/api/workers/", EVERYONE), ("POST", "/api/workers/", OFFICE),
        ("PATCH", f"/api/workers/{NONE}/", OFFICE), ("POST", f"/api/workers/{NONE}/archive/", OFFICE),
        ("GET", f"/api/workers/{NONE}/salary/", OFFICE), ("PUT", f"/api/workers/{NONE}/salary/", OFFICE),
        ("GET", "/api/payroll/2026-12/", OFFICE), ("PUT", "/api/payroll/2026-12/", OFFICE),
        ("POST", "/api/payroll/2099-01/close/", OFFICE),
        ("GET", f"/api/payroll/lines/{NONE}/payments/", OFFICE), ("POST", f"/api/payroll/lines/{NONE}/payments/", OFFICE),
        ("GET", "/api/rates/2026-12/", OFFICE), ("PUT", "/api/rates/2026-12/", OFFICE),
        ("GET", "/api/suppliers/", OFFICE), ("POST", "/api/suppliers/", OFFICE),
        ("PATCH", f"/api/suppliers/{NONE}/", OFFICE), ("POST", f"/api/suppliers/{NONE}/archive/", OFFICE),
        ("POST", "/api/sites/", OWNER),
        ("GET", f"{s}/application/", OWNER), ("PUT", f"{s}/application/", OWNER),
        ("GET", f"{s}/details/", OFFICE), ("PATCH", f"{s}/details/", OWNER), ("GET", f"{s}/changes/", OFFICE),
        ("GET", "/api/activity/", EVERYONE),
        ("GET", "/api/team/", OWNER), ("POST", "/api/team/", OWNER), ("PATCH", f"/api/team/{NONE}/", OWNER),
        ("POST", f"/api/team/{NONE}/archive/", OWNER), ("POST", f"/api/team/{NONE}/reset-password/", OWNER),
    ]


def test_every_role_gets_exactly_what_the_table_allows(client, site, users):
    wrong = []
    for method, url, allowed in routes(site):
        for role, user in users.items():
            response = call(client, method, url, user)
            if role in allowed and response.status_code == 403:
                wrong.append(f"{role} {method} {url}: 403, expected allowed")
            elif role not in allowed and (response.status_code != 403 or response.json()["detail"] != ROLE_FORBIDDEN):
                wrong.append(f"{role} {method} {url}: {response.status_code}, expected 403")
    assert wrong == []


def test_every_company_api_view_checks_the_role():
    """A view guarded only by IsCompany (or nothing) would let staff do everything; all must use CompanyRole."""
    unchecked = []

    def walk(patterns, prefix=""):
        for p in patterns:
            if hasattr(p, "url_patterns"):
                walk(p.url_patterns, prefix + str(p.pattern))
                continue
            view = getattr(p.callback, "view_class", None)
            route = prefix + str(p.pattern)
            if view is None or not route.startswith("api/") or route.startswith(("api/auth/", "api/admin/")):
                continue
            if not any(issubclass(c, CompanyRole) for c in view.permission_classes):
                unchecked.append(route)

    walk(get_resolver().url_patterns)
    assert unchecked == []


def test_foreman_cannot_open_a_site_not_assigned_to_them(client, site, second_site, users):
    for url in (f"/api/sites/{second_site.pk}/floors/", f"/api/sites/{second_site.pk}/bim/",
                f"/api/sites/{second_site.pk}/attendance/"):
        assert call(client, "GET", url, users[F]).status_code == 404
        assert call(client, "GET", url, users[A]).status_code == 200
        assert call(client, "GET", url, users[O]).status_code == 200


def test_staff_never_see_another_companys_site(client, site, rival_site, users):
    for role in (F, A):
        assert call(client, "GET", f"/api/sites/{rival_site.pk}/floors/", users[role]).status_code == 404


def test_me_shows_the_team_role_and_only_the_sites_one_may_open(client, site, second_site, users):
    me = {role: client.get("/api/auth/me/", **bearer(user)).json() for role, user in users.items()}
    assert [m["team_role"] for m in me.values()] == [O, F, A]
    assert all(m["company"]["name"] == "Golden House" for m in me.values())
    names = {role: sorted(s["name"] for s in m["sites"]) for role, m in me.items()}
    assert names == {O: ["Blok B", "Yunusobod Siti — Blok A"], F: ["Yunusobod Siti — Blok A"],
                     A: ["Blok B", "Yunusobod Siti — Blok A"]}


def test_admin_me_has_no_team_role(client, admin_user):
    me = client.get("/api/auth/me/", **bearer(admin_user)).json()
    assert me["team_role"] is None and me["company"] is None and me["sites"] == []


def test_a_deactivated_member_is_locked_out_at_once(client, site, users):
    headers = bearer(users[F])                         # a token issued before the deactivation
    users[F].is_active = False
    users[F].save()
    assert client.get(f"/api/sites/{site.pk}/floors/", **headers).status_code == 401


def test_an_account_that_is_neither_owner_nor_member_is_refused(client, site, admin_user):
    stray = User.objects.create_user(username="stray", password="Qurilish#2026")   # company role, no company
    response = client.get(f"/api/sites/{site.pk}/floors/", **bearer(stray))
    assert response.status_code == 403 and response.json()["detail"] == NOT_COMPANY
    response = client.get(f"/api/sites/{site.pk}/floors/", **bearer(admin_user))
    assert response.status_code == 403 and response.json()["detail"] == NOT_COMPANY


def test_foreman_can_do_the_site_work(client, site, users):
    s = f"/api/sites/{site.pk}"
    created = client.post(f"{s}/materials/", {"name": "Qum", "unit": "m3"}, content_type="application/json",
                          **bearer(users[F]))
    assert created.status_code == 201
    receipt = client.post(f"{s}/materials/{created.json()['id']}/movements/",
                          {"kind": "receipt", "quantity": 5, "price_usd": 12}, content_type="application/json",
                          **bearer(users[F]))
    assert receipt.status_code == 201
