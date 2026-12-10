"""18.5: a staff account must replace its temporary password before anything else; anyone may change their own."""
import pytest
from django.contrib.auth import get_user_model
from rest_framework_simplejwt.tokens import AccessToken

from accounts.serializers import RegistrationSerializer
from registration_payload import registration_data
from sites.models import ConstructionSite, add_member, reset_member_password

pytestmark = pytest.mark.django_db
User = get_user_model()
NEW = "Yangi#Parol2026"


@pytest.fixture(autouse=True)
def temp_media(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path


@pytest.fixture
def site():
    serializer = RegistrationSerializer(data=registration_data())
    assert serializer.is_valid(), serializer.errors
    admin = User.objects.create_superuser(username="boss", password="Str0ngPass!")
    return ConstructionSite.review(serializer.save().id, admin, approve=True)


@pytest.fixture
def new_foreman(site):
    member, password = add_member(site.company, {"username": "prorab", "full_name": "Ali Valiyev", "role": "foreman",
                                                 "sites": [site.pk]})
    return member, password


def login(client, username, password):
    return client.post("/api/auth/login/", {"username": username, "password": password}, content_type="application/json")


def change(client, headers, old, new=NEW, confirm=None):
    return client.post("/api/auth/password/", {"old_password": old, "new_password": new,
                                              "new_password_confirm": new if confirm is None else confirm},
                       content_type="application/json", **headers)


def bearer(access):
    return {"HTTP_AUTHORIZATION": f"Bearer {access}"}


def test_new_member_can_do_nothing_but_change_the_password(client, site, new_foreman):
    member, password = new_foreman
    tokens = login(client, "prorab", password).json()
    blocked = client.get(f"/api/sites/{site.pk}/floors/", **bearer(tokens["access"]))
    assert blocked.status_code == 403
    assert blocked.json() == {"detail": "Avval vaqtinchalik parolni o'zgartiring.", "code": "password_change_required"}
    me = client.get("/api/auth/me/", **bearer(tokens["access"])).json()
    assert me["must_change_credentials"] is True and me["team_role"] == "foreman"

    changed = change(client, bearer(tokens["access"]), password)
    assert changed.status_code == 200 and set(changed.json()) == {"access", "refresh"}
    fresh = bearer(changed.json()["access"])
    assert client.get(f"/api/sites/{site.pk}/floors/", **fresh).status_code == 200
    assert client.get("/api/auth/me/", **fresh).json()["must_change_credentials"] is False
    member.refresh_from_db()
    assert member.must_change_password is False


def test_after_the_change_only_the_new_password_and_new_tokens_work(client, site, new_foreman):
    _, password = new_foreman
    tokens = login(client, "prorab", password).json()
    new_tokens = change(client, bearer(tokens["access"]), password).json()
    refresh = lambda token: client.post("/api/auth/token/refresh/", {"refresh": token}, content_type="application/json")
    assert refresh(tokens["refresh"]).status_code == 401          # the session the owner could have opened ends
    assert refresh(new_tokens["refresh"]).status_code == 200
    assert login(client, "prorab", password).status_code == 401
    assert login(client, "prorab", NEW).status_code == 200


@pytest.mark.parametrize("old, new, confirm, field", [
    ("wrong-one", NEW, None, "old_password"),
    (None, NEW, "Boshqa#Parol2026", "new_password_confirm"),
    (None, None, None, "new_password"),            # the same as the current one
    (None, "12345678", None, "new_password"),      # Django's password rules
    (None, "prorab2026", None, "new_password"),    # too close to the login
])
def test_bad_changes_are_refused(client, new_foreman, old, new, confirm, field):
    _, password = new_foreman
    access = login(client, "prorab", password).json()["access"]
    response = change(client, bearer(access), old or password, new or password, confirm)
    assert response.status_code == 400 and field in response.json()


def test_owner_is_never_blocked_and_may_change_their_password(client, site):
    owner = bearer(AccessToken.for_user(site.company.user))
    assert client.get("/api/auth/me/", **owner).json()["must_change_credentials"] is False
    assert change(client, owner, "Qurilish#2026").status_code == 200
    assert login(client, "goldenhouse", NEW).status_code == 200


def test_reset_by_the_owner_blocks_again(client, site, new_foreman):
    member, password = new_foreman
    access = login(client, "prorab", password).json()["access"]
    access = change(client, bearer(access), password).json()["access"]
    _, temporary = reset_member_password(site.company, member.pk)
    access = login(client, "prorab", temporary).json()["access"]
    response = client.get(f"/api/sites/{site.pk}/floors/", **bearer(access))
    assert response.status_code == 403 and response.json()["code"] == "password_change_required"


def test_anonymous_cannot_change_a_password(client):
    assert change(client, {}, "x").status_code == 401


def test_guessing_the_current_password_is_throttled(client, new_foreman):
    _, password = new_foreman
    access = login(client, "prorab", password).json()["access"]
    codes = [change(client, bearer(access), f"guess-{i}").status_code for i in range(6)]
    assert codes == [400] * 5 + [429]
