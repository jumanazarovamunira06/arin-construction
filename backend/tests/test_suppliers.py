"""16.1: Supplier model and its database rules."""
import pytest
from django.conf import settings as django_settings
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction

from accounts.serializers import RegistrationSerializer
from management.models import Supplier
from registration_payload import registration_data

pytestmark = pytest.mark.django_db
ADMIN = "/" + django_settings.ADMIN_URL


@pytest.fixture(autouse=True)
def temp_media(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path


def register(**fields):
    serializer = RegistrationSerializer(data=registration_data(**fields))
    assert serializer.is_valid(), serializer.errors
    return serializer.save()


@pytest.fixture
def company():
    return register().company


@pytest.fixture
def other_company():
    return register(username="other", company_tin="111222333", site_permit_number="RX-OTHER-1").company


def full_clean(**fields):
    supplier = Supplier(**fields)
    supplier.full_clean()
    return supplier


def rejected_by_db(**fields):
    try:
        with transaction.atomic():
            Supplier.objects.create(**fields)
    except IntegrityError:
        return True
    return False


def test_supplier_defaults(company):
    supplier = Supplier.objects.create(company=company, name="Sement Savdo")
    assert supplier.is_active and supplier.phone == "" and supplier.note == ""
    assert list(company.suppliers.all()) == [supplier]


def test_clean_tidies_name_and_note(company):
    supplier = full_clean(company=company, name="  Sement    Savdo ", note="  naqd, 2 kunda  ")
    assert supplier.name == "Sement Savdo" and supplier.note == "naqd, 2 kunda"


def test_empty_name_is_refused(company):
    with pytest.raises(ValidationError) as error:
        full_clean(company=company, name="")
    assert "name" in error.value.message_dict


@pytest.mark.parametrize("name, message", [
    ("   ", "Yetkazib beruvchi nomini yozing."),
    ("<b>Savdo</b>", "Nomda < va > belgilari bo'lmasin."),
])
def test_bad_names_are_refused(company, name, message):
    with pytest.raises(ValidationError) as error:
        full_clean(company=company, name=name)
    assert error.value.message_dict["name"] == [message]


@pytest.mark.parametrize("phone", ["901234567", "+99890123456", "+9989012345678", "+998 90 123 45 67"])
def test_bad_phone_is_refused(company, phone):
    with pytest.raises(ValidationError) as error:
        full_clean(company=company, name="Savdo", phone=phone)
    assert "phone" in error.value.message_dict


def test_good_phone_is_accepted(company):
    assert full_clean(company=company, name="Savdo", phone="+998901234567").phone == "+998901234567"


def test_name_is_unique_per_company_ignoring_case(company):
    Supplier.objects.create(company=company, name="Sement Savdo")
    with pytest.raises(ValidationError) as error:
        full_clean(company=company, name="sement savdo")
    assert "Bu nomli yetkazib beruvchi bor." in str(error.value)
    assert rejected_by_db(company=company, name="SEMENT SAVDO")


def test_same_name_is_allowed_in_another_company(company, other_company):
    Supplier.objects.create(company=company, name="Sement Savdo")
    assert full_clean(company=other_company, name="Sement Savdo")
    assert not rejected_by_db(company=other_company, name="Sement Savdo")


@pytest.mark.parametrize("fields", [
    {"name": ""}, {"name": "   "},                                   # clean() skipped: the database still refuses
    {"name": "Savdo", "phone": "901234567"},
])
def test_bad_rows_are_refused_by_the_database(company, fields):
    assert rejected_by_db(company=company, **fields)


def test_suppliers_are_deleted_with_the_company(company):
    Supplier.objects.create(company=company, name="Sement Savdo")
    company.user.delete()
    assert not Supplier.objects.exists()


def test_admin_panel_is_read_only(admin_client, company):
    supplier = Supplier.objects.create(company=company, name="Sement Savdo")
    assert admin_client.get(f"{ADMIN}management/supplier/").status_code == 200
    assert admin_client.get(f"{ADMIN}management/supplier/add/").status_code == 403
    page = admin_client.get(f"{ADMIN}management/supplier/{supplier.id}/change/")
    assert page.status_code == 200 and b'name="_save"' not in page.content
