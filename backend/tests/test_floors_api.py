"""7A.4: company API for floors — access rules, response shape, every action, error codes. 7B.3: schedule."""
from datetime import date, datetime, timedelta
from datetime import timezone as dt_timezone

import pytest
from django.contrib.auth import get_user_model

from accounts.serializers import RegistrationSerializer
from management.models import Floor
from management.serializers import local_day
from registration_payload import TODAY, registration_data
from sites.models import ConstructionSite

pytestmark = pytest.mark.django_db
COMPANY_PASSWORD = "Qurilish#2026"   # registration_data() default
ADMIN_PASSWORD = "Str0ngPass!"
REASON = "Armatura sertifikati yo'q."
RIVAL = {"username": "rival", "company_name": "Rival Build", "company_tin": "111222333",
         "site_permit_number": "RX-RIVAL-1"}


@pytest.fixture(autouse=True)
def temp_media(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path


def register(**overrides) -> ConstructionSite:
    serializer = RegistrationSerializer(data=registration_data(**overrides))
    assert serializer.is_valid(), serializer.errors
    return serializer.save()


@pytest.fixture
def admin_user():
    return get_user_model().objects.create_superuser(username="boss", password=ADMIN_PASSWORD)


@pytest.fixture
def site(admin_user):
    return ConstructionSite.review(register().id, admin_user, approve=True)


def auth(client, username, password) -> dict:
    response = client.post("/api/auth/login/", {"username": username, "password": password},
                           content_type="application/json")
    return {"HTTP_AUTHORIZATION": f"Bearer {response.json()['access']}"}


@pytest.fixture
def owner(client, site):
    return auth(client, "goldenhouse", COMPANY_PASSWORD)


def url(site_id, number=None, action=None):
    path = f"/api/sites/{site_id}/floors/"
    if number is not None:
        path += f"{number}/"
    if action:
        path += f"{action}/"
    return path


def get(client, site_id, headers):
    return client.get(url(site_id), **headers)


def act(client, site_id, number, action, headers, **data):
    return client.post(url(site_id, number, action), data, content_type="application/json", **headers)


def patch(client, site_id, number, headers, data):
    return client.patch(url(site_id, number), data, content_type="application/json", **headers)


def floor(response, number):
    return next(f for f in response.json()["floors"] if f["number"] == number)


# --- who may call it ------------------------------------------------------------------

def every_call(client, site_id, headers):
    return [
        get(client, site_id, headers),
        patch(client, site_id, 1, headers, {"progress": 10}),
        act(client, site_id, 1, "start", headers),
    ]


def test_anonymous_gets_401(client, site):
    assert [r.status_code for r in every_call(client, site.id, {})] == [401, 401, 401]


def test_admin_gets_403(client, site, admin_user):
    headers = auth(client, "boss", ADMIN_PASSWORD)
    assert [r.status_code for r in every_call(client, site.id, headers)] == [403, 403, 403]


def test_other_company_gets_404_and_changes_nothing(client, site, admin_user):
    ConstructionSite.review(register(**RIVAL).id, admin_user, approve=True)
    headers = auth(client, "rival", COMPANY_PASSWORD)
    assert [r.status_code for r in every_call(client, site.id, headers)] == [404, 404, 404]
    assert not site.floor_set.exclude(status="plan").exists()


@pytest.mark.parametrize("decision", ["pending", "rejected"])
def test_own_site_that_is_not_approved_gets_403(client, admin_user, decision):
    pending = register()
    if decision == "rejected":
        ConstructionSite.review(pending.id, admin_user, approve=False, reason="Hujjatlar to'liq emas.")
    response = get(client, pending.id, auth(client, "goldenhouse", COMPANY_PASSWORD))
    assert response.status_code == 403
    assert response.json()["detail"] == "Bu ob'ekt hali tasdiqlanmagan yoki sizga tegishli emas."


def test_unknown_site_is_404(client, owner):
    assert get(client, 999999, owner).status_code == 404


# --- reading --------------------------------------------------------------------------

def test_list_shape_for_a_fresh_site(client, site, owner):
    response = get(client, site.id, owner)
    assert response.status_code == 200
    body = response.json()
    assert body["site"] == {"id": site.id, "name": site.name, "floors": 12}
    assert body["summary"] == {"plan": 12, "active": 0, "done": 0, "stopped": 0, "total": 12, "progress": 0}
    assert [f["number"] for f in body["floors"]] == list(range(1, 13))
    assert floor(response, 1) == {"number": 1, "status": "plan", "status_label": "Reja", "progress": 0,
                                  "stop_reason": "", "started_at": None, "accepted_at": None, "actions": ["start"],
                                  "plan_start": TODAY.isoformat(),
                                  "plan_end": (TODAY + timedelta(days=41)).isoformat(),   # 500 days // 12 floors
                                  "deviation_days": None, "bim": None}   # bim: no IFC model yet (9.6)
    assert floor(response, 2)["actions"] == []
    assert body["bim"] is None


# --- 7B.3: schedule in the same response ---------------------------------------------

def test_fresh_site_schedule_is_not_started(client, site, owner):
    s = get(client, site.id, owner).json()["schedule"]
    assert s == {
        "status": "not_started", "start_date": TODAY.isoformat(), "deadline": (TODAY + timedelta(days=500)).isoformat(),
        "days_to_deadline": 500, "planned_floors": 0.0, "built_floors": 0.0, "lag_days": 0,
        "days_per_floor": None, "forecast_finish": None, "forecast_delay_days": None,
    }


def test_plan_dates_cover_the_whole_period(client, site, owner):
    floors = get(client, site.id, owner).json()["floors"]
    assert floors[0]["plan_start"] == TODAY.isoformat()
    assert floors[-1]["plan_end"] == (TODAY + timedelta(days=500)).isoformat()
    assert all(floors[i]["plan_end"] == floors[i + 1]["plan_start"] for i in range(11))


def test_schedule_moves_with_every_action(client, site, owner):
    r = act(client, site.id, 1, "start", owner)
    assert r.json()["schedule"]["status"] == "no_forecast"
    patch(client, site.id, 1, owner, {"progress": 100})
    r = act(client, site.id, 1, "accept", owner)
    s = r.json()["schedule"]
    # accepted on its first day: pace counts as 1 day per floor, 11 floors left
    assert (s["status"], s["built_floors"], s["days_per_floor"]) == ("forecast", 1.0, 1.0)
    assert s["forecast_finish"] == (TODAY + timedelta(days=11)).isoformat()
    assert s["forecast_delay_days"] == 11 - 500
    assert floor(r, 1)["deviation_days"] == -41          # accepted 41 days before its planned end


def test_stored_utc_moment_is_counted_on_the_tashkent_day():
    late_evening_utc = datetime(2026, 3, 10, 20, 30, tzinfo=dt_timezone.utc)   # 11 Mar 01:30 in Tashkent
    assert local_day(late_evening_utc) == date(2026, 3, 11)
    assert local_day(None) is None


# --- the whole cycle ------------------------------------------------------------------

def test_start_progress_accept_cycle(client, site, owner):
    r = act(client, site.id, 1, "start", owner)
    assert r.status_code == 200
    assert floor(r, 1)["status"] == "active" and floor(r, 1)["actions"] == ["progress", "stop"]
    assert floor(r, 1)["started_at"] is not None

    r = patch(client, site.id, 1, owner, {"progress": 60})
    assert r.status_code == 200 and floor(r, 1)["progress"] == 60
    assert r.json()["summary"]["progress"] == 5.0          # 60 % of one floor out of 12

    r = patch(client, site.id, 1, owner, {"progress": 100})
    assert floor(r, 1)["status"] == "active" and floor(r, 1)["actions"] == ["progress", "accept", "stop"]
    r = act(client, site.id, 1, "accept", owner)
    assert floor(r, 1)["status"] == "done" and floor(r, 1)["progress"] == 100 and floor(r, 1)["actions"] == []
    assert floor(r, 2)["actions"] == ["start"]              # the floor above is unlocked
    assert r.json()["summary"]["done"] == 1 and r.json()["summary"]["progress"] == 8.3


def test_stop_and_resume(client, site, owner):
    act(client, site.id, 1, "start", owner)
    r = act(client, site.id, 1, "stop", owner, reason=REASON)
    assert floor(r, 1)["status"] == "stopped" and floor(r, 1)["stop_reason"] == REASON
    assert floor(r, 1)["actions"] == ["resume"] and r.json()["summary"]["stopped"] == 1
    r = act(client, site.id, 1, "resume", owner)
    assert floor(r, 1)["status"] == "active" and floor(r, 1)["stop_reason"] == ""


# --- errors ---------------------------------------------------------------------------

def test_rule_violation_is_409_with_uzbek_detail(client, site, owner):
    r = act(client, site.id, 2, "start", owner)
    assert r.status_code == 409
    assert r.json() == {"detail": "Avval 1-qavat qabul qilinishi kerak."}


def test_accepting_a_plan_floor_is_409(client, site, owner):
    r = act(client, site.id, 1, "accept", owner)
    assert r.status_code == 409 and "«Reja» holatida" in r.json()["detail"]


@pytest.mark.parametrize("data", [{"progress": 150}, {"progress": "60"}, {"progress": True}, {}, [60]])
def test_bad_progress_is_400_on_the_progress_field(client, site, owner, data):
    act(client, site.id, 1, "start", owner)
    r = patch(client, site.id, 1, owner, data)
    assert r.status_code == 400
    assert list(r.json()) == ["progress"] and "0 dan 100 gacha" in r.json()["progress"][0]


@pytest.mark.parametrize("progress", [0, 99])
def test_accepting_below_100_percent_is_400_and_the_floor_stays_active(client, site, owner, progress):
    act(client, site.id, 1, "start", owner)
    patch(client, site.id, 1, owner, {"progress": progress})
    r = act(client, site.id, 1, "accept", owner)
    assert r.status_code == 400
    assert r.json() == {"progress": ["Qavatni qabul qilish uchun bajarilish 100% bo'lishi kerak."]}
    floor_row = Floor.objects.get(site=site, number=1)
    assert (floor_row.status, floor_row.progress, floor_row.accepted_at) == ("active", progress, None)


@pytest.mark.parametrize("data", [{}, {"reason": "abc"}, {"reason": 123}])
def test_stop_without_a_proper_reason_is_400(client, site, owner, data):
    act(client, site.id, 1, "start", owner)
    r = act(client, site.id, 1, "stop", owner, **data)
    assert r.status_code == 400 and list(r.json()) == ["reason"]
    assert floor(get(client, site.id, owner), 1)["status"] == "active"


@pytest.mark.parametrize("number, action", [(13, "start"), (0, "start"), (1, "delete"), (1, "approve")])
def test_unknown_floor_or_action_is_404(client, site, owner, number, action):
    assert act(client, site.id, number, action, owner).status_code == 404


def test_progress_on_unknown_floor_is_404(client, site, owner):
    assert patch(client, site.id, 99, owner, {"progress": 10}).status_code == 404


def test_wrong_http_methods_are_405(client, site, owner):
    assert client.post(url(site.id), {}, content_type="application/json", **owner).status_code == 405
    assert client.get(url(site.id, 1, "start"), **owner).status_code == 405
    assert client.delete(url(site.id, 1), **owner).status_code == 405
