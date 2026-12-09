"""11.9: budget tips in "Bugun nima qilish kerak" — one test per case, links, and nothing from another company."""
from datetime import timedelta
from decimal import Decimal

import pytest
from django.utils import timezone

from management.models import ExchangeRate, Floor, Material, MaterialMovement, SiteExpense, month_start
from management.recommendations import site_overview, usd
from test_recommendations import approved

pytestmark = pytest.mark.django_db
TODAY = timezone.localdate()
LAST = month_start(month_start(TODAY) - timedelta(days=1))
D = Decimal
BUDGET_CODES = {"budget_over", "budget_80", "spend_ahead", "budget_rate_missing", "receipt_price_missing"}
MONTHS = ("Yanvar", "Fevral", "Mart", "Aprel", "May", "Iyun", "Iyul", "Avgust", "Sentabr", "Oktabr", "Noyabr", "Dekabr")


@pytest.fixture(autouse=True)
def temp_media(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path


@pytest.fixture
def site():
    return approved()          # 12 floors, nothing built yet


def spend(site, share, name="Sement", price=True):
    """A receipt worth `share` of the budget (USD, no rate needed)."""
    material = Material.objects.create(site=site, name=name, unit="t")
    MaterialMovement.objects.create(material=material, kind="receipt", quantity=D("1"), date=LAST,
                                    price_usd=(site.budget_usd * D(share)).quantize(D("0.01")) if price else None)


def build(site, floors):
    for n in range(1, floors + 1):
        Floor.start(site.id, n)
        Floor.set_progress(site.id, n, 100)
        Floor.accept(site.id, n)


def budget_tips(site):
    return {t["code"]: t for t in site_overview(site)["tips"] if t["code"] in BUDGET_CODES}


def test_fresh_site_has_no_budget_tip(site):
    assert budget_tips(site) == {}


def test_80_percent_spent_is_a_warning_with_what_is_left(site):
    build(site, 10)                       # 83,3 % built: spending is not ahead
    spend(site, "0.8")
    tips = budget_tips(site)
    assert set(tips) == {"budget_80"}
    assert tips["budget_80"]["level"] == "warn" and tips["budget_80"]["link"] == "/budget"
    assert tips["budget_80"]["text"] == f"Budjetning 80% sarflandi — qoldi {usd(site.budget_usd * D('0.2'))}."


def test_below_80_percent_is_quiet(site):
    build(site, 10)
    spend(site, "0.799")
    assert budget_tips(site) == {}


def test_over_budget_is_red_and_says_how_much_over(site):
    build(site, 12)                       # all built, yet 125 % spent: also 25 points ahead (B5)
    spend(site, "1.25")
    tips = budget_tips(site)
    assert set(tips) == {"budget_over", "spend_ahead"}
    assert tips["budget_over"]["level"] == "danger"
    assert tips["budget_over"]["text"] == (f"Budjet tugadi: 125% sarflandi ({usd(site.budget_usd * D('1.25'))}), "
                                           f"ortiqcha {usd(site.budget_usd * D('0.25'))}.")
    assert site_overview(site)["tips"][0]["code"] == "budget_over"          # red goes first


def test_spending_ahead_of_construction_is_a_warning(site):
    build(site, 1)                        # 8,3 % built
    spend(site, "0.2")
    tips = budget_tips(site)
    assert set(tips) == {"spend_ahead"}
    assert tips["spend_ahead"]["level"] == "warn"
    assert tips["spend_ahead"]["text"] == ("Xarajat qurilishdan oldinda: sarflangan 20%, qurilgan 8,3%. "
                                           "Xarajatlarni tekshiring.")


def test_spending_level_with_construction_is_quiet(site):
    build(site, 3)                        # 25 % built
    spend(site, "0.3")                    # 5 points ahead: fine
    assert budget_tips(site) == {}


def test_month_without_rate_is_an_info_tip_naming_the_month(site):
    SiteExpense.objects.create(site=site, date=LAST, kind="transport", amount_uzs=D("1000000"))
    tip = budget_tips(site)["budget_rate_missing"]
    assert tip["level"] == "info" and tip["link"] == "/budget"
    assert tip["text"] == f"Kurs kiritilmagan: {MONTHS[LAST.month - 1]} {LAST.year} — so'mdagi xarajatlar budjetga kirmadi."
    ExchangeRate.objects.create(company=site.company, month=LAST, uzs_per_usd=D("12800"))
    assert "budget_rate_missing" not in budget_tips(site)


def test_receipt_without_price_is_an_info_tip_naming_the_materials(site):
    spend(site, "0", name="Sement", price=False)
    spend(site, "0", name="Armatura", price=False)
    tip = budget_tips(site)["receipt_price_missing"]
    assert tip["level"] == "info" and tip["link"] == "/materials"
    assert tip["text"] == "Narxsiz kirim: 2 ta (Armatura, Sement) — budjetga kirmadi."


def test_budget_warning_removes_all_good(site):
    build(site, 10)
    spend(site, "0.9")
    codes = [t["code"] for t in site_overview(site)["tips"]]
    assert "budget_80" in codes and "all_good" not in codes


def test_another_companys_budget_does_not_reach_our_tips(site):
    rival = approved(username="rival", company_tin="111222333", site_permit_number="RX-RIVAL-1")
    spend(rival, "2")
    spend(rival, "0", name="Maxfiy", price=False)
    SiteExpense.objects.create(site=rival, date=LAST, kind="other", amount_uzs=D("1"))
    assert budget_tips(site) == {}
    assert set(budget_tips(rival)) == {"budget_over", "spend_ahead", "budget_rate_missing", "receipt_price_missing"}
