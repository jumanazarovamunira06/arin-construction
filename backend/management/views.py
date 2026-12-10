"""Company API: floors, attendance, materials, delay cost and tips, BIM model of its approved site (/api/sites/{id}/...)
and its workers (/api/workers/).

Everything is looked up only among the caller's own records, so another company's data is never listed,
and asking for it by id is a plain 404 — its existence is not revealed.
"""
from datetime import datetime

from django.core.exceptions import ValidationError
from django.db.models import Count
from django.http import FileResponse, Http404
from django.utils import timezone
from rest_framework import generics, status
from rest_framework.response import Response
from rest_framework.views import APIView

from activity.models import logged
from sites.models import ConstructionSite
from sites.permissions import (
    EVERYONE, OFFICE, OWNER, SITE_STAFF, CompanyRole, HasApprovedSite, company_of, role_of, sites_of,
)

from .models import (
    BimBuildingChoice, BimElement, BimEvidence, BimModel, BimStateError, BimVersion, Floor, FloorStateError, Material, MaterialMovement, OrderStateError,
    ExchangeRate, PayrollClosedError, PayrollLine, PayrollMonth, PurchaseOrder, WorkerSalary, SiteCostRates, SiteExpense, Supplier, Worker, add_expense,
    add_material, add_payment, allowed_targets, add_supplier, add_worker, cancel_order, close_month, delete_expense, delete_material,
    delete_movement, edit_material, edit_supplier, edit_worker, parse_month, place_order, receive_order,
    compare_versions, record_inspection, record_movement, restore_bim_version, save_bim, save_cost_rates, save_day, save_month_settings, set_rate, set_salary,
    set_supplier_active, set_worker_active,
)
from . import journal
from .recommendations import overview_payload, rates_payload
from .serializers import (
    SupplierSerializer, WorkerSerializer, attendance_sheet, bim_element_payload, bim_element_row, bim_payload, bim_version_row, budget_payload, building_choice_payload, expenses_payload,
    floors_payload, line_payments_payload, material_history, materials_payload, order_row, orders_payload,
    payroll_payload, rate_payload,
    salary_history_payload, single_material, week_payload,
)

ACTIONS = {   # action -> (change, journal code)
    "start": (lambda site_id, n, data: Floor.start(site_id, n), journal.FLOOR_STARTED),
    "accept": (lambda site_id, n, data: Floor.accept(site_id, n), journal.FLOOR_ACCEPTED),
    "stop": (lambda site_id, n, data: Floor.stop(site_id, n, data.get("reason")), journal.FLOOR_STOPPED),
    "resume": (lambda site_id, n, data: Floor.resume(site_id, n), journal.FLOOR_RESUMED),
}


def body(request) -> dict:
    """The JSON body as a dict; a list or a bare value becomes {} so it fails validation instead of crashing."""
    return request.data if isinstance(request.data, dict) else {}


class _OwnSiteView(APIView):
    permission_classes = [HasApprovedSite]

    def get_site(self, pk) -> ConstructionSite:
        # Searched only among the sites the caller may open (sites_of): another company's site, or one not
        # assigned to a foreman, is a plain 404,
        # so its existence is not revealed. An own site that is not approved yet gets 403.
        site = generics.get_object_or_404(sites_of(self.request.user), pk=pk)
        self.check_object_permissions(self.request, site)
        return site


class _SiteFloorsView(_OwnSiteView):
    def run(self, site, change) -> Response:
        try:
            change()
        except Floor.DoesNotExist:
            raise Http404
        except ValidationError as exc:
            return Response(exc.message_dict, status=status.HTTP_400_BAD_REQUEST)
        except FloorStateError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_409_CONFLICT)
        return Response(floors_payload(site))


class FloorListView(_SiteFloorsView):
    """GET /api/sites/{id}/floors/"""
    roles = {"GET": EVERYONE}

    def get(self, request, pk):
        return Response(floors_payload(self.get_site(pk)))


class FloorProgressView(_SiteFloorsView):
    """PATCH /api/sites/{id}/floors/{n}/  {"progress": 60}"""
    roles = {"PATCH": SITE_STAFF}

    def patch(self, request, pk, number):
        site = self.get_site(pk)

        def change():   # the progress before, read inside the change's transaction
            before = Floor.objects.filter(site=site, number=number).values_list("progress", flat=True).first()
            return Floor.set_progress(site.id, number, body(request).get("progress")), before
        return self.run(site, lambda: logged(request, journal.FLOOR_PROGRESS, change,
                                             lambda done: journal.floor_changed(journal.FLOOR_PROGRESS, done[1])(done[0]),
                                             site))


class FloorActionView(_SiteFloorsView):
    """POST /api/sites/{id}/floors/{n}/{start|accept|stop|resume}/   (stop: {"reason": "..."})"""
    roles = {"POST": SITE_STAFF}

    def post(self, request, pk, number, action):
        if action not in ACTIONS:
            raise Http404
        site = self.get_site(pk)
        change, code = ACTIONS[action]
        return self.run(site, lambda: logged(request, code, lambda: change(site.id, number, body(request)),
                                             journal.floor_changed(code), site))


# --- workers (7C.3) -------------------------------------------------------------------------

def invalid(exc: ValidationError) -> Response:
    return Response(exc.message_dict, status=status.HTTP_400_BAD_REQUEST)


def closed(exc: PayrollClosedError) -> Response:
    """The payroll month is closed: its data no longer changes."""
    return Response({"detail": str(exc)}, status=status.HTTP_409_CONFLICT)


class WorkerListView(APIView):
    """GET /api/workers/[?active=1|0]  -- the company's roster (not paged: the attendance sheet needs all of it)
    POST /api/workers/  {"full_name", "trade", "phone"}  -> 201"""
    roles = {"GET": EVERYONE, "POST": OFFICE}

    permission_classes = [CompanyRole]

    def get(self, request):
        workers = Worker.objects.filter(company=company_of(request.user))
        active = request.query_params.get("active")
        if active in ("1", "0"):
            workers = workers.filter(is_active=active == "1")
        return Response(WorkerSerializer(workers, many=True).data)

    def post(self, request):
        try:
            worker = logged(request, journal.WORKER_ADDED, lambda: add_worker(company_of(request.user), request.data),
                            journal.worker_added)
        except ValidationError as exc:
            return invalid(exc)
        return Response(WorkerSerializer(worker).data, status=status.HTTP_201_CREATED)


class WorkerDetailView(APIView):
    """PATCH /api/workers/{id}/  -- only the fields sent are changed"""
    roles = {"PATCH": OFFICE}

    permission_classes = [CompanyRole]

    def patch(self, request, worker_id):
        current = generics.get_object_or_404(Worker, pk=worker_id, company=company_of(request.user))
        try:
            worker = logged(request, journal.WORKER_EDITED,
                            lambda: edit_worker(company_of(request.user), worker_id, request.data),
                            journal.worker_edited(journal.worker_state(current)))
        except Worker.DoesNotExist:
            raise Http404
        except ValidationError as exc:
            return invalid(exc)
        return Response(WorkerSerializer(worker).data)


class WorkerActiveView(APIView):
    """POST /api/workers/{id}/archive/  |  /api/workers/{id}/restore/"""
    roles = {"POST": OFFICE}

    permission_classes = [CompanyRole]

    def post(self, request, worker_id, action):
        if action not in ("archive", "restore"):
            raise Http404
        current = generics.get_object_or_404(Worker, pk=worker_id, company=company_of(request.user))
        code = journal.WORKER_RESTORED if action == "restore" else journal.WORKER_ARCHIVED
        try:
            worker = logged(request, code,
                            lambda: set_worker_active(company_of(request.user), worker_id, action == "restore"),
                            journal.worker_active(current.is_active))
        except Worker.DoesNotExist:
            raise Http404
        return Response(WorkerSerializer(worker).data)


# --- attendance (7C.3) ----------------------------------------------------------------------

def requested_day(request):
    """?date=YYYY-MM-DD; today (Tashkent) when missing."""
    value = request.query_params.get("date")
    if not value:
        return timezone.localdate()
    try:
        day = datetime.strptime(value, "%Y-%m-%d").date()
    except ValueError:
        raise ValidationError({"date": "Sana YYYY-MM-DD formatida bo'lsin."})
    if not 2000 <= day.year <= 2100:     # also keeps week_bounds() away from date.max (9999-12-31 would overflow)
        raise ValidationError({"date": "Sana 2000–2100 yillar oralig'ida bo'lsin."})
    return day


class AttendanceView(_OwnSiteView):
    """GET /api/sites/{id}/attendance/?date=  -- the day's sheet
    PUT /api/sites/{id}/attendance/?date=  {"rows": [{"worker": 5, "status": "present", "hours": 8}, ...]}
    The rows are the whole sheet: a worker left out loses the day's mark on this site."""
    roles = {"GET": EVERYONE, "PUT": SITE_STAFF}

    def get(self, request, pk):
        site = self.get_site(pk)
        try:
            day = requested_day(request)
            if day > timezone.localdate():
                raise ValidationError({"date": "Kelajakdagi kun uchun davomat yozib bo'lmaydi."})
        except ValidationError as exc:
            return invalid(exc)
        return Response(attendance_sheet(site, day))

    def put(self, request, pk):
        site = self.get_site(pk)

        def change():   # the sheet before, read inside the change's transaction
            before = journal.attendance_state(site, day)
            save_day(site, day, body(request).get("rows"))
            return before
        try:
            day = requested_day(request)
            logged(request, journal.ATTENDANCE_SAVED, change, lambda before: journal.attendance_saved(site, day, before),
                   site)
        except ValidationError as exc:
            return invalid(exc)
        except PayrollClosedError as exc:
            return closed(exc)
        return Response(attendance_sheet(site, day))


class AttendanceWeekView(_OwnSiteView):
    """GET /api/sites/{id}/attendance/week/?date=  -- hours of the Mon-Sun week containing the date"""
    roles = {"GET": EVERYONE}

    def get(self, request, pk):
        site = self.get_site(pk)
        try:
            day = requested_day(request)
        except ValidationError as exc:
            return invalid(exc)
        return Response(week_payload(site, day))


# --- materials (7D.3) -----------------------------------------------------------------------
# A material or an entry is looked up only inside the caller's own approved site: anything else is 404.

class MaterialListView(_OwnSiteView):
    """GET /api/sites/{id}/materials/  -- every material with stock and days left
    POST /api/sites/{id}/materials/  {"name", "unit", "price_usd"}  -> 201"""
    roles = {"GET": EVERYONE, "POST": SITE_STAFF}

    def get(self, request, pk):
        return Response(materials_payload(self.get_site(pk)))

    def post(self, request, pk):
        site = self.get_site(pk)
        try:
            material = logged(request, journal.MATERIAL_ADDED, lambda: add_material(site, request.data),
                              journal.material_added, site)
        except ValidationError as exc:
            return invalid(exc)
        return Response(single_material(site, material.pk), status=status.HTTP_201_CREATED)


class MaterialDetailView(_OwnSiteView):
    """PATCH /api/sites/{id}/materials/{mid}/  -- only the fields sent are changed
    DELETE /api/sites/{id}/materials/{mid}/  -- only a material with no entries -> 204"""
    roles = {"PATCH": SITE_STAFF, "DELETE": SITE_STAFF}

    def patch(self, request, pk, material_id):
        site = self.get_site(pk)
        current = generics.get_object_or_404(Material, pk=material_id, site=site)
        try:
            logged(request, journal.MATERIAL_EDITED, lambda: edit_material(site, material_id, request.data),
                   journal.material_edited(journal.material_state(current)), site)
        except Material.DoesNotExist:
            raise Http404
        except ValidationError as exc:
            return invalid(exc)
        return Response(single_material(site, material_id))

    def delete(self, request, pk, material_id):
        site = self.get_site(pk)
        current = generics.get_object_or_404(Material, pk=material_id, site=site)
        try:
            logged(request, journal.MATERIAL_DELETED, lambda: delete_material(site, material_id),
                   lambda _: journal.material_deleted(current), site)
        except Material.DoesNotExist:
            raise Http404
        except ValidationError as exc:
            return invalid(exc)
        return Response(status=status.HTTP_204_NO_CONTENT)


class MaterialMovementsView(_OwnSiteView):
    """GET /api/sites/{id}/materials/{mid}/movements/  -- the material and its book
    POST ... {"kind": "receipt"|"usage", "quantity", "date" (default today), "note",
              "price_usd" (receipts only; left out: the material's price, null: unknown)}  -> 201, the updated book"""
    roles = {"GET": EVERYONE, "POST": SITE_STAFF}

    def get(self, request, pk, material_id):
        site = self.get_site(pk)
        try:
            return Response(material_history(site, material_id))
        except Material.DoesNotExist:
            raise Http404

    def post(self, request, pk, material_id):
        site = self.get_site(pk)
        try:
            logged(request, journal.MOVEMENT_ADDED, lambda: record_movement(site, material_id, request.data),
                   journal.movement_added, site)
        except Material.DoesNotExist:
            raise Http404
        except ValidationError as exc:
            return invalid(exc)
        return Response(material_history(site, material_id), status=status.HTTP_201_CREATED)


class MovementDetailView(_OwnSiteView):
    """DELETE /api/sites/{id}/movements/{movement_id}/  -> the updated book of its material"""
    roles = {"DELETE": SITE_STAFF}

    def delete(self, request, pk, movement_id):
        site = self.get_site(pk)
        movement = generics.get_object_or_404(MaterialMovement.objects.select_related("material"),
                                              pk=movement_id, material__site=site)
        material_id = movement.material_id
        try:
            logged(request, journal.MOVEMENT_DELETED, lambda: delete_movement(site, movement_id),
                   lambda _: journal.movement_deleted(movement), site)
        except MaterialMovement.DoesNotExist:
            raise Http404
        except ValidationError as exc:
            return invalid(exc)
        return Response(material_history(site, material_id))


# --- delay cost and tips (7E.4) ---------------------------------------------------------------

class OverviewView(_OwnSiteView):
    """GET /api/sites/{id}/overview/  -- the delay cost and today's tips"""
    roles = {"GET": OFFICE}

    def get(self, request, pk):
        return Response(overview_payload(self.get_site(pk)))


class CostRatesView(_OwnSiteView):
    """GET /api/sites/{id}/cost-rates/
    PUT /api/sites/{id}/cost-rates/  {"labor_usd_hour", "machinery_usd_day", "penalty_usd_day"} (null = not known)
    -> the updated overview, so the page shows the new cost at once"""
    roles = {"GET": OFFICE, "PUT": OFFICE}

    def get(self, request, pk):
        site = self.get_site(pk)
        return Response(rates_payload(SiteCostRates.objects.filter(site=site).first()))

    def put(self, request, pk):
        site = self.get_site(pk)
        before = journal.cost_rates_state(SiteCostRates.objects.filter(site=site).first())
        try:
            logged(request, journal.COST_RATES_SET, lambda: save_cost_rates(site, request.data),
                   journal.cost_rates_set(before), site)
        except ValidationError as exc:
            return invalid(exc)
        return Response(overview_payload(site))


class BimView(_OwnSiteView):
    """GET /api/sites/{id}/bim/  -> {"model": {...} | null}
    PUT /api/sites/{id}/bim/  multipart: file (.ifc), building (key, only when the file has several buildings),
    note (optional, what changed) -> {"model": {...}}, the next version; 400 with "buildings" when a building must
    be chosen (send the file again with it)"""
    roles = {"GET": EVERYONE}

    def get(self, request, pk):
        return Response(bim_payload(BimModel.objects.filter(site=self.get_site(pk)).first()))

    def put(self, request, pk):
        site = self.get_site(pk)
        try:
            bim = save_bim(site, request.FILES.get("file"), request.data.get("building"), author=request.user,
                           note=request.data.get("note", ""))
        except BimBuildingChoice as choice:
            return Response(building_choice_payload(choice.buildings), status=status.HTTP_400_BAD_REQUEST)
        except ValidationError as exc:
            return invalid(exc)
        return Response(bim_payload(bim))


class BimFileView(_OwnSiteView):
    """GET /api/sites/{id}/bim/file/  -- the uploaded IFC file itself"""
    roles = {"GET": EVERYONE}

    def get(self, request, pk):
        bim = BimModel.objects.filter(site=self.get_site(pk)).first()
        if bim is None:
            raise Http404
        return _ifc_response(bim.file, f"bim-{pk}.ifc")


def _ifc_response(field_file, filename):
    if not field_file.storage.exists(field_file.name):
        raise Http404
    response = FileResponse(field_file.open("rb"), as_attachment=True, filename=filename,
                            content_type="application/octet-stream")
    response["X-Content-Type-Options"] = "nosniff"
    response["Cache-Control"] = "private, no-store"
    return response



# --- BIM elements and inspections (Faza 20) ----------------------------------------------------

class _SiteBimView(_OwnSiteView):
    def get_bim(self, pk) -> BimModel:
        bim = BimModel.objects.filter(site=self.get_site(pk)).first()
        if bim is None:
            raise Http404
        return bim


class _BimVersionView(_SiteBimView):
    def get_version(self, pk, number) -> BimVersion:
        return generics.get_object_or_404(BimVersion, bim=self.get_bim(pk), number=number)


class BimVersionListView(_SiteBimView):
    """GET /api/sites/{id}/bim/versions/  -> {"versions": [...]} newest first; 404 before the first upload"""
    roles = {"GET": EVERYONE}

    def get(self, request, pk):
        versions = list(BimVersion.objects.filter(bim=self.get_bim(pk)).select_related(
            "uploaded_by__membership").order_by("-number"))
        current = versions[0].number if versions else None
        return Response({"versions": [bim_version_row(v, current) for v in versions]})


class BimVersionFileView(_BimVersionView):
    """GET /api/sites/{id}/bim/versions/{n}/file/  -- that version's IFC file (to open it in the 3D view)"""
    roles = {"GET": EVERYONE}

    def get(self, request, pk, number):
        return _ifc_response(self.get_version(pk, number).file, f"bim-{pk}-v{number}.ifc")


class BimVersionRestoreView(_BimVersionView):
    """POST /api/sites/{id}/bim/versions/{n}/restore/  {"note": "..."} (optional) -> {"model": {...}}: the old file
    becomes the next version. Owner only, as is uploading; 409 for the current version itself."""

    def post(self, request, pk, number):
        version = self.get_version(pk, number)
        try:
            bim = restore_bim_version(version, request.user, request.data.get("note", ""))
        except ValidationError as exc:
            return invalid(exc)
        except BimStateError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_409_CONFLICT)
        return Response(bim_payload(bim))


class BimCompareView(_BimVersionView):
    """GET /api/sites/{id}/bim/compare/?from=1&to=2  -> {"from", "to", "added", "removed", "changed", "unchanged"};
    "to" defaults to the current version. Nothing changes: elements to look at only carry "attention": true."""
    roles = {"GET": EVERYONE}

    def get(self, request, pk):
        numbers = {}
        for key in ("from", "to"):
            raw = request.query_params.get(key, "")
            if raw == "" and key == "to":
                continue
            if not raw.isdigit() or not 0 < int(raw) < 2 ** 31:
                return Response({key: ["Versiya raqamini kiriting."]}, status=status.HTTP_400_BAD_REQUEST)
            numbers[key] = int(raw)
        bim = self.get_bim(pk)
        old = self.get_version(pk, numbers["from"])
        new = (self.get_version(pk, numbers["to"]) if "to" in numbers
               else bim.versions.order_by("-number").first())
        return Response(compare_versions(old, new))


class BimElementListView(_SiteBimView):
    """GET /api/sites/{id}/bim/elements/  -> {"elements": [{global_id, ifc_type, name, floor, status, in_model}],
    "summary": {status: count}} (elements in the current model only); 404 before the first upload"""
    roles = {"GET": EVERYONE}

    def get(self, request, pk):
        elements = BimElement.objects.filter(bim=self.get_bim(pk))
        summary = {s: 0 for s in BimElement.Status.values}
        for row in elements.filter(in_model=True).values("status").annotate(n=Count("id")):
            summary[row["status"]] = row["n"]
        return Response({"elements": [bim_element_row(e) for e in elements], "summary": summary})


class BimElementDetailView(_SiteBimView):
    """GET /api/sites/{id}/bim/elements/{global_id}/  -> the element, its history and the caller's actions"""
    roles = {"GET": EVERYONE}

    def get(self, request, pk, global_id):
        element = generics.get_object_or_404(BimElement, bim=self.get_bim(pk), global_id=global_id)
        role = role_of(request.user)
        targets = allowed_targets(element, role == OWNER) if role in SITE_STAFF else []
        return Response(bim_element_payload(element, targets, role in SITE_STAFF))


class BimInspectionView(_SiteBimView):
    """POST /api/sites/{id}/bim/inspections/  global_ids (one or more), status, note, files (one element only)
    -> 201 {"elements": [...]} — the changed elements; 409 when the status cannot change so. Completed / rejected
    and reopening are the site owner's decision only."""
    roles = {"POST": SITE_STAFF}

    def post(self, request, pk):
        bim = self.get_bim(pk)
        data = request.data
        ids = data.getlist("global_ids") if hasattr(data, "getlist") else data.get("global_ids")
        try:
            entries = record_inspection(bim, ids, request.user, data.get("status"), data.get("note", ""),
                                        request.FILES.getlist("files"), may_decide=role_of(request.user) == OWNER)
        except ValidationError as exc:
            return invalid(exc)
        except BimStateError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_409_CONFLICT)
        return Response({"elements": [bim_element_row(e.element) for e in entries]}, status=status.HTTP_201_CREATED)


class BimEvidenceFileView(_SiteBimView):
    """GET /api/sites/{id}/bim/evidence/{evidence_id}/  -- an evidence file of this site's model"""
    roles = {"GET": EVERYONE}

    def get(self, request, pk, evidence_id):
        evidence = generics.get_object_or_404(BimEvidence, pk=evidence_id, inspection__element__bim=self.get_bim(pk))
        if not evidence.file.storage.exists(evidence.file.name):
            raise Http404
        response = FileResponse(evidence.file.open("rb"), as_attachment=True, filename=evidence.name)
        response["X-Content-Type-Options"] = "nosniff"
        response["Cache-Control"] = "private, no-store"
        return response


# --- payroll (10.7) -------------------------------------------------------------------------

class WorkerSalaryView(APIView):
    """GET /api/workers/{id}/salary/  -- salary history, newest first
    PUT /api/workers/{id}/salary/  {"month": "2026-01", "monthly_uzs": 6000000}  -- from that month on; 409 if closed"""
    roles = {"GET": OFFICE, "PUT": OFFICE}

    permission_classes = [CompanyRole]

    def get_worker(self, request, worker_id):
        try:
            return Worker.objects.get(pk=worker_id, company=company_of(request.user))
        except Worker.DoesNotExist:
            raise Http404

    def get(self, request, worker_id):
        return Response(salary_history_payload(self.get_worker(request, worker_id)))

    def put(self, request, worker_id):
        worker = self.get_worker(request, worker_id)

        def change():   # that month's salary before, if the month can be read (set_salary reports it otherwise)
            try:
                month = parse_month(body(request).get("month"))
            except ValidationError:
                month = None
            before = WorkerSalary.objects.filter(worker=worker, month=month).values_list("monthly_uzs", flat=True).first()
            return set_salary(company_of(request.user), worker.pk, request.data), before
        try:
            logged(request, journal.SALARY_SET, change,
                   lambda done: journal.salary_set(journal.plain(done[1]))(done[0]))
        except ValidationError as exc:
            return invalid(exc)
        except PayrollClosedError as exc:
            return closed(exc)
        return Response(salary_history_payload(worker))


class PayrollMonthView(APIView):
    """GET /api/payroll/{YYYY-MM}/  -- the month: live amounts while open, stored lines and balances once closed
    PUT /api/payroll/{YYYY-MM}/  {"work_days": 26, "overtime_coefficient": 1.5}  -- 409 if closed"""
    roles = {"GET": OFFICE, "PUT": OFFICE}

    permission_classes = [CompanyRole]

    def get(self, request, month):
        try:
            day = parse_month(month)
        except ValidationError as exc:
            return invalid(exc)
        return Response(payroll_payload(company_of(request.user), day))

    def put(self, request, month):
        company = company_of(request.user)

        def change():   # the month's settings before, read inside the change's transaction
            current = PayrollMonth.objects.filter(company=company, month=day).first()
            return save_month_settings(company, day, request.data), current and journal.payroll_state(current)
        try:
            day = parse_month(month)
            logged(request, journal.PAYROLL_SETTINGS, change,
                   lambda done: journal.payroll_settings(done[1])(done[0]))
        except ValidationError as exc:
            return invalid(exc)
        except PayrollClosedError as exc:
            return closed(exc)
        return Response(payroll_payload(company_of(request.user), day))


class PayrollCloseView(APIView):
    """POST /api/payroll/{YYYY-MM}/close/  -- store the lines and lock the month; 409 if already closed"""
    roles = {"POST": OFFICE}

    permission_classes = [CompanyRole]

    def post(self, request, month):
        try:
            day = parse_month(month)
            logged(request, journal.PAYROLL_CLOSED, lambda: close_month(company_of(request.user), day),
                   journal.payroll_closed)
        except ValidationError as exc:
            return invalid(exc)
        except PayrollClosedError as exc:
            return closed(exc)
        return Response(payroll_payload(company_of(request.user), day))


class PayrollPaymentsView(APIView):
    """GET /api/payroll/lines/{id}/payments/  -- the line, its balance and payments
    POST /api/payroll/lines/{id}/payments/  {"amount_uzs": 500000, "paid_on": "2026-02-05"}  -> 201"""
    roles = {"GET": OFFICE, "POST": OFFICE}

    permission_classes = [CompanyRole]

    def get_line(self, request, line_id):
        try:
            return PayrollLine.objects.select_related("payroll_month").get(
                pk=line_id, payroll_month__company=company_of(request.user))
        except PayrollLine.DoesNotExist:
            raise Http404

    def get(self, request, line_id):
        return Response(line_payments_payload(self.get_line(request, line_id)))

    def post(self, request, line_id):
        line = self.get_line(request, line_id)
        try:
            logged(request, journal.PAYMENT_ADDED, lambda: add_payment(company_of(request.user), line.pk, request.data),
                   journal.payment_added)
        except ValidationError as exc:
            return invalid(exc)
        return Response(line_payments_payload(line), status=status.HTTP_201_CREATED)


# --- budget, rates, expenses (11.7) ----------------------------------------------------------

class BudgetView(_OwnSiteView):
    """GET /api/sites/{id}/budget/  -- spent vs budget in USD, by kind and month; estimates and gaps listed apart"""
    roles = {"GET": OFFICE}

    def get(self, request, pk):
        return Response(budget_payload(self.get_site(pk)))


class RateView(APIView):
    """GET /api/rates/{YYYY-MM}/  -- {"month", "uzs_per_usd" (null: not entered), "locked"}
    PUT /api/rates/{YYYY-MM}/  {"uzs_per_usd": 12800}  -- 409 once the month's payroll is closed"""
    roles = {"GET": OFFICE, "PUT": OFFICE}

    permission_classes = [CompanyRole]

    def get(self, request, month):
        try:
            day = parse_month(month)
        except ValidationError as exc:
            return invalid(exc)
        return Response(rate_payload(company_of(request.user), day))

    def put(self, request, month):
        company = company_of(request.user)

        def change():   # the month's rate before, read inside the change's transaction
            before = ExchangeRate.objects.filter(company=company, month=day).values_list("uzs_per_usd", flat=True).first()
            return set_rate(company, day, request.data), journal.plain(before)
        try:
            day = parse_month(month)
            logged(request, journal.RATE_SET, change, lambda done: journal.rate_set(done[1])(done[0]))
        except ValidationError as exc:
            return invalid(exc)
        except PayrollClosedError as exc:
            return closed(exc)
        return Response(rate_payload(company_of(request.user), day))


class ExpenseListView(_OwnSiteView):
    """GET /api/sites/{id}/expenses/  -- the book, newest first
    POST /api/sites/{id}/expenses/  {"kind", "amount_uzs", "date" (default today), "note"}  -> 201, the updated book"""
    roles = {"GET": OFFICE, "POST": OFFICE}

    def get(self, request, pk):
        return Response(expenses_payload(self.get_site(pk)))

    def post(self, request, pk):
        site = self.get_site(pk)
        try:
            logged(request, journal.EXPENSE_ADDED, lambda: add_expense(site, request.data), journal.expense_added, site)
        except ValidationError as exc:
            return invalid(exc)
        return Response(expenses_payload(site), status=status.HTTP_201_CREATED)


class ExpenseDetailView(_OwnSiteView):
    """DELETE /api/sites/{id}/expenses/{eid}/  -- a wrong entry -> the updated book"""
    roles = {"DELETE": OFFICE}

    def delete(self, request, pk, expense_id):
        site = self.get_site(pk)
        expense = generics.get_object_or_404(SiteExpense, pk=expense_id, site=site)
        try:
            logged(request, journal.EXPENSE_DELETED, lambda: delete_expense(site, expense_id),
                   lambda _: journal.expense_deleted(expense), site)
        except SiteExpense.DoesNotExist:
            raise Http404
        except ValidationError as exc:
            return invalid(exc)
        return Response(expenses_payload(site))


# --- suppliers and purchase orders (16.4) ------------------------------------------------------

class SupplierListView(APIView):
    """GET /api/suppliers/[?active=1|0]  -- the company's suppliers
    POST /api/suppliers/  {"name", "phone", "note"}  -> 201"""
    roles = {"GET": OFFICE, "POST": OFFICE}

    permission_classes = [CompanyRole]

    def get(self, request):
        suppliers = Supplier.objects.filter(company=company_of(request.user))
        active = request.query_params.get("active")
        if active in ("1", "0"):
            suppliers = suppliers.filter(is_active=active == "1")
        return Response(SupplierSerializer(suppliers, many=True).data)

    def post(self, request):
        try:
            supplier = logged(request, journal.SUPPLIER_ADDED, lambda: add_supplier(company_of(request.user), request.data),
                              journal.supplier_added)
        except ValidationError as exc:
            return invalid(exc)
        return Response(SupplierSerializer(supplier).data, status=status.HTTP_201_CREATED)


class SupplierDetailView(APIView):
    """PATCH /api/suppliers/{id}/  -- only the fields sent are changed"""
    roles = {"PATCH": OFFICE}

    permission_classes = [CompanyRole]

    def patch(self, request, supplier_id):
        current = generics.get_object_or_404(Supplier, pk=supplier_id, company=company_of(request.user))
        try:
            supplier = logged(request, journal.SUPPLIER_EDITED,
                              lambda: edit_supplier(company_of(request.user), supplier_id, request.data),
                              journal.supplier_edited(journal.supplier_state(current)))
        except Supplier.DoesNotExist:
            raise Http404
        except ValidationError as exc:
            return invalid(exc)
        return Response(SupplierSerializer(supplier).data)


class SupplierActiveView(APIView):
    """POST /api/suppliers/{id}/archive/  |  /api/suppliers/{id}/restore/"""
    roles = {"POST": OFFICE}

    permission_classes = [CompanyRole]

    def post(self, request, supplier_id, action):
        if action not in ("archive", "restore"):
            raise Http404
        current = generics.get_object_or_404(Supplier, pk=supplier_id, company=company_of(request.user))
        code = journal.SUPPLIER_RESTORED if action == "restore" else journal.SUPPLIER_ARCHIVED
        try:
            supplier = logged(request, code,
                              lambda: set_supplier_active(company_of(request.user), supplier_id, action == "restore"),
                              journal.supplier_active(current.is_active))
        except Supplier.DoesNotExist:
            raise Http404
        return Response(SupplierSerializer(supplier).data)


class OrderListView(_OwnSiteView):
    """GET /api/sites/{id}/orders/[?status=ordered|received|cancelled]  -- newest first"""
    roles = {"GET": EVERYONE}

    def get(self, request, pk):
        wanted = request.query_params.get("status")
        return Response(orders_payload(self.get_site(pk), wanted if wanted in PurchaseOrder.Status.values else None))


class MaterialOrdersView(_OwnSiteView):
    """POST /api/sites/{id}/materials/{mid}/orders/  {"supplier", "quantity", "price_usd", "expected_date", "note"}
    -> 201, the order"""
    roles = {"POST": OFFICE}

    def post(self, request, pk, material_id):
        site = self.get_site(pk)
        try:
            order = logged(request, journal.ORDER_PLACED, lambda: place_order(site, material_id, request.data),
                           journal.order_placed, site)
        except Material.DoesNotExist:
            raise Http404
        except ValidationError as exc:
            return invalid(exc)
        return Response(order_row(order), status=status.HTTP_201_CREATED)


ORDER_ACTIONS = {   # action -> (change, journal code, journal words)
    "receive": (lambda site, order_id, data: receive_order(site, order_id, data), journal.ORDER_RECEIVED,
                journal.order_received),
    "cancel": (lambda site, order_id, data: cancel_order(site, order_id), journal.ORDER_CANCELLED,
               journal.order_cancelled),
}


class OrderActionView(_OwnSiteView):
    """POST /api/sites/{id}/orders/{oid}/receive/  {"date"} (default today)  |  .../cancel/
    -> the order; 409 if it already arrived or was cancelled"""

    def allowed_roles(self, request):
        # the foreman is the one who sees the delivery arrive; cancelling an order is the office's decision
        return EVERYONE if self.kwargs.get("action") == "receive" else OFFICE

    def post(self, request, pk, order_id, action):
        if action not in ORDER_ACTIONS:
            raise Http404
        site = self.get_site(pk)
        change, code, describe = ORDER_ACTIONS[action]
        try:
            order = logged(request, code, lambda: change(site, order_id, body(request)), describe, site)
        except PurchaseOrder.DoesNotExist:
            raise Http404
        except OrderStateError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_409_CONFLICT)
        except ValidationError as exc:
            return invalid(exc)
        return Response(order_row(order))
