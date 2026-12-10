"""18.1: CompanyMember model (a company's staff account) and its database rules."""
import pytest
from django.conf import settings as django_settings
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError, connection, transaction
from django.db.migrations.executor import MigrationExecutor

from accounts.serializers import RegistrationSerializer
from registration_payload import registration_data
from sites.models import CompanyMember

pytestmark = pytest.mark.django_db
ADMIN = "/" + django_settings.ADMIN_URL
User = get_user_model()


@pytest.fixture(autouse=True)
def temp_media(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path


def register(**fields):
    serializer = RegistrationSerializer(data=registration_data(**fields))
    assert serializer.is_valid(), serializer.errors
    return serializer.save()


@pytest.fixture
def company():
    return register().company


@pytest.fixture
def other_company():
    return register(username="other", company_tin="111222333", site_permit_number="RX-OTHER-1").company


def staff_user(username="prorab1"):
    return User.objects.create_user(username=username, password="Qurilish#2026")


def test_new_member_defaults(company):
    member = CompanyMember.objects.create(full_name="Ali Valiyev", user=staff_user(), company=company, role="foreman")
    assert member.must_change_password is True
    assert list(member.sites.all()) == []
    assert member.user.role == User.Role.COMPANY
    assert company.members.get() == member
    assert member.user.membership == member


def test_foreman_is_assigned_to_sites(company):
    site = company.sites.get()
    member = CompanyMember.objects.create(full_name="Ali Valiyev", user=staff_user(), company=company, role="foreman")
    member.sites.add(site)
    assert list(site.foremen.all()) == [member]


def test_unknown_role_is_refused_by_the_database(company):
    with pytest.raises(IntegrityError), transaction.atomic():
        CompanyMember.objects.create(full_name="Ali Valiyev", user=staff_user(), company=company, role="director")


def test_blank_name_is_refused_by_the_database(company):
    with pytest.raises(IntegrityError), transaction.atomic():
        CompanyMember.objects.create(user=staff_user(), company=company, role="foreman", full_name="   ")


def test_role_is_checked_by_full_clean(company):
    with pytest.raises(ValidationError) as error:
        CompanyMember(user=staff_user(), company=company, full_name="Ali Valiyev", role="owner").full_clean()
    assert "role" in error.value.message_dict


def test_a_user_belongs_to_one_company_only(company, other_company):
    user = staff_user()
    CompanyMember.objects.create(full_name="Ali Valiyev", user=user, company=company, role="foreman")
    with pytest.raises(IntegrityError), transaction.atomic():
        CompanyMember.objects.create(full_name="Ali Valiyev", user=user, company=other_company, role="accountant")


def test_members_are_deleted_with_the_company(company):
    CompanyMember.objects.create(full_name="Ali Valiyev", user=staff_user(), company=company, role="accountant")
    company.user.delete()                          # deleting the owner's account deletes the company
    assert not CompanyMember.objects.exists()


def test_deleting_a_site_only_removes_the_assignment(company):
    site = company.sites.get()
    member = CompanyMember.objects.create(full_name="Ali Valiyev", user=staff_user(), company=company, role="foreman")
    member.sites.add(site)
    site.delete()
    member.refresh_from_db()
    assert list(member.sites.all()) == []


def test_member_is_deleted_with_its_user(company):
    member = CompanyMember.objects.create(full_name="Ali Valiyev", user=staff_user(), company=company, role="foreman")
    member.user.delete()
    assert not CompanyMember.objects.exists()
    assert company.user.pk                          # the owner stays


def test_admin_panel_is_read_only(admin_client, company):
    member = CompanyMember.objects.create(full_name="Ali Valiyev", user=staff_user(), company=company, role="foreman")
    assert admin_client.get(f"{ADMIN}sites/companymember/").status_code == 200
    assert admin_client.get(f"{ADMIN}sites/companymember/add/").status_code == 403
    page = admin_client.get(f"{ADMIN}sites/companymember/{member.id}/change/")
    assert page.status_code == 200 and b'name="_save"' not in page.content
    assert admin_client.post(f"{ADMIN}sites/companymember/{member.id}/delete/", {"post": "yes"}).status_code == 403


@pytest.mark.django_db(transaction=True)   # migrations change the schema: they cannot run inside a test transaction
def test_migration_goes_back_and_forward():
    executor = MigrationExecutor(connection)
    try:
        executor.migrate([("sites", "0006_site_change")])
        assert "sites_companymember" not in connection.introspection.table_names()
    finally:
        executor = MigrationExecutor(connection)
        executor.migrate(executor.loader.graph.leaf_nodes())
    assert "sites_companymember" in connection.introspection.table_names()
