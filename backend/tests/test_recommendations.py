"""7E.3: tips for the site manager — one test per rule, the order, and nothing from another company."""
from datetime import timedelta
from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.utils import timezone

from accounts.serializers import RegistrationSerializer
from management.models import (
    Attendance, Floor, Material, MaterialMovement, SiteCostRates, Worker, week_bounds,
)
from management.recommendations import num, site_overview, usd
from registration_payload import registration_data
from sites.models import ConstructionSite

pytestmark = pytest.mark.django_db
TODAY = timezone.localdate()
D = Decimal


@pytest.fixture(autouse=True)
def temp_media(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path


def approved(**overrides):
    serializer = RegistrationSerializer(data=registration_data(**overrides))
    assert serializer.is_valid(), serializer.errors
    admin = get_user_model().objects.filter(is_superuser=True).first() or \
        get_user_model().objects.create_superuser(username="boss", password="Str0ngPass!")
    return ConstructionSite.review(serializer.save().id, admin, approve=True)


@pytest.fixture
def site():
    return approved()          # 12 floors, start today, deadline in 500 days


@pytest.fixture
def rival():
    return approved(username="rival", company_tin="111222333", site_permit_number="RX-RIVAL-1")


def tips(site, **kw):
    return site_overview(site, **kw)["tips"]


def codes(site):
    return [t["code"] for t in tips(site)]


def by_code(site, code):
    return [t for t in tips(site) if t["code"] == code]


def make_late(site):
    """Floor 1 took 100 days and was accepted yesterday: 100 days a floor -> 11 more floors -> 600 days late."""
    now = timezone.now()
    Floor.objects.filter(site=site, number=1).update(
        status="done", progress=100, started_at=now - timedelta(days=100), accepted_at=now - timedelta(days=1))


def full_rates(site):
    return SiteCostRates.objects.create(site=site, labor_usd_hour=D("5"), machinery_usd_day=D("300"),
                                        penalty_usd_day=D("500"))


def crew_yesterday(site, people=2, hours=8):
    for i in range(people):
        w = Worker.objects.create(company=site.company, full_name=f"Ishchi {i}", trade="helper")
        Attendance.objects.create(worker=w, site=site, date=TODAY - timedelta(days=1), status="present", hours=hours)


# --- formatting --------------------------------------------------------------------------------

@pytest.mark.parametrize("value, text", [(D("528000"), "$528 000"), (D("12500.5"), "$12 500,50"), (D("0"), "$0"),
                                         (D("999.999"), "$1 000")])
def test_usd(value, text):
    assert usd(value) == text


@pytest.mark.parametrize("value, text", [(45.4545, "45,5"), (100.0, "100"), (D("40"), "40"), (2.04, "2"), (0.25, "0,3")])
def test_num(value, text):
    assert num(value) == text


# --- a fresh site --------------------------------------------------------------------------------

def test_fresh_site_asks_for_rates_and_says_all_good(site):
    assert tips(site) == [
        {"level": "info", "code": "rates_missing", "link": "#rates",
         "text": "Kechikish narxini hisoblash uchun narxlarni kiriting: ishchi soati, texnika ijarasi, jarima."},
        {"level": "ok", "code": "all_good", "link": None, "text": "Jiddiy muammo topilmadi."},
    ]


def test_rates_tip_names_only_what_is_missing(site):
    SiteCostRates.objects.create(site=site, labor_usd_hour=D("5"), penalty_usd_day=D("0"))
    assert by_code(site, "rates_missing")[0]["text"].endswith("kiriting: texnika ijarasi.")
    SiteCostRates.objects.filter(site=site).update(machinery_usd_day=D("0"))
    assert "rates_missing" not in codes(site)


# --- the forecast -----------------------------------------------------------------------------------

def test_late_with_every_rate_known(site):
    make_late(site)
    full_rates(site)
    crew_yesterday(site)                         # 16 h a day x $5 = $80 + $300 + $500 = $880 a day x 600
    [late] = by_code(site, "late")
    assert late == {"level": "danger", "code": "late", "link": None, "text":
                    "Prognoz bo'yicha muddatdan 600 kun kechikish. Taxminiy zarar: $528 000. Muddatga ulgurish uchun "
                    "har qavat ~45,5 kunda qurilishi kerak (hozir ~100 kun)."}
    overview = site_overview(site)
    assert overview["cost"].total_usd == D("528000.00") and overview["labor_hours_per_day"] == D("16")


def test_late_with_missing_parts_says_what_is_not_counted(site):
    make_late(site)
    SiteCostRates.objects.create(site=site, penalty_usd_day=D("500"))
    assert "Taxminiy zarar: $300 000 (hisoblanmagan: ishchi soati, texnika)." in by_code(site, "late")[0]["text"]


def test_late_without_any_rate_gives_no_money_figure(site):
    make_late(site)
    text = by_code(site, "late")[0]["text"]
    assert "zarar" not in text and text.startswith("Prognoz bo'yicha muddatdan 600 kun kechikish.")


def test_deadline_already_passed(site):
    ConstructionSite.objects.filter(pk=site.pk).update(start_date=TODAY - timedelta(days=300),
                                                       deadline=TODAY - timedelta(days=1))
    site.refresh_from_db()
    make_late(site)
    assert by_code(site, "late")[0]["text"].endswith("Muddat o'tib bo'lgan.")


def test_on_time_has_no_late_tip(site):
    now = timezone.now()
    Floor.objects.filter(site=site, number=1).update(status="done", progress=100, started_at=now - timedelta(days=10),
                                                     accepted_at=now - timedelta(days=1))
    assert "late" not in codes(site) and site_overview(site)["cost"].status == "on_time"


def test_a_site_finished_late_is_not_losing_money_any_more(site):
    # every floor accepted yesterday, 99 days after the deadline: the delay is history, not a daily loss
    ConstructionSite.objects.filter(pk=site.pk).update(start_date=TODAY - timedelta(days=400),
                                                       deadline=TODAY - timedelta(days=100))
    site.refresh_from_db()
    now = timezone.now()
    Floor.objects.filter(site=site).update(status="done", progress=100, started_at=now - timedelta(days=300),
                                           accepted_at=now - timedelta(days=1))
    full_rates(site)
    overview = site_overview(site)
    assert "late" not in codes(site) and overview["cost"].total_usd is None


def test_behind_plan_before_any_forecast(site):
    ConstructionSite.objects.filter(pk=site.pk).update(start_date=TODAY - timedelta(days=250),
                                                       deadline=TODAY + timedelta(days=250))
    site.refresh_from_db()
    assert by_code(site, "behind_plan") == [{"level": "warn", "code": "behind_plan", "link": None, "text":
        "Reja bo'yicha 250 kun orqada. Prognoz birinchi qavat qabul qilingandan keyin chiqadi."}]
    assert site_overview(site)["cost"].status == "no_forecast"


# --- stopped floors ------------------------------------------------------------------------------------

def test_stopped_floor_with_idle_machinery(site):
    Floor.start(site.id, 1)
    Floor.stop(site.id, 1, "Beton kelmadi")
    assert by_code(site, "floor_stopped")[0]["text"] == "1-qavat to'xtatilgan: «Beton kelmadi»."
    full_rates(site)
    assert by_code(site, "floor_stopped")[0]["text"] == (
        "1-qavat to'xtatilgan: «Beton kelmadi». Texnika bekor turgan har kun ~$300.")


# --- materials -------------------------------------------------------------------------------------------

def test_low_and_empty_materials_link_to_the_material(site):
    cement = Material.objects.create(site=site, name="Sement M400", unit="t")
    MaterialMovement.objects.create(material=cement, kind="receipt", quantity=10, date=TODAY - timedelta(days=1))
    MaterialMovement.objects.create(material=cement, kind="usage", quantity=5, date=TODAY)
    sand = Material.objects.create(site=site, name="Qum", unit="m3")
    MaterialMovement.objects.create(material=sand, kind="receipt", quantity=6, date=TODAY - timedelta(days=1))
    MaterialMovement.objects.create(material=sand, kind="usage", quantity=6, date=TODAY)
    assert by_code(site, "material_low") == [
        {"level": "warn", "code": "material_low", "link": f"/materials/{sand.pk}", "text": "Qum: tugagan — buyurtma bering."},
        {"level": "warn", "code": "material_low", "link": f"/materials/{cement.pk}",
         "text": "Sement M400: ~2 kunga yetadi — buyurtma bering."},
    ]
    assert "all_good" not in codes(site)


# --- people ------------------------------------------------------------------------------------------------

def test_overtime_this_week(site):
    monday, _ = week_bounds(TODAY)
    ali = Worker.objects.create(company=site.company, full_name="Ali Valiyev", trade="concrete")
    vali = Worker.objects.create(company=site.company, full_name="Vali Aliyev", trade="rebar")
    for d in range(6):
        Attendance.objects.create(worker=ali, site=site, date=monday + timedelta(days=d), status="present", hours=7)
        Attendance.objects.create(worker=vali, site=site, date=monday + timedelta(days=d), status="present", hours=6)
    assert by_code(site, "overtime") == [{"level": "warn", "code": "overtime", "link": "/attendance/week",
        "text": "1 ishchi bu hafta 40 soatdan ko'p ishladi: Ali Valiyev — dam bering."}]


def test_attendance_missing_today_only_when_there_are_workers(site):
    assert "attendance_missing" not in codes(site)
    w = Worker.objects.create(company=site.company, full_name="Ali Valiyev", trade="concrete")
    assert by_code(site, "attendance_missing") == [{"level": "info", "code": "attendance_missing",
                                                    "link": "/attendance", "text": "Bugungi davomat hali yozilmagan."}]
    Attendance.objects.create(worker=w, site=site, date=TODAY, status="sick", hours=0)
    assert "attendance_missing" not in codes(site)


# --- order and isolation --------------------------------------------------------------------------------------

def test_most_urgent_first(site):
    make_late(site)
    Floor.start(site.id, 2)
    Floor.stop(site.id, 2, "Kran buzildi")
    cement = Material.objects.create(site=site, name="Sement", unit="t")
    MaterialMovement.objects.create(material=cement, kind="receipt", quantity=1, date=TODAY - timedelta(days=1))
    MaterialMovement.objects.create(material=cement, kind="usage", quantity=1, date=TODAY)
    Worker.objects.create(company=site.company, full_name="Ali Valiyev", trade="concrete")
    # the receipt has no price, so the budget rule (11.9) adds its info tip — before attendance, in rule order
    assert codes(site) == ["late", "floor_stopped", "material_low", "receipt_price_missing", "attendance_missing",
                           "rates_missing"]


def test_a_red_tip_goes_above_a_yellow_rule_written_before_it(site):
    # the schedule rule (here yellow "behind plan") is checked first, the stopped floor (red) second
    ConstructionSite.objects.filter(pk=site.pk).update(start_date=TODAY - timedelta(days=250),
                                                       deadline=TODAY + timedelta(days=250))
    site.refresh_from_db()
    Floor.start(site.id, 1)
    Floor.stop(site.id, 1, "Kran buzildi")
    assert codes(site)[:2] == ["floor_stopped", "behind_plan"]


def test_another_company_marking_today_does_not_hide_our_missing_sheet(site, rival):
    Worker.objects.create(company=site.company, full_name="Ali Valiyev", trade="concrete")
    theirs = Worker.objects.create(company=rival.company, full_name="Maxfiy Begonayev", trade="helper")
    Attendance.objects.create(worker=theirs, site=rival, date=TODAY, status="present", hours=8)
    assert "attendance_missing" in codes(site)


def test_another_company_never_shows_up(site, rival):
    make_late(rival)
    Floor.start(rival.id, 2)
    Floor.stop(rival.id, 2, "Maxfiy sabab")
    secret = Material.objects.create(site=rival, name="Maxfiy sement", unit="t")
    MaterialMovement.objects.create(material=secret, kind="receipt", quantity=1, date=TODAY - timedelta(days=1))
    MaterialMovement.objects.create(material=secret, kind="usage", quantity=1, date=TODAY)
    Worker.objects.create(company=rival.company, full_name="Maxfiy Begonayev", trade="helper")
    SiteCostRates.objects.create(site=rival, machinery_usd_day=D("999"))
    assert codes(site) == ["rates_missing", "all_good"]
    assert "Maxfiy" not in str(tips(site)) and site_overview(site)["cost"].machinery_usd_per_day is None
