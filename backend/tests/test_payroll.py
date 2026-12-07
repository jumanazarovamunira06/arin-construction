"""10.4: payroll.worker_pay — one worker's month, a pure function (no database)."""
from decimal import Decimal

import pytest

from management.payroll import Day, money, split, worker_pay

D = Decimal
SALARY = D("6000000")


def present(site=1, hours="8"):
    return Day(site, "present", D(hours))


def other(status, site=1):
    return Day(site, status, D("0"))


def test_the_worked_example_from_the_plan():
    days = [present() for _ in range(23)] + [present(hours="14.5")]           # 24 days, 6.5 h over 8 on one of them
    pay = worker_pay(SALARY, 26, D("1"), days)
    assert (pay.present_days, pay.overtime_hours) == (24, D("6.5"))
    assert (pay.base_uzs, pay.overtime_uzs, pay.total_uzs) == (D("5538461.54"), D("187500.00"), D("5725961.54"))
    assert not pay.salary_missing


def test_full_attendance_is_the_full_salary():
    pay = worker_pay(SALARY, 26, D("1"), [present() for _ in range(26)])
    assert (pay.base_uzs, pay.overtime_uzs, pay.total_uzs) == (D("6000000.00"), D("0.00"), D("6000000.00"))


def test_extra_days_beyond_the_work_days_are_paid_at_the_day_rate():   # approved: no cap
    pay = worker_pay(SALARY, 26, D("1"), [present() for _ in range(27)])
    assert pay.base_uzs == money(SALARY * 27 / 26) == D("6230769.23")


@pytest.mark.parametrize("status", ["absent", "sick", "leave"])
def test_only_present_days_are_paid(status):
    pay = worker_pay(SALARY, 26, D("1"), [present() for _ in range(20)] + [other(status) for _ in range(6)])
    assert pay.present_days == 20 and pay.base_uzs == D("4615384.62")


def test_no_present_day_means_zero_not_missing():
    pay = worker_pay(SALARY, 26, D("1"), [other("sick")])
    assert (pay.present_days, pay.base_uzs, pay.total_uzs, pay.sites) == (0, D("0.00"), D("0.00"), ())


def test_overtime_is_counted_per_day_above_8_hours():
    days = [present(hours="10"), present(hours="7.5"), present(hours="8"), present(hours="12.5")]
    assert worker_pay(SALARY, 26, D("1"), days).overtime_hours == D("6.5")   # 2 + 0 + 0 + 4.5; 7.5 does not offset


def test_short_days_still_count_as_a_whole_present_day():
    assert worker_pay(SALARY, 26, D("1"), [present(hours="4")]).base_uzs == money(SALARY / 26)


def test_coefficient_multiplies_only_the_overtime():
    days = [present() for _ in range(23)] + [present(hours="14.5")]
    pay = worker_pay(SALARY, 26, D("2"), days)
    assert (pay.base_uzs, pay.overtime_uzs) == (D("5538461.54"), D("375000.00"))


def test_hourly_rate_is_not_rounded_before_multiplying():
    # 5 000 000 / (26 x 8) = 24038.4615...; 3 h x 1.5 -> 108173.08 (rounding the rate first would give 108173.10)
    pay = worker_pay(D("5000000"), 26, D("1.5"), [present(hours="11")])
    assert pay.overtime_uzs == D("108173.08")


def test_rounding_is_half_up_to_the_tiyin():
    assert money(D("0.005")) == D("0.01") and money(D("0.0049")) == D("0.00")
    assert worker_pay(D("100"), 3, D("1"), [present()]).base_uzs == D("33.33")
    assert worker_pay(D("200"), 3, D("1"), [present()]).base_uzs == D("66.67")


def test_salary_not_entered_gives_none_amounts_but_keeps_the_days():
    pay = worker_pay(None, 26, D("1"), [present(1, "10"), present(2)])
    assert pay.salary_missing
    assert (pay.base_uzs, pay.overtime_uzs, pay.total_uzs) == (None, None, None)
    assert (pay.present_days, pay.overtime_hours) == (2, D("2"))
    assert [(s.site_id, s.present_days, s.overtime_hours, s.total_uzs) for s in pay.sites] == [
        (1, 1, D("2"), None), (2, 1, D("0"), None)]


# --- per-site shares --------------------------------------------------------------------------

def test_shares_follow_days_and_overtime_hours_per_site():
    days = [present(7) for _ in range(16)] + [present(3, "11") for _ in range(8)]   # 24 h overtime, all on site 3
    pay = worker_pay(SALARY, 26, D("1"), days)
    assert [s.site_id for s in pay.sites] == [3, 7]
    site3, site7 = pay.sites
    assert (site3.present_days, site3.overtime_hours, site7.present_days, site7.overtime_hours) == (8, D("24"), 16, D("0"))
    assert site7.overtime_uzs == D("0.00") and site3.overtime_uzs == pay.overtime_uzs
    assert site3.base_uzs + site7.base_uzs == pay.base_uzs == D("5538461.54")
    # 16/24 and 8/24 of 5538461.54 = 3692307.693... and 1846153.846...: both cut to the tiyin leave 1 tiyin,
    # which goes to the larger share (16 days)
    assert (site7.base_uzs, site3.base_uzs) == (D("3692307.70"), D("1846153.84"))


@pytest.mark.parametrize("weights", [[1, 1, 1], [5, 3, 7, 1], [2, 2], [10, 1, 1, 1, 1, 1, 1]])
def test_shares_always_add_up_to_the_total(weights):
    days = [present(site) for site, n in enumerate(weights, start=1) for _ in range(n)]
    pay = worker_pay(D("7777777.77"), 23, D("1.75"), days + [present(1, "9.3")])
    assert sum(s.base_uzs for s in pay.sites) == pay.base_uzs
    assert sum(s.overtime_uzs for s in pay.sites) == pay.overtime_uzs
    assert sum(s.total_uzs for s in pay.sites) == pay.total_uzs
    assert all(s.total_uzs == s.base_uzs + s.overtime_uzs for s in pay.sites)


def test_split_gives_the_remainder_to_the_largest_share():
    assert split(D("100.00"), [1, 1, 1]) == [D("33.34"), D("33.33"), D("33.33")]   # equal: the first one
    assert split(D("100.00"), [1, 2]) == [D("33.33"), D("66.67")]
    assert split(D("0.01"), [1, 1]) == [D("0.01"), D("0.00")]
    assert split(D("5.00"), [0, 0]) == [D("0.00"), D("0.00")]


# --- bad input --------------------------------------------------------------------------------

@pytest.mark.parametrize("work_days, coefficient", [(0, D("1")), (-1, D("1")), (26, D("0.99"))])
def test_impossible_arguments_raise(work_days, coefficient):
    with pytest.raises(ValueError):
        worker_pay(SALARY, work_days, coefficient, [present()])
