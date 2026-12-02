"""Schedule and forecast for one site — pure functions over dates, no database and no clock.

The caller passes "today" and the floors' dates already converted to the local (Tashkent) date,
so every case can be tested with exact dates.

    plan:      the period start_date..deadline split evenly between the floors
    planned:   how many floors should be built by today according to the plan
    built:     how many are built in fact (sum of floor percentages / 100)
    pace:      days per floor so far (since the first floor started)
    forecast:  today + remaining floors x pace, compared with the deadline
"""
from dataclasses import dataclass
from datetime import date, timedelta
from math import ceil

# Not enough data for an honest forecast until at least this many floors are accepted.
MIN_ACCEPTED_FOR_FORECAST = 1


@dataclass(frozen=True)
class FloorFacts:
    number: int
    progress: int                    # 0..100
    started_on: date | None
    accepted_on: date | None


@dataclass(frozen=True)
class FloorPlan:
    number: int
    plan_start: date
    plan_end: date
    deviation_days: int | None       # + late / - early; None while it is not late and not accepted


@dataclass(frozen=True)
class Schedule:
    status: str                      # not_started | no_forecast | forecast | finished
    start_date: date
    deadline: date
    days_to_deadline: int            # negative once the deadline has passed
    planned_floors: float            # floors that should be built by today
    built_floors: float              # floors built in fact
    lag_days: int                    # + behind the plan / - ahead of it
    days_per_floor: float | None     # actual pace
    forecast_finish: date | None
    forecast_delay_days: int | None  # + after the deadline / - before it
    floors: list[FloorPlan]


def plan_windows(start: date, deadline: date, count: int) -> list[tuple[date, date]]:
    """(plan_start, plan_end) per floor. Integer division: no rounding drift, the last floor ends on the deadline."""
    total = (deadline - start).days
    return [(start + timedelta(days=(n - 1) * total // count), start + timedelta(days=n * total // count))
            for n in range(1, count + 1)]


def _deviation(fact: FloorFacts, plan_end: date, today: date) -> int | None:
    if fact.accepted_on:
        return (fact.accepted_on - plan_end).days
    if today > plan_end:
        return (today - plan_end).days   # still not accepted after its planned end
    return None


def build_schedule(start: date, deadline: date, floors: list[FloorFacts], today: date) -> Schedule:
    count = len(floors)
    total_days = (deadline - start).days
    days_per_planned_floor = total_days / count
    windows = plan_windows(start, deadline, count)
    ordered = sorted(floors, key=lambda f: f.number)

    elapsed_share = min(max((today - start).days / total_days, 0.0), 1.0)   # floats, so JSON always has 0.0, not 0
    planned = elapsed_share * count
    built = sum(f.progress for f in floors) / 100
    lag_days = round((planned - built) * days_per_planned_floor)

    accepted = [f for f in floors if f.accepted_on]
    started = [f.started_on for f in floors if f.started_on]
    pace = finish = delay = None
    if len(accepted) == count:
        status = "finished"
        finish = max(f.accepted_on for f in accepted)
    elif not started:
        status = "not_started"
    elif len(accepted) < MIN_ACCEPTED_FOR_FORECAST:
        status = "no_forecast"
    else:
        status = "forecast"
        worked_days = max((today - min(started)).days, 1)   # a floor accepted on its first day is not "0 days"
        pace = worked_days / built
        finish = today + timedelta(days=ceil((count - built) * pace))
    if finish:
        delay = (finish - deadline).days

    return Schedule(
        status=status,
        start_date=start,
        deadline=deadline,
        days_to_deadline=(deadline - today).days,
        planned_floors=round(planned, 2),
        built_floors=round(built, 2),
        lag_days=lag_days,
        days_per_floor=round(pace, 1) if pace else None,
        forecast_finish=finish,
        forecast_delay_days=delay,
        floors=[FloorPlan(f.number, ps, pe, _deviation(f, pe, today)) for f, (ps, pe) in zip(ordered, windows)],
    )
