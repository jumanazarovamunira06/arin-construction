"""7D.2: material add / edit / delete, the received-used book (stock never below zero on any day), days left."""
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
    Material, MaterialMovement, add_material, delete_material, delete_movement, edit_material,
    materials_overview, record_movement,
)
from registration_payload import registration_data
from sites.models import ConstructionSite

pytestmark = pytest.mark.django_db
TODAY = timezone.localdate()


def ago(days):
    return TODAY - timedelta(days=days)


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
def rival_site():
    return approve(register(username="rival", company_tin="111222333", site_permit_number="RX-RIVAL-1"))


@pytest.fixture
def cement(site):
    return Material.objects.create(site=site, name="Sement M400", unit="t")


def move(material, kind, quantity, day=TODAY):
    return MaterialMovement.objects.create(material=material, kind=kind, quantity=Decimal(str(quantity)), date=day)


def errors_of(func, *args):
    with pytest.raises(ValidationError) as exc:
        func(*args)
    return exc.value.message_dict


# --- add / edit / delete a material ---------------------------------------------------

def test_add_material_cleans_the_name_and_keeps_the_price(site):
    m = add_material(site, {"name": "  Armatura   A500C ", "unit": "t", "price_usd": "780.50"})
    assert (m.name, m.unit, m.price_usd, m.site) == ("Armatura A500C", "t", Decimal("780.50"), site)


@pytest.mark.parametrize("price", [None, ""])
def test_price_is_optional(site, price):
    assert add_material(site, {"name": "Qum", "unit": "m3", "price_usd": price}).price_usd is None


def test_duplicate_name_in_any_case_is_reported_under_name(site, cement):
    assert errors_of(add_material, site, {"name": "SEMENT  m400", "unit": "kg"}) == {
        "name": ["Bu ob'ektda shu nomli material bor."]}


def test_same_name_on_another_company_site_is_fine(rival_site, cement):
    add_material(rival_site, {"name": "Sement M400", "unit": "t"})


@pytest.mark.parametrize("data, errors", [
    ({"name": "", "unit": "t"}, {"name"}),
    ({"name": "   ", "unit": "t"}, {"name"}),
    ({"name": 5, "unit": "t"}, {"name"}),
    ({"name": "Bo'yoq", "unit": "bucket"}, {"unit"}),
    ({"name": "Bo'yoq"}, {"unit"}),
    ({"name": "Bo'yoq", "unit": "litre", "price_usd": "abc"}, {"price_usd"}),
    ({"name": "Bo'yoq", "unit": "litre", "price_usd": -1}, {"price_usd"}),
    ({"name": "Bo'yoq", "unit": "litre", "price_usd": "1.234"}, {"price_usd"}),
    ({"name": "Bo'yoq", "unit": "litre", "price_usd": True}, {"price_usd"}),
    ({"name": "Bo'yoq", "unit": "litre", "price_usd": "1e12"}, {"price_usd"}),
])
def test_bad_material_data_is_refused_with_field_errors(site, data, errors):
    assert set(errors_of(add_material, site, data)) == errors
    assert not Material.objects.exists()


def test_messages_are_uzbek(site):
    assert errors_of(add_material, site, {"name": "X", "unit": "t", "price_usd": "-5"}) == {
        "price_usd": ["Narx 0 yoki undan katta, ko'pi bilan 2 xonali kasr bo'lsin."]}
    # stripped to "" before the model sees it: the field's own "required" message, once
    assert errors_of(add_material, site, {"name": "   ", "unit": "t"}) == {"name": ["Bu maydon bo'sh bo'lmasligi kerak."]}
    assert errors_of(add_material, site, ["not", "a", "dict"]) == {"material": ["Ma'lumot obyekt ko'rinishida yuborilsin."]}


def test_pending_site_cannot_keep_materials(site):
    site.status = ConstructionSite.Status.PENDING
    assert errors_of(add_material, site, {"name": "Qum", "unit": "m3"}) == {
        "site": ["Materiallar faqat tasdiqlangan ob'ekt uchun yuritiladi."]}


def test_edit_material(site, cement):
    m = edit_material(site, cement.pk, {"name": "Sement M500", "price_usd": 101})
    assert (m.name, m.unit, m.price_usd) == ("Sement M500", "t", Decimal("101"))


def test_edit_to_an_existing_name_is_refused(site, cement):
    sand = add_material(site, {"name": "Qum", "unit": "m3"})
    assert errors_of(edit_material, site, sand.pk, {"name": "sement m400"}) == {"name": ["Bu ob'ektda shu nomli material bor."]}


def test_edit_keeps_its_own_name(site, cement):
    edit_material(site, cement.pk, {"name": "Sement M400", "price_usd": 90})


def test_unit_can_change_only_while_there_are_no_movements(site, cement):
    assert edit_material(site, cement.pk, {"unit": "kg"}).unit == "kg"
    move(cement, "receipt", 40)
    assert errors_of(edit_material, site, cement.pk, {"unit": "t"}) == {
        "unit": ["Yozuvlari bor materialning birligini o'zgartirib bo'lmaydi."]}
    edit_material(site, cement.pk, {"unit": "kg", "name": "Sement"})      # same unit: fine


def test_material_of_another_site_is_not_found(site, rival_site):
    theirs = Material.objects.create(site=rival_site, name="Maxfiy material", unit="t")
    for func, args in [(edit_material, ({"name": "X"},)), (delete_material, ()), (record_movement, ({"kind": "receipt", "quantity": 1},))]:
        with pytest.raises(Material.DoesNotExist):
            func(site, theirs.pk, *args)
    assert Material.objects.get(pk=theirs.pk).name == "Maxfiy material"


def test_delete_material_only_without_history(site, cement):
    sand = add_material(site, {"name": "Qum", "unit": "m3"})
    delete_material(site, sand.pk)
    move(cement, "receipt", 10)
    assert errors_of(delete_material, site, cement.pk) == {"material": ["Yozuvlari bor materialni o'chirib bo'lmaydi."]}
    assert Material.objects.filter(pk=cement.pk).exists()


# --- received / used --------------------------------------------------------------------

def test_receipt_defaults_to_today_and_strips_the_note(site, cement):
    m = record_movement(site, cement.pk, {"kind": "receipt", "quantity": "40", "note": "  Yuk mashinasi #12 "})
    assert (m.kind, m.quantity, m.date, m.note) == ("receipt", Decimal("40"), TODAY, "Yuk mashinasi #12")


def test_usage_up_to_the_stock_is_allowed(site, cement):
    move(cement, "receipt", 6)
    record_movement(site, cement.pk, {"kind": "usage", "quantity": 2.5})
    record_movement(site, cement.pk, {"kind": "usage", "quantity": "3.5"})     # exactly the rest
    assert materials_overview(site)[0]["stock"] == 0


def test_usage_over_the_stock_is_refused_with_how_much_is_left(site, cement):
    move(cement, "receipt", "4.5")
    assert errors_of(record_movement, site, cement.pk, {"kind": "usage", "quantity": 5}) == {"quantity": [
        f"Omborda yetarli emas: {TODAY:%d.%m.%Y} sanasida ko'pi bilan 4,5 t ishlatish mumkin."]}
    assert cement.movements.count() == 1


def test_usage_before_the_delivery_arrived_is_refused(site, cement):
    move(cement, "receipt", 10, ago(2))
    errors = errors_of(record_movement, site, cement.pk, {"kind": "usage", "quantity": 3, "date": ago(4).isoformat()})
    assert errors == {"quantity": [f"Omborda yetarli emas: {ago(4):%d.%m.%Y} sanasida ko'pi bilan 0 t ishlatish mumkin."]}


def test_back_dated_usage_must_not_break_a_later_day(site, cement):
    # 10 came 3 days ago, 8 used yesterday: only 2 can still be used on the day in between
    move(cement, "receipt", 10, ago(3))
    move(cement, "usage", 8, ago(1))
    assert errors_of(record_movement, site, cement.pk, {"kind": "usage", "quantity": 5, "date": ago(2).isoformat()}) == {
        "quantity": [f"Omborda yetarli emas: {ago(2):%d.%m.%Y} sanasida ko'pi bilan 2 t ishlatish mumkin."]}
    record_movement(site, cement.pk, {"kind": "usage", "quantity": 2, "date": ago(2).isoformat()})


def test_a_later_receipt_does_not_cover_an_earlier_use(site, cement):
    move(cement, "receipt", 5, ago(5))
    move(cement, "receipt", 100, TODAY)
    assert "quantity" in errors_of(record_movement, site, cement.pk, {"kind": "usage", "quantity": 6, "date": ago(3).isoformat()})


def test_receipt_and_usage_on_the_same_day(site, cement):
    record_movement(site, cement.pk, {"kind": "receipt", "quantity": 10})
    record_movement(site, cement.pk, {"kind": "usage", "quantity": 10})


@pytest.mark.parametrize("data, field, message", [
    ({"kind": "return", "quantity": 1}, "kind", "Turini tanlang: keldi yoki ishlatildi."),
    ({"quantity": 1}, "kind", "Turini tanlang: keldi yoki ishlatildi."),
    ({"kind": "receipt", "quantity": 0}, "quantity", "Miqdor 0 dan katta, ko'pi bilan 3 xonali kasr bo'lsin."),
    ({"kind": "receipt", "quantity": -2}, "quantity", "Miqdor 0 dan katta, ko'pi bilan 3 xonali kasr bo'lsin."),
    ({"kind": "receipt", "quantity": "1.2345"}, "quantity", "Miqdor 0 dan katta, ko'pi bilan 3 xonali kasr bo'lsin."),
    ({"kind": "receipt", "quantity": "1e10"}, "quantity", "Miqdor 0 dan katta, ko'pi bilan 3 xonali kasr bo'lsin."),
    ({"kind": "receipt", "quantity": "abc"}, "quantity", "Miqdor son ko'rinishida yozilsin."),
    ({"kind": "receipt", "quantity": True}, "quantity", "Miqdor son ko'rinishida yozilsin."),
    ({"kind": "receipt", "quantity": "NaN"}, "quantity", "Miqdor son ko'rinishida yozilsin."),
    ({"kind": "receipt"}, "quantity", "Miqdor son ko'rinishida yozilsin."),
    ({"kind": "receipt", "quantity": 1, "date": "02.12.2026"}, "date", "Sana YYYY-MM-DD formatida bo'lsin."),
    ({"kind": "receipt", "quantity": 1, "date": "2026-13-01"}, "date", "Sana YYYY-MM-DD formatida bo'lsin."),
    ({"kind": "receipt", "quantity": 1, "date": "1999-01-01"}, "date", "Sana YYYY-MM-DD formatida bo'lsin."),
    ({"kind": "receipt", "quantity": 1, "date": 20261202}, "date", "Sana YYYY-MM-DD formatida bo'lsin."),
    ({"kind": "receipt", "quantity": 1, "date": (TODAY + timedelta(days=1)).isoformat()}, "date",
     "Kelajakdagi kun uchun yozib bo'lmaydi."),
    ({"kind": "receipt", "quantity": 1, "note": 5}, "note", "Matn ko'rinishida yozing."),
    ({"kind": "receipt", "quantity": 1, "note": "x" * 301}, "note", None),
])
def test_bad_movement_data(site, cement, data, field, message):
    errors = errors_of(record_movement, site, cement.pk, data)
    assert list(errors) == [field]
    if message:
        assert errors[field] == [message]
    assert not cement.movements.exists()


def test_pending_site_cannot_record(site, cement):
    site.status = ConstructionSite.Status.PENDING
    assert "site" in errors_of(record_movement, site, cement.pk, {"kind": "receipt", "quantity": 1})


# --- deleting an entry --------------------------------------------------------------------

def test_deleting_a_usage_is_always_fine(site, cement):
    move(cement, "receipt", 10, ago(1))
    used = move(cement, "usage", 10)
    delete_movement(site, used.pk)
    assert materials_overview(site)[0]["stock"] == 10


def test_deleting_a_receipt_that_was_used_is_refused_naming_the_day(site, cement):
    arrived = move(cement, "receipt", 10, ago(2))
    move(cement, "usage", 4, ago(1))
    assert errors_of(delete_movement, site, arrived.pk) == {"movement": [
        f"Bu yozuvni o'chirib bo'lmaydi: {ago(1):%d.%m.%Y} kuni qoldiq manfiy bo'lib qoladi (-4 t)."]}
    assert cement.movements.count() == 2


def test_deleting_a_receipt_covered_by_another_one_is_fine(site, cement):
    first = move(cement, "receipt", 10, ago(3))
    move(cement, "receipt", 10, ago(3))
    move(cement, "usage", 6, ago(1))
    delete_movement(site, first.pk)


def test_movement_of_another_site_is_not_found(site, rival_site):
    theirs = Material.objects.create(site=rival_site, name="Maxfiy material", unit="t")
    entry = move(theirs, "receipt", 5)
    with pytest.raises(MaterialMovement.DoesNotExist):
        delete_movement(site, entry.pk)
    with pytest.raises(MaterialMovement.DoesNotExist):
        delete_movement(site, 999999)
    assert MaterialMovement.objects.filter(pk=entry.pk).exists()


# --- stock and days left --------------------------------------------------------------------

def test_overview_of_a_material_without_movements(site, cement):
    row = materials_overview(site)[0]
    assert (row["material"], row["stock"], row["daily_use"], row["days_left"], row["low"]) == (cement, 0, None, None, False)


def test_days_left_uses_the_last_seven_days(site, cement):
    move(cement, "receipt", 100, ago(10))
    move(cement, "usage", 30, ago(8))     # outside the window: lowers the stock, not the pace
    move(cement, "usage", 14, ago(2))
    move(cement, "usage", 7, TODAY)
    row = materials_overview(site)[0]
    assert row["stock"] == 49
    assert row["daily_use"] == 3                       # 21 / 7
    assert round(row["days_left"], 2) == Decimal("16.33") and not row["low"]


def test_a_new_material_is_divided_by_its_own_days_not_seven(site, cement):
    move(cement, "receipt", 10, ago(1))
    move(cement, "usage", 4, TODAY)
    row = materials_overview(site)[0]
    assert row["daily_use"] == 2 and row["days_left"] == 3 and not row["low"]    # exactly 3: not "fewer than 3"


def test_low_stock_is_flagged(site, cement):
    move(cement, "receipt", 10, ago(1))
    move(cement, "usage", 5, TODAY)
    row = materials_overview(site)[0]
    assert row["days_left"] == 2 and row["low"]


def test_nothing_used_lately_means_unknown_pace(site, cement):
    move(cement, "receipt", 10, ago(20))
    move(cement, "usage", 5, ago(10))
    row = materials_overview(site)[0]
    assert row["stock"] == 5 and row["days_left"] is None and not row["low"]


def test_empty_stock_with_recent_use_is_low(site, cement):
    move(cement, "receipt", 6, ago(1))
    move(cement, "usage", 6, TODAY)
    row = materials_overview(site)[0]
    assert row["stock"] == 0 and row["days_left"] == 0 and row["low"]


def test_overview_shows_only_this_site(site, rival_site, cement):
    Material.objects.create(site=rival_site, name="Maxfiy material", unit="t")
    assert [r["material"] for r in materials_overview(site)] == [cement]


def test_overview_is_sorted_by_name_ignoring_case(site, cement):
    # GROUP BY queries drop Meta.ordering: the order must be explicit
    for name in ("qum", "Armatura", "beton"):
        Material.objects.create(site=site, name=name, unit="t")
    assert [r["material"].name for r in materials_overview(site)] == ["Armatura", "beton", "qum", "Sement M400"]


def test_overview_on_a_past_day_ignores_later_movements(site, cement):
    move(cement, "receipt", 10, ago(5))
    move(cement, "usage", 4, ago(1))
    assert materials_overview(site, today=ago(3))[0]["stock"] == 10


# --- two uses at the same moment ----------------------------------------------------------

@pytest.mark.django_db(transaction=True)  # real commits, so two connections can see each other
def test_two_uses_at_once_cannot_spend_the_same_stock(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path
    site = approve(register())
    cement = Material.objects.create(site=site, name="Sement", unit="t")
    move(cement, "receipt", 6)
    first_saved = threading.Barrier(2)
    results = {}

    def first():
        try:
            with transaction.atomic():
                record_movement(site, cement.pk, {"kind": "usage", "quantity": 5})
                first_saved.wait()
                time.sleep(0.5)                       # not committed yet: the second use runs meanwhile
            results["first"] = "saved"
        finally:
            connection.close()

    def second():
        try:
            first_saved.wait()
            record_movement(site, cement.pk, {"kind": "usage", "quantity": 5})
            results["second"] = "saved"
        except ValidationError as exc:
            results["second"] = exc.message_dict
        finally:
            connection.close()

    threads = [threading.Thread(target=first), threading.Thread(target=second)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=10)

    assert results == {"first": "saved", "second": {"quantity": [
        f"Omborda yetarli emas: {TODAY:%d.%m.%Y} sanasida ko'pi bilan 1 t ishlatish mumkin."]}}
    assert sum(m.quantity for m in cement.movements.filter(kind="usage")) == 5
