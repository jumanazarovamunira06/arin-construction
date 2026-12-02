"""RegistrationSerializer: validation of all three steps, error naming, atomic creation; licence and drawings (8.5)."""
from datetime import timedelta

import pytest
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile

from accounts.serializers import RegistrationSerializer
from companies.models import Company
from registration_payload import TODAY, registration_data
from sites.models import ConstructionSite

User = get_user_model()

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def temp_media(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path


def errors_for(**overrides) -> dict:
    serializer = RegistrationSerializer(data=registration_data(**overrides))
    assert not serializer.is_valid()
    return serializer.errors


def register(**overrides):
    serializer = RegistrationSerializer(data=registration_data(**overrides))
    assert serializer.is_valid(), serializer.errors
    return serializer.save()


def test_valid_registration_creates_user_company_and_pending_site():
    site = register()
    user = User.objects.get(username="goldenhouse")
    assert user.role == User.Role.COMPANY
    assert user.check_password("Qurilish#2026")
    assert user.company.tin == "305123456"
    assert site.company == user.company
    assert site.status == ConstructionSite.Status.PENDING


def test_password_mismatch_is_reported_on_confirm_field():
    assert "password_confirm" in errors_for(password_confirm="Boshqa#2026")


@pytest.mark.parametrize("weak", ["12345678", "password", "qisqa1"])
def test_weak_password_is_rejected(weak):
    assert "password" in errors_for(password=weak, password_confirm=weak)


def test_password_similar_to_username_is_rejected():
    assert "password" in errors_for(username="goldenhouse1", password="goldenhouse1", password_confirm="goldenhouse1")


def test_taken_username_is_rejected():
    register()
    assert "username" in errors_for(company_tin="111222333", site_permit_number="RX-2026-000999")


def test_taken_tin_is_reported_as_company_tin():
    register()
    assert "company_tin" in errors_for(username="other", site_permit_number="RX-2026-000999")


def test_taken_permit_number_is_reported_as_site_permit_number():
    register()
    assert "site_permit_number" in errors_for(username="other", company_tin="111222333")


def test_all_errors_are_returned_together():
    errors = errors_for(company_tin="123", company_phone="901234567", site_floors=0,
                        site_latitude="50.000000", password_confirm="Boshqa#2026")
    assert {"company_tin", "company_phone", "site_floors", "site_latitude", "password_confirm"} <= set(errors)


def test_model_rule_in_clean_is_applied():
    errors = errors_for(site_deadline=TODAY.isoformat())  # same day as start
    assert "site_deadline" in errors


def test_fake_document_is_rejected():
    fake = SimpleUploadedFile("ruxsatnoma.pdf", b"MZ\x90\x00payload")
    assert "site_permit_document" in errors_for(site_permit_document=fake)


def test_missing_fields_are_required():
    serializer = RegistrationSerializer(data={})
    assert not serializer.is_valid()
    assert len(serializer.errors) == 28


def test_client_cannot_self_approve():
    site = register(status="approved", site_status="approved", role="admin")
    assert site.status == ConstructionSite.Status.PENDING
    assert User.objects.get(username="goldenhouse").role == User.Role.COMPANY


def test_response_contains_no_password_or_file_paths():
    serializer = RegistrationSerializer(data=registration_data())
    serializer.is_valid()
    serializer.save()
    assert serializer.data == {
        "username": "goldenhouse", "company": "Golden House",
        "site_id": ConstructionSite.objects.get().id, "status": "pending",
    }


def test_failure_while_saving_site_rolls_back_user_and_company(monkeypatch):
    def broken_save(*args, **kwargs):
        raise RuntimeError("disk full")

    serializer = RegistrationSerializer(data=registration_data())
    assert serializer.is_valid(), serializer.errors
    monkeypatch.setattr(ConstructionSite, "save", broken_save)
    with pytest.raises(RuntimeError):
        serializer.save()
    assert User.objects.count() == 0
    assert Company.objects.count() == 0
    assert ConstructionSite.objects.count() == 0


# --- licence and project drawings (8.5) ----------------------------------------------------------------

def licence(**overrides) -> dict:
    data = {"company_license_number": "AL-2024-0001",
            "company_license_document": SimpleUploadedFile("litsenziya.pdf", b"%PDF-1.7\nlic"),
            "company_license_valid_until": (TODAY + timedelta(days=365)).isoformat()}
    data.update(overrides)
    return data


def drawings() -> dict:
    return {"site_project_document": SimpleUploadedFile("chizmalar.pdf", b"%PDF-1.7\ndrawings")}


def test_registration_without_licence_and_drawings_still_works():
    site = register()
    assert (site.company.license_number, site.company.license_document.name, site.project_document.name) == ("", "", "")


def test_registration_with_licence_and_drawings_saves_them():
    site = register(**licence(), **drawings())
    company = site.company
    assert company.license_number == "AL-2024-0001"
    assert company.license_document.name.startswith("documents/licenses/")
    assert company.license_valid_until == TODAY + timedelta(days=365)
    assert site.project_document.name.startswith("documents/projects/")


@pytest.mark.parametrize("overrides, field", [
    ({"company_license_document": None}, "company_license_document"),
    ({"company_license_number": "", "company_license_valid_until": None}, "company_license_number"),
])
def test_half_a_licence_is_reported_on_the_request_field(overrides, field):
    data = {k: v for k, v in licence(**overrides).items() if v is not None}
    assert set(errors_for(**data)) == {field}


def test_licence_expired_yesterday_is_rejected_today_is_fine():
    assert errors_for(**licence(company_license_valid_until=(TODAY - timedelta(days=1)).isoformat())) == {
        "company_license_valid_until": ["Litsenziya muddati o'tgan."]}
    register(**licence(company_license_valid_until=TODAY.isoformat()))


def test_licence_number_taken_by_another_company_is_rejected():
    register(**licence())
    errors = errors_for(**licence(), company_tin="111222333", site_permit_number="RX-OTHER-1", username="other")
    assert errors == {"company_license_number": ["Bu litsenziya raqami boshqa kompaniyada ro'yxatdan o'tgan."]}


def test_drawings_must_be_pdf():
    errors = errors_for(site_project_document=SimpleUploadedFile("chizma.png", b"\x89PNG\r\n\x1a\nbody"))
    assert errors == {"site_project_document": ["Faqat PDF fayl yuklash mumkin."]}
