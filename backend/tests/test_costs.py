"""7E.2: the delay cost (pure) and its labor input from attendance (hours per calendar day)."""
from datetime import timedelta
from decimal import Decimal

import pytest
from django.utils import timezone

from accounts.serializers import RegistrationSerializer
from management.costs import DelayCost, delay_cost
from management.models import Attendance, Worker, labor_hours_per_day
from registration_payload import registration_data
from sites.models import ConstructionSite

D = Decimal
TODAY = timezone.localdate()


def ago(days):
    return TODAY - timedelta(days=days)


# --- delay_cost: pure ------------------------------------------------------------------------

def test_late_with_every_rate_known():
    cost = delay_cost(10, labor_hours_per_day=D("40"), labor_usd_hour=D("5"), machinery_usd_day=D("300"),
                      penalty_usd_day=D("500"))
    assert cost == DelayCost("late", 10, D("200.00"), D("300.00"), D("500.00"),
                             D("2000.00"), D("3000.00"), D("5000.00"), D("10000.00"), ())


def test_one_day_late():
    cost = delay_cost(1, D("8"), D("10"), D("100"), D("50"))
    assert (cost.delay_days, cost.total_usd) == (1, D("230.00"))


def test_a_missing_rate_is_unknown_not_zero():
    cost = delay_cost(10, D("40"), D("5"), None, D("500"))
    assert cost.machinery_usd is None and cost.machinery_usd_per_day is None
    assert cost.total_usd == D("7000.00")                  # only the known parts
    assert cost.missing == ("machinery",)


def test_no_attendance_yet_makes_labor_unknown():
    cost = delay_cost(5, None, D("5"), D("100"), D("0"))
    assert cost.labor_usd is None and cost.missing == ("labor",)
    assert cost.penalty_usd == D("0.00") and cost.total_usd == D("500.00")    # a 0 rate is known: 0


def test_nothing_known_means_no_total():
    cost = delay_cost(7, None, None, None, None)
    assert cost.total_usd is None and cost.missing == ("labor", "machinery", "penalty")


@pytest.mark.parametrize("days", [0, -12])
def test_on_time_costs_nothing_whatever_the_rates(days):
    cost = delay_cost(days, None, None, D("300"), None)
    assert (cost.status, cost.delay_days, cost.total_usd, cost.missing) == ("on_time", 0, D("0.00"), ())
    assert cost.labor_usd == cost.machinery_usd == cost.penalty_usd == D("0.00")
    assert cost.machinery_usd_per_day == D("300.00")       # still shown: what a day of delay would cost


def test_no_forecast_leaves_the_cost_unknown():
    cost = delay_cost(None, D("16"), D("5"), D("300"), D("500"))
    assert (cost.status, cost.delay_days, cost.total_usd, cost.missing) == ("no_forecast", 0, None, ())
    assert cost.labor_usd is None and cost.penalty_usd is None
    assert (cost.labor_usd_per_day, cost.machinery_usd_per_day) == (D("80.00"), D("300.00"))


def test_cents_are_rounded_half_up():
    cost = delay_cost(3, D("22") / 3, D("4.75"), None, None)      # 7.333… h/day x $4.75 = 34.8333…
    assert cost.labor_usd_per_day == D("34.83")
    # from the shown per-day figure, so the page adds up: $34.83 x 3 = $104.49 (not 104.50 from 34.8333…)
    assert cost.labor_usd == D("104.49")
    assert delay_cost(1, D("1"), D("0.125"), None, None).labor_usd == D("0.13")


# --- labor_hours_per_day: from attendance -------------------------------------------------------

@pytest.fixture(autouse=True)
def temp_media(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path


@pytest.fixture
def site(db):
    serializer = RegistrationSerializer(data=registration_data())
    assert serializer.is_valid(), serializer.errors
    return serializer.save()


@pytest.fixture
def crew(site):
    return [Worker.objects.create(company=site.company, full_name=f"Ishchi {i}", trade="helper") for i in range(3)]


def mark(site, worker, day, hours=8, status="present"):
    Attendance.objects.create(worker=worker, site=site, date=day, status=status,
                              hours=D(str(hours)) if status == "present" else D("0"))


def test_no_attendance_is_unknown(site):
    assert labor_hours_per_day(site) is None


def test_only_today_is_not_a_complete_day(site, crew):
    mark(site, crew[0], TODAY)
    assert labor_hours_per_day(site) is None


def test_started_yesterday_is_divided_by_one_day(site, crew):
    for w in crew:
        mark(site, w, ago(1))
    mark(site, crew[0], TODAY, hours=12)          # today is ignored
    assert labor_hours_per_day(site) == D("24")


def test_started_three_days_ago_is_divided_by_three(site, crew):
    mark(site, crew[0], ago(3), 9)
    mark(site, crew[1], ago(2), 9)                # ago(1): nobody worked — still a day of the window
    assert labor_hours_per_day(site) == D("6")


def test_window_is_the_last_seven_complete_days_including_sundays(site, crew):
    mark(site, crew[0], ago(20), 10)              # before the window: not counted, but the site is "old"
    for days in range(1, 7):                      # six working days x 2 people x 8 h = 96 h, one day off
        mark(site, crew[0], ago(days))
        mark(site, crew[1], ago(days))
    assert labor_hours_per_day(site) == D("96") / 7


def test_only_present_hours_count(site, crew):
    mark(site, crew[0], ago(1), 8)
    mark(site, crew[1], ago(1), status="sick")
    assert labor_hours_per_day(site) == D("8")


def test_an_old_site_with_no_recent_work_is_zero_not_unknown(site, crew):
    mark(site, crew[0], ago(30))
    assert labor_hours_per_day(site) == D("0")


def test_other_sites_of_the_company_are_not_counted(site, crew):
    twin = ConstructionSite.objects.get(pk=site.pk)
    twin.pk = twin.id = None
    twin._state.adding = True
    twin.name, twin.permit_number = "Ikkinchi ob'ekt", "RX-TWIN-2"
    twin.save()
    mark(site, crew[0], ago(1), 8)
    mark(twin, crew[1], ago(1), 10)
    assert labor_hours_per_day(site) == D("8") and labor_hours_per_day(twin) == D("10")


def test_the_day_can_be_given(site, crew):
    mark(site, crew[0], ago(10), 8)
    assert labor_hours_per_day(site, today=ago(9)) == D("8")
