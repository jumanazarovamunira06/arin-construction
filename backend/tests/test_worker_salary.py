"""10.2: WorkerSalary — a worker's monthly salary history in so'm, and its database rules."""
from datetime import date
from decimal import Decimal

import pytest
from django.contrib.admin.sites import site as admin_site
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import RequestFactory

from accounts.models import User
from accounts.serializers import RegistrationSerializer
from management.models import Worker, WorkerSalary
from registration_payload import registration_data

pytestmark = pytest.mark.django_db
JAN, APR = date(2026, 1, 1), date(2026, 4, 1)


@pytest.fixture(autouse=True)
def temp_media(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path


@pytest.fixture
def worker():
    serializer = RegistrationSerializer(data=registration_data())
    assert serializer.is_valid(), serializer.errors
    return Worker.objects.create(company=serializer.save().company, full_name="Akmal Karimov", trade="concrete")


def rejected_by_db(**fields):
    try:
        with transaction.atomic():
            WorkerSalary.objects.create(**fields)
    except IntegrityError:
        return True
    return False


def test_salary_is_kept_exactly_in_soum(worker):
    WorkerSalary.objects.create(worker=worker, month=JAN, monthly_uzs=Decimal("6500000.50"))
    salary = WorkerSalary.objects.get()
    assert (salary.worker, salary.month, salary.monthly_uzs) == (worker, JAN, Decimal("6500000.50"))
    assert str(salary) == "Akmal Karimov — 01.2026 dan — 6500000.50 so'm"


def test_history_is_kept_newest_month_first(worker):
    WorkerSalary.objects.create(worker=worker, month=JAN, monthly_uzs=6_000_000)
    WorkerSalary.objects.create(worker=worker, month=APR, monthly_uzs=7_000_000)
    assert [(s.month, s.monthly_uzs) for s in worker.salaries.all()] == [(APR, 7_000_000), (JAN, 6_000_000)]


def test_one_salary_per_worker_per_month(worker):
    WorkerSalary.objects.create(worker=worker, month=JAN, monthly_uzs=6_000_000)
    assert rejected_by_db(worker=worker, month=JAN, monthly_uzs=6_500_000)


def test_another_worker_may_have_the_same_month(worker):
    other = Worker.objects.create(company=worker.company, full_name="Bobur Aliyev", trade="mason")
    WorkerSalary.objects.create(worker=worker, month=JAN, monthly_uzs=6_000_000)
    assert not rejected_by_db(worker=other, month=JAN, monthly_uzs=6_000_000)


@pytest.mark.parametrize("day", [date(2026, 1, 2), date(2026, 1, 31), date(2026, 2, 28)])
def test_month_must_be_its_first_day_in_the_database(worker, day):
    assert rejected_by_db(worker=worker, month=day, monthly_uzs=6_000_000)


def test_month_not_on_the_first_day_gets_an_uzbek_message(worker):
    salary = WorkerSalary(worker=worker, month=date(2026, 1, 15), monthly_uzs=6_000_000)
    with pytest.raises(ValidationError) as error:
        salary.full_clean()
    assert error.value.message_dict == {
        "month": ["Oylik oy boshidan kuchga kiradi: sana oyning 1-kuni bo'lishi kerak."]}


@pytest.mark.parametrize("amount", ["0", "-1", "1000000000.01"])
def test_amount_out_of_range_is_refused_by_the_database(worker, amount):
    assert rejected_by_db(worker=worker, month=JAN, monthly_uzs=Decimal(amount))


@pytest.mark.parametrize("amount, ok", [("0.01", True), ("1000000000", True), ("0", False), ("1000000000.01", False)])
def test_amount_limits_in_validation(worker, amount, ok):
    salary = WorkerSalary(worker=worker, month=JAN, monthly_uzs=Decimal(amount))
    if ok:
        salary.full_clean()
        assert not rejected_by_db(worker=worker, month=JAN, monthly_uzs=Decimal(amount))
    else:
        with pytest.raises(ValidationError) as error:
            salary.full_clean()
        assert list(error.value.message_dict) == ["monthly_uzs"]


def test_deleting_the_company_account_removes_salaries(worker):
    WorkerSalary.objects.create(worker=worker, month=JAN, monthly_uzs=6_000_000)
    worker.company.user.delete()
    assert not WorkerSalary.objects.exists()


def test_admin_sees_salaries_but_cannot_change_them():
    admin = User.objects.create_superuser(username="boss", password="Boss-parol-2026!")
    request = RequestFactory().get("/")
    request.user = admin
    model_admin = admin_site._registry[WorkerSalary]
    assert model_admin.has_view_permission(request)
    assert not (model_admin.has_add_permission(request) or model_admin.has_change_permission(request)
                or model_admin.has_delete_permission(request))
