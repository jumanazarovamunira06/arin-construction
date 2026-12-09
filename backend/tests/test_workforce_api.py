"""7C.3: workers and attendance API — access, isolation between companies, response shape, errors."""
from datetime import timedelta

import pytest
from django.contrib.auth import get_user_model

from accounts.serializers import RegistrationSerializer
from management.models import Attendance, Worker
from registration_payload import TODAY, registration_data
from sites.models import ConstructionSite

pytestmark = pytest.mark.django_db
COMPANY_PASSWORD = "Qurilish#2026"   # registration_data() default
ADMIN_PASSWORD = "Str0ngPass!"
RIVAL = {"username": "rival", "company_name": "Rival Build", "company_tin": "111222333",
         "site_permit_number": "RX-RIVAL-1"}
SECRET_NAME = "Maxfiy Begonayev"      # a rival's worker: must never appear in our responses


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


@pytest.fixture
def rival_site(admin_user):
    return ConstructionSite.review(register(**RIVAL).id, admin_user, approve=True)


@pytest.fixture
def rival_worker(rival_site):
    return Worker.objects.create(company=rival_site.company, full_name=SECRET_NAME, trade="helper")


@pytest.fixture
def ali(site):
    return Worker.objects.create(company=site.company, full_name="Ali Valiyev", trade="concrete")


@pytest.fixture
def vali(site):
    return Worker.objects.create(company=site.company, full_name="Vali Aliyev", trade="rebar")


def second_site(site, status="approved"):
    twin = ConstructionSite.objects.get(pk=site.pk)
    twin.pk = twin.id = None
    twin._state.adding = True
    twin.name, twin.permit_number = "Ikkinchi ob'ekt", "RX-TWIN-2"
    if status == "pending":
        twin.status, twin.reviewed_by, twin.reviewed_at = status, None, None
    twin.save()
    return twin


def auth(client, username, password) -> dict:
    response = client.post("/api/auth/login/", {"username": username, "password": password},
                           content_type="application/json")
    return {"HTTP_AUTHORIZATION": f"Bearer {response.json()['access']}"}


@pytest.fixture
def owner(client, site):
    return auth(client, "goldenhouse", COMPANY_PASSWORD)


def send(client, method, path, headers, data=None):
    return getattr(client, method)(path, data, content_type="application/json", **headers)


def sheet_url(site_id, day=None, week=False):
    path = f"/api/sites/{site_id}/attendance/" + ("week/" if week else "")
    return path + (f"?date={day.isoformat()}" if day else "")


# --- who may call -----------------------------------------------------------------------

@pytest.mark.parametrize("method, path", [
    ("get", "/api/workers/"), ("post", "/api/workers/"), ("patch", "/api/workers/1/"),
    ("post", "/api/workers/1/archive/"), ("get", "/api/sites/1/attendance/"),
    ("put", "/api/sites/1/attendance/"), ("get", "/api/sites/1/attendance/week/"),
])
def test_no_token_is_401(client, method, path):
    assert send(client, method, path, {}).status_code == 401


def test_platform_admin_is_not_a_company(client, site, admin_user, ali):
    headers = auth(client, "boss", ADMIN_PASSWORD)
    assert send(client, "get", "/api/workers/", headers).status_code == 403
    assert send(client, "get", sheet_url(site.id), headers).status_code == 403


# --- workers ------------------------------------------------------------------------------

def test_list_shows_only_own_workers(client, owner, ali, vali, rival_worker):
    response = send(client, "get", "/api/workers/", owner)
    assert response.status_code == 200
    assert response.json() == [
        {"id": ali.id, "full_name": "Ali Valiyev", "trade": "concrete", "trade_label": "Betonchi",
         "phone": "", "is_active": True},
        {"id": vali.id, "full_name": "Vali Aliyev", "trade": "rebar", "trade_label": "Armaturachi",
         "phone": "", "is_active": True},
    ]
    assert SECRET_NAME not in response.content.decode()


def test_list_filter_by_active(client, owner, ali, vali):
    send(client, "post", f"/api/workers/{vali.id}/archive/", owner)
    names = lambda q: [w["full_name"] for w in send(client, "get", f"/api/workers/{q}", owner).json()]
    assert names("?active=1") == ["Ali Valiyev"]
    assert names("?active=0") == ["Vali Aliyev"]
    assert names("") == ["Ali Valiyev", "Vali Aliyev"]


def test_add_worker(client, owner, site, rival_site):
    response = send(client, "post", "/api/workers/", owner,
                    {"full_name": "  Sardor  Aliyev", "trade": "welder", "phone": "+998901234567",
                     "company": rival_site.company_id, "is_active": False})
    assert response.status_code == 201
    body = response.json()
    assert (body["full_name"], body["trade_label"], body["is_active"]) == ("Sardor Aliyev", "Payvandchi", True)
    assert Worker.objects.get(pk=body["id"]).company == site.company


@pytest.mark.parametrize("data, field", [
    ({"trade": "welder"}, "full_name"),
    ({"full_name": "Sardor", "trade": "astronaut"}, "trade"),
    ({"full_name": "Sardor", "trade": "welder", "phone": "123"}, "phone"),
    ({"full_name": ["x"], "trade": "welder"}, "full_name"),
])
def test_add_worker_errors_are_400(client, owner, data, field):
    response = send(client, "post", "/api/workers/", owner, data)
    assert response.status_code == 400 and field in response.json()
    assert Worker.objects.count() == 0


def test_markup_in_a_worker_name_is_400(client, owner, ali):
    data = {"full_name": "<img src=x onerror=alert(1)>", "trade": "welder"}
    response = send(client, "post", "/api/workers/", owner, data)
    assert response.status_code == 400
    assert response.json() == {"full_name": ["F.I.Sh. da < va > belgilari bo'lmasin."]}
    response = send(client, "patch", f"/api/workers/{ali.id}/", owner, {"full_name": "Ali <b>"})
    assert response.status_code == 400 and Worker.objects.get(pk=ali.pk).full_name == "Ali Valiyev"


def test_add_worker_with_a_list_body_is_400(client, owner):
    assert send(client, "post", "/api/workers/", owner, ["Sardor"]).status_code == 400


def test_edit_worker(client, owner, ali):
    response = send(client, "patch", f"/api/workers/{ali.id}/", owner, {"trade": "mason"})
    assert response.status_code == 200 and response.json()["trade_label"] == "G'isht teruvchi"


def test_edit_error_is_400(client, owner, ali):
    response = send(client, "patch", f"/api/workers/{ali.id}/", owner, {"phone": "bad"})
    assert response.status_code == 400 and "phone" in response.json()


def test_archive_and_restore(client, owner, ali):
    assert send(client, "post", f"/api/workers/{ali.id}/archive/", owner).json()["is_active"] is False
    assert send(client, "post", f"/api/workers/{ali.id}/restore/", owner).json()["is_active"] is True


def test_unknown_worker_action_is_404(client, owner, ali):
    assert send(client, "post", f"/api/workers/{ali.id}/delete/", owner).status_code == 404
    assert Worker.objects.filter(pk=ali.pk).exists()


@pytest.mark.parametrize("method, suffix, data", [
    ("patch", "", {"full_name": "Hacked"}), ("post", "archive/", None), ("post", "restore/", None),
])
def test_rival_worker_is_404_and_untouched(client, owner, rival_worker, method, suffix, data):
    response = send(client, method, f"/api/workers/{rival_worker.id}/{suffix}", owner, data)
    assert response.status_code == 404
    assert SECRET_NAME not in response.content.decode()
    rival_worker.refresh_from_db()
    assert rival_worker.full_name == SECRET_NAME and rival_worker.is_active


# --- daily sheet -------------------------------------------------------------------------

def test_sheet_lists_active_workers_with_their_marks(client, owner, site, ali, vali, rival_worker):
    Attendance.objects.create(worker=ali, site=site, date=TODAY, status="present", hours=7.5)
    response = send(client, "get", sheet_url(site.id), owner)          # no date: today
    assert response.status_code == 200
    body = response.json()
    assert body["site"] == {"id": site.id, "name": site.name, "start_date": site.start_date.isoformat()}
    assert body["date"] == TODAY.isoformat()
    rows = {r["worker"]["full_name"]: (r["status"], r["hours"], r["elsewhere"]) for r in body["rows"]}
    assert rows == {"Ali Valiyev": ("present", 7.5, None), "Vali Aliyev": (None, None, None)}
    assert SECRET_NAME not in response.content.decode()


def test_sheet_shows_where_a_worker_is_busy(client, owner, site, ali):
    other = second_site(site)
    Attendance.objects.create(worker=ali, site=other, date=TODAY, status="present", hours=8)
    [row] = send(client, "get", sheet_url(site.id), owner).json()["rows"]
    assert (row["status"], row["elsewhere"]) == (None, "Ikkinchi ob'ekt")


def test_sheet_keeps_archived_worker_only_where_marked(client, owner, site, ali, vali):
    yesterday = TODAY - timedelta(days=1)
    Attendance.objects.create(worker=vali, site=site, date=yesterday, status="present", hours=8)
    send(client, "post", f"/api/workers/{vali.id}/archive/", owner)
    names = lambda day: [r["worker"]["full_name"] for r in send(client, "get", sheet_url(site.id, day), owner).json()["rows"]]
    assert names(yesterday) == ["Ali Valiyev", "Vali Aliyev"]    # history stays visible
    assert names(TODAY) == ["Ali Valiyev"]


def test_put_saves_and_returns_the_sheet(client, owner, site, ali, vali):
    response = send(client, "put", sheet_url(site.id, TODAY), owner, {"rows": [
        {"worker": ali.id, "status": "present", "hours": 8}, {"worker": vali.id, "status": "sick"}]})
    assert response.status_code == 200
    rows = {r["worker"]["id"]: (r["status"], r["hours"]) for r in response.json()["rows"]}
    assert rows == {ali.id: ("present", 8.0), vali.id: ("sick", 0.0)}
    assert Attendance.objects.filter(site=site, date=TODAY).count() == 2


def test_put_error_is_400_keyed_by_worker_and_saves_nothing(client, owner, site, ali, vali):
    response = send(client, "put", sheet_url(site.id), owner, {"rows": [
        {"worker": ali.id, "status": "present", "hours": 8},
        {"worker": vali.id, "status": "present", "hours": 25}]})
    assert response.status_code == 400
    assert response.json() == {str(vali.id): ["Kelgan ishchi uchun soat 0,5 dan 24 gacha bo'lsin."]}
    assert Attendance.objects.count() == 0


def test_put_with_a_rival_worker_reveals_nothing(client, owner, site, rival_worker):
    response = send(client, "put", sheet_url(site.id), owner,
                    {"rows": [{"worker": rival_worker.id, "status": "present", "hours": 8}]})
    assert response.status_code == 400
    assert response.json() == {str(rival_worker.id): ["Ishchi topilmadi."]}
    assert SECRET_NAME not in response.content.decode()
    assert Attendance.objects.count() == 0


@pytest.mark.parametrize("data", [None, [], {"rows": "x"}, {"other": []}])
def test_put_with_a_bad_body_is_400(client, owner, site, data):
    assert send(client, "put", sheet_url(site.id), owner, data).status_code == 400


@pytest.mark.parametrize("query, message", [
    ("?date=02.12.2026", "Sana YYYY-MM-DD formatida bo'lsin."),
    ("?date=2026-02-30", "Sana YYYY-MM-DD formatida bo'lsin."),
    ("?date=1999-12-31", "Sana 2000–2100 yillar oralig'ida bo'lsin."),
    ("?date=9999-12-31", "Sana 2000–2100 yillar oralig'ida bo'lsin."),
])
@pytest.mark.parametrize("method, week", [("get", False), ("put", False), ("get", True)])
def test_bad_date_is_400(client, owner, site, query, message, method, week):
    path = f"/api/sites/{site.id}/attendance/" + ("week/" if week else "") + query
    response = send(client, method, path, owner, {"rows": []})
    assert response.status_code == 400 and response.json() == {"date": [message]}


@pytest.mark.parametrize("method", ["get", "put"])
def test_future_day_sheet_is_400(client, owner, site, method):
    response = send(client, method, sheet_url(site.id, TODAY + timedelta(days=1)), owner, {"rows": []})
    assert response.status_code == 400
    assert response.json() == {"date": ["Kelajakdagi kun uchun davomat yozib bo'lmaydi."]}


def test_put_before_the_site_started_is_400(client, owner, site):
    ConstructionSite.objects.filter(pk=site.pk).update(start_date=TODAY - timedelta(days=2))
    day = TODAY - timedelta(days=3)
    response = send(client, "put", sheet_url(site.id, day), owner, {"rows": []})
    assert response.status_code == 400 and "undan oldingi kun" in response.json()["date"][0]


# --- other company's site / own site not approved ---------------------------------------------

@pytest.mark.parametrize("method, week", [("get", False), ("put", False), ("get", True)])
def test_rival_site_is_404_and_untouched(client, owner, rival_site, rival_worker, method, week):
    Attendance.objects.create(worker=rival_worker, site=rival_site, date=TODAY, status="present", hours=8)
    response = send(client, method, sheet_url(rival_site.id, week=week), owner, {"rows": []})
    assert response.status_code == 404
    assert SECRET_NAME not in response.content.decode() and rival_site.name not in response.content.decode()
    assert Attendance.objects.filter(site=rival_site).count() == 1     # PUT [] did not wipe it


@pytest.mark.parametrize("method, week", [("get", False), ("put", False), ("get", True)])
def test_own_pending_site_is_403(client, owner, site, ali, method, week):
    pending = second_site(site, status="pending")
    response = send(client, method, sheet_url(pending.id, week=week), owner,
                    {"rows": [{"worker": ali.id, "status": "present", "hours": 8}]})
    assert response.status_code == 403
    assert Attendance.objects.count() == 0


# --- week ----------------------------------------------------------------------------------

def test_week_summary(client, owner, site, ali, rival_worker):
    monday = TODAY - timedelta(days=TODAY.weekday() + 7)     # last week's Monday
    for offset, hours in enumerate(["8", "10", "8", "8", "8"]):
        Attendance.objects.create(worker=ali, site=site, date=monday + timedelta(days=offset),
                                  status="present", hours=hours)
    response = send(client, "get", sheet_url(site.id, monday + timedelta(days=2), week=True), owner)
    assert response.status_code == 200
    body = response.json()
    assert (body["week_start"], body["week_end"]) == (monday.isoformat(), (monday + timedelta(days=6)).isoformat())
    assert (body["day_limit"], body["week_limit"]) == (8.0, 40.0)
    [item] = body["workers"]
    assert item["worker"] == ali.id and item["full_name"] == "Ali Valiyev"
    assert item["total_hours"] == 42.0 and item["other_sites_hours"] == 0.0 and item["over_week_limit"] is True
    assert item["overtime_days"] == [(monday + timedelta(days=1)).isoformat()]
    assert item["days"][monday.isoformat()] == 8.0 and len(item["days"]) == 5
    assert SECRET_NAME not in response.content.decode()


def test_week_with_no_marks_is_empty(client, owner, site, ali):
    assert send(client, "get", sheet_url(site.id, week=True), owner).json()["workers"] == []
