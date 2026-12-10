"""16.3: supplier rules and the order life: placed -> arrived (one receipt) or cancelled."""
import threading
import time
from datetime import timedelta
from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import connection, transaction
from django.utils import timezone

from accounts.serializers import RegistrationSerializer
from management.models import (
    Material, MaterialMovement, OrderStateError, PurchaseOrder, Supplier, add_supplier, cancel_order,
    delete_material, delete_movement, edit_supplier, materials_overview, place_order, receive_order,
    set_supplier_active,
)
from registration_payload import registration_data
from sites.models import ConstructionSite

pytestmark = pytest.mark.django_db
TODAY = timezone.localdate()


def days(n):
    return (TODAY + timedelta(days=n)).isoformat()


def register(**overrides):
    serializer = RegistrationSerializer(data=registration_data(**overrides))
    assert serializer.is_valid(), serializer.errors
    return serializer.save()


def approve(site):
    admin = get_user_model().objects.filter(is_superuser=True).first() or \
        get_user_model().objects.create_superuser(username="boss", password="Str0ngPass!")
    return ConstructionSite.review(site.id, admin, approve=True)


@pytest.fixture(autouse=True)
def temp_media(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path


@pytest.fixture
def site():
    return approve(register())


@pytest.fixture
def other_site():
    return approve(register(username="other", company_tin="111222333", site_permit_number="RX-OTHER-1"))


@pytest.fixture
def cement(site):
    return Material.objects.create(site=site, name="Sement M400", unit="t", price_usd=Decimal("95"))


@pytest.fixture
def supplier(site):
    return Supplier.objects.create(company=site.company, name="Sement Savdo")


def order_data(seller, **overrides):
    return {"supplier": seller.pk, "quantity": 20, "price_usd": "92.50", "expected_date": days(3)} | overrides


def errors_of(call):
    with pytest.raises(ValidationError) as error:
        call()
    return error.value.message_dict


# --- suppliers ------------------------------------------------------------------------------

def test_add_and_edit_supplier(site):
    supplier = add_supplier(site.company, {"name": " Sement  Savdo ", "phone": "+998901234567", "note": " naqd "})
    assert (supplier.name, supplier.phone, supplier.note) == ("Sement Savdo", "+998901234567", "naqd")
    edited = edit_supplier(site.company, supplier.pk, {"note": "o'tkazma"})
    assert edited.name == "Sement Savdo" and edited.note == "o'tkazma"


def test_supplier_errors_are_under_their_fields(site, supplier):
    assert errors_of(lambda: add_supplier(site.company, {"name": "sement savdo"})) == {
        "name": ["Bu nomli yetkazib beruvchi bor."]}
    assert "phone" in errors_of(lambda: add_supplier(site.company, {"name": "Yangi", "phone": "123"}))
    assert errors_of(lambda: add_supplier(site.company, {"name": 5})) == {"name": ["Matn ko'rinishida yozing."]}
    assert "name" in errors_of(lambda: add_supplier(site.company, {}))
    assert "supplier" in errors_of(lambda: add_supplier(site.company, ["not", "a", "dict"]))


def test_rename_to_an_existing_name_is_refused(site, supplier):
    other = add_supplier(site.company, {"name": "Temir Savdo"})
    assert errors_of(lambda: edit_supplier(site.company, other.pk, {"name": "SEMENT SAVDO"})) == {
        "name": ["Bu nomli yetkazib beruvchi bor."]}


def test_archive_and_bring_back(site, supplier):
    assert set_supplier_active(site.company, supplier.pk, False).is_active is False
    assert set_supplier_active(site.company, supplier.pk, True).is_active is True
    assert "is_active" in errors_of(lambda: set_supplier_active(site.company, supplier.pk, "no"))


def test_another_companys_supplier_is_not_found(other_site, supplier):
    with pytest.raises(Supplier.DoesNotExist):
        edit_supplier(other_site.company, supplier.pk, {"name": "Buzilgan"})
    with pytest.raises(Supplier.DoesNotExist):
        set_supplier_active(other_site.company, supplier.pk, False)
    supplier.refresh_from_db()
    assert supplier.name == "Sement Savdo" and supplier.is_active


# --- placing an order ---------------------------------------------------------------------

def test_place_order(site, cement, supplier):
    order = place_order(site, cement.pk, order_data(supplier, note=" tez ", supplier=str(supplier.pk)))
    assert order.status == "ordered" and order.quantity == 20 and order.price_usd == Decimal("92.50")
    assert order.expected_date.isoformat() == days(3) and order.note == "tez" and order.supplier == supplier
    assert not cement.movements.exists()          # nothing arrived yet: stock unchanged


def test_expected_date_today_is_allowed(site, cement, supplier):
    assert place_order(site, cement.pk, order_data(supplier, expected_date=days(0))).expected_date == TODAY


def test_all_field_errors_come_at_once(site, cement):
    assert errors_of(lambda: place_order(site, cement.pk, {"note": 3})) == {
        "supplier": ["Yetkazib beruvchini tanlang."],
        "quantity": ["Miqdor son ko'rinishida yozilsin."],
        "price_usd": ["Narxni yozing."],
        "expected_date": ["Kutilgan sanani tanlang."],
        "note": ["Matn ko'rinishida yozing."],
    }


@pytest.mark.parametrize("overrides, field, message", [
    ({"quantity": 0}, "quantity", "Miqdor 0 dan katta, ko'pi bilan 3 xonali kasr bo'lsin."),
    ({"price_usd": "-1"}, "price_usd", "Narx 0 yoki undan katta, ko'pi bilan 2 xonali kasr bo'lsin."),
    ({"price_usd": "abc"}, "price_usd", "Narx son ko'rinishida yozilsin."),
    ({"expected_date": days(-1)}, "expected_date", "Kutilgan sana bugundan oldin bo'lmasin."),
    ({"expected_date": "12.12.2026"}, "expected_date", "Sana YYYY-MM-DD formatida bo'lsin."),
    ({"supplier": True}, "supplier", "Yetkazib beruvchini tanlang."),
    ({"supplier": 999999}, "supplier", "Yetkazib beruvchini tanlang."),
])
def test_bad_order_fields(site, cement, supplier, overrides, field, message):
    assert errors_of(lambda: place_order(site, cement.pk, order_data(supplier, **overrides))) == {field: [message]}


def test_archived_and_foreign_suppliers_get_the_same_answer(site, other_site, cement, supplier):
    foreign = Supplier.objects.create(company=other_site.company, name="Begona Savdo")
    set_supplier_active(site.company, supplier.pk, False)
    for candidate in (supplier, foreign):
        assert errors_of(lambda: place_order(site, cement.pk, order_data(candidate))) == {
            "supplier": ["Yetkazib beruvchini tanlang."]}
    assert not PurchaseOrder.objects.exists()


def test_material_of_another_site_is_not_found(other_site, cement, supplier):
    with pytest.raises(Material.DoesNotExist):
        place_order(other_site, cement.pk, order_data(supplier))


def test_not_approved_site_cannot_order():
    pending = register()
    material = Material.objects.create(site=pending, name="Sement", unit="t")
    supplier = Supplier.objects.create(company=pending.company, name="Savdo")
    assert "site" in errors_of(lambda: place_order(pending, material.pk, order_data(supplier)))


# --- arrived / cancelled -------------------------------------------------------------------

@pytest.fixture
def order(site, cement, supplier):
    return place_order(site, cement.pk, order_data(supplier))


def test_arrival_adds_one_receipt_with_the_order_price(site, cement, order):
    received = receive_order(site, order.pk)
    movement = received.movement
    assert received.status == "received"
    assert (movement.kind, movement.quantity, movement.price_usd, movement.date) == (
        "receipt", Decimal("20"), Decimal("92.50"), TODAY)
    assert movement.note == f"Buyurtma #{order.pk} — Sement Savdo"
    assert materials_overview(site)[0]["stock"] == 20


@pytest.mark.parametrize("day, message", [
    (days(1), "Kelajakdagi kun uchun yozib bo'lmaydi."),
    (days(-1), f"Kelgan sana buyurtma berilgan kundan ({TODAY:%d.%m.%Y}) oldin bo'lmasin."),
    ("yesterday", "Sana YYYY-MM-DD formatida bo'lsin."),
])
def test_bad_arrival_dates(site, order, day, message):
    assert errors_of(lambda: receive_order(site, order.pk, {"date": day})) == {"date": [message]}
    order.refresh_from_db()
    assert order.status == "ordered" and not MaterialMovement.objects.exists()


def test_cancel(site, order):
    cancelled = cancel_order(site, order.pk)
    assert cancelled.status == "cancelled" and cancelled.cancelled_at and cancelled.movement is None
    assert not MaterialMovement.objects.exists()


@pytest.mark.parametrize("first, second", [
    (receive_order, receive_order), (receive_order, cancel_order),
    (cancel_order, receive_order), (cancel_order, cancel_order),
])
def test_only_an_open_order_can_change(site, order, first, second):
    first(site, order.pk)
    with pytest.raises(OrderStateError):
        second(site, order.pk)
    assert MaterialMovement.objects.count() == (1 if first is receive_order else 0)


def test_order_of_another_site_is_not_found(other_site, order):
    for action in (receive_order, cancel_order):
        with pytest.raises(PurchaseOrder.DoesNotExist):
            action(other_site, order.pk)
    order.refresh_from_db()
    assert order.status == "ordered"


def test_archived_suppliers_open_order_can_still_arrive(site, supplier, order):
    set_supplier_active(site.company, supplier.pk, False)
    assert receive_order(site, order.pk).status == "received"


# --- what the existing material rules now refuse ------------------------------------------

def test_receipt_of_an_order_cannot_be_deleted(site, order):
    movement = receive_order(site, order.pk).movement
    assert errors_of(lambda: delete_movement(site, movement.pk)) == {
        "movement": ["Bu yozuv buyurtmadan kelgan, uni o'chirib bo'lmaydi."]}
    assert MaterialMovement.objects.filter(pk=movement.pk).exists()


def test_material_with_an_order_cannot_be_deleted(site, cement, order):
    assert errors_of(lambda: delete_material(site, cement.pk)) == {
        "material": ["Buyurtmasi bor materialni o'chirib bo'lmaydi."]}


# --- two "arrived" clicks at the same moment -------------------------------------------------

@pytest.mark.django_db(transaction=True)  # real commits, so two connections can see each other
def test_two_arrivals_at_once_add_stock_once(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path
    site = approve(register())
    cement = Material.objects.create(site=site, name="Sement", unit="t")
    supplier = Supplier.objects.create(company=site.company, name="Savdo")
    order = place_order(site, cement.pk, order_data(supplier))
    first_locked = threading.Barrier(2)
    results = {}

    def first():
        try:
            with transaction.atomic():
                receive_order(site, order.pk)
                first_locked.wait()
                time.sleep(0.5)                       # not committed yet: the second click runs meanwhile
            results["first"] = "received"
        finally:
            connection.close()

    def second():
        try:
            first_locked.wait()
            receive_order(site, order.pk)
            results["second"] = "received"
        except OrderStateError as exc:
            results["second"] = str(exc)
        finally:
            connection.close()

    threads = [threading.Thread(target=first), threading.Thread(target=second)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=10)

    assert results == {"first": "received",
                       "second": "Buyurtma «Keldi» holatida: uni o'zgartirib bo'lmaydi."}
    assert cement.movements.count() == 1
