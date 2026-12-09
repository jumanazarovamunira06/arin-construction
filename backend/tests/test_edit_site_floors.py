"""13.4: editing the number of floors and the start date — the floors follow, work history is never lost; BIM warns."""
import threading
import time
from datetime import timedelta

import pytest
from django.contrib.auth import get_user_model
from django.db import connection, transaction
from rest_framework.exceptions import ValidationError

from accounts.serializers import RegistrationSerializer
from management.models import BimModel, Floor
from management.serializers import bim_payload
from registration_payload import TODAY, registration_data
from sites.editing import edit_site
from sites.models import ConstructionSite, SiteChange

pytestmark = pytest.mark.django_db
REASON = "Loyiha o'zgardi, qavatlar qo'shildi"


@pytest.fixture(autouse=True)
def temp_media(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path


def register(**overrides) -> ConstructionSite:
    serializer = RegistrationSerializer(data=registration_data(**overrides))
    assert serializer.is_valid(), serializer.errors
    admin = get_user_model().objects.filter(is_superuser=True).first() or \
        get_user_model().objects.create_superuser(username="boss", password="Str0ngPass!")
    return ConstructionSite.review(serializer.save().id, admin, approve=True)   # 12 "plan" floors


@pytest.fixture
def site():
    return register()


def edit(site, **data):
    return edit_site(site.company, site.id, {**data, "reason": REASON}, site.company.user)


def numbers(site):
    return list(Floor.objects.filter(site=site).values_list("number", flat=True))


def statuses(site):
    return dict(Floor.objects.filter(site=site).values_list("number", "status"))


def finish(site, *floor_numbers):
    for n in floor_numbers:
        Floor.start(site.id, n)
        Floor.set_progress(site.id, n, 100)
        Floor.accept(site.id, n)


# --- more floors ---

def test_more_floors_adds_plan_floors_on_top_and_keeps_the_work_done(site):
    finish(site, 1)
    Floor.start(site.id, 2)
    Floor.set_progress(site.id, 2, 40)
    _, change = edit(site, floors=15)
    site.refresh_from_db()
    assert site.floors == 15 and numbers(site) == list(range(1, 16))
    st = statuses(site)
    assert (st[1], st[2]) == ("done", "active") and all(st[n] == "plan" for n in range(3, 16))
    assert Floor.objects.get(site=site, number=2).progress == 40
    assert change.changes == {"floors": [12, 15]}


# --- fewer floors ---

def test_fewer_floors_removes_unstarted_top_floors(site):
    finish(site, 1)
    _, change = edit(site, floors=3)
    assert numbers(site) == [1, 2, 3] and statuses(site)[1] == "done"
    assert change.changes == {"floors": [12, 3]}


def test_fewer_floors_is_refused_if_a_floor_that_would_go_was_started(site):
    finish(site, 1, 2, 3)
    Floor.start(site.id, 4)                                   # active: the 4th floor holds work
    with pytest.raises(ValidationError) as caught:
        edit(site, floors=3)
    assert caught.value.detail["floors"] == ["4-qavatda ish boshlangan: qavatlar sonini 4 tadan kam qilib bo'lmaydi."]
    site.refresh_from_db()
    assert site.floors == 12 and numbers(site) == list(range(1, 13))   # nothing changed, nothing recorded
    assert not SiteChange.objects.exists()


def test_a_stopped_floor_counts_as_started(site):
    finish(site, 1)
    Floor.start(site.id, 2)
    Floor.stop(site.id, 2, "Kran buzildi")
    with pytest.raises(ValidationError):
        edit(site, floors=1)
    assert numbers(site) == list(range(1, 13))


def test_down_to_the_last_started_floor_is_allowed(site):
    finish(site, 1, 2, 3)
    Floor.start(site.id, 4)
    edit(site, floors=4)
    assert numbers(site) == [1, 2, 3, 4] and statuses(site)[4] == "active"


@pytest.mark.parametrize("floors", [0, 201, -1])
def test_floors_out_of_range_are_a_field_error(site, floors):
    with pytest.raises(ValidationError) as caught:
        edit(site, floors=floors)
    assert "floors" in caught.value.detail
    assert numbers(site) == list(range(1, 13))


# --- start date ---

def test_start_date_moves_while_no_floor_has_started(site):
    new_start = (TODAY + timedelta(days=10)).isoformat()
    _, change = edit(site, start_date=new_start)
    site.refresh_from_db()
    assert site.start_date.isoformat() == new_start
    assert change.changes == {"start_date": [TODAY.isoformat(), new_start]}


@pytest.mark.parametrize("how", ["active", "done"])
def test_start_date_is_fixed_once_any_floor_has_started(site, how):
    finish(site, 1) if how == "done" else Floor.start(site.id, 1)
    with pytest.raises(ValidationError) as caught:
        edit(site, start_date=(TODAY + timedelta(days=10)).isoformat())
    assert "start_date" in caught.value.detail
    site.refresh_from_db()
    assert site.start_date == TODAY and not SiteChange.objects.exists()


def test_start_date_still_has_to_be_before_the_deadline(site):
    with pytest.raises(ValidationError) as caught:
        edit(site, start_date=(TODAY + timedelta(days=600)).isoformat())      # deadline is today + 500
    assert "deadline" in caught.value.detail


def test_a_refused_floor_change_also_undoes_the_other_fields_sent_with_it(site):
    finish(site, 1, 2)
    with pytest.raises(ValidationError):
        edit(site, floors=1, budget_usd="9000000")
    site.refresh_from_db()
    assert (site.floors, str(site.budget_usd)) == (12, "4500000.00")


def test_editing_other_fields_does_not_touch_the_floors(site):
    finish(site, 1)
    before = list(Floor.objects.filter(site=site).values_list("id", "status", "progress"))
    edit(site, budget_usd="5000000")
    assert list(Floor.objects.filter(site=site).values_list("id", "status", "progress")) == before


def test_other_sites_floors_are_not_touched(site):
    rival = register(username="rival", company_name="Rival Build", company_tin="111222333",
                     site_permit_number="RX-RIVAL-1")
    edit(site, floors=2)
    assert numbers(rival) == list(range(1, 13))


# --- BIM ---

def test_bim_model_stays_and_says_when_the_floor_count_no_longer_matches(site):
    bim = BimModel.objects.create(site=site, file="documents/bim/x.ifc", schema="IFC4", building_key="k",
                                  building_name="Blok A", storeys=[{"name": f"L{n}", "elevation": n * 3.0, "elements": {}}
                                                                   for n in range(12)])
    assert bim_payload(bim)["model"]["floors_match"] is True
    edit(site, floors=14)
    bim = BimModel.objects.get(site=site)                      # not deleted
    assert bim_payload(bim)["model"]["floors_match"] is False
    edit(site, floors=12)
    assert bim_payload(BimModel.objects.get(site=site))["model"]["floors_match"] is True


# --- at the same time ---

@pytest.mark.django_db(transaction=True)   # real commits, so two connections can see each other
def test_lowering_the_count_waits_for_a_floor_being_started_and_then_refuses(settings, tmp_path):
    """Floor 12 is started in a transaction that is still open when the edit comes: the edit must wait for it
    (floor rows are locked) and then see the started floor, instead of deleting it from under the work."""
    settings.MEDIA_ROOT = tmp_path
    site = register()
    finish(site, *range(1, 12))                               # floor 12 may be started now
    started = threading.Barrier(2)
    results = {}

    def begin():
        try:
            with transaction.atomic():
                Floor.start(site.id, 12)
                started.wait()
                time.sleep(0.5)                               # not committed yet: the edit runs meanwhile
            results["start"] = "started"
        finally:
            connection.close()

    def lower():
        try:
            started.wait()
            edit(site, floors=11)
            results["edit"] = "saved"
        except ValidationError:
            results["edit"] = "refused"
        finally:
            connection.close()

    threads = [threading.Thread(target=begin), threading.Thread(target=lower)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=10)
    assert results == {"start": "started", "edit": "refused"}
    site.refresh_from_db()
    assert site.floors == 12 and statuses(site)[12] == "active"
