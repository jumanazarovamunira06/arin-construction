"""22.5: GET /api/activity/ — the owner and the accountant read the whole company journal, a foreman only his sites';
filters, pages and refusals; another company's journal never shows."""
from datetime import timedelta

import pytest
from django.utils import timezone

from activity.models import ActivityEntry, record
from activity.views import PAGE_SIZE
from test_activity_materials import call
from test_bim_elements_api import member
from test_bim_rules import make_site

pytestmark = pytest.mark.django_db


@pytest.fixture
def admin(django_user_model):
    return django_user_model.objects.create_superuser(username="platform_admin", password="Str0ngPass!")


@pytest.fixture
def sites(admin):
    first = make_site(admin, floors=5)
    from sites.models import ConstructionSite
    second = ConstructionSite.objects.get(pk=first.pk)
    second.pk, second.name, second.permit_number = None, "Ikkinchi blok", "B-77"
    second.save()
    return first, second


@pytest.fixture
def people(sites):
    first, _ = sites
    return {"owner": first.company.user, "foreman": member(first, "foreman", "prorab", [first]),
            "accountant": member(first, "accountant", "hisobchi")}


@pytest.fixture
def journal(sites, people):
    first, second = sites
    record(people["foreman"], "attendance.saved", "Davomat 1", site=first)
    record(people["owner"], "material.added", "Sement 2", site=second)
    record(people["accountant"], "payroll.payment_added", "To'lov")
    old = record(people["owner"], "floor.started", "1-qavat", site=first)
    ActivityEntry.objects.filter(pk=old.pk).update(created_at=timezone.now() - timedelta(days=10))


def summaries(response):
    assert response.status_code == 200, response.json()
    return [e["summary"] for e in response.json()["entries"]]


def test_owner_and_accountant_see_everything_newest_first(client, people, journal):
    for role in ("owner", "accountant"):
        assert summaries(call(client, people[role], "get", "activity/")) == ["To'lov", "Sement 2", "Davomat 1", "1-qavat"]


def test_a_foreman_sees_only_his_sites(client, sites, people, journal):
    data = call(client, people["foreman"], "get", "activity/").json()
    assert [e["summary"] for e in data["entries"]] == ["Davomat 1", "1-qavat"]
    assert [s["id"] for s in data["filters"]["sites"]] == [sites[0].pk]
    assert call(client, people["foreman"], "get", f"activity/?site={sites[1].pk}").json()["entries"] == []


def test_an_entry_row(client, sites, people, journal):
    row = call(client, people["owner"], "get", "activity/").json()["entries"][2]
    assert row["actor"] == {"id": people["foreman"].pk, "name": "Prorab Aka", "role": "foreman", "role_label": "Prorab"}
    assert row["site"] == {"id": sites[0].pk, "name": sites[0].name}
    assert (row["action"], row["kind"]) == ("attendance.saved", "attendance")


def test_filters(client, sites, people, journal):
    owner = people["owner"]
    today = timezone.localdate()
    assert summaries(call(client, owner, "get", f"activity/?site={sites[1].pk}")) == ["Sement 2"]
    assert summaries(call(client, owner, "get", f"activity/?actor={people['foreman'].pk}")) == ["Davomat 1"]
    assert summaries(call(client, owner, "get", "activity/?kind=floor")) == ["1-qavat"]
    assert summaries(call(client, owner, "get", f"activity/?from={today}")) == ["To'lov", "Sement 2", "Davomat 1"]
    assert summaries(call(client, owner, "get", f"activity/?to={today - timedelta(days=5)}")) == ["1-qavat"]
    choices = call(client, owner, "get", "activity/").json()["filters"]
    assert {a["name"] for a in choices["actors"]} == {"Prorab Aka", "Hisobchi Aka", people["owner"].username}
    assert len(choices["sites"]) == 2 and {"id": "team", "name": "Jamoa"} in choices["kinds"]


@pytest.mark.parametrize("query, field", [
    ("site=x", "site"), ("actor=-1", "actor"), ("kind=nope", "kind"), ("from=2026-13-01", "from"),
    ("from=2026-12-10&to=2026-12-01", "to"), ("page=0", "page"), ("to=1999-01-01", "to"),
])
def test_bad_filters_are_refused(client, people, query, field):
    response = call(client, people["owner"], "get", f"activity/?{query}")
    assert response.status_code == 400 and field in response.json()


def test_pages(client, sites, people):
    for n in range(PAGE_SIZE + 2):
        record(people["owner"], "material.added", f"Yozuv {n}", site=sites[0])
    first = call(client, people["owner"], "get", "activity/").json()
    assert len(first["entries"]) == PAGE_SIZE and first["next_page"] == 2
    second = call(client, people["owner"], "get", "activity/?page=2").json()
    assert [e["summary"] for e in second["entries"]] == ["Yozuv 1", "Yozuv 0"] and second["next_page"] is None


def test_another_company_and_the_platform_admin_see_nothing_of_ours(client, admin, people, journal):
    rival = make_site(admin, floors=5, username="raqib", company_tin="305999999", site_permit_number="R-1")
    assert summaries(call(client, rival.company.user, "get", "activity/")) == []
    assert call(client, admin, "get", "activity/").status_code == 403
