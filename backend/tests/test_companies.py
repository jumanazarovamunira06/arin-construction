"""Company model: field rules in Django and in PostgreSQL, relation to User, document upload, licence (8.3)."""
import re
from datetime import date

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


# --- construction licence (8.3) ----------------------------------------------------------------------

def licence(number="AL-2024-0001", **overrides):
    data = {"license_number": number, "license_document": SimpleUploadedFile("litsenziya.pdf", PDF + b"lic"),
            "license_valid_until": date(2027, 12, 31)}
    data.update(overrides)
    return data


@pytest.mark.django_db
def test_company_without_licence_is_valid():
    company = Company(**company_data(make_user()))
    company.full_clean()
    company.save()
    company.refresh_from_db()
    assert (company.license_number, company.license_document.name, company.license_valid_until) == ("", "", None)


@pytest.mark.django_db
def test_company_with_full_licence_is_saved():
    company = Company(**company_data(make_user(), **licence(number="  AL-2024-0001 ")))
    company.full_clean()
    company.save()
    company.refresh_from_db()
    assert company.license_number == "AL-2024-0001"   # spaces trimmed
    assert re.match(r"^documents/licenses/[0-9a-f]{32}\.pdf$", company.license_document.name)
    assert company.license_valid_until == date(2027, 12, 31)


@pytest.mark.django_db
def test_licence_without_expiry_date_is_valid():
    Company(**company_data(make_user(), **licence(license_valid_until=None))).full_clean()


@pytest.mark.django_db
@pytest.mark.parametrize("overrides, field, message", [
    ({"license_document": ""}, "license_document", "Litsenziya raqami bilan birga uning hujjati ham yuklansin."),
    ({"license_number": "   ", "license_valid_until": None}, "license_number", "Litsenziya hujjati bilan birga uning raqami ham yozilsin."),
    ({"license_number": "", "license_document": ""}, "license_valid_until",
     "Amal qilish muddati faqat litsenziya bilan birga kiritiladi."),
])
def test_half_a_licence_is_rejected_by_django(overrides, field, message):
    errors = field_errors(Company(**company_data(make_user(), **licence(**overrides))))
    assert errors == {field: [message]}


@pytest.mark.django_db
@pytest.mark.parametrize("change", [
    {"license_number": "AL-1"},                                        # number, no document
    {"license_document": "documents/licenses/x.pdf"},                  # document, no number
    {"license_valid_until": date(2027, 1, 1)},                         # date, no licence
    {"license_number": "AL-1", "license_valid_until": date(2027, 1, 1)},
])
def test_half_a_licence_is_rejected_by_postgresql(change):
    Company.objects.create(**company_data(make_user()))
    with pytest.raises(IntegrityError), transaction.atomic():
        Company.objects.update(**change)


@pytest.mark.django_db
@pytest.mark.parametrize("number", ["   ", " AL-1", "AL-1 "])
def test_untrimmed_licence_number_is_rejected_by_postgresql(number):
    Company.objects.create(**company_data(make_user()))
    with pytest.raises(IntegrityError), transaction.atomic():
        Company.objects.update(license_number=number, license_document="documents/licenses/x.pdf")


@pytest.mark.django_db
def test_full_licence_written_directly_is_accepted_by_postgresql():
    Company.objects.create(**company_data(make_user()))
    Company.objects.update(license_number="AL 2024/1", license_document="documents/licenses/x.pdf")


@pytest.mark.django_db
def test_licence_number_is_unique_between_companies():
    Company.objects.create(**company_data(make_user("first"), **licence()))
    duplicate = Company(**company_data(make_user("second"), tin="111222333", **licence()))
    assert field_errors(duplicate) == {"license_number": ["Bu litsenziya raqami boshqa kompaniyada ro'yxatdan o'tgan."]}
    duplicate.license_number = " AL-2024-0001 "   # surrounding spaces do not hide a duplicate
    assert field_errors(duplicate) == {"license_number": ["Bu litsenziya raqami boshqa kompaniyada ro'yxatdan o'tgan."]}
    with pytest.raises(IntegrityError), transaction.atomic():
        Company.objects.create(**company_data(User.objects.get(username="second"), tin="111222333", **licence()))


@pytest.mark.django_db
def test_company_saved_again_does_not_clash_with_its_own_licence():
    company = Company.objects.create(**company_data(make_user(), **licence()))
    company.full_clean()


@pytest.mark.django_db
def test_many_companies_without_licence_do_not_clash():
    for i, tin in enumerate(["111111111", "222222222", "333333333"]):
        Company(**company_data(make_user(f"c{i}"), tin=tin)).full_clean()
        Company.objects.create(**company_data(User.objects.get(username=f"c{i}"), tin=tin))
    assert Company.objects.filter(license_number="").count() == 3


@pytest.mark.django_db
def test_licence_document_is_checked_like_other_documents():
    fake = SimpleUploadedFile("litsenziya.pdf", b"MZ\x90\x00payload")
    errors = field_errors(Company(**company_data(make_user(), **licence(license_document=fake))))
    assert errors == {"license_document": ["Fayl mazmuni uning turiga mos emas."]}
    png = SimpleUploadedFile("litsenziya.png", b"\x89PNG\r\n\x1a\nbody")
    Company(**company_data(make_user("png"), tin="111222333", **licence(license_document=png))).full_clean()
