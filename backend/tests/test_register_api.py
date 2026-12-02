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


# --- licence and drawings over HTTP; request size limit (8.5) ---------------------------------------------

def extras() -> dict:
    return {"company_license_number": "AL-2024-0001",
            "company_license_document": SimpleUploadedFile("litsenziya.png", b"\x89PNG\r\n\x1a\nlic"),
            "company_license_valid_until": "",
            "site_project_document": SimpleUploadedFile("chizmalar.pdf", b"%PDF-1.7\ndrawings")}


def test_registration_with_licence_and_drawings_stores_five_files(client, media):
    response = client.post(URL, registration_data(**extras()))
    assert response.status_code == 201
    folders = sorted(p.parent.name for p in stored_files(media))
    assert folders == ["cadastre", "certificates", "licenses", "permits", "projects"]


def test_error_in_a_new_field_returns_400_and_saves_nothing(client, media):
    response = client.post(URL, registration_data(**{**extras(), "company_license_valid_until": "2000-01-01"}))
    assert response.status_code == 400
    assert response.json() == {"company_license_valid_until": ["Litsenziya muddati o'tgan."]}
    assert_nothing_saved(media)


def test_failure_after_files_are_written_removes_new_files_too(client, media, monkeypatch):
    """The site's files (drawings included) are written by its save(); if the transaction then fails, none stay."""
    real_save = ConstructionSite.save

    def save_then_fail(self, *args, **kwargs):
        real_save(self, *args, **kwargs)
        raise RuntimeError("disk full")

    monkeypatch.setattr(ConstructionSite, "save", save_then_fail)
    client.raise_request_exception = False
    assert client.post(URL, registration_data(**extras())).status_code == 500
    assert_nothing_saved(media)


def test_oversized_request_is_refused_before_reading_the_body(client, media, settings):
    response = client.post(URL, registration_data(), CONTENT_LENGTH=str(settings.MAX_REQUEST_BYTES + 1))
    assert response.status_code == 413
    assert response.json() == {"detail": "So'rov hajmi 100 MB dan oshmasligi kerak."}
    assert_nothing_saved(media)


def test_request_exactly_at_the_limit_goes_through(client, media, settings):
    body = client.post(URL, registration_data())     # measure a real request, then make it the limit
    assert body.status_code == 201
    User.objects.all().delete()
    for f in stored_files(media):
        f.unlink()
    settings.MAX_REQUEST_BYTES = int(body.wsgi_request.META["CONTENT_LENGTH"])
    assert client.post(URL, registration_data()).status_code == 201
    settings.MAX_REQUEST_BYTES -= 1
    User.objects.all().delete()
    assert client.post(URL, registration_data()).status_code == 413


def test_size_limit_is_the_first_middleware(settings):
    assert settings.MIDDLEWARE[0] == "config.middleware.RequestSizeLimitMiddleware"
    assert settings.MAX_REQUEST_BYTES == 100 * 1024 * 1024


def test_empty_optional_fields_of_a_form_mean_no_licence(client, media):
    """A browser form sends empty inputs as "" — that must mean "not given", not an invalid date."""
    response = client.post(URL, registration_data(company_license_number="", company_license_valid_until=""))
    assert response.status_code == 201
    company = Company.objects.get()
    assert (company.license_number, company.license_document.name, company.license_valid_until) == ("", "", None)
