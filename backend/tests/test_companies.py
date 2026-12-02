"""Company model: field rules in Django and in PostgreSQL, relation to User, document upload."""
import re

import pytest
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError, transaction

from companies.models import Company

User = get_user_model()
PDF = b"%PDF-1.7\n"


@pytest.fixture(autouse=True)
def temp_media(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path


def make_user(username="goldenhouse"):
    return User.objects.create_user(username=username, password="Str0ngPass!")


def company_data(user, **overrides):
    data = {
        "user": user,
        "name": "Golden House",
        "legal_form": Company.LegalForm.LLC,
        "tin": "305123456",
        "legal_address": "Toshkent sh., Yunusobod t., Amir Temur ko'chasi 1",
        "director_full_name": "Murod Salimov",
        "phone": "+998901234567",
        "email": "info@goldenhouse.uz",
        "registration_certificate": SimpleUploadedFile("guvohnoma.pdf", PDF + b"body"),
    }
    data.update(overrides)
    return data


def field_errors(company) -> dict:
    with pytest.raises(ValidationError) as exc:
        company.full_clean()
    return exc.value.message_dict


@pytest.mark.django_db
def test_valid_company_is_saved_with_certificate():
    company = Company(**company_data(make_user()))
    company.full_clean()
    company.save()
    company.refresh_from_db()
    assert Company.objects.count() == 1
    assert re.match(r"^documents/certificates/[0-9a-f]{32}\.pdf$", company.registration_certificate.name)
    assert company.registration_certificate.read() == PDF + b"body"


@pytest.mark.django_db
@pytest.mark.parametrize("tin", ["30512345", "3051234567", "30512345A", "ABCDEFGHI"])
def test_invalid_tin_is_rejected_by_django(tin):
    assert "tin" in field_errors(Company(**company_data(make_user(), tin=tin)))


@pytest.mark.django_db
def test_invalid_tin_is_rejected_by_postgresql():
    Company.objects.create(**company_data(make_user()))
    # .update() skips Django validation entirely; the database CHECK must still refuse it.
    with pytest.raises(IntegrityError), transaction.atomic():
        Company.objects.update(tin="ABCDEFGHI")


@pytest.mark.django_db
def test_duplicate_tin_is_rejected():
    Company.objects.create(**company_data(make_user("first")))
    duplicate = Company(**company_data(make_user("second")))
    assert "tin" in field_errors(duplicate)
    with pytest.raises(IntegrityError), transaction.atomic():
        Company.objects.create(**company_data(User.objects.get(username="second")))


@pytest.mark.django_db
def test_valid_phone_is_accepted():
    Company(**company_data(make_user(), phone="+998901234567")).full_clean()


@pytest.mark.django_db
@pytest.mark.parametrize("phone", ["901234567", "+79011234567", "+99890123456", "+9989012345678", "+998 90 123 45 67"])
def test_invalid_phone_is_rejected(phone):
    assert "phone" in field_errors(Company(**company_data(make_user(), phone=phone)))


@pytest.mark.django_db
def test_invalid_phone_is_rejected_by_postgresql():
    Company.objects.create(**company_data(make_user()))
    with pytest.raises(IntegrityError), transaction.atomic():
        Company.objects.update(phone="901234567")


@pytest.mark.django_db
def test_invalid_legal_form_is_rejected():
    assert "legal_form" in field_errors(Company(**company_data(make_user(), legal_form="corp")))
    Company.objects.create(**company_data(make_user("other"), tin="111222333"))
    with pytest.raises(IntegrityError), transaction.atomic():
        Company.objects.update(legal_form="corp")


@pytest.mark.django_db
def test_one_user_cannot_have_two_companies():
    user = make_user()
    Company.objects.create(**company_data(user))
    with pytest.raises(IntegrityError), transaction.atomic():
        Company.objects.create(**company_data(user, tin="111222333"))


@pytest.mark.django_db
def test_deleting_user_deletes_company():
    user = make_user()
    Company.objects.create(**company_data(user))
    user.delete()
    assert Company.objects.count() == 0


@pytest.mark.django_db
def test_exe_as_certificate_is_rejected():
    fake = SimpleUploadedFile("guvohnoma.pdf", b"MZ\x90\x00payload")
    errors = field_errors(Company(**company_data(make_user(), registration_certificate=fake)))
    assert "registration_certificate" in errors
