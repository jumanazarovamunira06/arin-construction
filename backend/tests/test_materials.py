"""7D.1: Material and MaterialMovement models and their database rules."""
from datetime import timedelta
from decimal import Decimal

import pytest
from django.contrib.admin.sites import site as admin_site
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import RequestFactory
from django.utils import timezone

from accounts.models import User
from accounts.serializers import RegistrationSerializer
from management.models import Material, MaterialMovement
from registration_payload import registration_data

pytestmark = pytest.mark.django_db
TODAY = timezone.localdate()


@pytest.fixture(autouse=True)
def temp_media(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path


def register(**fields):
    serializer = RegistrationSerializer(data=registration_data(**fields))
    assert serializer.is_valid(), serializer.errors
    return serializer.save()


@pytest.fixture
def site():
    return register()


@pytest.fixture
def cement(site):
    return Material.objects.create(site=site, name="Sement M400", unit="t", price_usd=Decimal("95"))


def rejected_by_db(model, **fields):
    try:
        with transaction.atomic():
            model.objects.create(**fields)
    except IntegrityError:
        return True
    return False


# --- Material ------------------------------------------------------------------------

def test_material_defaults(site):
    m = Material.objects.create(site=site, name="Qum", unit="m3")
    assert m.price_usd is None and m.get_unit_display() == "m³" and str(m) == "Qum (m³)"
    assert list(site.materials.all()) == [m]


@pytest.mark.parametrize("fields", [
    {"name": ""}, {"name": "   "},            # empty or only spaces
    {"unit": "bucket"},                       # not in the list
    {"price_usd": Decimal("-1")},
])
def test_bad_material_rows_are_refused_by_the_database(site, fields):
    assert rejected_by_db(Material, **{"site": site, "name": "Armatura", "unit": "t", **fields})


def test_price_zero_and_empty_are_allowed(site):
    Material.objects.create(site=site, name="Bepul qum", unit="m3", price_usd=Decimal("0"))
    Material.objects.create(site=site, name="Narxsiz", unit="piece")


def test_same_name_on_one_site_is_refused_whatever_the_case(site, cement):
    assert rejected_by_db(Material, site=site, name="sement m400", unit="kg")


def test_same_name_on_another_site_is_allowed(site, cement):
    other = register(username="other", company_tin="111222333", site_permit_number="RX-OTHER-1")
    Material.objects.create(site=other, name="Sement M400", unit="t")


def test_clean_squeezes_spaces_and_reports_duplicate_in_uzbek(site, cement):
    m = Material(site=site, name="  Sement   M400 ", unit="t")
    with pytest.raises(ValidationError) as exc:
        m.full_clean()
    assert m.name == "Sement M400"
    assert exc.value.messages == ["Bu ob'ektda shu nomli material bor."]


def test_clean_blank_name_gives_one_message(site):
    with pytest.raises(ValidationError) as exc:
        Material(site=site, name="   ", unit="t").full_clean()
    assert exc.value.message_dict == {"name": ["Material nomini yozing."]}


def test_clean_unknown_unit_is_refused(site):
    with pytest.raises(ValidationError) as exc:
        Material(site=site, name="Bo'yoq", unit="bucket").full_clean()
    assert "unit" in exc.value.message_dict


# --- MaterialMovement -----------------------------------------------------------------

@pytest.mark.parametrize("kind, quantity", [("receipt", "40"), ("usage", "6.5"), ("usage", "0.001")])
def test_valid_movements(cement, kind, quantity):
    row = MaterialMovement.objects.create(material=cement, kind=kind, quantity=Decimal(quantity), date=TODAY)
    row.full_clean()


@pytest.mark.parametrize("kind, quantity", [("receipt", "0"), ("usage", "-3"), ("return", "5")])
def test_bad_movements_are_refused_by_the_database(cement, kind, quantity):
    assert rejected_by_db(MaterialMovement, material=cement, kind=kind, quantity=Decimal(quantity), date=TODAY)


@pytest.mark.parametrize("fields, field, message", [
    ({"quantity": Decimal("0")}, "quantity", "Miqdor 0 dan katta bo'lsin."),
    ({"quantity": Decimal("-2")}, "quantity", "Miqdor 0 dan katta bo'lsin."),
    ({"date": TODAY + timedelta(days=1)}, "date", "Kelajakdagi kun uchun yozib bo'lmaydi."),
])
def test_movement_validation_messages(cement, fields, field, message):
    row = MaterialMovement(material=cement, kind="receipt", **{"quantity": Decimal("5"), "date": TODAY, **fields})
    with pytest.raises(ValidationError) as exc:
        row.full_clean()
    assert exc.value.message_dict[field] == [message]


def test_quantity_keeps_three_decimals(cement):
    row = MaterialMovement.objects.create(material=cement, kind="receipt", quantity=Decimal("1.125"), date=TODAY)
    row.refresh_from_db()
    assert row.quantity == Decimal("1.125")


def test_newest_movement_first(cement):
    old = MaterialMovement.objects.create(material=cement, kind="receipt", quantity=10, date=TODAY - timedelta(days=2))
    new = MaterialMovement.objects.create(material=cement, kind="usage", quantity=3, date=TODAY)
    assert list(cement.movements.all()) == [new, old]


# --- deletion ------------------------------------------------------------------------

def test_deleting_the_site_removes_its_materials_and_their_history(site, cement):
    MaterialMovement.objects.create(material=cement, kind="receipt", quantity=10, date=TODAY)
    site.delete()          # with RESTRICT on the movement this would raise: the reason for CASCADE
    assert Material.objects.count() == 0 and MaterialMovement.objects.count() == 0


def test_deleting_the_whole_company_account_removes_materials(site, cement):
    MaterialMovement.objects.create(material=cement, kind="receipt", quantity=10, date=TODAY)
    site.company.user.delete()
    assert Material.objects.count() == 0 and MaterialMovement.objects.count() == 0


# --- admin panel: read only ----------------------------------------------------------

@pytest.mark.parametrize("model", [Material, MaterialMovement])
def test_admin_sees_materials_but_cannot_change_them(model):
    admin = User.objects.create_superuser(username="boss", password="Boss-parol-2026!")
    request = RequestFactory().get("/")
    request.user = admin
    model_admin = admin_site._registry[model]
    assert model_admin.has_view_permission(request)
    assert not model_admin.has_add_permission(request)
    assert not model_admin.has_change_permission(request)
    assert not model_admin.has_delete_permission(request)
