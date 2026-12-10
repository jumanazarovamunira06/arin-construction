"""What the site manager should do today — fixed rules over the site's own data (not "AI").

Each rule looks at one source the earlier modules keep: the forecast (7B), stopped floors (7A),
material stock (7D) and its purchase orders (16), weekly hours and today's sheet (7C), the cost rates (7E), and the budget (11). Every tip carries a level,
a stable code (for tests and the page), an Uzbek text and a link to the section where it can be acted on.
Only this site's data is read (workers: this company's), so nothing of another company can leak into a tip.
"""
from decimal import ROUND_HALF_UP, Decimal

from django.utils import timezone

from .costs import DelayCost, delay_cost
from .models import (
    LOW_STOCK_DAYS, WEEK_LIMIT, Attendance, Floor, PurchaseOrder, SiteCostRates, Worker, budget_of,
    labor_hours_per_day,
    materials_overview, week_summary,
)
from .serializers import site_schedule

LEVELS = ("danger", "warn", "info", "ok")      # shown in this order: the most urgent first
PART_LABELS = {"labor": "ishchi soati", "machinery": "texnika", "penalty": "jarima"}
MONTHS = ("Yanvar", "Fevral", "Mart", "Aprel", "May", "Iyun", "Iyul", "Avgust", "Sentabr", "Oktabr", "Noyabr",
          "Dekabr")


def usd(value: Decimal) -> str:
    """Decimal("12500.50") -> "$12 500,50"; whole dollars without ",00"."""
    value = value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    whole, cents = f"{value:,.2f}".split(".")
    return "$" + whole.replace(",", " ") + ("" if cents == "00" else f",{cents}")


def num(value, places=1) -> str:
    """2.54 -> "2,5"; 3.0 -> "3"."""
    text = f"{Decimal(str(value)).quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP):f}"
    return text.rstrip("0").rstrip(".").replace(".", ",") if "." in text else text


def tip(level, code, text, link=None) -> dict:
    return {"level": level, "code": code, "text": text, "link": link}


def _schedule_tips(schedule, cost: DelayCost, floors_total: int) -> list[dict]:
    if schedule is None:
        return []
    if schedule.status == "forecast" and cost.status == "late":
        text = f"Prognoz bo'yicha muddatdan {cost.delay_days} kun kechikish."
        if cost.total_usd is not None:
            text += f" Taxminiy zarar: {usd(cost.total_usd)}"
            text += f" (hisoblanmagan: {', '.join(PART_LABELS[p] for p in cost.missing)})." if cost.missing else "."
        remaining = floors_total - schedule.built_floors
        if schedule.days_to_deadline > 0 and remaining > 0 and schedule.days_per_floor:
            text += (f" Muddatga ulgurish uchun har qavat ~{num(schedule.days_to_deadline / remaining)} kunda "
                     f"qurilishi kerak (hozir ~{num(schedule.days_per_floor)} kun).")
        elif schedule.days_to_deadline <= 0:
            text += " Muddat o'tib bo'lgan."
        return [tip("danger", "late", text)]
    if schedule.status in ("no_forecast", "not_started") and schedule.lag_days > 0:
        return [tip("warn", "behind_plan", f"Reja bo'yicha {schedule.lag_days} kun orqada. Prognoz birinchi qavat "
                                           "qabul qilingandan keyin chiqadi.")]
    return []


def _stopped_floor_tips(floors, cost: DelayCost) -> list[dict]:
    idle = f" Texnika bekor turgan har kun ~{usd(cost.machinery_usd_per_day)}." if cost.machinery_usd_per_day else ""
    return [tip("danger", "floor_stopped", f"{f.number}-qavat to'xtatilgan: «{f.stop_reason}».{idle}")
            for f in floors if f.status == Floor.Status.STOPPED]


def _material_tips(site, today) -> list[dict]:
    tips = []
    open_orders = PurchaseOrder.objects.filter(material__site=site, status=PurchaseOrder.Status.ORDERED)
    expected = {}                                   # material id -> the earliest expected date of its open orders
    for material_id, day in open_orders.values_list("material_id", "expected_date"):
        expected[material_id] = min(day, expected.get(material_id, day))
    for item in materials_overview(site, today):
        if not item["low"]:
            continue
        m = item["material"]
        left = "tugagan" if item["stock"] <= 0 else f"~{num(item['days_left'])} kunga yetadi"
        # already ordered: the advice is to wait for it, not to order a second time
        action = f"buyurtma kutilmoqda ({expected[m.pk]:%d.%m.%Y})" if m.pk in expected else "buyurtma bering"
        tips.append(tip("warn", "material_low", f"{m.name}: {left} — {action}.", f"/materials/{m.pk}"))
    late = sorted({o.material.name for o in open_orders.filter(expected_date__lt=today).select_related("material")})
    if late:
        count = open_orders.filter(expected_date__lt=today).count()
        tips.append(tip("warn", "orders_overdue", f"Kechikkan buyurtma: {count} ta ({', '.join(late)}) — "
                                                  "yetkazib beruvchi bilan bog'laning.", "/orders"))
    return tips


def _overtime_tips(site, today) -> list[dict]:
    over = [w["full_name"] for w in week_summary(site, today) if w["over_week_limit"]]
    if not over:
        return []
    return [tip("warn", "overtime", f"{len(over)} ishchi bu hafta {num(WEEK_LIMIT)} soatdan ko'p ishladi: "
                                    f"{', '.join(over)} — dam bering.", "/attendance/week")]


def _attendance_tips(site, today) -> list[dict]:
    has_workers = Worker.objects.filter(company=site.company, is_active=True).exists()
    if has_workers and not Attendance.objects.filter(site=site, date=today).exists():
        return [tip("info", "attendance_missing", "Bugungi davomat hali yozilmagan.", "/attendance")]
    return []


def _budget_tips(site) -> list[dict]:
    """B5 warnings, and the gaps that make the spent figure too low (a month without a rate, a receipt without a price)."""
    b = budget_of(site)
    tips = []
    if "over_budget" in b.warnings:
        tips.append(tip("danger", "budget_over", f"Budjet tugadi: {num(b.spent_percent)}% sarflandi "
                                                 f"({usd(b.spent_usd)}), ortiqcha {usd(-b.remaining_usd)}.", "/budget"))
    elif "budget_80" in b.warnings:
        tips.append(tip("warn", "budget_80", f"Budjetning {num(b.spent_percent)}% sarflandi — qoldi {usd(b.remaining_usd)}.",
                        "/budget"))
    if "ahead_of_progress" in b.warnings:
        tips.append(tip("warn", "spend_ahead", f"Xarajat qurilishdan oldinda: sarflangan {num(b.spent_percent)}%, "
                                               f"qurilgan {num(b.built_percent)}%. Xarajatlarni tekshiring.", "/budget"))
    if "over_with_orders" in b.warnings:
        tips.append(tip("warn", "budget_orders_over", f"Ochiq buyurtmalar ({usd(b.ordered_usd)}) kelsa, budjet "
                                                      f"{usd(-b.remaining_after_orders_usd)} ga oshadi.", "/orders"))
    if b.missing_rate_months:
        months = ", ".join(f"{MONTHS[m.month - 1]} {m.year}" for m in b.missing_rate_months)
        tips.append(tip("info", "budget_rate_missing", f"Kurs kiritilmagan: {months} — so'mdagi xarajatlar budjetga "
                                                       "kirmadi.", "/budget"))
    if b.unpriced_receipts:
        tips.append(tip("info", "receipt_price_missing", f"Narxsiz kirim: {b.unpriced_receipts} ta "
                                                         f"({', '.join(b.unpriced_materials)}) — budjetga kirmadi.",
                        "/materials"))
    return tips


def _rates_tips(rates) -> list[dict]:
    missing = [label for field, label in (("labor_usd_hour", "ishchi soati"), ("machinery_usd_day", "texnika ijarasi"),
                                          ("penalty_usd_day", "jarima"))
               if rates is None or getattr(rates, field) is None]
    if not missing:
        return []
    return [tip("info", "rates_missing", f"Kechikish narxini hisoblash uchun narxlarni kiriting: {', '.join(missing)}.",
                "#rates")]


def site_overview(site, today=None) -> dict:
    """Everything the floors page shows above the building: the delay cost and today's tips."""
    today = today or timezone.localdate()
    floors = list(site.floor_set.all())
    schedule = site_schedule(site, floors, today=today)
    rates = SiteCostRates.objects.filter(site=site).first()
    hours = labor_hours_per_day(site, today)
    cost = delay_cost(
        schedule.forecast_delay_days if schedule and schedule.status == "forecast" else None,
        hours,
        rates.labor_usd_hour if rates else None,
        rates.machinery_usd_day if rates else None,
        rates.penalty_usd_day if rates else None,
    )
    tips = (_schedule_tips(schedule, cost, len(floors)) + _stopped_floor_tips(floors, cost) + _budget_tips(site)
            + _material_tips(site, today) + _overtime_tips(site, today)
            + _attendance_tips(site, today) + _rates_tips(rates))
    if not any(t["level"] in ("danger", "warn") for t in tips):
        tips.append(tip("ok", "all_good", "Jiddiy muammo topilmadi."))
    tips.sort(key=lambda t: LEVELS.index(t["level"]))         # stable: within a level, rule order is kept
    return {"cost": cost, "labor_hours_per_day": hours, "rates": rates, "tips": tips,
            "low_stock_days": LOW_STOCK_DAYS}


# --- API shape (7E.4) -------------------------------------------------------------------------------

def _money(value):
    return None if value is None else float(value)


def rates_payload(rates) -> dict:
    return {field: None if rates is None or getattr(rates, field) is None else float(getattr(rates, field))
            for field in ("labor_usd_hour", "machinery_usd_day", "penalty_usd_day")}


def overview_payload(site, today=None) -> dict:
    data = site_overview(site, today)
    cost = data["cost"]
    hours = data["labor_hours_per_day"]
    return {
        "site": {"id": site.pk, "name": site.name},
        "cost": {
            "status": cost.status,
            "delay_days": cost.delay_days,
            "per_day": {"labor": _money(cost.labor_usd_per_day), "machinery": _money(cost.machinery_usd_per_day),
                        "penalty": _money(cost.penalty_usd_per_day)},
            "parts": {"labor": _money(cost.labor_usd), "machinery": _money(cost.machinery_usd),
                      "penalty": _money(cost.penalty_usd)},
            "total_usd": _money(cost.total_usd),
            "missing": list(cost.missing),
        },
        "labor_hours_per_day": None if hours is None else round(float(hours), 1),
        "rates": rates_payload(data["rates"]),
        "tips": data["tips"],
    }
