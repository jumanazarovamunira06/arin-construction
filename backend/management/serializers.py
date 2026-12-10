"""What the company sees: floors (each floor, its actions, a summary, the schedule), workers, attendance, materials,
the BIM model."""
from dataclasses import asdict
from decimal import Decimal

from django.db.models import F, Max, Q
from django.utils import timezone
from rest_framework import serializers

from .models import (
    DAY_LIMIT, LOW_STOCK_DAYS, USAGE_WINDOW_DAYS, WEEK_LIMIT, Attendance, BimModel, ExchangeRate, Floor, Material,
    PayrollMonth, PurchaseOrder, SiteExpense, Supplier, Worker, budget_of, lines_with_balance, materials_overview, month_end, month_pay, payroll_sheet, suggested_work_days, week_bounds,
    week_summary,
)
from .schedule import FloorFacts, build_schedule


class FloorSerializer(serializers.ModelSerializer):
    status_label = serializers.CharField(source="get_status_display")
    actions = serializers.SerializerMethodField()
    plan_start = serializers.SerializerMethodField()
    plan_end = serializers.SerializerMethodField()
    deviation_days = serializers.SerializerMethodField()

    class Meta:
        model = Floor
        fields = ["number", "status", "status_label", "progress", "stop_reason", "started_at", "accepted_at",
                  "actions", "plan_start", "plan_end", "deviation_days"]

    def get_actions(self, floor) -> list[str]:
        return floor.actions(below_done=floor.number - 1 in self.context["done_numbers"])

    def _plan(self, floor):
        return self.context["plans"].get(floor.number)

    def get_plan_start(self, floor):
        plan = self._plan(floor)
        return plan.plan_start.isoformat() if plan else None

    def get_plan_end(self, floor):
        plan = self._plan(floor)
        return plan.plan_end.isoformat() if plan else None

    def get_deviation_days(self, floor):
        plan = self._plan(floor)
        return plan.deviation_days if plan else None


def local_day(moment):
    """A stored UTC moment -> the calendar day in Tashkent (an acceptance at 01:00 local belongs to that day)."""
    return timezone.localdate(moment) if moment else None


def site_schedule(site, floors, today=None):
    if not floors:
        return None
    facts = [FloorFacts(f.number, f.progress, local_day(f.started_at), local_day(f.accepted_at)) for f in floors]
    return build_schedule(site.start_date, site.deadline, facts, today=today or timezone.localdate())


def floors_payload(site) -> dict:
    """The one response shape for GET and for every change, so the page always redraws from fresh data."""
    floors = list(site.floor_set.all())
    done = {f.number for f in floors if f.status == Floor.Status.DONE}
    counts = {status: sum(f.status == status for f in floors) for status in Floor.Status.values}
    schedule = site_schedule(site, floors)
    summary = asdict(schedule) if schedule else None
    if summary:
        del summary["floors"]   # per-floor plan dates go into each floor below
        summary = {k: v.isoformat() if hasattr(v, "isoformat") else v for k, v in summary.items()}
    bim = BimModel.objects.filter(site=site).first()
    floor_data = FloorSerializer(floors, many=True, context={
        "done_numbers": done,
        "plans": {p.number: p for p in schedule.floors} if schedule else {},
    }).data
    for floor in floor_data:   # storey n of the model is floor n (save_bim keeps the counts equal)
        storey = bim.storeys[floor["number"] - 1] if bim and floor["number"] <= len(bim.storeys) else None
        floor["bim"] = {"name": storey["name"], "elements": storey["elements"]} if storey else None
    return {
        "site": {"id": site.id, "name": site.name, "floors": site.floors},
        "bim": {"building_name": bim.building_name, "uploaded_at": bim.uploaded_at.isoformat()} if bim else None,
        "summary": {
            **counts,
            "total": len(floors),
            # average of floor percentages: a 12-storey site with 3 accepted floors is 25 % built
            "progress": round(sum(f.progress for f in floors) / len(floors), 1) if floors else 0,
        },
        "schedule": summary,
        "floors": floor_data,
    }


# --- workers and attendance (7C.3) -------------------------------------------------------

class WorkerSerializer(serializers.ModelSerializer):
    """Read-only shape of a worker; changes go through add_worker / edit_worker, which hold the rules."""
    trade_label = serializers.CharField(source="get_trade_display")

    class Meta:
        model = Worker
        fields = ["id", "full_name", "trade", "trade_label", "phone", "is_active"]


def attendance_sheet(site, day) -> dict:
    """The day's sheet: every active worker of the company, plus archived ones already marked here that day.

    elsewhere: the name of the company's other site the worker is marked on that day (cannot be marked here).
    """
    marks = {a.worker_id: a for a in Attendance.objects.filter(
        worker__company=site.company, date=day).select_related("site")}
    marked_here = [wid for wid, a in marks.items() if a.site_id == site.pk]
    workers = Worker.objects.filter(company=site.company).filter(Q(is_active=True) | Q(pk__in=marked_here))
    rows = []
    for worker in workers:
        mark = marks.get(worker.pk)
        here = mark is not None and mark.site_id == site.pk
        rows.append({
            "worker": WorkerSerializer(worker).data,
            "status": mark.status if here else None,
            "hours": float(mark.hours) if here else None,
            "elsewhere": mark.site.name if mark is not None and not here else None,
        })
    return {"site": {"id": site.pk, "name": site.name, "start_date": site.start_date.isoformat()},
            "date": day.isoformat(), "rows": rows}


def week_payload(site, day) -> dict:
    monday, sunday = week_bounds(day)
    workers = [{
        **item,
        "days": {d.isoformat(): float(h) for d, h in item["days"].items()},
        "other_sites_hours": float(item["other_sites_hours"]),
        "total_hours": float(item["total_hours"]),
        "overtime_days": [d.isoformat() for d in item["overtime_days"]],
    } for item in week_summary(site, day)]
    return {"site": {"id": site.pk, "name": site.name}, "week_start": monday.isoformat(),
            "week_end": sunday.isoformat(), "day_limit": float(DAY_LIMIT), "week_limit": float(WEEK_LIMIT),
            "workers": workers}


# --- materials (7D.3) ---------------------------------------------------------------------

def _number(value, places):
    """Decimal -> JSON number (None stays None); rounded for display, the exact value stays in the database."""
    return None if value is None else round(float(value), places)


def material_row(item: dict) -> dict:
    """One line of materials_overview() as the company sees it."""
    m = item["material"]
    return {
        "id": m.pk, "name": m.name, "unit": m.unit, "unit_label": m.get_unit_display(),
        "price_usd": _number(m.price_usd, 2),
        "stock": _number(item["stock"], 3),
        "daily_use": _number(item["daily_use"], 3),
        "days_left": _number(item["days_left"], 1),
        "low": item["low"],
        "has_movements": item["material"].first_day is not None,   # deletable / unit editable only without
    }


def materials_payload(site) -> dict:
    return {"site": {"id": site.pk, "name": site.name}, "low_stock_days": float(LOW_STOCK_DAYS),
            "window_days": USAGE_WINDOW_DAYS, "materials": [material_row(i) for i in materials_overview(site)]}


def single_material(site, material_id) -> dict:
    return material_row(materials_overview(site, only=material_id)[0])


def material_history(site, material_id) -> dict:
    """The material with its stock, and its whole book, newest first. Raises Material.DoesNotExist (404)."""
    material = Material.objects.get(pk=material_id, site=site)
    return {
        "site": {"id": site.pk, "name": site.name},
        "today": timezone.localdate().isoformat(),           # the latest date an entry may have
        "low_stock_days": float(LOW_STOCK_DAYS),
        "material": single_material(site, material.pk),
        "movements": [{
            "id": m.pk, "kind": m.kind, "kind_label": m.get_kind_display(), "quantity": _number(m.quantity, 3),
            "date": m.date.isoformat(), "note": m.note,
            "price_usd": _number(m.price_usd, 2),   # receipts: the unit price at arrival (None: unknown)
            "from_order": m.order_ref,   # made by an order's "arrived": cannot be deleted alone
        } for m in material.movements.annotate(order_ref=F("order__id"))],
    }


# --- suppliers and purchase orders (16.4) ------------------------------------------------------

class SupplierSerializer(serializers.ModelSerializer):
    """Read-only shape; changes go through add_supplier / edit_supplier, which hold the rules."""

    class Meta:
        model = Supplier
        fields = ["id", "name", "phone", "note", "is_active"]


def order_row(order: PurchaseOrder, today=None) -> dict:
    today = today or timezone.localdate()
    is_open = order.status == PurchaseOrder.Status.ORDERED
    return {
        "id": order.pk,
        "material": {"id": order.material_id, "name": order.material.name, "unit": order.material.unit,
                     "unit_label": order.material.get_unit_display()},
        "supplier": {"id": order.supplier_id, "name": order.supplier.name},
        "quantity": _number(order.quantity, 3),
        "price_usd": _number(order.price_usd, 2),
        "total_usd": _number(order.quantity * order.price_usd, 2),
        "expected_date": order.expected_date.isoformat(),
        "status": order.status, "status_label": order.get_status_display(),
        "note": order.note,
        "created_at": order.created_at.isoformat(),
        "received_on": order.movement.date.isoformat() if order.movement_id else None,
        "cancelled_at": order.cancelled_at.isoformat() if order.cancelled_at else None,
        "overdue": is_open and order.expected_date < today,
    }


def orders_payload(site, status=None) -> dict:
    orders = PurchaseOrder.objects.filter(material__site=site).select_related("material", "supplier", "movement")
    if status:
        orders = orders.filter(status=status)
    today = timezone.localdate()
    return {"site": {"id": site.pk, "name": site.name}, "today": today.isoformat(),
            "orders": [order_row(o, today) for o in orders]}


# --- BIM model (9.6) --------------------------------------------------------------------------

def bim_payload(bim) -> dict:
    """{"model": null} before the first upload; the stored file path is never sent (download: .../bim/file/)."""
    if bim is None:
        return {"model": None}
    return {"model": {
        "schema": bim.schema,
        "building_name": bim.building_name,
        "uploaded_at": bim.uploaded_at.isoformat(),
        "version": bim.versions.aggregate(last=Max("number"))["last"],   # the current one is always the latest
        "storeys": [{"number": n, **storey} for n, storey in enumerate(bim.storeys, start=1)],
        # the site's floors may have been edited since the upload (13.4): the model stays, the page warns
        "floors_match": len(bim.storeys) == bim.site.floors,
    }}


def bim_element_row(element) -> dict:
    """One element as the 3D view colours it (20.3)."""
    return {
        "global_id": element.global_id,
        "ifc_type": element.ifc_type,
        "name": element.name,
        "floor": element.floor,
        "status": element.status,
        "in_model": element.in_model,
    }


def _author(user) -> dict:
    """Who wrote a history entry: a staff member by name and role, the owner as the company's owner."""
    member = getattr(user, "membership", None)
    if member is not None:
        return {"name": member.full_name, "role": member.get_role_display()}
    return {"name": user.username, "role": "Ob'ekt egasi"}


def bim_version_row(version, current: int) -> dict:
    """One version of the model (21.4); the file is fetched by number (.../bim/versions/{n}/file/), never by path."""
    return {
        "number": version.number,
        "current": version.number == current,
        "building_name": version.building_name,
        "elements": len(version.elements),
        "storeys": version.storeys,   # the 3D view matches an old file's storeys to floors by these step ids
        "note": version.note,
        "restored_from": version.restored_from,
        "uploaded_by": _author(version.uploaded_by) if version.uploaded_by else None,   # None: before Faza 21
        "uploaded_at": version.uploaded_at.isoformat(),
    }


def bim_inspection_row(entry) -> dict:
    return {
        "id": entry.pk,
        "previous_status": entry.previous_status,
        "status": entry.status,
        "note": entry.note,
        "author": _author(entry.author),
        "created_at": entry.created_at.isoformat(),
        # the stored path is never sent: a file is fetched through .../bim/evidence/{id}/
        "evidence": [{"id": e.pk, "name": e.name, "size": e.size} for e in entry.evidence.all()],
    }


def bim_element_payload(element, targets: list[str], may_note: bool) -> dict:
    """An element with its history (oldest first) and what the caller may do with it now."""
    entries = element.inspections.select_related("author__membership").prefetch_related("evidence")
    return {
        **bim_element_row(element),
        "history": [bim_inspection_row(e) for e in entries],
        "actions": {"statuses": targets, "note": may_note and element.in_model},
    }


def building_choice_payload(buildings) -> dict:
    return {
        "building": [f"Faylda {len(buildings)} ta bino bor: shu ob'ekt qaysi biri ekanini tanlang."],
        "buildings": [{"key": b.key, "name": b.name, "storeys": len(b.storeys)} for b in buildings],
    }


# --- payroll (10.7) -------------------------------------------------------------------------

def payroll_line_row(line) -> dict:
    """A closed month's stored line; `line` comes from lines_with_balance() (paid_uzs, balance_uzs annotated)."""
    return {
        "worker": WorkerSerializer(line.worker).data, "line": line.pk, "salary_missing": False,
        "monthly_uzs": _number(line.monthly_uzs, 2), "present_days": line.present_days,
        "overtime_hours": _number(line.overtime_hours, 1), "base_uzs": _number(line.base_uzs, 2),
        "overtime_uzs": _number(line.overtime_uzs, 2), "total_uzs": _number(line.total_uzs, 2),
        "paid_uzs": _number(line.paid_uzs, 2), "balance_uzs": _number(line.balance_uzs, 2),
    }


def payroll_payload(company, month, today=None) -> dict:
    """The month as the company sees it: live amounts while open, the stored lines with payments once closed."""
    today = today or timezone.localdate()
    sheet = payroll_sheet(company, month)
    if sheet.is_closed:
        rows = [payroll_line_row(line) for line in lines_with_balance(sheet)]
    else:
        rows = [{
            "worker": WorkerSerializer(worker).data, "line": None, "salary_missing": pay.salary_missing,
            "monthly_uzs": _number(pay.monthly_uzs, 2), "present_days": pay.present_days,
            "overtime_hours": _number(pay.overtime_hours, 1), "base_uzs": _number(pay.base_uzs, 2),
            "overtime_uzs": _number(pay.overtime_uzs, 2), "total_uzs": _number(pay.total_uzs, 2),
            "paid_uzs": None, "balance_uzs": None,
        } for worker, pay in month_pay(company, sheet)]

    def total(key):
        values = [row[key] for row in rows if row[key] is not None]
        return round(sum(values), 2) if sheet.is_closed or key == "total_uzs" else None

    return {
        "month": f"{month:%Y-%m}", "work_days": sheet.work_days, "suggested_work_days": suggested_work_days(month),
        "overtime_coefficient": _number(sheet.overtime_coefficient, 2), "saved": sheet.pk is not None,
        "closed": sheet.is_closed, "closed_at": sheet.closed_at.isoformat() if sheet.closed_at else None,
        "month_ended": month_end(month) < today,
        "rows": rows,
        "totals": {"total_uzs": total("total_uzs"), "paid_uzs": total("paid_uzs"), "balance_uzs": total("balance_uzs")},
    }


def line_payments_payload(line) -> dict:
    """One closed line with its balance and its payments, oldest first."""
    row = lines_with_balance(line.payroll_month).get(pk=line.pk)
    return {"month": f"{line.payroll_month.month:%Y-%m}", "line": payroll_line_row(row),
            "payments": [{"id": p.pk, "amount_uzs": _number(p.amount_uzs, 2), "paid_on": p.paid_on.isoformat()}
                         for p in line.payments.all()]}


def salary_history_payload(worker) -> dict:
    return {"worker": WorkerSerializer(worker).data,
            "salaries": [{"month": f"{s.month:%Y-%m}", "monthly_uzs": _number(s.monthly_uzs, 2)}
                         for s in worker.salaries.all()]}


# --- budget, rates, expenses (11.7) ----------------------------------------------------------

def _usd(value):
    return _number(value, 2)


def budget_payload(site) -> dict:
    """The site's budget: totals, kinds, months (oldest first) and what is missing. Money as JSON numbers."""
    b = budget_of(site)
    locked = set(PayrollMonth.objects.filter(company=site.company, closed_at__isnull=False)
                 .values_list("month", flat=True))
    return {
        "site": {"id": site.pk, "name": site.name},
        "budget_usd": _usd(b.budget_usd), "spent_usd": _usd(b.spent_usd), "remaining_usd": _usd(b.remaining_usd),
        "spent_percent": _number(b.spent_percent, 1), "built_percent": _number(b.built_percent, 1),
        "by_kind": {k: _usd(v) for k, v in b.by_kind.items()},
        "months": [{
            "month": f"{m.month:%Y-%m}",
            "uzs_per_usd": _usd(m.uzs_per_usd),
            "rate_locked": m.month in locked,          # payroll closed: the rate can no longer change (409)
            "kinds": {k: _usd(v) for k, v in m.kinds.items()},   # null: so'm amount without a rate
            "total_usd": _usd(m.total_usd),
            "payroll_open": m.payroll_open,
            "payroll_estimate_usd": _usd(m.payroll_estimate_usd),
            "missing_rate": m.missing_rate,
        } for m in b.months],
        "estimate_usd": _usd(b.estimate_usd),
        "salary_missing": b.salary_missing,
        "missing_rate_months": [f"{m:%Y-%m}" for m in b.missing_rate_months],
        "unpriced_receipts": b.unpriced_receipts,
        "unpriced_materials": list(b.unpriced_materials),
        "warnings": list(b.warnings),
        "ordered_usd": _usd(b.ordered_usd),              # open orders, not in spent_usd (16.5)
        "ordered_count": b.ordered_count,
        "remaining_after_orders_usd": _usd(b.remaining_after_orders_usd),
    }


def rate_payload(company, month) -> dict:
    rate = ExchangeRate.objects.filter(company=company, month=month).first()
    return {
        "month": f"{month:%Y-%m}",
        "uzs_per_usd": _usd(rate.uzs_per_usd) if rate else None,
        "locked": PayrollMonth.objects.filter(company=company, month=month, closed_at__isnull=False).exists(),
    }


def expenses_payload(site) -> dict:
    """The site's other-expense book, newest first, with the kinds to choose from."""
    expenses = list(SiteExpense.objects.filter(site=site))
    return {
        "site": {"id": site.pk, "name": site.name},
        "today": timezone.localdate().isoformat(),   # the latest date an entry may have
        "kinds": [{"value": v, "label": label} for v, label in SiteExpense.Kind.choices],
        "expenses": [{"id": e.pk, "date": e.date.isoformat(), "kind": e.kind, "kind_label": e.get_kind_display(),
                      "amount_uzs": _number(e.amount_uzs, 2), "note": e.note} for e in expenses],
        "total_uzs": _number(sum((e.amount_uzs for e in expenses), Decimal("0")), 2),
    }
