"""11.5: a site's share of the payroll — closed months from the stored lines, the open month as a live estimate."""
from datetime import timedelta
from decimal import Decimal

import pytest
from django.utils import timezone

from management.models import (
    Attendance, PayrollLine, Worker, WorkerSalary, close_month, month_pay, month_start, payroll_sheet,
    save_month_settings, site_payroll,
)
from management.payroll import Day, site_shares
from test_payroll_rules import register

pytestmark = pytest.mark.django_db
TODAY = timezone.localdate()
LAST = month_start(month_start(TODAY) - timedelta(days=1))
BEFORE = month_start(LAST - timedelta(days=1))
D = Decimal


@pytest.fixture(autouse=True)
def temp_media(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path


def twin_of(site, name, permit):
    from sites.models import ConstructionSite
    twin = ConstructionSite.objects.get(pk=site.pk)
    twin.pk = twin.id = None
    twin._state.adding = True
    twin.name, twin.permit_number = name, permit
    twin.save()
    return twin


@pytest.fixture
def site_a():
    return register()


@pytest.fixture
def site_b(site_a):
    return twin_of(site_a, "Blok B", "RX-TWIN-B")


@pytest.fixture
def site_c(site_a):
    return twin_of(site_a, "Blok C", "RX-TWIN-C")


@pytest.fixture
def company(site_a):
    return site_a.company


def worker(company, name):
    return Worker.objects.create(company=company, full_name=name, trade="concrete")


def mark(site, who, day, status="present", hours=8):
    return Attendance.objects.create(site=site, worker=who, date=day, status=status,
                                     hours=D(str(hours)) if status == "present" else D("0"))


def salary(who, amount, month=BEFORE):
    WorkerSalary.objects.create(worker=who, month=month, monthly_uzs=D(amount))


def settle(company, month=LAST, work_days=26, coefficient="1"):
    save_month_settings(company, month, {"work_days": work_days, "overtime_coefficient": coefficient})


def close(company, month=LAST, **settings):
    settle(company, month, **settings)
    return close_month(company, month)


def by_month(site):
    return {row.month: row for row in site_payroll(site)}


# --- the pure split ------------------------------------------------------------------------------

def test_site_shares_split_base_by_days_and_overtime_by_hours():
    days = [Day(1, "present", D("8")), Day(1, "present", D("8")), Day(2, "present", D("12")),
            Day(2, "absent", D("0")), Day(3, "sick", D("0"))]
    a, b = site_shares(D("300.00"), D("90.00"), days)
    assert (a.site_id, a.present_days, a.base_uzs, a.overtime_uzs, a.total_uzs) == (1, 2, D("200.00"), D("0.00"),
                                                                                    D("200.00"))
    assert (b.site_id, b.present_days, b.base_uzs, b.overtime_uzs, b.total_uzs) == (2, 1, D("100.00"), D("90.00"),
                                                                                    D("190.00"))


def test_site_shares_without_salary_have_no_amounts():
    (share,) = site_shares(None, None, [Day(7, "present", D("10"))])
    assert (share.site_id, share.present_days, share.overtime_hours) == (7, 1, D("2"))
    assert (share.base_uzs, share.overtime_uzs, share.total_uzs) == (None, None, None)


def test_site_shares_ignore_sites_without_a_present_day():
    assert site_shares(D("0.00"), D("0.00"), [Day(1, "absent", D("0")), Day(2, "leave", D("0"))]) == ()


# --- closed months -------------------------------------------------------------------------------

def test_worker_on_one_site_gives_that_site_the_whole_line(site_a, company):
    ali = worker(company, "Ali")
    salary(ali, "2600000")
    for i in range(3):
        mark(site_a, ali, LAST + timedelta(days=i), hours=10)
    close(company, coefficient="2")
    line = PayrollLine.objects.get(worker=ali)
    row = by_month(site_a)[LAST]
    assert row.closed is True and row.salary_missing == 0
    assert row.total_uzs == line.total_uzs == D("450000.00")   # 300 000 base + 6 h × 12 500 × 2


def test_multi_site_worker_is_split_days_for_base_hours_for_overtime(site_a, site_b, company):
    ali = worker(company, "Ali")
    salary(ali, "2600000")
    for i in range(3):
        mark(site_a, ali, LAST + timedelta(days=i))                 # 3 days, no overtime
    for i in range(3, 5):
        mark(site_b, ali, LAST + timedelta(days=i), hours=12)       # 2 days, 8 h overtime
    close(company, coefficient="2")
    line = PayrollLine.objects.get(worker=ali)
    assert (line.base_uzs, line.overtime_uzs) == (D("500000.00"), D("200000.00"))
    assert by_month(site_a)[LAST].total_uzs == D("300000.00")                     # 3/5 of base, no overtime
    assert by_month(site_b)[LAST].total_uzs == D("200000.00") + D("200000.00")    # 2/5 of base + all overtime


@pytest.mark.parametrize("amount, work_days, hours", [("1000001", 23, [8, 9, 11]), ("777777.77", 7, [13, 8.5, 9.5]),
                                                      ("3333333", 26, [24, 24, 24])])
def test_shares_of_a_closed_line_add_up_to_its_total_exactly(site_a, site_b, site_c, company, amount, work_days, hours):
    ali = worker(company, "Ali")
    salary(ali, amount)
    for i, (site, h) in enumerate(zip([site_a, site_b, site_c], hours)):
        mark(site, ali, LAST + timedelta(days=i), hours=h)
    close(company, work_days=work_days, coefficient="1.7")
    line = PayrollLine.objects.get(worker=ali)
    shares = [by_month(s)[LAST].total_uzs for s in (site_a, site_b, site_c)]
    assert sum(shares) == line.total_uzs
    assert all(s == s.quantize(D("0.01")) for s in shares)


def test_closed_shares_equal_the_live_split_at_closing(site_a, site_b, company):
    ali, vali = worker(company, "Ali"), worker(company, "Vali")
    salary(ali, "3100000"), salary(vali, "2900000")
    for i in range(4):
        mark(site_a if i % 2 else site_b, ali, LAST + timedelta(days=i), hours=9 + i)
        mark(site_b, vali, LAST + timedelta(days=i), hours=8)
    settle(company, work_days=25, coefficient="1.5")
    live = {s.pk: sum((sh.total_uzs for _, pay in month_pay(company, payroll_sheet(company, LAST))
                       for sh in pay.sites if sh.site_id == s.pk), D("0")) for s in (site_a, site_b)}
    close_month(company, LAST)
    assert by_month(site_a)[LAST].total_uzs == live[site_a.pk]
    assert by_month(site_b)[LAST].total_uzs == live[site_b.pk]


def test_closed_month_uses_the_stored_line_not_a_new_calculation(site_a, company):
    ali = worker(company, "Ali")
    salary(ali, "2600000")
    mark(site_a, ali, LAST)
    close(company)
    # the salary record changes behind the lock (as a later wrong edit would): the closed share must not follow it
    WorkerSalary.objects.filter(worker=ali).update(monthly_uzs=D("9000000"))
    assert by_month(site_a)[LAST].total_uzs == D("100000.00")
    PayrollLine.objects.filter(worker=ali).update(base_uzs=D("123.45"), total_uzs=D("123.45"))
    assert by_month(site_a)[LAST].total_uzs == D("123.45")


# --- open months ---------------------------------------------------------------------------------

def test_open_month_is_a_live_estimate_marked_as_open(site_a, company):
    ali = worker(company, "Ali")
    salary(ali, "2600000")
    mark(site_a, ali, LAST)
    mark(site_a, ali, LAST + timedelta(days=1), hours=10)
    settle(company, coefficient="2")
    row = by_month(site_a)[LAST]
    assert row.closed is False
    assert row.total_uzs == D("200000.00") + D("50000.00")   # 2 days + 2 h × 12 500 × 2
    assert not PayrollLine.objects.exists()                   # nothing is stored for an estimate


def test_open_month_without_saved_settings_uses_the_suggested_ones(site_a, company):
    ali = worker(company, "Ali")
    salary(ali, "2600000")
    mark(site_a, ali, LAST)
    sheet = payroll_sheet(company, LAST)
    assert by_month(site_a)[LAST].total_uzs == (D("2600000") / sheet.work_days).quantize(D("0.01"))


def test_open_month_counts_workers_without_salary_and_leaves_them_out(site_a, site_b, company):
    ali, vali, sobir = worker(company, "Ali"), worker(company, "Vali"), worker(company, "Sobir")
    salary(ali, "2600000")
    mark(site_a, ali, LAST)
    mark(site_a, vali, LAST)
    mark(site_b, sobir, LAST)              # no salary either, but on the other site
    settle(company)
    row = by_month(site_a)[LAST]
    assert (row.total_uzs, row.salary_missing) == (D("100000.00"), 1)
    assert by_month(site_b)[LAST].salary_missing == 1


def test_closed_and_open_months_come_separately_in_month_order(site_a, company):
    ali = worker(company, "Ali")
    salary(ali, "2600000")
    mark(site_a, ali, BEFORE)
    mark(site_a, ali, LAST)
    close(company, BEFORE)
    rows = site_payroll(site_a)
    assert [(r.month, r.closed) for r in rows] == [(BEFORE, True), (LAST, False)]


# --- what is left out ----------------------------------------------------------------------------

def test_only_months_with_someone_present_on_the_site_are_listed(site_a, site_b, company):
    ali = worker(company, "Ali")
    salary(ali, "2600000")
    mark(site_a, ali, BEFORE, status="sick")
    mark(site_b, ali, LAST)
    assert site_payroll(site_a) == []
    assert [r.month for r in site_payroll(site_b)] == [LAST]


def test_workers_of_other_sites_are_not_in_the_share(site_a, site_b, company):
    ali, vali = worker(company, "Ali"), worker(company, "Vali")
    salary(ali, "2600000"), salary(vali, "5200000")
    mark(site_a, ali, LAST)
    mark(site_b, vali, LAST)
    close(company)
    assert by_month(site_a)[LAST].total_uzs == D("100000.00")
    assert by_month(site_b)[LAST].total_uzs == D("200000.00")


def test_another_companys_payroll_is_not_mixed_in(site_a, company):
    ali = worker(company, "Ali")
    salary(ali, "2600000")
    mark(site_a, ali, LAST)
    settle(company)
    rival_site = register(**{"username": "rival", "company_name": "Rival Build", "company_tin": "111222333",
                             "site_permit_number": "RX-RIVAL-1"})
    rival = worker(rival_site.company, "Rival")
    salary(rival, "9900000")
    mark(rival_site, rival, LAST)
    close(rival_site.company)
    row = by_month(site_a)[LAST]
    assert (row.closed, row.total_uzs) == (False, D("100000.00"))   # the rival's closed month does not close ours
    assert by_month(rival_site)[LAST].total_uzs == D("380769.23")   # 9 900 000 / 26, its own month only
