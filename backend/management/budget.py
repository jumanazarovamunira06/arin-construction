"""Budget of one site — a pure function, no database and no clock (like costs.py and schedule.py).

Phase 11 decisions (docs/PROGRESS.md):

    materials  = receipt quantity x the price at receipt (USD already, needs no rate)             (B2)
    payroll    = the site's share of closed months, so'm -> USD at that month's rate            (B4, B1)
    expenses   = equipment / subcontract / transport / other, so'm -> USD at that month's rate   (B3, B1)
    spent      = the sum of the above; remaining = budget - spent (negative when over)
    warnings   = 80 % and 100 % of the budget; spent % more than 10 points ahead of built %     (B5)
    ordered    = open purchase orders (quantity x price), NOT in spent: they are not paid for yet (16.5).
                 An order that arrived is already a priced receipt above, so it is never counted twice.
                 over_with_orders: still under the budget, but not once the open orders arrive.

A month without a rate leaves its so'm amounts out (None, never 0) and is listed in missing_rate_months.
The open month's payroll is an estimate: shown on its own, never in the spent total.
Rounding happens once, per month x kind cell; every total is a sum of cells, so the table always adds up.
"""
from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

CENT = Decimal("0.01")
KINDS = ("materials", "payroll", "equipment", "subcontract", "transport", "other")
EXPENSE_KINDS = KINDS[2:]   # SiteExpense.Kind values — not imported, so this module stays free of Django
WARN_PERCENT = Decimal("80")
OVER_PERCENT = Decimal("100")
AHEAD_POINTS = Decimal("10")


@dataclass(frozen=True)
class Receipt:
    month: date
    material: str
    quantity: Decimal
    price_usd: Decimal | None   # None: price unknown, left out and reported


@dataclass(frozen=True)
class PayrollShare:
    month: date
    closed: bool
    total_uzs: Decimal
    salary_missing: int = 0


@dataclass(frozen=True)
class Expense:
    month: date
    kind: str                   # one of EXPENSE_KINDS
    amount_uzs: Decimal


@dataclass(frozen=True)
class MonthCost:
    month: date
    uzs_per_usd: Decimal | None
    kinds: dict                     # kind -> USD; None: so'm amount without a rate; kinds with nothing are absent
    total_usd: Decimal              # known cells only
    payroll_open: bool              # the month's payroll is not closed yet
    payroll_estimate_usd: Decimal | None   # open month only (None without a rate); not in total_usd
    missing_rate: bool


@dataclass(frozen=True)
class Budget:
    budget_usd: Decimal
    spent_usd: Decimal
    remaining_usd: Decimal
    spent_percent: Decimal          # 1 decimal
    built_percent: Decimal
    by_kind: dict                   # kind -> USD, every kind present
    months: tuple[MonthCost, ...]   # oldest first
    estimate_usd: Decimal           # open payroll months that have a rate
    salary_missing: int             # workers without a salary in the open months
    missing_rate_months: tuple[date, ...]
    unpriced_receipts: int
    unpriced_materials: tuple[str, ...]
    warnings: tuple[str, ...]       # budget_80 | over_budget, ahead_of_progress, over_with_orders
    ordered_usd: Decimal = Decimal("0.00")      # open orders, not in spent_usd
    ordered_count: int = 0
    remaining_after_orders_usd: Decimal | None = None


def money(value: Decimal) -> Decimal:
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def warnings_for(spent_percent: Decimal, built_percent: Decimal, over_with_orders: bool = False) -> tuple[str, ...]:
    found = []
    if spent_percent >= OVER_PERCENT:
        found.append("over_budget")
    elif spent_percent >= WARN_PERCENT:
        found.append("budget_80")
    if spent_percent - built_percent > AHEAD_POINTS:
        found.append("ahead_of_progress")
    if over_with_orders:
        found.append("over_with_orders")
    return tuple(found)


def site_budget(budget_usd: Decimal, built_percent: Decimal, receipts: list[Receipt], payroll: list[PayrollShare],
                expenses: list[Expense], rates: dict, ordered: list[Decimal] = ()) -> Budget:
    """rates: month (first day) -> so'm per 1 USD. budget_usd > 0; built_percent 0..100.
    ordered: the USD total of each open purchase order."""
    materials_usd: dict[date, Decimal] = defaultdict(Decimal)
    uzs: dict[date, dict[str, Decimal]] = defaultdict(lambda: defaultdict(Decimal))
    open_uzs: dict[date, Decimal] = {}
    salary_missing = 0
    unpriced = [r for r in receipts if r.price_usd is None]

    for r in receipts:
        if r.price_usd is not None:
            materials_usd[r.month] += r.quantity * r.price_usd
    for p in payroll:
        if p.closed:
            uzs[p.month]["payroll"] += p.total_uzs
        else:
            open_uzs[p.month] = open_uzs.get(p.month, Decimal("0")) + p.total_uzs
            salary_missing += p.salary_missing
    for e in expenses:
        if e.kind not in EXPENSE_KINDS:
            raise ValueError(f"unknown expense kind: {e.kind}")
        uzs[e.month][e.kind] += e.amount_uzs

    months = []
    for month in sorted({r.month for r in receipts} | set(uzs) | set(open_uzs)):
        rate = rates.get(month)
        kinds = {}
        if month in materials_usd:
            kinds["materials"] = money(materials_usd[month])
        for kind, amount in uzs.get(month, {}).items():
            kinds[kind] = money(amount / rate) if rate else None
        estimate = None
        if month in open_uzs and rate:
            estimate = money(open_uzs[month] / rate)
        months.append(MonthCost(
            month, rate, {k: kinds[k] for k in KINDS if k in kinds},
            sum((v for v in kinds.values() if v is not None), Decimal("0.00")),
            month in open_uzs, estimate,
            not rate and (month in uzs or month in open_uzs)))

    by_kind = {k: sum((m.kinds.get(k) or Decimal("0") for m in months), Decimal("0.00")) for k in KINDS}
    spent = sum((m.total_usd for m in months), Decimal("0.00"))
    spent_percent = (spent * 100 / budget_usd).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
    ordered_usd = sum((money(total) for total in ordered), Decimal("0.00"))
    after_orders = budget_usd - spent - ordered_usd
    return Budget(
        budget_usd=budget_usd, spent_usd=spent, remaining_usd=budget_usd - spent,
        spent_percent=spent_percent, built_percent=built_percent, by_kind=by_kind, months=tuple(months),
        estimate_usd=sum((m.payroll_estimate_usd for m in months if m.payroll_estimate_usd is not None),
                         Decimal("0.00")),
        salary_missing=salary_missing,
        missing_rate_months=tuple(m.month for m in months if m.missing_rate),
        unpriced_receipts=len(unpriced), unpriced_materials=tuple(sorted({r.material for r in unpriced})),
        warnings=warnings_for(spent_percent, built_percent,
                              over_with_orders=spent < budget_usd and ordered_usd > 0 and after_orders < 0),
        ordered_usd=ordered_usd, ordered_count=len(ordered), remaining_after_orders_usd=after_orders,
    )
