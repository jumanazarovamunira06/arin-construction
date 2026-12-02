from django.contrib import admin

from .models import Attendance, BimModel, Floor, Material, MaterialMovement, SiteCostRates, Worker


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
