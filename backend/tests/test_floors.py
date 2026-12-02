"""7A.1: the Floor model and its database rules. 7A.2: floors created on approval + data migration."""
import importlib
from unittest import mock

import pytest
from django.apps import apps as django_apps
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from accounts.serializers import RegistrationSerializer
from management.models import Floor
from registration_payload import registration_data
from sites.models import ConstructionSite

pytestmark = pytest.mark.django_db
NOW = timezone.now()


@pytest.fixture(autouse=True)
def temp_media(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path


@pytest.fixture
def site():
    serializer = RegistrationSerializer(data=registration_data())
    assert serializer.is_valid(), serializer.errors
    return serializer.save()


def rejected_by_db(**fields):
    """True if PostgreSQL refuses the row (model validation is bypassed on purpose)."""
    try:
        with transaction.atomic():
            Floor.objects.create(**fields)
    except IntegrityError:
        return True
    return False


# --- valid shapes are accepted ------------------------------------------------------

@pytest.mark.parametrize("fields", [
    {"status": "plan"},
    {"status": "active", "progress": 40, "started_at": NOW},
    {"status": "stopped", "progress": 40, "started_at": NOW, "stop_reason": "Armatura sifatsiz."},
    {"status": "done", "progress": 100, "started_at": NOW, "accepted_at": NOW},
])
def test_each_status_with_its_shape_is_saved(site, fields):
    floor = Floor.objects.create(site=site, number=1, **fields)
    floor.full_clean()
    assert Floor.objects.get(pk=floor.pk).status == fields["status"]


def test_new_floor_defaults_to_plan_with_zero_progress(site):
    floor = Floor.objects.create(site=site, number=1)
    assert (floor.status, floor.progress, floor.started_at, floor.accepted_at) == ("plan", 0, None, None)


def test_floors_are_reachable_from_the_site_in_order(site):
    for n in (3, 1, 2):
        Floor.objects.create(site=site, number=n)
    assert list(site.floor_set.values_list("number", flat=True)) == [1, 2, 3]
    assert site.floors == 12   # the original field (number of floors) is untouched


def test_deleting_the_site_deletes_its_floors(site):
    Floor.objects.create(site=site, number=1)
    site.delete()
    assert Floor.objects.count() == 0


# --- database rules ----------------------------------------------------------------

def test_same_number_twice_on_one_site_is_rejected(site):
    Floor.objects.create(site=site, number=1)
    assert rejected_by_db(site=site, number=1)


@pytest.mark.parametrize("number", [0, 201])
def test_number_outside_1_200_is_rejected(site, number):
    assert rejected_by_db(site=site, number=number)


def test_progress_above_100_is_rejected(site):
    assert rejected_by_db(site=site, number=1, status="active", progress=101, started_at=NOW)


def test_unknown_status_is_rejected(site):
    assert rejected_by_db(site=site, number=1, status="paused", started_at=NOW)


@pytest.mark.parametrize("fields", [
    {"status": "plan", "progress": 10},                                   # planned floor has no progress
    {"status": "plan", "started_at": NOW},                                # ...and has not started
    {"status": "active", "progress": 10},                                 # active without a start time
    {"status": "done", "progress": 90, "started_at": NOW, "accepted_at": NOW},   # accepted below 100 %
    {"status": "done", "progress": 100, "started_at": NOW},               # accepted without a date
    {"status": "active", "progress": 50, "started_at": NOW, "accepted_at": NOW},  # accepted date on active
    {"status": "stopped", "progress": 50, "started_at": NOW},             # stopped without a reason
    {"status": "active", "progress": 50, "started_at": NOW, "stop_reason": "eski sabab"},  # leftover reason
])
def test_inconsistent_status_shapes_are_rejected(site, fields):
    assert rejected_by_db(site=site, number=1, **fields)


# --- model validation (the friendly message before the database) --------------------

def test_stopped_with_blank_reason_has_uzbek_message(site):
    floor = Floor(site=site, number=1, status="stopped", progress=10, started_at=NOW, stop_reason="   ")
    with pytest.raises(ValidationError) as exc:
        floor.full_clean()
    assert exc.value.message_dict["stop_reason"] == ["To'xtatish sababini yozing."]


def test_progress_validator_has_uzbek_message(site):
    floor = Floor(site=site, number=1, status="active", progress=150, started_at=NOW)
    with pytest.raises(ValidationError) as exc:
        floor.full_clean()
    assert exc.value.message_dict["progress"] == ["Ushbu qiymat 100 dan kichik yoki unga teng ekanligini tekshiring."]


# --- 7A.2: floors are created when a site is approved -------------------------------

@pytest.fixture
def admin_user():
    return get_user_model().objects.create_superuser(username="boss", password="Str0ngPass!")


def test_approval_creates_one_plan_floor_per_storey(site, admin_user):
    ConstructionSite.review(site.id, admin_user, approve=True)
    floors = list(site.floor_set.all())
    assert [f.number for f in floors] == list(range(1, site.floors + 1))
    assert {(f.status, f.progress) for f in floors} == {("plan", 0)}


def test_rejection_creates_no_floors(site, admin_user):
    ConstructionSite.review(site.id, admin_user, approve=False, reason="Ruxsatnoma reyestrda topilmadi.")
    assert not site.floor_set.exists()


def test_pending_site_has_no_floors(site):
    assert not site.floor_set.exists()


def test_if_floor_creation_fails_the_approval_is_rolled_back(site, admin_user):
    with mock.patch.object(Floor.objects, "bulk_create", side_effect=IntegrityError("boom")):
        with pytest.raises(IntegrityError):
            ConstructionSite.review(site.id, admin_user, approve=True)
    site.refresh_from_db()
    assert (site.status, site.reviewed_by, site.reviewed_at) == ("pending", None, None)
    assert not site.floor_set.exists()


def test_approval_through_the_admin_api_creates_floors(client, site, admin_user):
    token = client.post("/api/auth/login/", {"username": "boss", "password": "Str0ngPass!"},
                        content_type="application/json").json()["access"]
    response = client.post(f"/api/admin/sites/{site.id}/approve/", HTTP_AUTHORIZATION=f"Bearer {token}")
    assert response.status_code == 200
    assert site.floor_set.count() == site.floors


def test_create_plan_keeps_existing_floors_and_adds_only_missing(site):
    Floor.objects.create(site=site, number=2, status="active", progress=30, started_at=NOW)
    Floor.create_plan(site)
    assert site.floor_set.count() == site.floors
    assert site.floor_set.get(number=2).progress == 30   # untouched


def test_data_migration_backfills_approved_sites_only_and_is_idempotent(site, admin_user):
    other = RegistrationSerializer(data=registration_data(
        username="other", company_tin="111222333", site_permit_number="RX-OTHER-1"))
    assert other.is_valid(), other.errors
    pending = other.save()
    ConstructionSite.review(site.id, admin_user, approve=True)
    Floor.objects.all().delete()             # as if the site was approved before floors existed

    migration = importlib.import_module("management.migrations.0002_floors_for_approved_sites")
    migration.create_missing_floors(django_apps, None)
    migration.create_missing_floors(django_apps, None)   # second run must not duplicate
    assert site.floor_set.count() == site.floors
    assert not pending.floor_set.exists()
