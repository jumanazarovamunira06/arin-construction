"""ConstructionSite model: boundary values, status rules, PostgreSQL constraints, documents, project drawings (8.4)."""
import re
from datetime import date, datetime, timedelta
from datetime import timezone as dt_timezone
from unittest import mock
from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError, transaction
from django.db.models import ProtectedError
from django.utils import timezone

from companies.models import Company
from sites.models import ConstructionSite

User = get_user_model()
PDF = b"%PDF-1.7\n"
PNG = b"\x89PNG\r\n\x1a\n"
TODAY = timezone.localdate()


@pytest.fixture(autouse=True)
def temp_media(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path


@pytest.fixture
def company(db):
    user = User.objects.create_user(username="goldenhouse", password="Str0ngPass!")
    return Company.objects.create(
        user=user, name="Golden House", legal_form="llc", tin="305123456",
        legal_address="Toshkent sh.", director_full_name="Murod Salimov", phone="+998901234567",
        email="info@goldenhouse.uz", registration_certificate=SimpleUploadedFile("g.pdf", PDF),
    )


def site_data(company, **overrides):
    data = {
        "company": company,
        "name": "Yunusobod Siti — Blok A",
        "site_type": ConstructionSite.SiteType.RESIDENTIAL,
        "region": ConstructionSite.Region.TASHKENT_CITY,
        "district": "Yunusobod",
        "address": "Amir Temur ko'chasi 108",
        "latitude": Decimal("41.364500"),
        "longitude": Decimal("69.288700"),
        "cadastral_number": "10:01:05:01:02:0345",
        "cadastral_document": SimpleUploadedFile("kadastr.png", PNG + b"body"),
        "permit_number": "RX-2026-000123",
        "permit_date": TODAY - timedelta(days=30),
        "permit_document": SimpleUploadedFile("ruxsatnoma.pdf", PDF + b"body"),
        "floors": 12,
        "total_area_m2": Decimal("14500.00"),
        "start_date": TODAY,
        "deadline": TODAY + timedelta(days=500),
        "budget_usd": Decimal("4500000.00"),
    }
    data.update(overrides)
    return data


def assert_valid(company, **overrides):
    ConstructionSite(**site_data(company, **overrides)).full_clean()


def invalid_fields(company, **overrides) -> set:
    with pytest.raises(ValidationError) as exc:
        ConstructionSite(**site_data(company, **overrides)).full_clean()
    return set(exc.value.message_dict)


def assert_db_rejects(company, **update):
    """Writes through .update(), bypassing Django validation: PostgreSQL must refuse."""
    ConstructionSite.objects.create(**site_data(company))
    with pytest.raises(IntegrityError), transaction.atomic():
        ConstructionSite.objects.update(**update)


# --- saving and defaults ----------------------------------------------------

def test_valid_site_is_saved_as_pending_with_documents(company):
    site = ConstructionSite(**site_data(company))
    site.full_clean()
    site.save()
    site.refresh_from_db()
    assert site.status == ConstructionSite.Status.PENDING
    assert site.rejection_reason == ""
    assert re.match(r"^documents/cadastre/[0-9a-f]{32}\.png$", site.cadastral_document.name)
    assert re.match(r"^documents/permits/[0-9a-f]{32}\.pdf$", site.permit_document.name)


def test_budget_is_stored_exactly(company):
    site = ConstructionSite.objects.create(**site_data(company, budget_usd=Decimal("0.30")))
    site.refresh_from_db()
    assert site.budget_usd == Decimal("0.30")


# --- boundary values ----------------------------------------------------------

@pytest.mark.parametrize("floors", [1, 200])
def test_floors_at_limits_are_accepted(company, floors):
    assert_valid(company, floors=floors)


@pytest.mark.parametrize("floors", [0, 201])
def test_floors_outside_limits_are_rejected(company, floors):
    assert "floors" in invalid_fields(company, floors=floors)


@pytest.mark.parametrize("lat, lon", [("37.1", "55.9"), ("45.6", "73.2")])
def test_coordinates_on_uzbekistan_border_are_accepted(company, lat, lon):
    assert_valid(company, latitude=Decimal(lat), longitude=Decimal(lon))


@pytest.mark.parametrize("field, value", [
    ("latitude", "37.09"), ("latitude", "45.61"), ("longitude", "55.89"), ("longitude", "73.21"),
])
def test_coordinates_outside_uzbekistan_are_rejected(company, field, value):
    assert field in invalid_fields(company, **{field: Decimal(value)})


@pytest.mark.parametrize("field", ["total_area_m2", "budget_usd"])
def test_smallest_positive_amount_is_accepted(company, field):
    assert_valid(company, **{field: Decimal("0.01")})


@pytest.mark.parametrize("field", ["total_area_m2", "budget_usd"])
@pytest.mark.parametrize("value", ["0", "-1"])
def test_zero_or_negative_amount_is_rejected(company, field, value):
    assert field in invalid_fields(company, **{field: Decimal(value)})


def test_deadline_one_day_after_start_is_accepted(company):
    assert_valid(company, start_date=TODAY, deadline=TODAY + timedelta(days=1))


@pytest.mark.parametrize("days", [0, -1])
def test_deadline_not_after_start_is_rejected(company, days):
    assert "deadline" in invalid_fields(company, start_date=TODAY, deadline=TODAY + timedelta(days=days))


def test_permit_dated_today_is_accepted(company):
    assert_valid(company, permit_date=TODAY)


def test_permit_dated_tomorrow_is_rejected(company):
    assert "permit_date" in invalid_fields(company, permit_date=TODAY + timedelta(days=1))


def test_today_is_the_tashkent_date_not_utc(company, settings):
    """At 20:30 UTC on 10 Mar it is already 11 Mar 01:30 in Tashkent: a permit dated 11 Mar is not "future"."""
    assert settings.TIME_ZONE == "Asia/Tashkent"
    utc_evening = datetime(2027, 3, 10, 20, 30, tzinfo=dt_timezone.utc)
    with mock.patch("django.utils.timezone.now", return_value=utc_evening):
        assert timezone.localdate() == date(2027, 3, 11)
        assert_valid(company, permit_date=date(2027, 3, 11), start_date=date(2027, 3, 11),
                     deadline=date(2028, 3, 11))
        assert "permit_date" in invalid_fields(company, permit_date=date(2027, 3, 12), start_date=date(2027, 3, 11),
                                               deadline=date(2028, 3, 11))


# --- status -------------------------------------------------------------------

def test_rejected_without_reason_is_invalid(company):
    assert "rejection_reason" in invalid_fields(company, status="rejected", rejection_reason="  ")


@pytest.fixture
def reviewer(db):
    return User.objects.create_superuser(username="platform_admin", password="Str0ngPass!")


def test_rejected_with_reason_and_reviewer_is_valid(company, reviewer):
    assert_valid(company, status="rejected", rejection_reason="Ruxsatnoma raqami reyestrda topilmadi.",
                 reviewed_by=reviewer, reviewed_at=timezone.now())


@pytest.mark.parametrize("status", ["approved", "rejected"])
def test_decision_without_reviewer_is_invalid(company, status):
    with pytest.raises(ValidationError):
        ConstructionSite(**site_data(company, status=status, rejection_reason="Sabab yozilgan matn.")).full_clean()


def test_pending_with_reviewer_is_invalid(company, reviewer):
    with pytest.raises(ValidationError):
        ConstructionSite(**site_data(company, reviewed_by=reviewer, reviewed_at=timezone.now())).full_clean()


def test_reviewer_cannot_be_deleted_while_referenced(company, reviewer):
    site = ConstructionSite.objects.create(**site_data(company))
    ConstructionSite.review(site.id, reviewer, approve=True)
    with pytest.raises(ProtectedError):
        reviewer.delete()


@pytest.mark.parametrize("field", ["status", "site_type", "region"])
def test_unknown_choice_is_rejected_by_django(company, field):
    assert field in invalid_fields(company, **{field: "unknown"})


# --- PostgreSQL constraints (Django validation bypassed) ---------------------

@pytest.mark.parametrize("update", [
    {"region": "moscow"},
    {"status": "deleted"},
    {"site_type": "castle"},
    {"floors": 0},
    {"latitude": Decimal("50.0")},
    {"longitude": Decimal("80.0")},
    {"budget_usd": Decimal("0")},
    {"total_area_m2": Decimal("-5")},
    {"deadline": TODAY - timedelta(days=1)},
    {"status": "rejected", "rejection_reason": ""},
], ids=lambda u: ",".join(u))
def test_invalid_values_are_rejected_by_postgresql(company, update):
    assert_db_rejects(company, **update)


# --- relations ----------------------------------------------------------------

def test_duplicate_permit_number_is_rejected(company):
    ConstructionSite.objects.create(**site_data(company))
    assert "permit_number" in invalid_fields(company)
    with pytest.raises(IntegrityError), transaction.atomic():
        ConstructionSite.objects.create(**site_data(company))


def test_company_can_have_several_sites(company):
    ConstructionSite.objects.create(**site_data(company))
    ConstructionSite.objects.create(**site_data(company, name="Blok B", permit_number="RX-2026-000124"))
    assert company.sites.count() == 2


def test_deleting_company_deletes_its_sites(company):
    ConstructionSite.objects.create(**site_data(company))
    company.delete()
    assert ConstructionSite.objects.count() == 0


def test_exe_as_permit_document_is_rejected(company):
    fake = SimpleUploadedFile("ruxsatnoma.pdf", b"MZ\x90\x00payload")
    assert "permit_document" in invalid_fields(company, permit_document=fake)


# --- project drawings (8.4) --------------------------------------------------------------------------

MB = 1024 * 1024


def drawings(size=0, name="chizmalar.pdf", head=PDF):
    return SimpleUploadedFile(name, head + b"0" * max(0, size - len(head)) if size else head + b"body")


def test_site_without_drawings_is_valid(company):
    site = ConstructionSite.objects.create(**site_data(company))
    site.refresh_from_db()
    assert site.project_document.name == ""
    site.full_clean()


def test_drawings_are_saved_under_projects(company):
    data = site_data(company, project_document=drawings())
    ConstructionSite(**data).full_clean()
    site = ConstructionSite.objects.create(**site_data(company, project_document=drawings()))
    site.refresh_from_db()
    assert re.match(r"^documents/projects/[0-9a-f]{32}\.pdf$", site.project_document.name)
    assert site.project_document.read() == PDF + b"body"


def test_drawings_over_10_mb_are_fine_unlike_a_permit(company):
    assert_valid(company, project_document=drawings(11 * MB))
    assert invalid_fields(company, permit_document=drawings(11 * MB, "ruxsatnoma.pdf")) == {"permit_document"}


def test_drawings_over_50_mb_are_rejected(company):
    with pytest.raises(ValidationError) as exc:
        ConstructionSite(**site_data(company, project_document=drawings(50 * MB + 1))).full_clean()
    assert exc.value.message_dict == {"project_document": ["Fayl hajmi 50 MB dan oshmasligi kerak."]}


@pytest.mark.parametrize("name, head", [("chizma.jpg", b"\xff\xd8\xff\xe0"), ("chizma.png", PNG),
                                        ("chizmalar.pdf", b"MZ\x90\x00")])
def test_drawings_must_be_a_real_pdf(company, name, head):
    assert invalid_fields(company, project_document=drawings(name=name, head=head)) == {"project_document"}
