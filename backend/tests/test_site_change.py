"""13.2: the edit history of approved sites (SiteChange) — shape rules, database constraints, ownership, admin panel."""
from datetime import timedelta

import pytest
from django.contrib.admin.sites import site as admin_site
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError, connection, transaction
from django.db.migrations.executor import MigrationExecutor
from django.db.models import ProtectedError
from django.test import RequestFactory
from django.utils import timezone

from accounts.serializers import RegistrationSerializer
from registration_payload import registration_data
from sites.models import EDITABLE_FIELDS, ConstructionSite, SiteChange

pytestmark = pytest.mark.django_db
REASON = "Investor qo'shimcha mablag' ajratdi"
BUDGET = {"budget_usd": ["4500000.00", "5000000.00"]}


@pytest.fixture(autouse=True)
def temp_media(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path


@pytest.fixture
def site():
    serializer = RegistrationSerializer(data=registration_data())
    assert serializer.is_valid(), serializer.errors
    admin = get_user_model().objects.create_superuser(username="boss", password="Str0ngPass!")
    return ConstructionSite.review(serializer.save().id, admin, approve=True)


@pytest.fixture
def owner(site):
    return site.company.user


def change(site, user, changes=None, reason=REASON, **extra):
    return SiteChange(site=site, changed_by=user, changes=BUDGET if changes is None else changes, reason=reason, **extra)


def test_a_valid_change_is_saved_as_it_was_given(site, owner):
    row = change(site, owner, {**BUDGET, "floors": [12, 14]})
    row.full_clean()
    row.save()
    row.refresh_from_db()
    assert row.changes == {"budget_usd": ["4500000.00", "5000000.00"], "floors": [12, 14]}
    assert (row.reason, row.changed_by, row.site) == (REASON, owner, site)
    assert abs(row.changed_at - timezone.now()) < timedelta(seconds=5)


def test_the_editable_fields_are_the_work_fields_only():
    assert set(EDITABLE_FIELDS) == {"name", "budget_usd", "deadline", "start_date", "floors", "total_area_m2"}
    for checked_by_admin in ("permit_number", "cadastral_number", "address", "latitude", "site_type", "region"):
        assert checked_by_admin not in EDITABLE_FIELDS


@pytest.mark.parametrize("changes", [
    {"permit_number": ["RX-1", "RX-2"]},            # checked by the admin: not editable
    {"budget_usd": "5000000.00"},                    # not [old, new]
    {"budget_usd": ["4500000.00"]},
    {"budget_usd": ["4500000.00", "4500000.00"]},    # nothing changed
    {},
    [],
])
def test_clean_refuses_a_wrong_change(site, owner, changes):
    with pytest.raises(ValidationError) as caught:
        change(site, owner, changes).full_clean()
    assert "changes" in caught.value.message_dict


@pytest.mark.parametrize("reason", ["", "   ", "abc", "abcd", "  ab  "])
def test_clean_wants_a_reason_of_at_least_5_characters(site, owner, reason):
    with pytest.raises(ValidationError) as caught:
        change(site, owner, reason=reason).full_clean()
    assert "reason" in caught.value.message_dict


def test_a_reason_of_exactly_5_characters_is_enough(site, owner):
    change(site, owner, reason="  12345 ").full_clean()


def test_the_database_refuses_an_empty_change(site, owner):
    with pytest.raises(IntegrityError, match="site_change_not_empty"), transaction.atomic():
        change(site, owner, {}).save()


@pytest.mark.parametrize("reason", ["", "  \n\t "])
def test_the_database_refuses_a_blank_reason(site, owner, reason):
    with pytest.raises(IntegrityError, match="site_change_has_reason"), transaction.atomic():
        change(site, owner, reason=reason).save()


def test_history_is_oldest_first(site, owner):
    now = timezone.now()
    later = change(site, owner, {"floors": [12, 14]}, changed_at=now)
    earlier = change(site, owner, changed_at=now - timedelta(days=1))
    later.save(), earlier.save()
    assert list(site.changes.all()) == [earlier, later]


def test_whoever_changed_a_site_cannot_be_deleted(site):
    author = get_user_model().objects.create_user(username="editor", password="Str0ngPass!")   # owns nothing else
    change(site, author).save()
    with pytest.raises(ProtectedError):
        author.delete()   # deactivate instead, so the history keeps its author
    assert SiteChange.objects.filter(changed_by=author).exists()


def test_history_goes_with_the_site(site, owner):
    other = get_user_model().objects.create_user(username="worker", password="Str0ngPass!")
    change(site, other).save()
    site.delete()
    assert not SiteChange.objects.exists()


def test_admin_sees_the_history_but_cannot_change_it(site, owner):
    change(site, owner).save()
    request = RequestFactory().get("/admin/")
    request.user = get_user_model().objects.get(username="boss")
    model_admin = admin_site._registry[SiteChange]
    entry = SiteChange.objects.get()
    assert model_admin.has_view_permission(request)
    assert not (model_admin.has_add_permission(request) or model_admin.has_change_permission(request, entry)
                or model_admin.has_delete_permission(request, entry))


def change_table_exists() -> bool:
    with connection.cursor() as cursor:
        return "sites_sitechange" in connection.introspection.table_names(cursor)


@pytest.mark.django_db(transaction=True)
def test_migration_goes_back_and_forth_and_keeps_the_sites(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path
    serializer = RegistrationSerializer(data=registration_data())
    assert serializer.is_valid(), serializer.errors
    serializer.save()
    executor = MigrationExecutor(connection)
    try:
        executor.migrate([("sites", "0005_site_review")])
        assert not change_table_exists() and ConstructionSite.objects.count() == 1
        executor = MigrationExecutor(connection)
        executor.migrate([("sites", "0006_site_change")])
        assert change_table_exists() and not SiteChange.objects.exists()
    finally:
        executor = MigrationExecutor(connection)
        executor.migrate(executor.loader.graph.leaf_nodes())
    assert change_table_exists()
