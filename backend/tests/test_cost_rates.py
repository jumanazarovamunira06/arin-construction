"""7E.1: SiteCostRates — the site's prices for the delay-cost estimate, and their database rules."""
from decimal import Decimal

import pytest
from django.contrib.admin.sites import site as admin_site
from django.db import IntegrityError, transaction
from django.test import RequestFactory

from accounts.models import User
from accounts.serializers import RegistrationSerializer
from management.models import SiteCostRates
from registration_payload import registration_data

pytestmark = pytest.mark.django_db
FIELDS = ("labor_usd_hour", "machinery_usd_day", "penalty_usd_day")


@pytest.fixture(autouse=True)
def temp_media(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path


@pytest.fixture
def site():
    serializer = RegistrationSerializer(data=registration_data())
    assert serializer.is_valid(), serializer.errors
    return serializer.save()


def rejected_by_db(**fields):
    try:
        with transaction.atomic():
            SiteCostRates.objects.create(**fields)
    except IntegrityError:
        return True
    return False


def test_every_rate_is_optional(site):
    rates = SiteCostRates.objects.create(site=site)
    assert all(getattr(rates, f) is None for f in FIELDS)
    assert site.cost_rates == rates and str(rates).endswith("— narxlar")


def test_rates_are_kept_exactly(site):
    SiteCostRates.objects.create(site=site, labor_usd_hour=Decimal("4.75"), machinery_usd_day=Decimal("1250.50"),
                                 penalty_usd_day=Decimal("0"))
    rates = SiteCostRates.objects.get(site=site)
    assert (rates.labor_usd_hour, rates.machinery_usd_day, rates.penalty_usd_day) == (
        Decimal("4.75"), Decimal("1250.50"), Decimal("0"))


@pytest.mark.parametrize("field", FIELDS)
def test_negative_rate_is_refused_by_the_database(site, field):
    assert rejected_by_db(site=site, **{field: Decimal("-0.01")})


def test_one_set_of_rates_per_site(site):
    SiteCostRates.objects.create(site=site)
    assert rejected_by_db(site=site)


def test_deleting_the_site_removes_its_rates(site):
    SiteCostRates.objects.create(site=site, penalty_usd_day=500)
    site.company.user.delete()
    assert not SiteCostRates.objects.exists()


def test_admin_sees_rates_but_cannot_change_them():
    admin = User.objects.create_superuser(username="boss", password="Boss-parol-2026!")
    request = RequestFactory().get("/")
    request.user = admin
    model_admin = admin_site._registry[SiteCostRates]
    assert model_admin.has_view_permission(request)
    assert not (model_admin.has_add_permission(request) or model_admin.has_change_permission(request)
                or model_admin.has_delete_permission(request))
