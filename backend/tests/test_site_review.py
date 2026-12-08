"""12.2: the review history (SiteReview) — written by every decision, constraints, the data migration, the admin panel."""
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
from sites.models import ConstructionSite, SiteAlreadyReviewed, SiteReview

pytestmark = pytest.mark.django_db
BEFORE_HISTORY = ("sites", "0004_site_project_document")
WITH_HISTORY = ("sites", "0005_site_review")
REASON = "Ruxsatnoma nusxasi o'qilmaydi, qayta yuklang."


@pytest.fixture(autouse=True)
def temp_media(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path


@pytest.fixture
def admin():
    return get_user_model().objects.create_superuser(username="boss", password="Str0ngPass!")


def apply(n=1):
    overrides = {} if n == 1 else {"username": f"company{n}", "company_tin": f"30000000{n}",
                                   "site_permit_number": f"RX-2026-00{n}"}
    serializer = RegistrationSerializer(data=registration_data(**overrides))
    assert serializer.is_valid(), serializer.errors
    return serializer.save()


@pytest.fixture
def site():
    return apply()


def test_approval_writes_one_history_row(site, admin):
    reviewed = ConstructionSite.review(site.id, admin, approve=True)
    (row,) = SiteReview.objects.filter(site=site)
    assert (row.decision, row.reason, row.reviewed_by, row.reviewed_at) == ("approved", "", admin, reviewed.reviewed_at)


def test_rejection_writes_its_reason(site, admin):
    reviewed = ConstructionSite.review(site.id, admin, approve=False, reason=f"  {REASON}  ")
    (row,) = SiteReview.objects.filter(site=site)
    assert (row.decision, row.reason, row.reviewed_at) == ("rejected", REASON, reviewed.reviewed_at)
    assert list(site.reviews.all()) == [row]


def test_a_second_decision_is_refused_and_writes_nothing(site, admin):
    ConstructionSite.review(site.id, admin, approve=False, reason=REASON)
    with pytest.raises(SiteAlreadyReviewed):
        ConstructionSite.review(site.id, admin, approve=True)
    assert SiteReview.objects.filter(site=site).count() == 1


def test_a_failed_rejection_writes_no_history(site, admin):
    with pytest.raises(ValidationError):
        ConstructionSite.review(site.id, admin, approve=False, reason="   ")
    assert not SiteReview.objects.exists()
    site.refresh_from_db()
    assert site.status == "pending"


def test_history_is_oldest_first(admin):
    a, b = apply(1), apply(2)
    ConstructionSite.review(b.id, admin, approve=False, reason=REASON)
    ConstructionSite.review(a.id, admin, approve=True)
    later = SiteReview.objects.get(site=a)
    SiteReview.objects.filter(pk=later.pk).update(reviewed_at=later.reviewed_at - timedelta(days=1))
    assert [r.site_id for r in SiteReview.objects.all()] == [a.id, b.id]


# --- database constraints ------------------------------------------------------------------------

def row(site, admin, **fields):
    data = {"decision": "rejected", "reason": REASON, "reviewed_at": timezone.now(), **fields}
    return SiteReview(site=site, reviewed_by=admin, **data)


@pytest.mark.parametrize("fields", [{"decision": "pending", "reason": ""}, {"decision": "rejected", "reason": ""},
                                    {"decision": "approved", "reason": REASON}])
def test_database_refuses_a_bad_row(site, admin, fields):
    with pytest.raises(IntegrityError), transaction.atomic():
        row(site, admin, **fields).save()


def test_an_unknown_decision_is_refused_by_its_own_constraint(site, admin):
    # the reason rule would refuse it too; the named rule says what is actually wrong (PostgreSQL checks in name order)
    with pytest.raises(IntegrityError, match="review_decision_valid"), transaction.atomic():
        row(site, admin, decision="pending", reason="").save()


def test_a_site_is_approved_only_once_but_may_be_rejected_many_times(site, admin):
    row(site, admin).save()
    row(site, admin).save()
    row(site, admin, decision="approved", reason="").save()
    with pytest.raises(IntegrityError), transaction.atomic():
        row(site, admin, decision="approved", reason="").save()
    assert SiteReview.objects.filter(site=site).count() == 3


def test_reviewer_with_decisions_cannot_be_deleted(site, admin):
    ConstructionSite.review(site.id, admin, approve=False, reason=REASON)
    # the site now names another reviewer, so only the history row still points at `admin`
    other = get_user_model().objects.create_superuser(username="boss2", password="Str0ngPass!")
    ConstructionSite.objects.filter(pk=site.pk).update(reviewed_by=other)
    with pytest.raises(ProtectedError):
        admin.delete()
    assert SiteReview.objects.filter(site=site, reviewed_by=admin).exists()


def test_history_goes_with_the_company_account(site, admin):
    ConstructionSite.review(site.id, admin, approve=False, reason=REASON)
    site.company.user.delete()
    assert not SiteReview.objects.exists()


# --- admin panel ---------------------------------------------------------------------------------

def test_admin_sees_the_history_but_cannot_change_it(site, admin):
    ConstructionSite.review(site.id, admin, approve=False, reason=REASON)
    request = RequestFactory().get("/admin/")
    request.user = admin
    model_admin = admin_site._registry[SiteReview]
    entry = SiteReview.objects.get()
    assert model_admin.has_view_permission(request)
    assert not (model_admin.has_add_permission(request) or model_admin.has_change_permission(request, entry)
                or model_admin.has_delete_permission(request, entry))


# --- the data migration --------------------------------------------------------------------------

def history_table_exists() -> bool:
    with connection.cursor() as cursor:
        return "sites_sitereview" in connection.introspection.table_names(cursor)


@pytest.mark.django_db(transaction=True)
def test_migration_copies_every_existing_decision(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path
    admin = get_user_model().objects.create_superuser(username="boss", password="Str0ngPass!")
    approved, rejected, pending = apply(1), apply(2), apply(3)
    ConstructionSite.review(approved.id, admin, approve=True)
    ConstructionSite.review(rejected.id, admin, approve=False, reason=REASON)
    approved.refresh_from_db(), rejected.refresh_from_db()

    executor = MigrationExecutor(connection)
    try:
        executor.migrate([BEFORE_HISTORY])                   # the history did not exist yet
        assert not history_table_exists()
        assert ConstructionSite.objects.count() == 3         # the applications themselves stay

        executor = MigrationExecutor(connection)
        executor.migrate([WITH_HISTORY])
        rows = {r.site_id: (r.decision, r.reason, r.reviewed_by_id, r.reviewed_at) for r in SiteReview.objects.all()}
        assert rows == {approved.id: ("approved", "", admin.id, approved.reviewed_at),
                        rejected.id: ("rejected", REASON, admin.id, rejected.reviewed_at)}
        assert pending.id not in rows
    finally:
        executor = MigrationExecutor(connection)
        executor.migrate(executor.loader.graph.leaf_nodes())
    assert history_table_exists()
