"""User model: roles, password hashing, uniqueness, admin panel."""
import pytest
from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.conf import settings as django_settings

ADMIN = "/" + django_settings.ADMIN_URL   # DJANGO_ADMIN_URL (14.3)

User = get_user_model()


@pytest.mark.django_db
def test_user_is_saved_to_database():
    User.objects.create_user(username="goldenhouse", password="Str0ngPass!")
    assert User.objects.filter(username="goldenhouse").exists()


@pytest.mark.django_db
@pytest.mark.real_password_hasher
def test_password_is_hashed_not_plain_text():
    user = User.objects.create_user(username="goldenhouse", password="Str0ngPass!")
    user.refresh_from_db()
    assert user.password != "Str0ngPass!"
    assert user.password.startswith("pbkdf2_sha256$")
    assert user.check_password("Str0ngPass!")
    assert not user.check_password("wrong-pass")


@pytest.mark.django_db
def test_new_user_defaults_to_company_role():
    user = User.objects.create_user(username="goldenhouse", password="Str0ngPass!")
    assert user.role == User.Role.COMPANY
    assert not user.is_platform_admin


@pytest.mark.django_db
def test_superuser_gets_admin_role():
    admin = User.objects.create_superuser(username="platform_admin", password="Str0ngPass!")
    assert admin.role == User.Role.ADMIN
    assert admin.is_platform_admin
    assert admin.is_staff and admin.is_superuser


@pytest.mark.django_db
def test_duplicate_username_is_rejected():
    User.objects.create_user(username="goldenhouse", password="Str0ngPass!")
    with pytest.raises(IntegrityError), transaction.atomic():
        User.objects.create_user(username="goldenhouse", password="Other0Pass!")


@pytest.mark.django_db
def test_invalid_role_is_rejected_by_database():
    # Bypasses model validation on purpose: the PostgreSQL CHECK constraint must still block it.
    with pytest.raises(IntegrityError), transaction.atomic():
        User.objects.create_user(username="boss", password="Str0ngPass!", role="boss")


@pytest.mark.django_db
def test_admin_panel_lists_users_with_role(client):
    admin = User.objects.create_superuser(username="platform_admin", password="Str0ngPass!")
    User.objects.create_user(username="goldenhouse", password="Str0ngPass!")
    client.force_login(admin)
    response = client.get(f"{ADMIN}accounts/user/")
    assert response.status_code == 200
    assert b"goldenhouse" in response.content
    assert b"Qurilish kompaniyasi" in response.content
