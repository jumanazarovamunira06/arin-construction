"""16.5: open purchase orders in the budget ("kutilayotgan xarajat") and the order tips."""
from datetime import date, timedelta
from decimal import Decimal

import pytest
from django.utils import timezone

from management.budget import Receipt, site_budget
from management.models import (
    Material, PurchaseOrder, Supplier, budget_of, cancel_order, materials_overview, place_order, receive_order,
    record_movement,
)
from management.recommendations import site_overview, usd
from test_recommendations import approved

D = Decimal
TODAY = timezone.localdate()
JAN = date(2026, 1, 1)


@pytest.fixture(autouse=True)
def temp_media(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path


# --- pure ---------------------------------------------------------------------------------------

def calc(receipts=(), ordered=(), budget="1000"):
    return site_budget(D(budget), D("0"), list(receipts), [], [], {}, list(ordered))


def test_without_orders_nothing_changes():
    b = calc(receipts=[Receipt(JAN, "Sement", D("1"), D("100"))])
    assert (b.ordered_usd, b.ordered_count, b.remaining_after_orders_usd) == (D("0.00"), 0, D("900.00"))
    assert b.warnings == ()


def test_open_orders_are_shown_apart_and_not_spent():
    b = calc(receipts=[Receipt(JAN, "Sement", D("1"), D("100"))], ordered=[D("200.005"), D("50")])
    assert (b.spent_usd, b.remaining_usd) == (D("100.00"), D("900.00"))     # unchanged by the orders
    assert (b.ordered_usd, b.ordered_count, b.remaining_after_orders_usd) == (D("250.01"), 2, D("649.99"))


def test_orders_that_would_break_the_budget_warn():
    assert "over_with_orders" in calc(receipts=[Receipt(JAN, "Sement", D("1"), D("700"))], ordered=[D("301")]).warnings
    assert "over_with_orders" not in calc(receipts=[Receipt(JAN, "Sement", D("1"), D("700"))],
                                          ordered=[D("300")]).warnings     # exactly the budget: not over


def test_already_over_budget_does_not_repeat_the_warning():
    b = calc(receipts=[Receipt(JAN, "Sement", D("1"), D("1000"))], ordered=[D("5")])
    assert "over_with_orders" not in b.warnings and "over_budget" in b.warnings


# --- from the database ---------------------------------------------------------------------------

@pytest.fixture
def site(db):
    return approved()


@pytest.fixture
def cement(site):
    return Material.objects.create(site=site, name="Sement", unit="t")


@pytest.fixture
def seller(site):
    return Supplier.objects.create(company=site.company, name="Sement Savdo")


def order(site, material, seller, quantity=10, price="100", expected=3):
    return place_order(site, material.pk, {"supplier": seller.pk, "quantity": quantity, "price_usd": price,
                                           "expected_date": (TODAY + timedelta(days=expected)).isoformat()})


def test_order_life_in_the_budget(site, cement, seller):
    first, second, third = order(site, cement, seller), order(site, cement, seller, 2, "50"), order(site, cement, seller)
    b = budget_of(site)
    assert (b.ordered_usd, b.ordered_count, b.spent_usd) == (D("2100.00"), 3, D("0.00"))
    receive_order(site, first.pk)                         # arrived: now spent, no longer expected
    cancel_order(site, third.pk)                          # cancelled: neither
    b = budget_of(site)
    assert (b.ordered_usd, b.ordered_count, b.spent_usd) == (D("100.00"), 1, D("1000.00"))
    assert b.remaining_after_orders_usd == site.budget_usd - D("1100.00")
    assert second.pk in PurchaseOrder.objects.filter(status="ordered").values_list("pk", flat=True)


def test_budget_api_has_the_order_fields(client, site, cement, seller):
    order(site, cement, seller)
    login = client.post("/api/auth/login/", {"username": "goldenhouse", "password": "Qurilish#2026"},
                        content_type="application/json").json()
    data = client.get(f"/api/sites/{site.pk}/budget/", HTTP_AUTHORIZATION=f"Bearer {login['access']}").json()
    assert (data["ordered_usd"], data["ordered_count"]) == (1000, 1)
    assert data["remaining_after_orders_usd"] == float(site.budget_usd) - 1000


def tips(site):
    return {t["code"]: t for t in site_overview(site)["tips"]}


def test_orders_over_budget_tip(site, cement, seller):
    order(site, cement, seller, quantity=1, price=str(site.budget_usd + 1))
    tip = tips(site)["budget_orders_over"]
    assert tip["level"] == "warn" and tip["link"] == "/orders"
    assert tip["text"] == f"Ochiq buyurtmalar ({usd(site.budget_usd + 1)}) kelsa, budjet {usd(D('1'))} ga oshadi."


def test_overdue_orders_tip(site, cement, seller):
    late = order(site, cement, seller)
    PurchaseOrder.objects.filter(pk=late.pk).update(expected_date=TODAY - timedelta(days=1))
    order(site, cement, seller)                           # on time: not counted
    tip = tips(site)["orders_overdue"]
    assert tip["level"] == "warn" and tip["link"] == "/orders"
    assert tip["text"] == "Kechikkan buyurtma: 1 ta (Sement) — yetkazib beruvchi bilan bog'laning."
    receive_order(site, late.pk)
    assert "orders_overdue" not in tips(site)


def test_low_stock_tip_says_an_order_is_on_its_way(site, cement, seller):
    record_movement(site, cement.pk, {"kind": "receipt", "quantity": 10, "date": (TODAY - timedelta(days=1)).isoformat()})
    record_movement(site, cement.pk, {"kind": "usage", "quantity": 9})
    assert materials_overview(site)[0]["low"]
    assert tips(site)["material_low"]["text"].endswith("— buyurtma bering.")
    order(site, cement, seller, expected=2)
    expected = (TODAY + timedelta(days=2)).strftime("%d.%m.%Y")
    assert tips(site)["material_low"]["text"].endswith(f"— buyurtma kutilmoqda ({expected}).")
