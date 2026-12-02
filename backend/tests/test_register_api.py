"""POST /api/auth/register/ over HTTP: status codes, response body, database and disk state."""
from pathlib import Path

import pytest
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError

from companies.models import Company
from registration_payload import registration_data
from sites.models import ConstructionSite

User = get_user_model()
URL = "/api/auth/register/"

pytestmark = pytest.mark.django_db


@pytest.fixture
def media(settings, tmp_path) -> Path:
    settings.MEDIA_ROOT = tmp_path
    return tmp_path


def stored_files(media: Path) -> list:
    return [p for p in media.rglob("*") if p.is_file()]


def assert_nothing_saved(media: Path):
    assert User.objects.count() == 0
    assert Company.objects.count() == 0
    assert ConstructionSite.objects.count() == 0
    assert stored_files(media) == []


def test_valid_multipart_registration_returns_201(client, media):
    response = client.post(URL, registration_data())  # Django's test client sends multipart by default
    assert response.status_code == 201
    assert User.objects.count() == Company.objects.count() == ConstructionSite.objects.count() == 1
    assert len(stored_files(media)) == 3


def test_response_has_only_public_fields(client, media):
    body = client.post(URL, registration_data()).json()
    assert body == {"username": "goldenhouse", "company": "Golden House",
                    "site_id": ConstructionSite.objects.get().id, "status": "pending"}


def test_endpoint_is_open_to_anonymous_users(client, media):
    assert "_auth_user_id" not in client.session  # nobody is logged in
    assert client.post(URL, registration_data()).status_code == 201


@pytest.mark.parametrize("overrides, field", [
    ({"company_tin": "12345"}, "company_tin"),
    ({"site_floors": 0}, "site_floors"),
    ({"password_confirm": "Boshqa#2026"}, "password_confirm"),
    ({"site_permit_document": SimpleUploadedFile("r.pdf", b"MZ\x90\x00payload")}, "site_permit_document"),
])
def test_invalid_data_returns_400_and_saves_nothing(client, media, overrides, field):
    response = client.post(URL, registration_data(**overrides))
    assert response.status_code == 400
    assert field in response.json()
    assert_nothing_saved(media)


def test_duplicate_registration_returns_400_and_keeps_only_first(client, media):
    client.post(URL, registration_data())
    response = client.post(URL, registration_data())
    assert response.status_code == 400
    assert {"username", "company_tin", "site_permit_number"} <= set(response.json())
    assert User.objects.count() == 1
    assert len(stored_files(media)) == 3  # only the first application's files


def test_failure_during_save_leaves_no_orphan_files(client, media, monkeypatch):
    """Regression: the database rolled back but the certificate file stayed on disk."""
    def broken_save(*args, **kwargs):
        raise RuntimeError("disk full")

    monkeypatch.setattr(ConstructionSite, "save", broken_save)
    client.raise_request_exception = False
    response = client.post(URL, registration_data())
    assert response.status_code == 500
    assert_nothing_saved(media)


def test_race_on_unique_field_returns_400_not_500(client, media, monkeypatch):
    """Two requests with the same TIN can both pass validation; the database stops the second."""
    def conflicting_save(*args, **kwargs):
        raise IntegrityError("duplicate key value violates unique constraint")

    monkeypatch.setattr(Company, "save", conflicting_save)
    response = client.post(URL, registration_data())
    assert response.status_code == 400
    assert "non_field_errors" in response.json()
    assert_nothing_saved(media)


def test_json_body_is_rejected_with_415(client, media):
    payload = {k: v for k, v in registration_data().items() if not hasattr(v, "read")}
    response = client.post(URL, payload, content_type="application/json")
    assert response.status_code == 415
    assert_nothing_saved(media)


@pytest.mark.parametrize("method", ["get", "put", "patch", "delete"])
def test_only_post_is_allowed(client, method):
    assert getattr(client, method)(URL).status_code == 405
