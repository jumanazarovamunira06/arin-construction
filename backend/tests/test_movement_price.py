"""11.3: the unit price on a material receipt (B2) — database rule, record_movement defaults and the data migration."""
from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError, connection, transaction
from django.db.migrations.executor import MigrationExecutor
from django.utils import timezone

from accounts.serializers import RegistrationSerializer
from management.models import Material, MaterialMovement, edit_material, record_movement
from registration_payload import registration_data
from sites.models import ConstructionSite

pytestmark = pytest.mark.django_db
TODAY = timezone.localdate()
BEFORE_PRICE = ("management", "0010_exchange_rate")
WITH_PRICE = ("management", "0011_movement_price")
D = Decimal


def register(**overrides):
    serializer = RegistrationSerializer(data=registration_data(**overrides))
    assert serializer.is_valid(), serializer.errors
    site = serializer.save()
    admin = get_user_model().objects.filter(is_superuser=True).first() or \
        get_user_model().objects.create_superuser(username="boss", password="Str0ngPass!")
    return ConstructionSite.review(site.id, admin, approve=True)


@pytest.fixture(autouse=True)
def temp_media(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path


@pytest.fixture
def site():
    return register()


@pytest.fixture
def cement(site):
    return Material.objects.create(site=site, name="Sement", unit="t", price_usd=D("95.50"))


@pytest.fixture
def sand(site):
    return Material.objects.create(site=site, name="Qum", unit="m3")          # no price


def receipt(site, material, **extra):
    return record_movement(site, material.pk, {"kind": "receipt", "quantity": 10, **extra})


# --- database ---------------------------------------------------------------------------------

def test_receipt_keeps_its_price_exactly(cement):
    MaterialMovement.objects.create(material=cement, kind="receipt", quantity=D("1"), date=TODAY, price_usd=D("12.34"))
    assert MaterialMovement.objects.get().price_usd == D("12.34")


def test_database_refuses_a_price_on_usage(cement):
    with pytest.raises(IntegrityError), transaction.atomic():
        MaterialMovement.objects.create(material=cement, kind="usage", quantity=D("1"), date=TODAY, price_usd=D("1"))


def test_database_refuses_a_negative_price(cement):
    with pytest.raises(IntegrityError), transaction.atomic():
        MaterialMovement.objects.create(material=cement, kind="receipt", quantity=D("1"), date=TODAY, price_usd=D("-1"))


def test_zero_price_and_no_price_are_allowed(cement):
    MaterialMovement.objects.create(material=cement, kind="receipt", quantity=D("1"), date=TODAY, price_usd=D("0"))
    MaterialMovement.objects.create(material=cement, kind="receipt", quantity=D("1"), date=TODAY)
    MaterialMovement.objects.create(material=cement, kind="usage", quantity=D("1"), date=TODAY)
    assert MaterialMovement.objects.count() == 3


def test_clean_explains_that_usage_has_no_price(cement):
    movement = MaterialMovement(material=cement, kind="usage", quantity=D("1"), date=TODAY, price_usd=D("5"))
    with pytest.raises(ValidationError) as error:
        movement.full_clean()
    assert error.value.message_dict == {"price_usd": ["Narx faqat kirim (keldi) uchun yoziladi."]}


# --- record_movement ----------------------------------------------------------------------------

def test_receipt_without_a_price_takes_the_materials_current_price(site, cement):
    assert receipt(site, cement).price_usd == D("95.50")


def test_later_price_change_does_not_rewrite_the_receipt(site, cement):
    first = receipt(site, cement)
    edit_material(site, cement.pk, {"price_usd": 120})
    second = receipt(site, cement)
    first.refresh_from_db()
    assert (first.price_usd, second.price_usd) == (D("95.50"), D("120.00"))


@pytest.mark.parametrize("price, expected", [(101.25, D("101.25")), ("88", D("88")), (0, D("0"))])
def test_price_sent_with_the_receipt_wins(site, cement, price, expected):
    movement = receipt(site, cement, price_usd=price)
    movement.refresh_from_db()
    assert movement.price_usd == expected


@pytest.mark.parametrize("price", [None, ""])
def test_empty_price_means_unknown_even_if_the_material_has_one(site, cement, price):
    assert receipt(site, cement, price_usd=price).price_usd is None


def test_material_without_a_price_gives_an_unknown_receipt_price(site, sand):
    assert receipt(site, sand).price_usd is None


def test_usage_never_takes_a_price(site, cement):
    receipt(site, cement)
    used = record_movement(site, cement.pk, {"kind": "usage", "quantity": 2})
    empty = record_movement(site, cement.pk, {"kind": "usage", "quantity": 2, "price_usd": ""})
    assert (used.price_usd, empty.price_usd) == (None, None)


@pytest.mark.parametrize("price", [5, "abc", -1])
def test_usage_with_a_price_is_refused(site, cement, price):
    receipt(site, cement)
    with pytest.raises(ValidationError) as error:
        record_movement(site, cement.pk, {"kind": "usage", "quantity": 2, "price_usd": price})
    assert error.value.message_dict == {"price_usd": ["Narx faqat kirim (keldi) uchun yoziladi."]}
    assert MaterialMovement.objects.count() == 1


@pytest.mark.parametrize("price, message", [
    ("qimmat", "Narx son ko'rinishida yozilsin."),
    (True, "Narx son ko'rinishida yozilsin."),
    (-0.01, "Narx 0 yoki undan katta, ko'pi bilan 2 xonali kasr bo'lsin."),
    ("1.234", "Narx 0 yoki undan katta, ko'pi bilan 2 xonali kasr bo'lsin."),
    ("10000000000", "Narx 0 yoki undan katta, ko'pi bilan 2 xonali kasr bo'lsin."),
])
def test_bad_receipt_price_is_refused_under_the_field(site, cement, price, message):
    with pytest.raises(ValidationError) as error:
        receipt(site, cement, price_usd=price)
    assert error.value.message_dict == {"price_usd": [message]}
    assert not MaterialMovement.objects.exists()


def test_material_price_rules_are_unchanged(site, cement):
    """_material_details now shares the price check with receipts: same messages, empty still clears the price."""
    with pytest.raises(ValidationError) as error:
        edit_material(site, cement.pk, {"price_usd": "1.234"})
    assert error.value.message_dict == {"price_usd": ["Narx 0 yoki undan katta, ko'pi bilan 2 xonali kasr bo'lsin."]}
    assert edit_material(site, cement.pk, {"price_usd": ""}).price_usd is None


# --- the data migration -----------------------------------------------------------------------------

def price_column_exists():
    with connection.cursor() as cursor:
        columns = connection.introspection.get_table_description(cursor, "management_materialmovement")
    return "price_usd" in [c.name for c in columns]


@pytest.mark.django_db(transaction=True)   # migrations change the schema: they cannot run inside a test transaction
def test_migration_fills_old_receipts_and_goes_back(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path
    site = register()
    executor = MigrationExecutor(connection)
    try:
        executor.migrate([BEFORE_PRICE])
        assert not price_column_exists()
        old = executor.loader.project_state(BEFORE_PRICE).apps
        OldMaterial, OldMovement = old.get_model("management", "Material"), old.get_model("management", "MaterialMovement")
        priced = OldMaterial.objects.create(site_id=site.pk, name="Sement", unit="t", price_usd=D("95.50"))
        unpriced = OldMaterial.objects.create(site_id=site.pk, name="Qum", unit="m3")
        ids = {
            "priced receipt": OldMovement.objects.create(material=priced, kind="receipt", quantity=D("10"), date=TODAY).pk,
            "priced usage": OldMovement.objects.create(material=priced, kind="usage", quantity=D("2"), date=TODAY).pk,
            "unpriced receipt": OldMovement.objects.create(material=unpriced, kind="receipt", quantity=D("5"), date=TODAY).pk,
        }

        executor = MigrationExecutor(connection)
        executor.migrate([WITH_PRICE])
        prices = {name: MaterialMovement.objects.get(pk=pk).price_usd for name, pk in ids.items()}
        assert prices == {"priced receipt": D("95.50"), "priced usage": None, "unpriced receipt": None}

        executor = MigrationExecutor(connection)
        executor.migrate([BEFORE_PRICE])                      # backwards: the column goes, the entries stay
        assert not price_column_exists()
        assert OldMovement.objects.count() == 3
    finally:
        executor = MigrationExecutor(connection)
        executor.migrate(executor.loader.graph.leaf_nodes())
    assert price_column_exists()
