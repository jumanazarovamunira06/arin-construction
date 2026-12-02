"""7B.2: schedule and forecast — pure date arithmetic, expected values worked out by hand (no database)."""
from datetime import date, timedelta

import pytest

from management.schedule import FloorFacts, build_schedule, plan_windows

START, DEADLINE = date(2026, 1, 1), date(2026, 12, 27)   # 360 days, 12 floors -> 30 days per floor


def plan(n_floors=12):
    return [FloorFacts(n, 0, None, None) for n in range(1, n_floors + 1)]


def facts(*specs, total=12):
    """specs: (number, progress, started, accepted) for floors that are not plain "plan"."""
    given = {s[0]: FloorFacts(*s) for s in specs}
    return [given.get(n, FloorFacts(n, 0, None, None)) for n in range(1, total + 1)]


# --- plan windows ------------------------------------------------------------------

def test_period_is_split_evenly_and_ends_on_the_deadline():
    windows = plan_windows(START, DEADLINE, 12)
    assert windows[0] == (date(2026, 1, 1), date(2026, 1, 31))
    assert windows[1] == (date(2026, 1, 31), date(2026, 3, 2))
    assert windows[-1][1] == DEADLINE


@pytest.mark.parametrize("count, days", [(1, 360), (12, 360), (200, 365), (7, 100), (12, 5)])
def test_windows_are_contiguous_and_cover_the_whole_period(count, days):
    deadline = START + timedelta(days=days)
    windows = plan_windows(START, deadline, count)
    assert len(windows) == count
    assert windows[0][0] == START and windows[-1][1] == deadline
    assert all(windows[i][1] == windows[i + 1][0] for i in range(count - 1))   # no gaps, no overlaps
    assert all(s <= e for s, e in windows)


# --- the main case: behind schedule --------------------------------------------------

def behind():
    floors = facts((1, 100, date(2026, 1, 1), date(2026, 2, 5)),
                   (2, 100, date(2026, 2, 5), date(2026, 3, 10)),
                   (3, 40, date(2026, 3, 10), None))
    return build_schedule(START, DEADLINE, floors, today=date(2026, 4, 1))   # day 90


def test_plan_versus_fact_when_behind():
    s = behind()
    assert s.status == "forecast"
    assert (s.planned_floors, s.built_floors) == (3.0, 2.4)
    assert s.lag_days == 18                         # 0.6 floor x 30 days


def test_forecast_when_behind():
    s = behind()
    assert s.days_per_floor == 37.5                 # 90 days / 2.4 floors
    assert s.forecast_finish == date(2027, 3, 27)   # 9.6 floors x 37.5 = 360 days after 1 Apr
    assert s.forecast_delay_days == 90
    assert s.days_to_deadline == 270


def test_floor_deviation_days():
    rows = {f.number: f for f in behind().floors}
    assert rows[1].deviation_days == 5              # accepted 5 Feb, planned end 31 Jan
    assert rows[2].deviation_days == 8              # accepted 10 Mar, planned end 2 Mar
    assert rows[3].deviation_days is None           # active, planned end is today: not late yet
    assert rows[4].deviation_days is None


def test_active_floor_past_its_planned_end_counts_as_late():
    floors = facts((1, 60, date(2026, 1, 1), None))
    s = build_schedule(START, DEADLINE, floors, today=date(2026, 2, 10))
    assert s.floors[0].deviation_days == 10         # planned end 31 Jan


# --- other situations -----------------------------------------------------------------

def test_ahead_of_schedule():
    floors = facts(*[(n, 100, date(2026, 1, 1), date(2026, 1, 1) + timedelta(days=22 * n)) for n in (1, 2, 3, 4)])
    s = build_schedule(START, DEADLINE, floors, today=date(2026, 4, 1))
    assert (s.planned_floors, s.built_floors, s.lag_days) == (3.0, 4.0, -30)
    assert s.days_per_floor == 22.5
    assert s.forecast_finish == date(2026, 9, 28)   # 8 floors x 22.5 = 180 days
    assert s.forecast_delay_days == -90
    assert s.floors[0].deviation_days == -8         # accepted 23 Jan, planned end 31 Jan


def test_not_started_before_the_start_date():
    s = build_schedule(START, DEADLINE, plan(), today=date(2025, 12, 20))
    assert s.status == "not_started"
    assert (s.planned_floors, s.built_floors, s.lag_days) == (0, 0, 0)
    assert isinstance(s.planned_floors, float) and isinstance(s.built_floors, float)   # same JSON type every time
    assert s.forecast_finish is None and s.days_per_floor is None
    assert s.days_to_deadline == 372


def test_not_started_after_the_start_date_is_already_behind():
    s = build_schedule(START, DEADLINE, plan(), today=date(2026, 3, 2))   # day 60
    assert s.status == "not_started" and s.planned_floors == 2.0 and s.lag_days == 60


def test_no_forecast_until_a_floor_is_accepted():
    floors = facts((1, 90, date(2026, 1, 1), None))
    s = build_schedule(START, DEADLINE, floors, today=date(2026, 1, 25))
    assert s.status == "no_forecast"
    assert s.built_floors == 0.9
    assert s.forecast_finish is None and s.forecast_delay_days is None and s.days_per_floor is None


def test_finished_uses_the_last_acceptance_date():
    floors = [FloorFacts(n, 100, date(2026, 1, 1), date(2026, 1, 1) + timedelta(days=25 * n)) for n in range(1, 13)]
    s = build_schedule(START, DEADLINE, floors, today=date(2027, 1, 15))
    assert s.status == "finished"
    assert s.forecast_finish == date(2026, 10, 28)  # 12 x 25 = 300 days after 1 Jan (day 301 of the year)
    assert s.forecast_delay_days == -60             # 28 Oct -> 27 Dec
    assert s.days_per_floor is None


def test_deadline_passed_and_not_finished():
    floors = facts((1, 100, date(2026, 1, 1), date(2026, 6, 1)), (2, 50, date(2026, 6, 1), None))
    s = build_schedule(START, DEADLINE, floors, today=date(2027, 1, 6))   # 10 days after the deadline
    assert s.days_to_deadline == -10
    assert s.planned_floors == 12.0                 # the plan is capped at all floors
    assert s.forecast_finish > DEADLINE and s.forecast_delay_days > 10


def test_floor_accepted_on_its_first_day_does_not_divide_by_zero():
    floors = facts((1, 100, date(2026, 1, 1), date(2026, 1, 1)), total=2)
    s = build_schedule(START, START + timedelta(days=60), floors, today=date(2026, 1, 1))
    assert s.days_per_floor == 1.0 and s.forecast_finish == date(2026, 1, 2)


def test_single_floor_site():
    floors = [FloorFacts(1, 30, date(2026, 1, 1), None)]
    s = build_schedule(START, START + timedelta(days=100), floors, today=date(2026, 1, 21))
    assert s.status == "no_forecast" and s.planned_floors == 0.2 and s.lag_days == -10


def test_floors_given_out_of_order_are_matched_to_their_own_window():
    floors = facts((1, 100, date(2026, 1, 1), date(2026, 2, 5)))
    s = build_schedule(START, DEADLINE, list(reversed(floors)), today=date(2026, 4, 1))
    assert [f.number for f in s.floors] == list(range(1, 13))
    assert s.floors[0].deviation_days == 5
