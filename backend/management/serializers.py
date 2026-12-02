"""What the company sees: floors (each floor, its actions, a summary, the schedule), workers, attendance, materials,
the BIM model."""
from dataclasses import asdict

from django.db.models import Q
from django.utils import timezone
from rest_framework import serializers

from .models import (
    DAY_LIMIT, LOW_STOCK_DAYS, USAGE_WINDOW_DAYS, WEEK_LIMIT, Attendance, BimModel, Floor, Material, Worker,
    materials_overview, week_bounds, week_summary,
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
    return {"site": {"id": site.pk, "name": site.name}, "date": day.isoformat(), "rows": rows}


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
        } for m in material.movements.all()],
    }


# --- BIM model (9.6) --------------------------------------------------------------------------

def bim_payload(bim) -> dict:
    """{"model": null} before the first upload; the stored file path is never sent (download: .../bim/file/)."""
    if bim is None:
        return {"model": None}
    return {"model": {
        "schema": bim.schema,
        "building_name": bim.building_name,
        "uploaded_at": bim.uploaded_at.isoformat(),
        "storeys": [{"number": n, **storey} for n, storey in enumerate(bim.storeys, start=1)],
    }}


def building_choice_payload(buildings) -> dict:
    return {
        "building": [f"Faylda {len(buildings)} ta bino bor: shu ob'ekt qaysi biri ekanini tanlang."],
        "buildings": [{"key": b.key, "name": b.name, "storeys": len(b.storeys)} for b in buildings],
    }
