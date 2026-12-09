"""7C.2: worker add / edit / archive, the daily attendance sheet (all or nothing) and overtime."""
import threading
import time
from datetime import date, timedelta
from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import connection, transaction
from django.utils import timezone

from accounts.serializers import RegistrationSerializer
from management.models import (
    Attendance, Worker, add_worker, edit_worker, save_day, set_worker_active, week_bounds, week_summary,
)
from registration_payload import registration_data
from sites.models import ConstructionSite

pytestmark = pytest.mark.django_db
TODAY = timezone.localdate()


def register(**overrides):
    serializer = RegistrationSerializer(data=registration_data(**overrides))
    assert serializer.is_valid(), serializer.errors
    return serializer.save()


def approve(site):
    admin = get_user_model().objects.filter(is_superuser=True).first() or \
        get_user_model().objects.create_superuser(username="boss", password="Str0ngPass!")
    return ConstructionSite.review(site.id, admin, approve=True)


def second_site(site, status="approved"):
    """Another site of the same company (registration makes only one)."""
    twin = ConstructionSite.objects.get(pk=site.pk)
    twin.pk = twin.id = None
    twin._state.adding = True
    twin.name, twin.permit_number = "Ikkinchi ob'ekt", "RX-TWIN-2"
    if status == "pending":
        twin.status, twin.reviewed_by, twin.reviewed_at = status, None, None
    twin.save()
    return twin


@pytest.fixture(autouse=True)
def temp_media(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path


@pytest.fixture
def site():
    return approve(register())


@pytest.fixture
def company(site):
    return site.company


@pytest.fixture
def ali(company):
    return Worker.objects.create(company=company, full_name="Ali Valiyev", trade="concrete")


@pytest.fixture
def vali(company):
    return Worker.objects.create(company=company, full_name="Vali Aliyev", trade="rebar")


@pytest.fixture
def stranger():
    """A worker of another company."""
    other = register(username="other", company_tin="111222333", site_permit_number="RX-OTHER-1")
    return Worker.objects.create(company=other.company, full_name="Begona Ishchi", trade="helper")


def marks(site, day=TODAY):
    return {(a.worker.full_name, a.status, a.hours) for a in Attendance.objects.filter(site=site, date=day)}


# --- workers -------------------------------------------------------------------------

def test_add_worker_cleans_and_saves(company):
    worker = add_worker(company, {"full_name": "  Sardor   Aliyev ", "trade": "welder", "phone": "+998901234567"})
    worker.refresh_from_db()
    assert (worker.company, worker.full_name, worker.trade, worker.is_active) == (company, "Sardor Aliyev", "welder", True)


def test_add_worker_ignores_fields_that_are_not_editable(company, stranger):
    worker = add_worker(company, {"full_name": "Sardor", "trade": "welder", "is_active": False,
                                  "company": stranger.company_id})
    assert worker.is_active and worker.company == company


@pytest.mark.parametrize("data, field", [
    ({"trade": "welder"}, "full_name"),                                  # missing name
    ({"full_name": "   ", "trade": "welder"}, "full_name"),
    ({"full_name": "Sardor", "trade": "astronaut"}, "trade"),
    ({"full_name": "Sardor", "trade": "welder", "phone": "12345"}, "phone"),
    ({"full_name": 123, "trade": "welder"}, "full_name"),                # not text: 400, not a crash
    ({"full_name": "Sardor", "trade": None}, "trade"),
])
def test_bad_worker_data_is_refused(company, data, field):
    with pytest.raises(ValidationError) as exc:
        add_worker(company, data)
    assert field in exc.value.message_dict
    assert Worker.objects.count() == 0


@pytest.mark.parametrize("name", ["<img src=x onerror=alert(1)>", "Ali <b>Valiyev</b>", "Ali > Vali", "<"])
def test_angle_brackets_in_a_name_are_refused(company, ali, name):
    with pytest.raises(ValidationError) as exc:
        add_worker(company, {"full_name": name, "trade": "welder"})
    assert exc.value.message_dict == {"full_name": ["F.I.Sh. da < va > belgilari bo'lmasin."]}
    with pytest.raises(ValidationError):
        edit_worker(company, ali.pk, {"full_name": name})
    assert Worker.objects.get(pk=ali.pk).full_name == "Ali Valiyev"
    assert Worker.objects.count() == 1


@pytest.mark.parametrize("name", ["O'tkir G'ulomov", "Abdulla-Xo'ja Karimov", "Ali Valiyev o'g'li", "Мухаммад Али"])
def test_ordinary_names_with_apostrophes_and_hyphens_are_kept(company, name):
    assert add_worker(company, {"full_name": name, "trade": "welder"}).full_name == name


@pytest.mark.parametrize("name", ["", "   "])
def test_blank_name_gets_one_message_not_two(company, name):
    with pytest.raises(ValidationError) as exc:
        add_worker(company, {"full_name": name, "trade": "welder"})
    assert len(exc.value.message_dict["full_name"]) == 1


def test_add_worker_needs_an_object(company):
    with pytest.raises(ValidationError):
        add_worker(company, ["Sardor"])


def test_edit_worker_changes_only_given_fields(company, ali):
    edit_worker(company, ali.pk, {"trade": "mason", "phone": "+998911112233"})
    ali.refresh_from_db()
    assert (ali.full_name, ali.trade, ali.phone) == ("Ali Valiyev", "mason", "+998911112233")


def test_bad_edit_changes_nothing(company, ali):
    with pytest.raises(ValidationError):
        edit_worker(company, ali.pk, {"full_name": "Ali Karimov", "phone": "bad"})
    ali.refresh_from_db()
    assert ali.full_name == "Ali Valiyev"


def test_another_companys_worker_is_not_found(company, stranger):
    with pytest.raises(Worker.DoesNotExist):
        edit_worker(company, stranger.pk, {"full_name": "Hacked"})
    with pytest.raises(Worker.DoesNotExist):
        set_worker_active(company, stranger.pk, False)
    stranger.refresh_from_db()
    assert stranger.full_name == "Begona Ishchi" and stranger.is_active


def test_archive_and_bring_back_keeps_history(site, company, ali):
    save_day(site, TODAY, [{"worker": ali.pk, "status": "present", "hours": 8}])
    assert set_worker_active(company, ali.pk, False).is_active is False
    assert Attendance.objects.filter(worker=ali).count() == 1
    assert set_worker_active(company, ali.pk, True).is_active is True


# --- daily sheet: saving ---------------------------------------------------------------

def test_save_day_writes_every_row(site, ali, vali):
    rows = save_day(site, TODAY, [{"worker": ali.pk, "status": "present", "hours": 7.5},
                                  {"worker": vali.pk, "status": "sick"}])
    assert len(rows) == 2
    assert marks(site) == {("Ali Valiyev", "present", Decimal("7.5")), ("Vali Aliyev", "sick", Decimal("0"))}


@pytest.mark.parametrize("hours", [8, 8.0, "8", "8.0", " 8 "])
def test_hours_may_come_as_number_or_text(site, ali, hours):
    save_day(site, TODAY, [{"worker": ali.pk, "status": "present", "hours": hours}])
    assert marks(site) == {("Ali Valiyev", "present", Decimal("8"))}


def test_saving_again_updates_and_does_not_duplicate(site, ali):
    save_day(site, TODAY, [{"worker": ali.pk, "status": "present", "hours": 8}])
    save_day(site, TODAY, [{"worker": ali.pk, "status": "present", "hours": 10}])
    assert marks(site) == {("Ali Valiyev", "present", Decimal("10"))}
    assert Attendance.objects.count() == 1


def test_worker_left_out_of_the_sheet_loses_the_mark(site, ali, vali):
    save_day(site, TODAY, [{"worker": ali.pk, "status": "present", "hours": 8},
                           {"worker": vali.pk, "status": "present", "hours": 8}])
    save_day(site, TODAY, [{"worker": ali.pk, "status": "present", "hours": 8}])
    assert marks(site) == {("Ali Valiyev", "present", Decimal("8"))}


def started_days_ago(site, days):
    ConstructionSite.objects.filter(pk=site.pk).update(start_date=TODAY - timedelta(days=days))
    site.refresh_from_db()


def test_sheet_of_one_day_does_not_touch_other_days(site, ali):
    started_days_ago(site, 1)
    yesterday = TODAY - timedelta(days=1)
    save_day(site, yesterday, [{"worker": ali.pk, "status": "present", "hours": 8}])
    save_day(site, TODAY, [])
    assert marks(site, yesterday) == {("Ali Valiyev", "present", Decimal("8"))}


def test_past_day_can_be_filled(site, ali):
    started_days_ago(site, 30)
    save_day(site, TODAY - timedelta(days=30), [{"worker": ali.pk, "status": "absent"}])
    assert Attendance.objects.get().date == TODAY - timedelta(days=30)


# --- daily sheet: refusals (nothing is written) ---------------------------------------

def refused(site, rows, day=TODAY):
    before = list(Attendance.objects.values_list("worker_id", "site_id", "date", "status", "hours"))
    with pytest.raises(ValidationError) as exc:
        save_day(site, day, rows)
    after = list(Attendance.objects.values_list("worker_id", "site_id", "date", "status", "hours"))
    assert before == after, "a refused sheet must not change anything"
    return exc.value.message_dict


def test_one_bad_row_saves_nothing_and_names_the_worker(site, ali, vali):
    errors = refused(site, [{"worker": ali.pk, "status": "present", "hours": 8},
                            {"worker": vali.pk, "status": "present", "hours": 30}])
    assert errors == {str(vali.pk): ["Kelgan ishchi uchun soat 0,5 dan 24 gacha bo'lsin."]}


def test_all_bad_rows_are_reported_at_once(site, ali, vali):
    errors = refused(site, [{"worker": ali.pk, "status": "present", "hours": 7.3},
                            {"worker": vali.pk, "status": "absent", "hours": 4}])
    assert errors == {str(ali.pk): ["Soat yarim soat aniqligida bo'lsin (masalan 7,5)."],
                      str(vali.pk): ["Kelmagan ishchi uchun soat 0 bo'lishi kerak."]}


def test_a_refused_sheet_keeps_the_old_marks(site, ali, vali):
    save_day(site, TODAY, [{"worker": ali.pk, "status": "present", "hours": 8},
                           {"worker": vali.pk, "status": "present", "hours": 8}])
    refused(site, [{"worker": ali.pk, "status": "present", "hours": 99}])   # would also drop vali
    assert len(marks(site)) == 2


def test_another_companys_worker_is_refused(site, ali, stranger):
    errors = refused(site, [{"worker": ali.pk, "status": "present", "hours": 8},
                            {"worker": stranger.pk, "status": "present", "hours": 8}])
    assert errors == {str(stranger.pk): ["Ishchi topilmadi."]}


def test_unknown_worker_is_refused(site):
    assert refused(site, [{"worker": 999999, "status": "absent"}]) == {"999999": ["Ishchi topilmadi."]}


def test_archived_worker_cannot_be_newly_marked(site, company, ali):
    set_worker_active(company, ali.pk, False)
    errors = refused(site, [{"worker": ali.pk, "status": "present", "hours": 8}])
    assert errors == {str(ali.pk): ["Ali Valiyev arxivda: avval arxivdan qaytaring."]}


def test_archived_worker_old_mark_can_be_kept_and_corrected(site, company, ali):
    save_day(site, TODAY, [{"worker": ali.pk, "status": "present", "hours": 8}])
    set_worker_active(company, ali.pk, False)
    save_day(site, TODAY, [{"worker": ali.pk, "status": "present", "hours": 6}])
    assert marks(site) == {("Ali Valiyev", "present", Decimal("6"))}


def test_worker_marked_on_another_site_that_day_is_refused(site, ali):
    other = second_site(site)
    save_day(other, TODAY, [{"worker": ali.pk, "status": "present", "hours": 8}])
    errors = refused(site, [{"worker": ali.pk, "status": "present", "hours": 4}])
    assert errors == {str(ali.pk): ["Ali Valiyev bu kuni boshqa ob'ektda belgilangan: Ikkinchi ob'ekt."]}


def test_mark_removed_from_one_site_frees_the_worker_for_another(site, ali):
    other = second_site(site)
    save_day(other, TODAY, [{"worker": ali.pk, "status": "present", "hours": 8}])
    save_day(other, TODAY, [])                       # the mistake is undone
    save_day(site, TODAY, [{"worker": ali.pk, "status": "present", "hours": 8}])
    assert marks(site) == {("Ali Valiyev", "present", Decimal("8"))}


def test_same_worker_twice_is_refused(site, ali):
    errors = refused(site, [{"worker": ali.pk, "status": "present", "hours": 8},
                            {"worker": ali.pk, "status": "absent"}])
    assert errors == {str(ali.pk): ["Ishchi ro'yxatda ikki marta bor."]}


@pytest.mark.parametrize("row", [{}, {"worker": "1"}, {"worker": True}, {"worker": None}])
def test_row_without_a_worker_id_is_refused(site, row):
    assert refused(site, [row]) == {"rows": ["1-qator: ishchi ko'rsatilmagan."]}


@pytest.mark.parametrize("row, message", [
    ({"status": "late"}, "Holatni tanlang: keldi, kelmadi, kasal yoki ta'tilda."),
    ({"status": None}, "Holatni tanlang: keldi, kelmadi, kasal yoki ta'tilda."),
    ({"status": "present", "hours": "abc"}, "Soat son ko'rinishida yozilsin."),
    ({"status": "present", "hours": True}, "Soat son ko'rinishida yozilsin."),
    ({"status": "present", "hours": None}, "Soat son ko'rinishida yozilsin."),
    ({"status": "present", "hours": [8]}, "Soat son ko'rinishida yozilsin."),
    ({"status": "present", "hours": "NaN"}, "Soat son ko'rinishida yozilsin."),
    ({"status": "present", "hours": "Infinity"}, "Soat son ko'rinishida yozilsin."),
])
def test_bad_status_or_hours_type_is_a_clear_error_not_a_crash(site, ali, row, message):
    assert refused(site, [{"worker": ali.pk, **row}]) == {str(ali.pk): [message]}


@pytest.mark.parametrize("rows", [None, "x", {"worker": 1}, [1, 2], [["a"]]])
def test_sheet_must_be_a_list_of_objects(site, rows):
    assert "rows" in refused(site, rows)


def test_future_day_is_refused(site, ali):
    errors = refused(site, [{"worker": ali.pk, "status": "present", "hours": 8}], day=TODAY + timedelta(days=1))
    assert errors == {"date": ["Kelajakdagi kun uchun davomat yozib bo'lmaydi."]}


def test_a_day_before_the_site_started_is_refused(site, ali):
    ConstructionSite.objects.filter(pk=site.pk).update(start_date=TODAY - timedelta(days=3))
    site.refresh_from_db()
    start = site.start_date
    errors = refused(site, [{"worker": ali.pk, "status": "present", "hours": 8}], day=start - timedelta(days=1))
    assert errors == {"date": [f"Ob'ekt {start:%d.%m.%Y} da boshlangan: undan oldingi kun uchun davomat yozib bo'lmaydi."]}


def test_the_start_day_itself_can_be_marked(site, ali):
    ConstructionSite.objects.filter(pk=site.pk).update(start_date=TODAY - timedelta(days=3))
    site.refresh_from_db()
    save_day(site, site.start_date, [{"worker": ali.pk, "status": "present", "hours": 8}])
    assert Attendance.objects.get(worker=ali).date == site.start_date


def test_the_model_itself_refuses_a_day_before_the_start(site, ali):
    """The admin panel or a script goes past save_day: clean() holds the same rule."""
    mark = Attendance(worker=ali, site=site, date=site.start_date - timedelta(days=1), status="absent")
    with pytest.raises(ValidationError) as exc:
        mark.full_clean()
    assert "undan oldingi kun" in exc.value.message_dict["date"][0]


def test_site_not_approved_is_refused(site, ali):
    pending = second_site(site, status="pending")
    errors = refused(pending, [{"worker": ali.pk, "status": "present", "hours": 8}])
    assert errors == {"site": ["Davomat faqat tasdiqlangan ob'ekt uchun yuritiladi."]}


# --- two saves at the same moment -------------------------------------------------------

@pytest.mark.django_db(transaction=True)  # real commits, so two connections can see each other
def test_same_worker_on_two_sites_at_once_only_first_wins(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path
    site = approve(register())
    other = second_site(site)
    ali = Worker.objects.create(company=site.company, full_name="Ali Valiyev", trade="concrete")
    first_saved = threading.Barrier(2)
    results = {}

    def first():
        try:
            with transaction.atomic():
                save_day(site, TODAY, [{"worker": ali.pk, "status": "present", "hours": 8}])
                first_saved.wait()
                time.sleep(0.5)                       # not committed yet: the second save runs meanwhile
            results["first"] = "saved"
        finally:
            connection.close()

    def second():
        try:
            first_saved.wait()
            save_day(other, TODAY, [{"worker": ali.pk, "status": "present", "hours": 8}])
            results["second"] = "saved"
        except ValidationError as exc:
            results["second"] = exc.message_dict
        except Exception as exc:                     # e.g. IntegrityError if the worker were not locked
            results["second"] = type(exc).__name__
        finally:
            connection.close()

    threads = [threading.Thread(target=first), threading.Thread(target=second)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=10)

    assert results == {"first": "saved", "second": {
        str(ali.pk): ["Ali Valiyev bu kuni boshqa ob'ektda belgilangan: " + site.name + "."]}}
    assert list(Attendance.objects.values_list("site_id", flat=True)) == [site.pk]


# --- week and overtime -----------------------------------------------------------------

def test_week_is_monday_to_sunday():
    assert week_bounds(date(2026, 12, 2)) == (date(2026, 11, 30), date(2026, 12, 6))    # Wednesday
    assert week_bounds(date(2026, 11, 30)) == (date(2026, 11, 30), date(2026, 12, 6))   # Monday
    assert week_bounds(date(2026, 12, 6)) == (date(2026, 11, 30), date(2026, 12, 6))    # Sunday


def fill_week(site, worker, hours_by_weekday, monday):
    for weekday, hours in hours_by_weekday.items():
        day = monday + timedelta(days=weekday)
        Attendance.objects.create(worker=worker, site=site, date=day, status="present", hours=Decimal(hours))


def test_week_summary_flags_long_days_and_long_weeks(site, ali, vali):
    monday, _ = week_bounds(TODAY - timedelta(days=7))      # a full past week
    fill_week(site, ali, {0: "8", 1: "10", 2: "8", 3: "8", 4: "8"}, monday)    # 42 h, one 10 h day
    fill_week(site, vali, {0: "8", 1: "8", 2: "8", 3: "8", 4: "8"}, monday)    # exactly 40 h: no warning
    summary = {item["full_name"]: item for item in week_summary(site, monday + timedelta(days=3))}

    assert summary["Ali Valiyev"]["total_hours"] == Decimal("42")
    assert summary["Ali Valiyev"]["overtime_days"] == [monday + timedelta(days=1)]
    assert summary["Ali Valiyev"]["over_week_limit"] is True
    assert summary["Ali Valiyev"]["days"][monday] == Decimal("8")
    assert summary["Vali Aliyev"]["total_hours"] == Decimal("40")
    assert summary["Vali Aliyev"]["overtime_days"] == [] and summary["Vali Aliyev"]["over_week_limit"] is False


def test_week_total_counts_hours_on_other_sites(site, ali):
    other = second_site(site)
    monday, _ = week_bounds(TODAY - timedelta(days=7))
    fill_week(site, ali, {0: "8", 1: "8", 2: "8"}, monday)
    fill_week(other, ali, {3: "9", 4: "9"}, monday)
    [item] = week_summary(site, monday)
    assert (item["total_hours"], item["other_sites_hours"], item["over_week_limit"]) == (Decimal("42"), Decimal("18"), True)
    assert sorted(item["days"]) == [monday, monday + timedelta(days=1), monday + timedelta(days=2)]


def test_week_summary_ignores_other_weeks_and_unmarked_workers(site, ali, vali):
    monday, _ = week_bounds(TODAY - timedelta(days=14))
    fill_week(site, ali, {0: "12"}, monday)
    fill_week(site, ali, {0: "12"}, monday + timedelta(days=7))       # next week: not counted
    [item] = week_summary(site, monday)
    assert item["full_name"] == "Ali Valiyev" and item["total_hours"] == Decimal("12")


def test_absent_days_count_zero_hours(site, ali):
    monday, _ = week_bounds(TODAY - timedelta(days=7))
    Attendance.objects.create(worker=ali, site=site, date=monday, status="sick")
    [item] = week_summary(site, monday)
    assert item["total_hours"] == 0 and item["overtime_days"] == []
