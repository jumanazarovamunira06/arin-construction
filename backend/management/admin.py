from django.contrib import admin

from .models import (
    Attendance, BimElement, BimInspection, BimModel, BimVersion, ExchangeRate, Floor, Material, MaterialMovement, PayrollLine, PayrollMonth, PayrollPayment,
    PurchaseOrder, SiteCostRates, SiteExpense, Supplier, Worker, WorkerSalary,
)


class ReadOnlyAdmin(admin.ModelAdmin):
    """Visible to platform admins, changed only by the company through the rules — never hand-edited here."""

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Floor)
class FloorAdmin(ReadOnlyAdmin):
    list_display = ["site", "number", "status", "progress", "updated_at"]
    list_filter = ["status"]
    search_fields = ["site__name", "site__company__name"]


@admin.register(Worker)
class WorkerAdmin(ReadOnlyAdmin):
    list_display = ["full_name", "trade", "company", "is_active"]
    list_filter = ["trade", "is_active"]
    search_fields = ["full_name", "company__name"]


@admin.register(Attendance)
class AttendanceAdmin(ReadOnlyAdmin):
    list_display = ["date", "worker", "site", "status", "hours"]
    list_filter = ["status"]
    search_fields = ["worker__full_name", "site__name"]
    date_hierarchy = "date"


@admin.register(Supplier)
class SupplierAdmin(ReadOnlyAdmin):
    list_display = ["name", "phone", "company", "is_active"]
    list_filter = ["is_active"]
    search_fields = ["name", "company__name"]


@admin.register(Material)
class MaterialAdmin(ReadOnlyAdmin):
    list_display = ["name", "unit", "site", "price_usd"]
    list_filter = ["unit"]
    search_fields = ["name", "site__name", "site__company__name"]


@admin.register(MaterialMovement)
class MaterialMovementAdmin(ReadOnlyAdmin):
    list_display = ["date", "material", "kind", "quantity", "note"]
    list_filter = ["kind"]
    search_fields = ["material__name", "material__site__name"]
    date_hierarchy = "date"


@admin.register(PurchaseOrder)
class PurchaseOrderAdmin(ReadOnlyAdmin):
    list_display = ["created_at", "material", "supplier", "quantity", "price_usd", "expected_date", "status"]
    list_filter = ["status"]
    search_fields = ["material__name", "supplier__name", "material__site__name"]


@admin.register(SiteCostRates)
class SiteCostRatesAdmin(ReadOnlyAdmin):
    list_display = ["site", "labor_usd_hour", "machinery_usd_day", "penalty_usd_day", "updated_at"]
    search_fields = ["site__name", "site__company__name"]


@admin.register(BimModel)
class BimModelAdmin(ReadOnlyAdmin):
    list_display = ["site", "building_name", "schema", "uploaded_at"]
    search_fields = ["site__name", "site__company__name", "building_name"]
    exclude = ["file"]   # documents are never linked from here: /media/ is not served
    readonly_fields = ["ifc_file"]

    @admin.display(description="IFC fayl")
    def ifc_file(self, bim):
        return bim.file.name


@admin.register(BimVersion)
class BimVersionAdmin(ReadOnlyAdmin):
    list_display = ["bim", "number", "building_name", "uploaded_by", "uploaded_at", "restored_from"]
    search_fields = ["bim__site__name", "note"]
    exclude = ["file", "elements"]   # no file link (/media/ is not served); the element list is long


@admin.register(BimElement)
class BimElementAdmin(ReadOnlyAdmin):
    list_display = ["global_id", "name", "ifc_type", "floor", "status", "in_model", "bim"]
    list_filter = ["status", "in_model"]
    search_fields = ["global_id", "name", "bim__site__name"]


@admin.register(BimInspection)
class BimInspectionAdmin(ReadOnlyAdmin):
    # evidence files are not linked from here, like every document (/media/ is not served)
    list_display = ["element", "previous_status", "status", "author", "created_at"]
    search_fields = ["element__global_id", "element__name", "author__username"]


@admin.register(WorkerSalary)
class WorkerSalaryAdmin(ReadOnlyAdmin):
    list_display = ["worker", "month", "monthly_uzs", "created_at"]
    search_fields = ["worker__full_name", "worker__company__name"]


@admin.register(PayrollMonth)
class PayrollMonthAdmin(ReadOnlyAdmin):
    list_display = ["company", "month", "work_days", "overtime_coefficient", "closed_at"]
    search_fields = ["company__name"]


@admin.register(PayrollLine)
class PayrollLineAdmin(ReadOnlyAdmin):
    list_display = ["payroll_month", "worker", "present_days", "overtime_hours", "total_uzs"]
    search_fields = ["worker__full_name", "payroll_month__company__name"]


@admin.register(PayrollPayment)
class PayrollPaymentAdmin(ReadOnlyAdmin):
    list_display = ["line", "amount_uzs", "paid_on"]
    search_fields = ["line__worker__full_name", "line__payroll_month__company__name"]


@admin.register(ExchangeRate)
class ExchangeRateAdmin(ReadOnlyAdmin):
    list_display = ["company", "month", "uzs_per_usd"]


@admin.register(SiteExpense)
class SiteExpenseAdmin(ReadOnlyAdmin):
    list_display = ["site", "date", "kind", "amount_uzs"]
    list_filter = ["kind"]
    search_fields = ["site__name", "site__company__name"]
