"""Faza 22: the words of the activity journal — one short Uzbek line per change and its details. The views call these
through `logged()` (management/views.py), inside the change's transaction. Each builder returns (summary, details)
or None when nothing actually changed (no entry then)."""
from decimal import Decimal

from activity.models import changes

# action codes; the journal page groups them by the part before the dot
MATERIAL_ADDED, MATERIAL_EDITED, MATERIAL_DELETED = "material.added", "material.edited", "material.deleted"
MOVEMENT_ADDED, MOVEMENT_DELETED = "material.movement_added", "material.movement_deleted"
ORDER_PLACED, ORDER_RECEIVED, ORDER_CANCELLED = "order.placed", "order.received", "order.cancelled"


def num(value) -> str:
    """12500.000 -> "12 500"; 2.50 -> "2.5"; None -> "—"."""
    if value is None:
        return "—"
    value = Decimal(value).normalize()
    whole, _, fraction = f"{value:f}".partition(".")
    sign = "-" if whole.startswith("-") else ""
    digits = whole.lstrip("-")
    grouped = " ".join(digits[max(i - 3, 0):i] for i in range(len(digits), 0, -3)[::-1])
    return sign + grouped + (f".{fraction}" if fraction else "")


def usd(value) -> str:
    return "noma'lum" if value is None else f"{num(value)} $"


def uzs(value) -> str:
    return f"{num(value)} so'm"


def plain(value):
    """JSON-safe and comparable: 97.50 from the database and 97.5 from the request are both "97.5"; dates as text."""
    if isinstance(value, Decimal):
        return f"{value.normalize():f}"
    return None if value is None else value if isinstance(value, (bool, int, str)) else str(value)


def material_state(material) -> dict:
    return {"name": material.name, "unit": material.get_unit_display(), "price_usd": plain(material.price_usd)}


# --- materials ------------------------------------------------------------------------------------

def material_added(material):
    return (f"Material qo'shildi: {material.name} ({material.get_unit_display()}), narxi {usd(material.price_usd)}",
            {"material_id": material.pk, **material_state(material)})


def material_edited(before: dict):
    """before: material_state of the material before the change."""
    def describe(material):
        diff = changes(before, material_state(material))
        if not diff:
            return None
        return f"Material tahrirlandi: {material.name}", {"material_id": material.pk, "changes": diff}
    return describe


def material_deleted(material):
    return f"Material o'chirildi: {material.name}", {"material_id": material.pk, **material_state(material)}


def _movement_text(movement) -> str:
    material = movement.material
    sign, verb = ("+", "keldi") if movement.kind == movement.Kind.RECEIPT else ("−", "ishlatildi")
    return f"{material.name}: {sign}{num(movement.quantity)} {material.get_unit_display()} {verb} ({movement.date:%d.%m.%Y})"


def _movement_details(movement) -> dict:
    return {"material_id": movement.material_id, "kind": movement.kind, "quantity": plain(movement.quantity),
            "date": plain(movement.date), "note": movement.note, "price_usd": plain(movement.price_usd)}


def movement_added(movement):
    return _movement_text(movement), _movement_details(movement)


def movement_deleted(movement):
    return f"Yozuv o'chirildi — {_movement_text(movement)}", _movement_details(movement)


# --- purchase orders ------------------------------------------------------------------------------

def _order_text(order) -> str:
    material = order.material
    return f"{material.name} {num(order.quantity)} {material.get_unit_display()}, {order.supplier.name}"


def _order_details(order) -> dict:
    return {"order_id": order.pk, "material_id": order.material_id, "supplier": order.supplier.name,
            "quantity": plain(order.quantity), "price_usd": plain(order.price_usd),
            "expected_date": plain(order.expected_date)}


def order_placed(order):
    return (f"Buyurtma berildi: {_order_text(order)}, {usd(order.price_usd)} dan, kutilmoqda "
            f"{order.expected_date:%d.%m.%Y}", _order_details(order))


def order_received(order):
    return f"Buyurtma keldi: {_order_text(order)}", _order_details(order)


def order_cancelled(order):
    return f"Buyurtma bekor qilindi: {_order_text(order)}", _order_details(order)


# --- attendance, floors, workers (22.3) -----------------------------------------------------------

ATTENDANCE_SAVED = "attendance.saved"
FLOOR_STARTED, FLOOR_PROGRESS, FLOOR_ACCEPTED = "floor.started", "floor.progress", "floor.accepted"
FLOOR_STOPPED, FLOOR_RESUMED = "floor.stopped", "floor.resumed"
WORKER_ADDED, WORKER_EDITED, WORKER_ARCHIVED, WORKER_RESTORED = (
    "worker.added", "worker.edited", "worker.archived", "worker.restored")
SALARY_SET = "worker.salary_set"


def attendance_state(site, day) -> dict:
    """worker id -> "Keldi, 8 soat" for the site's sheet of the day."""
    from .models import Attendance
    rows = Attendance.objects.filter(site=site, date=day).select_related("worker")
    return {row.worker_id: f"{row.get_status_display()}, {num(row.hours)} soat" for row in rows}


def attendance_saved(site, day, before: dict):
    from .models import Attendance, Worker
    after = attendance_state(site, day)
    changed = sorted(set(before) | set(after), key=str)
    changed = [worker for worker in changed if before.get(worker) != after.get(worker)]
    if not changed:
        return None
    names = dict(Worker.objects.filter(pk__in=changed).values_list("pk", "full_name"))
    present = Attendance.objects.filter(site=site, date=day, status=Attendance.Status.PRESENT).count()
    rows = [{"worker": names.get(w, f"#{w}"), "before": before.get(w), "after": after.get(w)} for w in changed]
    rows.sort(key=lambda r: r["worker"])
    return (f"{day:%d.%m.%Y} davomati: {present} kishi keldi, {len(rows)} ta o'zgarish",
            {"date": day.isoformat(), "changes": rows})


def floor_changed(code: str, before=None, reason=""):
    """Words for a floor change; before: the floor's progress before set_progress."""
    def describe(floor):
        n = floor.number
        if code == FLOOR_PROGRESS:
            if before == floor.progress:
                return None
            return f"{n}-qavat: bajarilish {before}% → {floor.progress}%", {"floor": n, "changes": {
                "progress": [before, floor.progress]}}
        words = {FLOOR_STARTED: "ish boshlandi", FLOOR_ACCEPTED: "qabul qilindi",
                 FLOOR_STOPPED: f"to'xtatildi — sabab: {floor.stop_reason}", FLOOR_RESUMED: "ish davom ettirildi"}
        return f"{n}-qavat: {words[code]}", {"floor": n, "status": floor.status}
    return describe


def worker_state(worker) -> dict:
    return {"full_name": worker.full_name, "trade": worker.get_trade_display(), "phone": worker.phone}


def worker_added(worker):
    return f"Ishchi qo'shildi: {worker.full_name} ({worker.get_trade_display()})", {"worker_id": worker.pk,
                                                                                   **worker_state(worker)}


def worker_edited(before: dict):
    def describe(worker):
        diff = changes(before, worker_state(worker))
        if not diff:
            return None
        return f"Ishchi tahrirlandi: {worker.full_name}", {"worker_id": worker.pk, "changes": diff}
    return describe


def worker_active(was_active: bool):
    def describe(worker):
        if worker.is_active == was_active:
            return None
        verb = "arxivdan qaytarildi" if worker.is_active else "arxivga o'tkazildi"
        return f"Ishchi {verb}: {worker.full_name}", {"worker_id": worker.pk}
    return describe


def salary_set(before):
    """before: the worker's monthly salary for that month before the change (None if there was none)."""
    def describe(salary):
        now = plain(salary.monthly_uzs)
        if before == now:
            return None
        return (f"{salary.worker.full_name}: oylik {uzs(salary.monthly_uzs)}, {salary.month:%m.%Y} dan",
                {"worker_id": salary.worker_id, "month": salary.month.isoformat(), "changes": {
                    "monthly_uzs": [before, now]}})
    return describe


# --- payroll, rates, expenses, cost rates, suppliers (22.4) ----------------------------------------

PAYROLL_SETTINGS, PAYROLL_CLOSED, PAYMENT_ADDED = "payroll.settings", "payroll.closed", "payroll.payment_added"
RATE_SET, COST_RATES_SET = "rate.set", "cost_rates.set"
EXPENSE_ADDED, EXPENSE_DELETED = "expense.added", "expense.deleted"
SUPPLIER_ADDED, SUPPLIER_EDITED, SUPPLIER_ARCHIVED, SUPPLIER_RESTORED = (
    "supplier.added", "supplier.edited", "supplier.archived", "supplier.restored")


def payroll_state(month) -> dict:
    return {"work_days": month.work_days, "overtime_coefficient": plain(month.overtime_coefficient)}


def payroll_settings(before: dict | None):
    """before: payroll_state of the month before the change, None if the month had no settings yet."""
    def describe(month):
        diff = changes(before or {}, payroll_state(month))
        if before is not None and not diff:
            return None
        return (f"{month.month:%m.%Y} ish haqi sozlamalari: {month.work_days} ish kuni, ortiqcha ish koeffitsienti "
                f"{num(month.overtime_coefficient)}", {"month": month.month.isoformat(), "changes": diff})
    return describe


def payroll_closed(month):
    lines = list(month.lines.all())
    total = sum((line.total_uzs for line in lines), Decimal(0))
    return (f"{month.month:%m.%Y} ish haqi yopildi: {len(lines)} ishchi, jami {uzs(total)}",
            {"month": month.month.isoformat(), "workers": len(lines), "total_uzs": plain(total)})


def payment_added(payment):
    line = payment.line
    return (f"To'lov: {line.worker.full_name}, {uzs(payment.amount_uzs)} ({payment.paid_on:%d.%m.%Y}), "
            f"{line.payroll_month.month:%m.%Y} oyi uchun",
            {"worker_id": line.worker_id, "amount_uzs": plain(payment.amount_uzs), "paid_on": plain(payment.paid_on),
             "month": line.payroll_month.month.isoformat()})


def rate_set(before):
    """before: the month's rate before (plain text) or None."""
    def describe(rate):
        now = plain(rate.uzs_per_usd)
        if before == now:
            return None
        return (f"{rate.month:%m.%Y} kursi: 1 $ = {uzs(rate.uzs_per_usd)}",
                {"month": rate.month.isoformat(), "changes": {"uzs_per_usd": [before, now]}})
    return describe


def cost_rates_state(rates) -> dict:
    if rates is None:
        return {}
    return {"labor_usd_hour": plain(rates.labor_usd_hour), "machinery_usd_day": plain(rates.machinery_usd_day),
            "penalty_usd_day": plain(rates.penalty_usd_day)}


def cost_rates_set(before: dict):
    def describe(rates):
        diff = changes(before, cost_rates_state(rates))
        if not diff:
            return None
        return "Kechikish narxi stavkalari o'zgartirildi", {"changes": diff}
    return describe


def _expense_text(expense) -> str:
    note = f" — {expense.note}" if expense.note else ""
    return f"{expense.get_kind_display()}, {uzs(expense.amount_uzs)} ({expense.date:%d.%m.%Y}){note}"


def _expense_details(expense) -> dict:
    return {"expense_id": expense.pk, "kind": expense.kind, "amount_uzs": plain(expense.amount_uzs),
            "date": plain(expense.date), "note": expense.note}


def expense_added(expense):
    return f"Xarajat: {_expense_text(expense)}", _expense_details(expense)


def expense_deleted(expense):
    return f"Xarajat o'chirildi: {_expense_text(expense)}", _expense_details(expense)


def supplier_state(supplier) -> dict:
    return {"name": supplier.name, "phone": supplier.phone, "note": supplier.note}


def supplier_added(supplier):
    return f"Ta'minotchi qo'shildi: {supplier.name}", {"supplier_id": supplier.pk, **supplier_state(supplier)}


def supplier_edited(before: dict):
    def describe(supplier):
        diff = changes(before, supplier_state(supplier))
        if not diff:
            return None
        return f"Ta'minotchi tahrirlandi: {supplier.name}", {"supplier_id": supplier.pk, "changes": diff}
    return describe


def supplier_active(was_active: bool):
    def describe(supplier):
        if supplier.is_active == was_active:
            return None
        verb = "arxivdan qaytarildi" if supplier.is_active else "arxivga o'tkazildi"
        return f"Ta'minotchi {verb}: {supplier.name}", {"supplier_id": supplier.pk}
    return describe
