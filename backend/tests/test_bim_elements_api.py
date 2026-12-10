"""20.3: the BIM element API — list for the 3D colours, one element with its history and the caller's actions,
status changes (one or a group) and evidence, evidence download. Roles: the owner and the site's foreman work,
only the owner decides, the accountant reads."""
import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework_simplejwt.tokens import AccessToken

from management.models import BimElement, save_bim
from sites.models import CompanyMember
from test_bim_rules import SAMPLES, make_site, upload

pytestmark = pytest.mark.django_db
GEOMETRY = (SAMPLES / "geometriya_bino.ifc").read_bytes()
WALL = "3Geok00000000000000000"
PNG = b"\x89PNG\r\n\x1a\n"


@pytest.fixture(autouse=True)
def temp_media(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path


@pytest.fixture
def admin(django_user_model):
    return django_user_model.objects.create_superuser(username="platform_admin", password="Str0ngPass!")


@pytest.fixture
def site(admin):
    site = make_site(admin, floors=5)
    save_bim(site, upload(GEOMETRY))
    return site


def member(site, role, username, sites=()):
    from django.contrib.auth import get_user_model
    user = get_user_model().objects.create_user(username=username, password="Qurilish#2026")
    m = CompanyMember.objects.create(user=user, company=site.company, role=role, full_name=f"{username.title()} Aka",
                                     must_change_password=False)
    m.sites.set(sites)
    return user


@pytest.fixture
def people(site):
    return {"owner": site.company.user, "foreman": member(site, "foreman", "prorab", [site]),
            "accountant": member(site, "accountant", "hisobchi")}


def api(client, user, method, url, data=None, multipart=False):
    auth = {"HTTP_AUTHORIZATION": f"Bearer {AccessToken.for_user(user)}"}
    if multipart:
        return getattr(client, method)(url, data, **auth)
    return getattr(client, method)(url, data or {}, content_type="application/json", **auth)


def url(site, tail=""):
    return f"/api/sites/{site.pk}/bim/{tail}"


def change(client, user, site, status, ids=(WALL,), note=""):
    return api(client, user, "post", url(site, "inspections/"), {"global_ids": list(ids), "status": status, "note": note})


def test_list_gives_every_element_with_its_status_and_a_summary(client, site, people):
    for role in people.values():
        response = api(client, role, "get", url(site, "elements/"))
        assert response.status_code == 200
    data = response.json()
    assert len(data["elements"]) == 110
    assert data["elements"][1] == {"global_id": WALL, "ifc_type": "IFCWALL", "name": "Devor D-1.1", "floor": 1,
                                   "status": "not_started", "in_model": True}
    assert data["summary"] == {"not_started": 110, "in_progress": 0, "under_review": 0, "completed": 0, "rejected": 0}


def test_no_model_yet_is_404(client, admin):
    site = make_site(admin, floors=5)
    assert api(client, site.company.user, "get", url(site, "elements/")).status_code == 404


def test_foreman_moves_to_review_and_only_the_owner_decides(client, site, people):
    foreman, owner = people["foreman"], people["owner"]
    assert change(client, foreman, site, "in_progress").status_code == 201
    response = change(client, foreman, site, "under_review", note="Quyildi, tekshirishga tayyor")
    assert response.status_code == 201 and response.json() == {"elements": [{
        "global_id": WALL, "ifc_type": "IFCWALL", "name": "Devor D-1.1", "floor": 1, "status": "under_review",
        "in_model": True}]}
    refused = change(client, foreman, site, "completed")
    assert refused.status_code == 409 and "faqat ob'ekt egasi" in refused.json()["detail"]
    assert change(client, owner, site, "rejected").status_code == 400            # a rejection needs a reason
    assert change(client, owner, site, "rejected", note="Armatura himoya qatlami yupqa").status_code == 201
    assert BimElement.objects.get(global_id=WALL).status == "rejected"


def test_detail_shows_history_authors_and_the_callers_own_actions(client, site, people):
    change(client, people["foreman"], site, "in_progress")
    change(client, people["foreman"], site, "under_review")
    detail = {role: api(client, user, "get", url(site, f"elements/{WALL}/")).json() for role, user in people.items()}
    assert detail["owner"]["actions"] == {"statuses": ["completed", "rejected"], "note": True}
    assert detail["foreman"]["actions"] == {"statuses": [], "note": True}
    assert detail["accountant"]["actions"] == {"statuses": [], "note": False}
    history = detail["accountant"]["history"]
    assert [(h["previous_status"], h["status"]) for h in history] == [("not_started", "in_progress"),
                                                                    ("in_progress", "under_review")]
    assert history[0]["author"] == {"name": "Prorab Aka", "role": "Prorab"}
    change(client, people["owner"], site, "completed")
    last = api(client, people["owner"], "get", url(site, f"elements/{WALL}/")).json()
    assert last["history"][-1]["author"] == {"name": people["owner"].username, "role": "Ob'ekt egasi"}
    assert last["actions"]["statuses"] == ["in_progress"]                    # the owner may reopen, with a reason


def test_unknown_element_is_404(client, site, people):
    assert api(client, people["owner"], "get", url(site, "elements/3GeoNOPE00000000000000/")).status_code == 404


def test_group_change_from_a_json_list(client, site, people):
    columns = list(BimElement.objects.filter(floor=2, ifc_type="IFCCOLUMN").values_list("global_id", flat=True))
    response = change(client, people["foreman"], site, "in_progress", ids=columns)
    assert response.status_code == 201 and len(response.json()["elements"]) == 12
    again = change(client, people["foreman"], site, "in_progress", ids=columns)
    assert again.status_code == 409 and "allaqachon" in again.json()["detail"]


def test_bad_input_is_400_with_the_field(client, site, people):
    assert set(change(client, people["owner"], site, "tayyor").json()) == {"status"}
    assert set(change(client, people["owner"], site, "in_progress", ids=[]).json()) == {"global_ids"}
    body = api(client, people["owner"], "post", url(site, "inspections/"), {"global_ids": WALL, "status": "in_progress"})
    assert body.status_code == 400                                          # a string is not a list


def test_evidence_upload_and_download(client, site, people, tmp_path):
    photo = SimpleUploadedFile("ustun.png", PNG + b"rasm")
    response = api(client, people["foreman"], "post", url(site, "inspections/"), {
        "global_ids": [WALL], "status": "in_progress", "note": "Qolip", "files": [photo]}, multipart=True)
    assert response.status_code == 201
    detail = api(client, people["accountant"], "get", url(site, f"elements/{WALL}/"))
    assert b"documents/" not in detail.content                               # the stored path is never sent
    (evidence,) = detail.json()["history"][0]["evidence"]
    assert (evidence["name"], evidence["size"]) == ("ustun.png", 12)
    file = api(client, people["accountant"], "get", url(site, f"evidence/{evidence['id']}/"))
    assert file.status_code == 200 and b"".join(file.streaming_content) == PNG + b"rasm"
    assert file["X-Content-Type-Options"] == "nosniff" and "attachment" in file["Content-Disposition"]
    assert file["Cache-Control"] == "private, no-store"


def test_bad_evidence_is_400(client, site, people):
    response = api(client, people["foreman"], "post", url(site, "inspections/"), {
        "global_ids": [WALL], "status": "in_progress", "files": [SimpleUploadedFile("x.exe", b"MZ")]}, multipart=True)
    assert response.status_code == 400 and "files" in response.json()
    assert BimElement.objects.get(global_id=WALL).status == "not_started"


def test_evidence_of_another_site_is_404(client, site, people, admin):
    rival = make_site(admin, floors=5, username="raqib", company_tin="305999999", site_permit_number="R-1")
    save_bim(rival, upload(GEOMETRY))
    api(client, rival.company.user, "post", url(rival, "inspections/"), {
        "global_ids": [WALL], "status": "in_progress", "files": [SimpleUploadedFile("r.png", PNG)]}, multipart=True)
    rival_evidence = BimElement.objects.get(bim__site=rival, global_id=WALL).inspections.get().evidence.get()
    assert api(client, people["owner"], "get", url(site, f"evidence/{rival_evidence.pk}/")).status_code == 404
    assert api(client, people["owner"], "get", url(rival, f"evidence/{rival_evidence.pk}/")).status_code == 404
    assert api(client, people["owner"], "get", url(rival, "elements/")).status_code == 404


def test_foreman_of_another_site_cannot_touch_this_one(client, site, admin):
    other = make_site(admin, floors=5, username="boshqa", company_tin="305888888", site_permit_number="B-9")
    stranger = member(other, "foreman", "begona", [other])
    assert api(client, stranger, "get", url(site, "elements/")).status_code == 404
    assert change(client, stranger, site, "in_progress").status_code == 404
