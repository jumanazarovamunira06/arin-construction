"""16.2: PurchaseOrder model and its database rules."""
from datetime import timedelta
from decimal import Decimal

import pytest
from django.conf import settings as django_settings
from django.db import IntegrityError, transaction
from django.db.models import RestrictedError
from django.utils import timezone

from accounts.serializers import RegistrationSerializer
from management.models import Material, MaterialMovement, PurchaseOrder, Supplier
from registration_payload import registration_data

pytestmark = pytest.mark.django_db
ADMIN = "/" + django_settings.ADMIN_URL
TODAY = timezone.localdate()


@pytest.fixture(autouse=True)
def temp_media(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path


@pytest.fixture
def site():
    serializer = RegistrationSerializer(data=registration_data())
    assert serializer.is_valid(), serializer.errors
    return serializer.save()


@pytest.fixture
def cement(site):
    return Material.objects.create(site=site, name="Sement M400", unit="t", price_usd=Decimal("95"))


@pytest.fixture
def supplier(site):
    return Supplier.objects.create(company=site.company, name="Sement Savdo")


def order_fields(cement, supplier, **overrides):
    fields = {"material": cement, "supplier": supplier, "quantity": Decimal("20"), "price_usd": Decimal("92.50"),
              "expected_date": TODAY + timedelta(days=3)}
    return fields | overrides


def receipt(cement):
    return MaterialMovement.objects.create(material=cement, kind="receipt", quantity=Decimal("20"), date=TODAY,
                                           price_usd=Decimal("92.50"))


def rejected_by_db(**fields):
    try:
        with transaction.atomic():
            PurchaseOrder.objects.create(**fields)
    except IntegrityError:
        return True
    return False


def test_new_order_defaults(cement, supplier):
    order = PurchaseOrder.objects.create(**order_fields(cement, supplier))
    assert order.status == "ordered" and order.movement is None and order.cancelled_at is None
    assert order.get_status_display() == "Buyurtma qilindi"
    assert list(cement.orders.all()) == [order] and list(supplier.orders.all()) == [order]


def test_each_status_has_a_valid_shape(cement, supplier):
    received = PurchaseOrder.objects.create(**order_fields(cement, supplier, status="received",
                                                           movement=receipt(cement)))
    cancelled = PurchaseOrder.objects.create(**order_fields(cement, supplier, status="cancelled",
                                                            cancelled_at=timezone.now()))
    assert received.movement.order == received and cancelled.cancelled_at


@pytest.mark.parametrize("overrides", [
    {"status": "lost"},
    {"quantity": Decimal("0")}, {"quantity": Decimal("-1")},
    {"price_usd": Decimal("-0.01")},
])
def test_bad_values_are_refused_by_the_database(cement, supplier, overrides):
    assert rejected_by_db(**order_fields(cement, supplier, **overrides))


def test_status_shape_is_enforced_by_the_database(cement, supplier):
    now = timezone.now()
    assert rejected_by_db(**order_fields(cement, supplier, status="received"))                      # no movement
    assert rejected_by_db(**order_fields(cement, supplier, status="cancelled"))                     # no time
    assert rejected_by_db(**order_fields(cement, supplier, cancelled_at=now))                       # ordered + time
    assert rejected_by_db(**order_fields(cement, supplier, movement=receipt(cement)))               # ordered + movement
    assert rejected_by_db(**order_fields(cement, supplier, status="received", movement=receipt(cement),
                                         cancelled_at=now))
    assert rejected_by_db(**order_fields(cement, supplier, status="cancelled", cancelled_at=now,
                                         movement=receipt(cement)))


def test_one_receipt_belongs_to_one_order(cement, supplier):
    movement = receipt(cement)
    PurchaseOrder.objects.create(**order_fields(cement, supplier, status="received", movement=movement))
    assert rejected_by_db(**order_fields(cement, supplier, status="received", movement=movement))


def test_supplier_with_orders_cannot_be_deleted(cement, supplier):
    PurchaseOrder.objects.create(**order_fields(cement, supplier))
    with pytest.raises(RestrictedError):
        supplier.delete()


def test_receipt_of_an_order_cannot_be_deleted_alone(cement, supplier):
    movement = receipt(cement)
    PurchaseOrder.objects.create(**order_fields(cement, supplier, status="received", movement=movement))
    with pytest.raises(RestrictedError):
        movement.delete()


def test_deleting_the_material_deletes_its_orders_and_receipts(cement, supplier):
    PurchaseOrder.objects.create(**order_fields(cement, supplier, status="received", movement=receipt(cement)))
    PurchaseOrder.objects.create(**order_fields(cement, supplier))
    cement.delete()
    assert not PurchaseOrder.objects.exists() and not MaterialMovement.objects.exists()
    assert Supplier.objects.filter(pk=supplier.pk).exists()


def test_deleting_the_company_account_deletes_everything(site, cement, supplier):
    PurchaseOrder.objects.create(**order_fields(cement, supplier, status="received", movement=receipt(cement)))
    PurchaseOrder.objects.create(**order_fields(cement, supplier))
    site.company.user.delete()
    assert not PurchaseOrder.objects.exists() and not Supplier.objects.exists()
    assert not MaterialMovement.objects.exists()


def test_admin_panel_is_read_only(admin_client, cement, supplier):
    order = PurchaseOrder.objects.create(**order_fields(cement, supplier))
    assert admin_client.get(f"{ADMIN}management/purchaseorder/").status_code == 200
    assert admin_client.get(f"{ADMIN}management/purchaseorder/add/").status_code == 403
    page = admin_client.get(f"{ADMIN}management/purchaseorder/{order.id}/change/")
    assert page.status_code == 200 and b'name="_save"' not in page.content
