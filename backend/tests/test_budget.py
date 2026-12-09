"""11.6: the budget calculation — pure (management/budget.py) and fed from the database (budget_of)."""
from datetime import date, timedelta
from decimal import Decimal

import pytest
from django.utils import timezone

from management.budget import AHEAD_POINTS, KINDS, Expense, PayrollShare, Receipt, site_budget, warnings_for
from management.models import (
    Attendance, ExchangeRate, Floor, Material, MaterialMovement, SiteExpense, Worker, WorkerSalary, budget_of,
    built_percent, close_month, month_start, save_month_settings,
)
from test_payroll_rules import register

D = Decimal
JAN, FEB, MAR = date(2026, 1, 1), date(2026, 2, 1), date(2026, 3, 1)


def calc(receipts=(), payroll=(), expenses=(), rates=None, budget="100000", built="0"):
    return site_budget(D(budget), D(built), list(receipts), list(payroll), list(expenses), rates or {})


# --- pure: amounts -------------------------------------------------------------------------------

def test_empty_site_has_spent_nothing():
    b = calc()
    assert (b.spent_usd, b.remaining_usd, b.spent_percent, b.months, b.warnings) == (D("0.00"), D("100000"),
                                                                                     D("0.0"), (), ())
    assert b.by_kind == {k: D("0.00") for k in KINDS}


def test_materials_are_quantity_times_price_at_receipt_and_need_no_rate():
    b = calc(receipts=[Receipt(JAN, "Sement", D("2.5"), D("95.00")), Receipt(JAN, "Armatura", D("1.250"), D("700"))])
    (jan,) = b.months
    assert jan.kinds == {"materials": D("1112.50")}           # 237.50 + 875.00
    assert (jan.missing_rate, b.missing_rate_months, b.spent_usd) == (False, (), D("1112.50"))


def test_som_amounts_are_converted_with_their_own_months_rate():
    b = calc(payroll=[PayrollShare(JAN, True, D("12500000")), PayrollShare(FEB, True, D("12500000"))],
             expenses=[Expense(FEB, "equipment", D("2600000"))],
             rates={JAN: D("12500"), FEB: D("13000")})
    jan, feb = b.months
    assert jan.kinds == {"payroll": D("1000.00")}
    assert feb.kinds == {"payroll": D("961.54"), "equipment": D("200.00")}
    assert b.spent_usd == D("2161.54")


def test_every_expense_kind_has_its_own_column():
    b = calc(expenses=[Expense(JAN, k, D("1000000")) for k in ("equipment", "subcontract", "transport", "other")],
             rates={JAN: D("10000")})
    assert b.months[0].kinds == {"equipment": D("100.00"), "subcontract": D("100.00"), "transport": D("100.00"),
                                 "other": D("100.00")}
    assert b.by_kind["materials"] == b.by_kind["payroll"] == D("0.00")


def test_unknown_expense_kind_is_a_programming_error():
    with pytest.raises(ValueError):
        calc(expenses=[Expense(JAN, "fuel", D("1"))], rates={JAN: D("1")})


def test_rounding_happens_per_cell_and_every_total_adds_up():
    receipts = [Receipt(m, "Qum", D("0.333"), D("10.01")) for m in (JAN, FEB, MAR) for _ in range(3)]
    expenses = [Expense(m, k, D("1000001")) for m in (JAN, FEB, MAR) for k in ("equipment", "other")]
    payroll = [PayrollShare(m, True, D("3333333.33")) for m in (JAN, FEB, MAR)]
    b = calc(receipts, payroll, expenses, rates={JAN: D("12345.67"), FEB: D("12777.77"), MAR: D("13000.01")})
    for m in b.months:
        assert all(v == v.quantize(D("0.01")) for v in m.kinds.values())
        assert m.total_usd == sum(m.kinds.values())
    assert b.spent_usd == sum(m.total_usd for m in b.months) == sum(b.by_kind.values())
    assert b.remaining_usd == D("100000") - b.spent_usd


def test_materials_of_one_month_are_rounded_once_not_per_receipt():
    b = calc(receipts=[Receipt(JAN, "Qum", D("0.001"), D("4.00"))] * 3)   # 3 × 0.004 = 0.012 → 0.01, not 3 × 0.00
    assert b.months[0].kinds["materials"] == D("0.01")


# --- pure: what is left out ----------------------------------------------------------------------

def test_month_without_rate_is_listed_and_its_som_amounts_stay_out():
    b = calc(receipts=[Receipt(FEB, "Sement", D("1"), D("100"))],
             payroll=[PayrollShare(JAN, True, D("13000000")), PayrollShare(FEB, True, D("13000000"))],
             expenses=[Expense(FEB, "transport", D("1300000"))], rates={JAN: D("13000")})
    jan, feb = b.months
    assert (jan.missing_rate, feb.missing_rate) == (False, True)
    assert feb.kinds == {"materials": D("100.00"), "payroll": None, "transport": None}   # None, never 0
    assert feb.total_usd == D("100.00")
    assert b.missing_rate_months == (FEB,)
    assert b.spent_usd == D("1100.00")


def test_month_with_only_materials_needs_no_rate():
    b = calc(receipts=[Receipt(MAR, "Sement", D("1"), D("100"))])
    assert b.missing_rate_months == () and b.months[0].missing_rate is False


def test_open_payroll_is_an_estimate_outside_the_total():
    b = calc(payroll=[PayrollShare(JAN, True, D("13000000")), PayrollShare(FEB, False, D("6500000"), 2)],
             rates={JAN: D("13000"), FEB: D("13000")})
    jan, feb = b.months
    assert (jan.payroll_open, feb.payroll_open) == (False, True)
    assert feb.kinds == {} and feb.total_usd == D("0.00")
    assert (feb.payroll_estimate_usd, b.estimate_usd) == (D("500.00"), D("500.00"))
    assert (b.spent_usd, b.salary_missing) == (D("1000.00"), 2)


def test_open_payroll_without_rate_has_no_estimate_and_the_month_is_listed():
    b = calc(payroll=[PayrollShare(MAR, False, D("1000000"))])
    assert (b.months[0].payroll_estimate_usd, b.estimate_usd, b.missing_rate_months) == (None, D("0.00"), (MAR,))


def test_unpriced_receipts_are_counted_named_and_left_out():
    b = calc(receipts=[Receipt(JAN, "Sement", D("1"), None), Receipt(JAN, "Armatura", D("2"), None),
                       Receipt(FEB, "Sement", D("3"), None), Receipt(FEB, "Qum", D("1"), D("0"))])
    assert (b.unpriced_receipts, b.unpriced_materials) == (3, ("Armatura", "Sement"))
    assert b.spent_usd == D("0.00")
    assert [m.month for m in b.months] == [JAN, FEB]   # an unpriced month still shows up


def test_months_come_oldest_first():
    b = calc(receipts=[Receipt(MAR, "a", D("1"), D("1")), Receipt(JAN, "a", D("1"), D("1"))],
             expenses=[Expense(FEB, "other", D("1"))], rates={FEB: D("1")})
    assert [m.month for m in b.months] == [JAN, FEB, MAR]


# --- pure: percent and warnings ------------------------------------------------------------------

def test_over_budget_leaves_a_negative_remainder():
    b = calc(receipts=[Receipt(JAN, "a", D("1"), D("1500"))], budget="1000", built="100")
    assert (b.remaining_usd, b.spent_percent, b.warnings) == (D("-500.00"), D("150.0"), ("over_budget", "ahead_of_progress"))


@pytest.mark.parametrize("spent, expected", [("79.94", ()), ("79.95", ("budget_80",)), ("99.94", ("budget_80",)),
                                             ("99.95", ("over_budget",)), ("100", ("over_budget",))])
def test_budget_warnings_follow_the_shown_percent(spent, expected):
    b = calc(receipts=[Receipt(JAN, "a", D("1"), D(spent))], budget="100", built="100")
    assert b.warnings == expected


@pytest.mark.parametrize("spent, built, ahead", [("30", "20", False), ("30.1", "20", True), ("50", "39.9", True),
                                                 ("10", "50", False)])
def test_spending_far_ahead_of_construction_is_warned(spent, built, ahead):
    assert ("ahead_of_progress" in warnings_for(D(spent), D(built))) is ahead
    assert AHEAD_POINTS == D("10")


def test_both_kinds_of_warning_can_come_together():
    b = calc(receipts=[Receipt(JAN, "a", D("1"), D("85"))], budget="100", built="40")
    assert b.warnings == ("budget_80", "ahead_of_progress")


def test_percent_is_rounded_to_one_decimal():
    b = calc(receipts=[Receipt(JAN, "a", D("1"), D("1"))], budget="3")
    assert b.spent_percent == D("33.3")


# --- from the database ---------------------------------------------------------------------------

TODAY = timezone.localdate()
LAST = month_start(month_start(TODAY) - timedelta(days=1))


@pytest.fixture
def site(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path
    return register()


def twin(site):
    from sites.models import ConstructionSite
    other = ConstructionSite.objects.get(pk=site.pk)
    other.pk = other.id = None
    other._state.adding = True
    other.name, other.permit_number = "Blok B", "RX-TWIN-B"
    other.save()
    return other


@pytest.mark.django_db
def test_built_percent_is_the_average_of_the_floors(site):
    # the floors were made by the approval signal
    floors = list(Floor.objects.filter(site=site).order_by("number"))
    Floor.start(site.id, 1)
    Floor.set_progress(site.id, 1, 100)
    Floor.accept(site.id, 1)                 # 100 %
    Floor.start(site.id, 2)
    Floor.set_progress(site.id, 2, 55)
    expected = Decimal(str(round(155 / len(floors), 1)))
    assert built_percent(site) == expected


@pytest.mark.django_db
def test_built_percent_without_floors_is_zero(site):
    Floor.objects.filter(site=site).delete()
    assert built_percent(site) == D("0")


@pytest.mark.django_db
def test_budget_of_collects_the_sites_own_costs_only(site):
    other = twin(site)
    rival = register(username="rival", company_name="Rival Build", company_tin="111222333",
                     site_permit_number="RX-RIVAL-1")
    company = site.company
    ExchangeRate.objects.create(company=company, month=LAST, uzs_per_usd=D("13000"))
    ExchangeRate.objects.create(company=rival.company, month=LAST, uzs_per_usd=D("1"))   # must not be used

    cement = Material.objects.create(site=site, name="Sement", unit="t", price_usd=D("95"))
    MaterialMovement.objects.create(material=cement, kind="receipt", quantity=D("2"), date=LAST, price_usd=D("90"))
    MaterialMovement.objects.create(material=cement, kind="receipt", quantity=D("1"), date=LAST, price_usd=None)
    MaterialMovement.objects.create(material=cement, kind="usage", quantity=D("1"), date=LAST)   # not a cost
    sand = Material.objects.create(site=other, name="Qum", unit="t", price_usd=D("10"))
    MaterialMovement.objects.create(material=sand, kind="receipt", quantity=D("5"), date=LAST, price_usd=D("10"))

    SiteExpense.objects.create(site=site, date=LAST, kind="equipment", amount_uzs=D("1300000"))
    SiteExpense.objects.create(site=other, date=LAST, kind="equipment", amount_uzs=D("9900000"))

    ali = Worker.objects.create(company=company, full_name="Ali", trade="concrete")
    WorkerSalary.objects.create(worker=ali, month=LAST, monthly_uzs=D("2600000"))
    Attendance.objects.create(site=site, worker=ali, date=LAST, status="present", hours=D("8"))
    Attendance.objects.create(site=other, worker=ali, date=LAST + timedelta(days=1), status="present", hours=D("8"))
    save_month_settings(company, LAST, {"work_days": 26, "overtime_coefficient": "1"})
    close_month(company, LAST)

    b = budget_of(site)
    (month,) = b.months
    assert month.month == LAST and month.uzs_per_usd == D("13000")
    assert month.kinds == {"materials": D("180.00"), "payroll": D("7.69"), "equipment": D("100.00")}
    assert b.spent_usd == D("287.69")
    assert (b.unpriced_receipts, b.unpriced_materials) == (1, ("Sement",))
    assert b.budget_usd == site.budget_usd


@pytest.mark.django_db
def test_budget_of_shows_the_open_month_as_an_estimate(site):
    company = site.company
    ali = Worker.objects.create(company=company, full_name="Ali", trade="concrete")
    WorkerSalary.objects.create(worker=ali, month=LAST, monthly_uzs=D("2600000"))
    Attendance.objects.create(site=site, worker=ali, date=LAST, status="present", hours=D("8"))
    save_month_settings(company, LAST, {"work_days": 26, "overtime_coefficient": "1"})
    ExchangeRate.objects.create(company=company, month=LAST, uzs_per_usd=D("10000"))
    b = budget_of(site)
    assert (b.spent_usd, b.estimate_usd, b.months[0].payroll_open) == (D("0.00"), D("10.00"), True)


@pytest.mark.django_db
def test_budget_of_lists_a_month_without_rate(site):
    SiteExpense.objects.create(site=site, date=LAST, kind="transport", amount_uzs=D("500000"))
    b = budget_of(site)
    assert (b.missing_rate_months, b.spent_usd) == ((LAST,), D("0.00"))
