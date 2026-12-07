"""One worker's pay for one month — a pure function, no database and no clock (like costs.py and schedule.py).

Phase 10 decisions (docs/PROGRESS.md):

    base          = monthly salary x "present" days / the month's work days               (P3)
    hourly        = monthly salary / (work days x 8)
    overtime h    = for every "present" day, the hours above 8, added up                  (P5)
    overtime      = overtime h x hourly x the company's coefficient
    total         = base + overtime

Sick, leave and absent days are not paid (P3). Amounts are in so'm, rounded to the tiyin once, on the worker's
totals; the per-site shares are then split from those totals so that they always add up to them exactly.
A worker without a salary gets None amounts ("salary not entered"), never 0.
"""
from collections import defaultdict
from dataclasses import dataclass
from decimal import ROUND_DOWN, ROUND_HALF_UP, Decimal

TIYIN = Decimal("0.01")
DAY_HOURS = Decimal("8")
PRESENT = "present"   # Attendance.Status.PRESENT — not imported, so this module stays free of Django


@dataclass(frozen=True)
class Day:
    site_id: int
    status: str        # present | absent | sick | leave
    hours: Decimal     # > 0 only when present


@dataclass(frozen=True)
class SiteShare:
    site_id: int
    present_days: int
    overtime_hours: Decimal
    base_uzs: Decimal | None
    overtime_uzs: Decimal | None
    total_uzs: Decimal | None


@dataclass(frozen=True)
class WorkerPay:
    monthly_uzs: Decimal | None
    present_days: int
    overtime_hours: Decimal
    base_uzs: Decimal | None       # None: the salary is not entered
    overtime_uzs: Decimal | None
    total_uzs: Decimal | None
    sites: tuple[SiteShare, ...]   # in site id order, only sites with a present day

    @property
    def salary_missing(self) -> bool:
        return self.monthly_uzs is None


def money(value: Decimal) -> Decimal:
    return value.quantize(TIYIN, rounding=ROUND_HALF_UP)


def split(total: Decimal, weights: list) -> list[Decimal]:
    """Split a rounded amount in proportion to the weights so that the parts add up to `total` exactly.

    Every part is first cut down to the tiyin; the tiyins left over (fewer than the number of parts) go one each to
    the largest weights, the first of equal ones — a part only ever gains from rounding, never loses."""
    whole = sum(weights)
    if not whole:
        return [Decimal("0.00") for _ in weights]
    parts = [(total * Decimal(w) / Decimal(whole)).quantize(TIYIN, rounding=ROUND_DOWN) for w in weights]
    left_over = int((total - sum(parts)) / TIYIN)
    for i in sorted(range(len(weights)), key=lambda i: (-weights[i], i))[:left_over]:
        parts[i] += TIYIN
    return parts


def site_shares(base: Decimal | None, overtime: Decimal | None, days: list[Day]) -> tuple[SiteShare, ...]:
    """Split a worker's month amounts over the sites: base by present days, overtime by overtime hours (B4).

    The parts add up to `base` and `overtime` exactly. Used for live pay and, later, for the stored amounts of a
    closed month — same days and same amounts give the same split. None amounts (no salary) give None parts."""
    site_days: dict[int, int] = defaultdict(int)
    site_overtime: dict[int, Decimal] = defaultdict(Decimal)
    for day in days:
        if day.status != PRESENT:
            continue
        site_days[day.site_id] += 1
        site_overtime[day.site_id] += max(day.hours - DAY_HOURS, Decimal("0"))
    site_ids = sorted(site_days)
    if base is None:
        return tuple(SiteShare(s, site_days[s], site_overtime[s], None, None, None) for s in site_ids)
    base_parts = split(base, [site_days[s] for s in site_ids])
    overtime_parts = split(overtime, [site_overtime[s] for s in site_ids])
    return tuple(SiteShare(s, site_days[s], site_overtime[s], b, o, b + o)
                 for s, b, o in zip(site_ids, base_parts, overtime_parts))


def worker_pay(monthly_uzs: Decimal | None, work_days: int, overtime_coefficient: Decimal, days: list[Day]) -> WorkerPay:
    """days: the worker's attendance in the month (any sites). work_days >= 1, overtime_coefficient >= 1."""
    if work_days < 1:
        raise ValueError("work_days must be at least 1")
    if overtime_coefficient < 1:
        raise ValueError("overtime_coefficient must be at least 1")

    present = [d for d in days if d.status == PRESENT]
    present_days = len(present)
    overtime_hours = sum((max(d.hours - DAY_HOURS, Decimal("0")) for d in present), Decimal("0"))

    if monthly_uzs is None:
        return WorkerPay(None, present_days, overtime_hours, None, None, None, site_shares(None, None, days))

    base = money(monthly_uzs * present_days / work_days)
    hourly = monthly_uzs / (work_days * DAY_HOURS)   # not rounded: rounding happens once, on the result
    overtime = money(overtime_hours * hourly * overtime_coefficient)
    return WorkerPay(monthly_uzs, present_days, overtime_hours, base, overtime, base + overtime,
                     site_shares(base, overtime, days))
