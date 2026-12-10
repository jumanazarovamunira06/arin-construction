"""22.3: attendance, floors, workers and salaries leave journal entries — what changed, by whom; saving the same
again leaves none."""
import pytest
from django.utils import timezone

from activity.models import ActivityEntry
from management.models import Worker
from test_activity_materials import call, last
from test_bim_elements_api import member
from test_bim_rules import make_site

pytestmark = pytest.mark.django_db
TODAY = timezone.localdate()


@pytest.fixture
def admin(django_user_model):
    return django_user_model.objects.create_superuser(username="platform_admin", password="Str0ngPass!")


@pytest.fixture
def site(admin):
    return make_site(admin, floors=5)


@pytest.fixture
def people(site):
    return {"owner": site.company.user, "foreman": member(site, "foreman", "prorab", [site]),
            "accountant": member(site, "accountant", "hisobchi")}


@pytest.fixture
def workers(client, people):
    for name in ("Aliyev Vali", "Karimov Sobir"):
        assert call(client, people["accountant"], "post", "workers/", {"full_name": name, "trade": "mason"}).status_code == 201
    return list(Worker.objects.order_by("full_name"))


def count():
    return ActivityEntry.objects.count()


def test_a_new_worker_is_a_company_entry(workers):
    entry = last()
    assert (entry.actor_role, entry.site, entry.action) == ("accountant", None, "worker.added")
    assert entry.summary == "Ishchi qo'shildi: Karimov Sobir (G'isht teruvchi)"


def test_attendance_lists_whose_mark_changed(client, site, people, workers):
    ali, karim = workers
    path = f"sites/{site.pk}/attendance/?date={TODAY.isoformat()}"
    rows = [{"worker": ali.pk, "status": "present", "hours": 8}, {"worker": karim.pk, "status": "present", "hours": 8}]
    assert call(client, people["foreman"], "put", path, {"rows": rows}).status_code == 200
    entry = last()
    assert (entry.actor_role, entry.site, entry.action) == ("foreman", site, "attendance.saved")
    assert entry.summary == f"{TODAY:%d.%m.%Y} davomati: 2 kishi keldi, 2 ta o'zgarish"
    before = count()
    assert call(client, people["foreman"], "put", path, {"rows": rows}).status_code == 200
    assert count() == before                                              # the same sheet again: no entry
    rows[1] = {"worker": karim.pk, "status": "sick", "hours": 0}
    assert call(client, people["owner"], "put", path, {"rows": rows}).status_code == 200
    entry = last()
    assert entry.summary == f"{TODAY:%d.%m.%Y} davomati: 1 kishi keldi, 1 ta o'zgarish"
    assert entry.details["changes"] == [{"worker": "Karimov Sobir", "before": "Keldi, 8 soat", "after": "Kasal, 0 soat"}]


def test_a_refused_sheet_leaves_no_entry(client, site, people, workers):
    before = count()
    response = call(client, people["foreman"], "put", f"sites/{site.pk}/attendance/?date={TODAY.isoformat()}",
                    {"rows": [{"worker": workers[0].pk, "status": "nope"}]})
    assert response.status_code == 400 and count() == before


def test_floor_steps(client, site, people):
    floor = f"sites/{site.pk}/floors/1/"
    assert call(client, people["foreman"], "post", floor + "start/").status_code == 200
    assert (last().action, last().summary) == ("floor.started", "1-qavat: ish boshlandi")
    assert call(client, people["foreman"], "patch", floor, {"progress": 40}).status_code == 200
    assert last().summary == "1-qavat: bajarilish 0% → 40%" and last().details["changes"] == {"progress": [0, 40]}
    before = count()
    assert call(client, people["foreman"], "patch", floor, {"progress": 40}).status_code == 200
    assert count() == before
    assert call(client, people["foreman"], "post", floor + "stop/", {"reason": "Beton kelmadi"}).status_code == 200
    assert last().summary == "1-qavat: to'xtatildi — sabab: Beton kelmadi"
    assert call(client, people["foreman"], "post", floor + "resume/").status_code == 200
    assert last().summary == "1-qavat: ish davom ettirildi"
    before = count()
    assert call(client, people["foreman"], "post", floor + "start/").status_code == 409    # already started
    assert count() == before


def test_worker_edit_archive_and_salary(client, people, workers):
    ali = workers[0]
    office = people["accountant"]
    assert call(client, office, "patch", f"workers/{ali.pk}/", {"phone": "+998901112233"}).status_code == 200
    assert last().details["changes"] == {"phone": ["", "+998901112233"]}
    before = count()
    assert call(client, office, "patch", f"workers/{ali.pk}/", {"phone": "+998901112233"}).status_code == 200
    assert count() == before
    assert call(client, office, "post", f"workers/{ali.pk}/archive/").status_code == 200
    assert last().summary == "Ishchi arxivga o'tkazildi: Aliyev Vali"
    before = count()
    assert call(client, office, "post", f"workers/{ali.pk}/archive/").status_code == 200   # already archived
    assert count() == before
    month = TODAY.strftime("%Y-%m")
    assert call(client, office, "put", f"workers/{ali.pk}/salary/", {"month": month, "monthly_uzs": 6000000}).status_code == 200
    entry = last()
    assert entry.summary == f"Aliyev Vali: oylik 6 000 000 so'm, {TODAY:%m.%Y} dan"
    assert entry.details["changes"] == {"monthly_uzs": [None, "6000000"]}
    before = count()
    assert call(client, office, "put", f"workers/{ali.pk}/salary/", {"month": month, "monthly_uzs": 6000000}).status_code == 200
    assert count() == before
