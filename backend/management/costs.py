"""Delay cost of one site — a pure function, no database and no clock (like schedule.py).

The MVP's "golden triangle", fed with the site's real data:

    delay days  = days the forecast finish falls after the deadline (schedule.py)
    labor       = delay days x labor hours per calendar day (attendance) x labor rate per hour
    machinery   = delay days x machinery rent per day
    penalty     = delay days x contract penalty per day
    total       = the sum of the parts that are known

A rate the company has not entered makes its part None ("unknown"), never 0: an empty field must not
read as "this delay costs nothing". The total then covers only the known parts and `missing` names the rest.
"""
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

CENT = Decimal("0.01")
PARTS = ("labor", "machinery", "penalty")


@dataclass(frozen=True)
class DelayCost:
    status: str                          # no_forecast | on_time | late
    delay_days: int                      # > 0 only when late
    labor_usd_per_day: Decimal | None    # what one more calendar day costs, part by part
    machinery_usd_per_day: Decimal | None
    penalty_usd_per_day: Decimal | None
    labor_usd: Decimal | None            # the same x delay days
    machinery_usd: Decimal | None
    penalty_usd: Decimal | None
    total_usd: Decimal | None            # sum of the known parts; None when none is known
    missing: tuple[str, ...]             # parts that could not be computed (no rate / no attendance yet)


def money(value: Decimal) -> Decimal:
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def _per_day(rate: Decimal | None, factor: Decimal | None = Decimal("1")) -> Decimal | None:
    return None if rate is None or factor is None else money(rate * factor)


def delay_cost(forecast_delay_days: int | None, labor_hours_per_day: Decimal | None,
               labor_usd_hour: Decimal | None, machinery_usd_day: Decimal | None,
               penalty_usd_day: Decimal | None) -> DelayCost:
    """forecast_delay_days: schedule.forecast_delay_days (None while there is no forecast yet).
    labor_hours_per_day: worked hours per calendar day on the site (None while there is no attendance)."""
    per_day = {
        "labor": _per_day(labor_usd_hour, labor_hours_per_day),
        "machinery": _per_day(machinery_usd_day),
        "penalty": _per_day(penalty_usd_day),
    }
    if forecast_delay_days is None or forecast_delay_days <= 0:
        # no forecast: the delay itself is unknown; on time: nothing is lost, whatever the rates
        status = "no_forecast" if forecast_delay_days is None else "on_time"
        zero = None if status == "no_forecast" else Decimal("0.00")
        return DelayCost(status, 0, per_day["labor"], per_day["machinery"], per_day["penalty"],
                         zero, zero, zero, zero, ())
    days = Decimal(forecast_delay_days)
    # from the rounded per-day figures, so what the page shows adds up: $34.83 x 3 days = $104.49
    parts = {name: None if value is None else money(value * days) for name, value in per_day.items()}
    known = [v for v in parts.values() if v is not None]
    return DelayCost(
        "late", forecast_delay_days, per_day["labor"], per_day["machinery"], per_day["penalty"],
        parts["labor"], parts["machinery"], parts["penalty"],
        money(sum(known, Decimal("0"))) if known else None,
        tuple(name for name in PARTS if parts[name] is None),
    )
