"""21.4: the BIM version API — list, a version's file, comparison, restoring. Everyone of the company with the site
reads; only the owner uploads and restores; another company's site is 404."""
import pytest
from rest_framework_simplejwt.tokens import AccessToken

from management.models import BimVersion, record_inspection, save_bim
from test_bim_elements_api import member
from test_bim_rules import make_site, upload
from test_bim_versions import COLUMN, GEOMETRY, NEW_ID, second_version

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def temp_media(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path


@pytest.fixture
def admin(django_user_model):
    return django_user_model.objects.create_superuser(username="platform_admin", password="Str0ngPass!")


@pytest.fixture
def site(admin):
    site = make_site(admin, floors=5)
    save_bim(site, upload(GEOMETRY), author=site.company.user, note="Birinchi")
    return site


@pytest.fixture
def people(site):
    return {"owner": site.company.user, "foreman": member(site, "foreman", "prorab", [site]),
            "accountant": member(site, "accountant", "hisobchi")}


def api(client, user, method, path, data=None, **extra):
    auth = {"HTTP_AUTHORIZATION": f"Bearer {AccessToken.for_user(user)}"}
    if method == "put":
        return client.put(path, data, **auth, **extra)   # multipart is built by the caller
    return getattr(client, method)(path, data or {}, **({} if method == "get" else {"content_type": "application/json"}),
                                   **auth)


def url(site, tail=""):
    return f"/api/sites/{site.pk}/bim/{tail}"


def put_file(client, user, site, content, note=""):
    from django.test.client import MULTIPART_CONTENT, encode_multipart, BOUNDARY
    body = encode_multipart(BOUNDARY, {"file": upload(content), "note": note})
    return api(client, user, "put", url(site), body, content_type=MULTIPART_CONTENT)


def test_upload_records_who_and_why_and_answers_with_the_version(client, site, people):
    response = put_file(client, people["owner"], site, second_version(), note="Ustun K-1.1 siljidi")
    assert response.status_code == 200 and response.json()["model"]["version"] == 2
    latest = BimVersion.objects.get(number=2)
    assert (latest.uploaded_by, latest.note) == (people["owner"], "Ustun K-1.1 siljidi")
    assert put_file(client, people["foreman"], site, GEOMETRY).status_code == 403


def test_list_is_newest_first_for_every_role(client, site, people):
    put_file(client, people["owner"], site, second_version())
    for user in people.values():
        response = api(client, user, "get", url(site, "versions/"))
        assert response.status_code == 200
    first, second = response.json()["versions"][1], response.json()["versions"][0]
    assert second["number"] == 2 and second["current"] and not first["current"]
    assert first["storeys"] == site.bim.versions.get(number=1).storeys and len(first["storeys"]) == 5
    assert first == {"number": 1, "current": False, "building_name": first["building_name"], "elements": 110,
                     "storeys": first["storeys"],
                     "note": "Birinchi", "restored_from": None, "uploaded_by": {"name": people["owner"].username,
                                                                                 "role": "Ob'ekt egasi"},
                     "uploaded_at": first["uploaded_at"]}
    assert "file" not in first


def test_an_old_version_file_can_be_downloaded(client, site, people):
    put_file(client, people["owner"], site, second_version())
    response = api(client, people["accountant"], "get", url(site, "versions/1/file/"))
    assert response.status_code == 200 and b"".join(response.streaming_content) == GEOMETRY
    assert response["Content-Disposition"] == f'attachment; filename="bim-{site.pk}-v1.ifc"'
    assert response["X-Content-Type-Options"] == "nosniff" and response["Cache-Control"] == "private, no-store"
    assert api(client, people["owner"], "get", url(site, "versions/9/file/")).status_code == 404


def test_compare_defaults_to_the_current_version_and_checks_its_input(client, site, people):
    owner = people["owner"]
    bim = site.bim
    for status in ("in_progress", "under_review", "completed"):
        record_inspection(bim, [COLUMN], owner, status, may_decide=True)
    put_file(client, owner, site, second_version())
    response = api(client, people["foreman"], "get", url(site, "compare/"), {"from": 1})
    assert response.status_code == 200
    data = response.json()
    assert (data["from"], data["to"], data["unchanged"]) == (1, 2, 107)
    assert [r["global_id"] for r in data["added"]] == [NEW_ID]
    assert {r["global_id"]: r["attention"] for r in data["changed"]}[COLUMN] is True
    for bad in ({}, {"from": "x"}, {"from": 0}, {"from": 1, "to": "-2"}):
        assert api(client, owner, "get", url(site, "compare/"), bad).status_code == 400
    assert api(client, owner, "get", url(site, "compare/"), {"from": 1, "to": 7}).status_code == 404


def test_only_the_owner_restores_and_not_the_current_version(client, site, people):
    put_file(client, people["owner"], site, second_version())
    for role in ("foreman", "accountant"):
        assert api(client, people[role], "post", url(site, "versions/1/restore/")).status_code == 403
    assert api(client, people["owner"], "post", url(site, "versions/2/restore/")).status_code == 409
    response = api(client, people["owner"], "post", url(site, "versions/1/restore/"), {"note": "Eski loyiha"})
    assert response.status_code == 200 and response.json()["model"]["version"] == 3
    latest = BimVersion.objects.get(number=3)
    assert (latest.restored_from, latest.note) == (1, "Eski loyiha")


def test_another_companys_site_is_not_found(client, site, people, admin):
    rival_site = make_site(admin, floors=5, username="raqib", company_tin="305999999", site_permit_number="R-1")
    rival = rival_site.company.user
    for tail in ("versions/", "versions/1/file/", "compare/?from=1"):
        assert api(client, rival, "get", url(site, tail)).status_code == 404
    assert api(client, rival, "post", url(site, "versions/1/restore/")).status_code == 404
    assert api(client, rival, "get", url(rival_site, "versions/")).status_code == 404   # no model there yet
