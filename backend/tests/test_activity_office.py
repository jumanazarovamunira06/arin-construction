"""22.4: payroll, rates, expenses, cost rates, suppliers and the owner's team leave journal entries; a temporary
password never reaches the journal. And a guard: every view that changes data goes through `logged()`."""
import inspect
from datetime import date

import pytest

from activity.models import ActivityEntry
from management import views as management_views
from management.models import PayrollLine, Supplier, Worker
from sites import views as site_views
from sites.models import CompanyMember, ConstructionSite
from test_activity_materials import call, last
from test_bim_elements_api import member
from test_bim_rules import make_site

pytestmark = pytest.mark.django_db
MONTH = "2026-01"                                       # a finished month: it can be closed


@pytest.fixture
def admin(django_user_model):
    return django_user_model.objects.create_superuser(username="platform_admin", password="Str0ngPass!")


@pytest.fixture
def site(admin):
    site = make_site(admin, floors=5)
    # running since before MONTH, so that month's attendance is after the start (as test_payroll_api does)
    ConstructionSite.objects.filter(pk=site.pk).update(start_date=date(2025, 12, 1))
    site.refresh_from_db()
    return site


@pytest.fixture
def people(site):
    return {"owner": site.company.user, "foreman": member(site, "foreman", "prorab", [site]),
            "accountant": member(site, "accountant", "hisobchi")}


def count():
    return ActivityEntry.objects.count()


def test_payroll_month_close_and_payment(client, site, people):
    office = people["accountant"]
    assert call(client, office, "post", "workers/", {"full_name": "Aliyev Vali", "trade": "mason"}).status_code == 201
    worker = Worker.objects.get()
    assert call(client, office, "put", f"workers/{worker.pk}/salary/", {"month": MONTH, "monthly_uzs": 6600000}).status_code == 200
    sheet = call(client, people["foreman"], "put", f"sites/{site.pk}/attendance/?date={MONTH}-15",
                 {"rows": [{"worker": worker.pk, "status": "present", "hours": 8}]})
    assert sheet.status_code == 200, sheet.json()
    settings = {"work_days": 22, "overtime_coefficient": 1.5}
    assert call(client, office, "put", f"payroll/{MONTH}/", settings).status_code == 200
    assert last().summary == "01.2026 ish haqi sozlamalari: 22 ish kuni, ortiqcha ish koeffitsienti 1.5"
    before = count()
    assert call(client, office, "put", f"payroll/{MONTH}/", settings).status_code == 200
    assert count() == before
    assert call(client, office, "post", f"payroll/{MONTH}/close/").status_code == 200
    assert last().summary == "01.2026 ish haqi yopildi: 1 ishchi, jami 300 000 so'm"
    before = count()
    assert call(client, office, "post", f"payroll/{MONTH}/close/").status_code == 409
    assert count() == before
    line = PayrollLine.objects.get()
    assert call(client, office, "post", f"payroll/lines/{line.pk}/payments/",
                {"amount_uzs": 100000, "paid_on": "2026-02-05"}).status_code == 201
    entry = last()
    assert (entry.actor_role, entry.site, entry.action) == ("accountant", None, "payroll.payment_added")
    assert entry.summary == "To'lov: Aliyev Vali, 100 000 so'm (05.02.2026), 01.2026 oyi uchun"


def test_rate_expenses_and_cost_rates(client, site, people):
    owner = people["owner"]
    assert call(client, owner, "put", "rates/2026-11/", {"uzs_per_usd": 12800}).status_code == 200
    assert last().summary == "11.2026 kursi: 1 $ = 12 800 so'm"
    before = count()
    assert call(client, owner, "put", "rates/2026-11/", {"uzs_per_usd": "12800.00"}).status_code == 200
    assert count() == before
    assert call(client, owner, "post", f"sites/{site.pk}/expenses/",
                {"kind": "transport", "amount_uzs": 1500000, "date": "2026-11-20", "note": "Kran"}).status_code == 201
    assert (last().site, last().summary) == (site, "Xarajat: Transport, 1 500 000 so'm (20.11.2026) — Kran")
    expense_id = last().details["expense_id"]
    assert call(client, owner, "delete", f"sites/{site.pk}/expenses/{expense_id}/").status_code == 200
    assert last().summary == "Xarajat o'chirildi: Transport, 1 500 000 so'm (20.11.2026) — Kran"
    rates = {"labor_usd_hour": 3, "machinery_usd_day": 150, "penalty_usd_day": None}
    assert call(client, owner, "put", f"sites/{site.pk}/cost-rates/", rates).status_code == 200
    assert last().details["changes"] == {"labor_usd_hour": [None, "3"], "machinery_usd_day": [None, "150"]}
    before = count()
    assert call(client, owner, "put", f"sites/{site.pk}/cost-rates/", rates).status_code == 200
    assert count() == before


def test_suppliers(client, people):
    office = people["accountant"]
    assert call(client, office, "post", "suppliers/", {"name": "Sement Savdo"}).status_code == 201
    assert last().summary == "Ta'minotchi qo'shildi: Sement Savdo"
    supplier = Supplier.objects.get()
    assert call(client, office, "patch", f"suppliers/{supplier.pk}/", {"note": "naqd"}).status_code == 200
    assert last().details["changes"] == {"note": ["", "naqd"]}
    assert call(client, office, "post", f"suppliers/{supplier.pk}/archive/").status_code == 200
    assert last().summary == "Ta'minotchi arxivga o'tkazildi: Sement Savdo"


def test_team_changes_never_carry_the_password(client, site, people):
    owner = people["owner"]
    response = call(client, owner, "post", "team/", {"username": "yangi_prorab", "full_name": "Yangi Prorab",
                                                     "role": "foreman", "sites": [site.pk]})
    assert response.status_code == 201
    password = response.json()["temporary_password"]
    added = last()
    assert added.summary == "Xodim qo'shildi: Yangi Prorab (Prorab, login yangi_prorab)"
    assert added.details["sites"] == site.name
    new = CompanyMember.objects.get(user__username="yangi_prorab")
    assert call(client, owner, "patch", f"team/{new.pk}/", {"full_name": "Yangi Prorab Aka"}).status_code == 200
    assert last().details["changes"] == {"full_name": ["Yangi Prorab", "Yangi Prorab Aka"]}
    reset = call(client, owner, "post", f"team/{new.pk}/reset-password/")
    assert reset.status_code == 200 and last().summary == "Xodim paroli tiklandi: Yangi Prorab Aka"
    assert call(client, owner, "post", f"team/{new.pk}/archive/").status_code == 200
    assert last().summary == "Xodim arxivga o'tkazildi: Yangi Prorab Aka"
    for entry in ActivityEntry.objects.all():
        text = entry.summary + str(entry.details)
        assert password not in text and reset.json()["temporary_password"] not in text


# Views that change data but keep their own history instead of this journal (decision Q4)
OWN_HISTORY = {
    "BimView", "BimVersionRestoreView", "BimInspectionView",        # BIM versions and inspections
    "SiteDetailsView", "SiteApplicationView", "SiteApplicationCreateView",   # SiteChange / the admin's review
}


@pytest.mark.parametrize("module", [management_views, site_views])
def test_every_view_that_changes_data_writes_the_journal(module):
    missing = []
    for name, view in inspect.getmembers(module, inspect.isclass):
        if view.__module__ != module.__name__ or name in OWN_HISTORY or name.startswith("Admin"):
            continue
        for method in ("post", "put", "patch", "delete"):
            if method in view.__dict__ and "logged(" not in inspect.getsource(view.__dict__[method]):
                missing.append(f"{name}.{method}")
    assert missing == []
