"""12.3: the shared site part of an application — fields, rules and error names in one place."""
from datetime import timedelta

import pytest
from django.core.exceptions import NON_FIELD_ERRORS, ValidationError
from django.utils import timezone

from accounts.serializers import RegistrationSerializer
from registration_payload import registration_data
from sites.application import SITE_FIELDS, SiteApplicationSerializer, prefixed_errors
from sites.models import ConstructionSite

pytestmark = pytest.mark.django_db
TODAY = timezone.localdate()


@pytest.fixture(autouse=True)
def temp_media(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path


def site_data(**overrides):
    data = {k: v for k, v in registration_data().items() if k.startswith("site_")}
    data.update(overrides)
    return data


def checked(data, site=None):
    serializer = SiteApplicationSerializer(data=data)
    assert serializer.is_valid(), serializer.errors
    return serializer.check_site(serializer.validated_data, site)


def test_valid_data_gives_an_unsaved_site_and_no_errors():
    site, errors = checked(site_data())
    assert errors == {}
    assert site.pk is None and site.status == "pending"
    assert (site.name, site.permit_number, site.floors) == ("Yunusobod Siti — Blok A", "RX-2026-000123", 12)


@pytest.mark.parametrize("overrides, field", [
    ({"site_deadline": (TODAY - timedelta(days=1)).isoformat(), "site_start_date": TODAY.isoformat()}, "site_deadline"),
    ({"site_permit_date": (TODAY + timedelta(days=1)).isoformat()}, "site_permit_date"),
    ({"site_latitude": "50.0"}, "site_latitude"),
    ({"site_type": "castle"}, "site_type"),
    ({"site_floors": 0}, "site_floors"),
])
def test_model_rules_come_back_under_request_names(overrides, field):
    site, errors = checked(site_data(**overrides))
    assert field in errors and errors[field]


def test_a_taken_permit_number_is_an_error_on_its_field():
    serializer = RegistrationSerializer(data=registration_data())
    assert serializer.is_valid(), serializer.errors
    serializer.save()
    _, errors = checked(site_data())
    assert list(errors) == ["site_permit_number"]


def test_an_existing_application_is_updated_and_its_own_permit_number_is_not_a_clash():
    serializer = RegistrationSerializer(data=registration_data())
    assert serializer.is_valid(), serializer.errors
    existing = serializer.save()
    site, errors = checked(site_data(site_name="Blok A (tuzatilgan)"), site=existing)
    assert errors == {}
    assert site is existing and site.name == "Blok A (tuzatilgan)"
    assert ConstructionSite.objects.get(pk=existing.pk).name == "Yunusobod Siti — Blok A"   # nothing saved yet


def test_required_site_fields_are_required():
    serializer = SiteApplicationSerializer(data={})
    assert not serializer.is_valid()
    optional = {"site_project_document"}
    assert set(serializer.errors) == set(SITE_FIELDS) - optional


def test_registration_uses_the_shared_site_fields_instead_of_its_own():
    assert issubclass(RegistrationSerializer, SiteApplicationSerializer)
    shared = SiteApplicationSerializer().fields
    registration = RegistrationSerializer().fields
    for name in SITE_FIELDS:
        assert type(registration[name]) is type(shared[name]) and registration[name].required == shared[name].required


def test_prefixed_errors_maps_model_names_and_general_errors():
    error = ValidationError({"permit_number": ["band"], NON_FIELD_ERRORS: ["umumiy"], "extra": ["boshqa"]})
    assert prefixed_errors(error, SITE_FIELDS, "site") == {
        "site_permit_number": ["band"], "site_non_field_errors": ["umumiy"], "site_extra": ["boshqa"]}
