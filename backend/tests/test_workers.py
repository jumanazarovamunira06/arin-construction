"""7C.1: Worker and Attendance models and their database rules."""
from datetime import timedelta
from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import RestrictedError
from django.utils import timezone

from accounts.serializers import RegistrationSerializer
from management.models import Attendance, Worker
from registration_payload import registration_data

pytestmark = pytest.mark.django_db
TODAY = timezone.localdate()


@pytest.fixture(autouse=True)
def temp_media(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path


@pytest.fixture
def site():
    serializer = RegistrationSerializer(data=registration_data())
    assert serializer.is_valid(), serializer.errors
    return serializer.save()


@pytest.fixture
def worker(site):
    return Worker.objects.create(company=site.company, full_name="Akmal Karimov", trade="concrete")


def rejected_by_db(model, **fields):
    try:
        with transaction.atomic():
            model.objects.create(**fields)
    except IntegrityError:
        return True
    return False


# --- Worker --------------------------------------------------------------------------

def test_worker_defaults(worker):
    assert worker.is_active and worker.phone == "" and worker.get_trade_display() == "Betonchi"


def test_workers_belong_to_the_company(site, worker):
    assert list(site.company.workers.all()) == [worker]


@pytest.mark.parametrize("fields", [
    {"full_name": ""}, {"full_name": "   "},                    # empty or only spaces
    {"trade": "astronaut"},
    {"phone": "901234567"}, {"phone": "+99890123456"},           # without +998 / one digit short
])
def test_bad_worker_rows_are_refused_by_the_database(site, fields):
    data = {"company": site.company, "full_name": "Jasur Toshmatov", "trade": "rebar", **fields}
    assert rejected_by_db(Worker, **data)


def test_valid_phone_is_accepted(site):
    Worker.objects.create(company=site.company, full_name="Bekzod", trade="helper", phone="+998901234567")


def test_clean_squeezes_spaces_in_name(site):
    w = Worker(company=site.company, full_name="  Sardor   Aliyev ", trade="welder")
    w.full_clean()
    assert w.full_name == "Sardor Aliyev"


def test_clean_rejects_blank_name_and_bad_phone_with_uzbek_messages(site):
    with pytest.raises(ValidationError) as exc:
        Worker(company=site.company, full_name="   ", trade="welder", phone="12345").full_clean()
    errors = exc.value.message_dict
    assert errors["phone"] == ["Telefon +998XXXXXXXXX formatida bo'lishi kerak."]
    assert "full_name" in errors


def test_worker_with_attendance_cannot_be_deleted(site, worker):
    Attendance.objects.create(worker=worker, site=site, date=TODAY, status="present", hours=8)
    with pytest.raises(RestrictedError):
        worker.delete()


# --- Attendance ----------------------------------------------------------------------

@pytest.mark.parametrize("status, hours", [("present", "8"), ("present", "0.5"), ("present", "24"),
                                           ("absent", "0"), ("sick", "0"), ("leave", "0")])
def test_valid_attendance_rows(site, worker, status, hours):
    row = Attendance.objects.create(worker=worker, site=site, date=TODAY, status=status, hours=Decimal(hours))
    row.full_clean()


def test_one_row_per_worker_per_day_even_on_another_site(site, worker):
    other = RegistrationSerializer(data=registration_data(
        username="other", company_tin="111222333", site_permit_number="RX-OTHER-1"))
    assert other.is_valid(), other.errors
    other_site = other.save()
    Attendance.objects.create(worker=worker, site=site, date=TODAY, status="present", hours=8)
    assert rejected_by_db(Attendance, worker=worker, site=other_site, date=TODAY, status="present", hours=4)
    Attendance.objects.create(worker=worker, site=site, date=TODAY - timedelta(days=1), status="absent")


@pytest.mark.parametrize("status, hours", [
    ("present", "0"), ("present", "0.4"), ("present", "24.5"),   # present needs 0.5..24
    ("absent", "8"), ("sick", "1"), ("leave", "0.5"),             # not present must be 0
    ("late", "0"),                                                 # unknown status
])
def test_bad_attendance_rows_are_refused_by_the_database(site, worker, status, hours):
    assert rejected_by_db(Attendance, worker=worker, site=site, date=TODAY, status=status, hours=Decimal(hours))


@pytest.mark.parametrize("fields, field, message", [
    ({"status": "present", "hours": Decimal("7.3")}, "hours", "Soat yarim soat aniqligida bo'lsin (masalan 7,5)."),
    ({"status": "present", "hours": Decimal("0")}, "hours", "Kelgan ishchi uchun soat 0,5 dan 24 gacha bo'lsin."),
    ({"status": "sick", "hours": Decimal("3")}, "hours", "Kelmagan ishchi uchun soat 0 bo'lishi kerak."),
    ({"status": "present", "hours": Decimal("8"), "date": TODAY + timedelta(days=1)}, "date",
     "Kelajakdagi kun uchun davomat yozib bo'lmaydi."),
])
def test_model_validation_messages(site, worker, fields, field, message):
    row = Attendance(worker=worker, site=site, **{"date": TODAY, **fields})
    with pytest.raises(ValidationError) as exc:
        row.full_clean()
    assert exc.value.message_dict[field] == [message]


def test_half_hours_are_accepted(site, worker):
    Attendance(worker=worker, site=site, date=TODAY, status="present", hours=Decimal("7.5")).full_clean()


def test_deleting_the_site_removes_its_attendance_but_keeps_workers(site, worker):
    Attendance.objects.create(worker=worker, site=site, date=TODAY, status="present", hours=8)
    site.delete()
    assert Attendance.objects.count() == 0
    assert Worker.objects.filter(pk=worker.pk).exists()


def test_deleting_the_whole_company_account_also_removes_workers_and_attendance(site, worker):
    Attendance.objects.create(worker=worker, site=site, date=TODAY, status="present", hours=8)
    site.company.user.delete()        # account removal: company -> sites, workers -> attendance
    assert Worker.objects.count() == 0 and Attendance.objects.count() == 0
