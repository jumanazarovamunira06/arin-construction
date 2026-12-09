"""13.5: an edit reaches everything that reads the site — budget and its warnings, the schedule and forecast,
the delay cost and today's tips, the built percentage. Nothing is cached: each figure is computed from the site."""
from datetime import timedelta
from decimal import Decimal

import pytest

from management.models import Floor, Material, MaterialMovement, budget_of, month_start
from management.recommendations import overview_payload, site_overview
from management.serializers import floors_payload
from registration_payload import TODAY
from sites.editing import edit_site
from test_recommendations import approved

pytestmark = pytest.mark.django_db
D = Decimal
REASON = "Shartnomaga qo'shimcha kelishuv"
LAST = month_start(month_start(TODAY) - timedelta(days=1))


@pytest.fixture(autouse=True)
def temp_media(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path


@pytest.fixture
def site():
    return approved()          # budget 4 500 000 $, 12 floors, start today, deadline in 500 days


def edit(site, **data):
    edit_site(site.company, site.id, {**data, "reason": REASON}, site.company.user)
    site.refresh_from_db()


def spend(site, usd):
    material = Material.objects.create(site=site, name="Sement", unit="t")
    MaterialMovement.objects.create(material=material, kind="receipt", quantity=D("1"), date=LAST, price_usd=D(usd))


def budget_codes(site):
    return {t["code"] for t in site_overview(site)["tips"] if t["code"].startswith("budget")}


def accept(site, *numbers):
    for n in numbers:
        Floor.start(site.id, n)
        Floor.set_progress(site.id, n, 100)
        Floor.accept(site.id, n)


def test_a_bigger_budget_lowers_the_spent_share_and_clears_the_warning(site):
    spend(site, "3825000")                                    # 85 % of 4.5 M
    before = budget_of(site)
    assert (before.spent_percent, before.warnings[0]) == (D("85.0"), "budget_80")
    assert "budget_80" in budget_codes(site)

    edit(site, budget_usd="9000000")
    after = budget_of(site)
    assert (after.budget_usd, after.spent_percent, after.remaining_usd) == (D("9000000.00"), D("42.5"), D("5175000.00"))
    assert "budget_80" not in after.warnings and "budget_80" not in budget_codes(site)


def test_a_smaller_budget_raises_the_over_budget_warning(site):
    spend(site, "3825000")
    edit(site, budget_usd="3000000")
    assert budget_of(site).warnings[0] == "over_budget" and "budget_over" in budget_codes(site)


def test_a_closer_deadline_turns_the_forecast_late_and_the_cost_appears(site):
    accept(site, 1)                                           # 1 of 12 accepted today: ~1 day a floor
    before = floors_payload(site)["schedule"]
    assert before["status"] == "forecast" and before["forecast_delay_days"] < 0
    assert overview_payload(site)["cost"]["status"] == "on_time"

    edit(site, deadline=(TODAY + timedelta(days=5)).isoformat())
    after = floors_payload(site)["schedule"]
    assert after["deadline"] == (TODAY + timedelta(days=5)).isoformat()
    assert after["forecast_finish"] == before["forecast_finish"]               # the work itself did not change
    assert after["forecast_delay_days"] == before["forecast_delay_days"] + 495 > 0             # 500 -> 5 days
    cost = overview_payload(site)["cost"]
    assert (cost["status"], cost["delay_days"]) == ("late", after["forecast_delay_days"])


def test_a_later_start_moves_the_plan(site):
    new_start = TODAY + timedelta(days=30)
    edit(site, start_date=new_start.isoformat())
    schedule = floors_payload(site)["schedule"]
    assert schedule["start_date"] == new_start.isoformat()
    first = floors_payload(site)["floors"][0]
    assert first["plan_start"] == new_start.isoformat()


def test_fewer_floors_raise_the_built_percentage_everywhere(site):
    accept(site, 1)
    assert floors_payload(site)["summary"]["progress"] == 8.3 and budget_of(site).built_percent == D("8.3")
    edit(site, floors=4)
    summary = floors_payload(site)["summary"]
    assert (summary["total"], summary["progress"]) == (4, 25.0)
    assert budget_of(site).built_percent == D("25.0")
    assert floors_payload(site)["site"]["floors"] == 4


def test_a_new_name_shows_on_the_site_pages(site):
    edit(site, name="Yunusobod Siti — Blok A1")
    assert floors_payload(site)["site"]["name"] == overview_payload(site)["site"]["name"] == "Yunusobod Siti — Blok A1"
