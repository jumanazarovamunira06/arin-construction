from django.contrib import admin

from .models import CompanyMember, ConstructionSite, SiteChange, SiteReview


@admin.register(ConstructionSite)
class ConstructionSiteAdmin(admin.ModelAdmin):
    list_display = ("name", "company", "region", "status", "created_at")
    list_filter = ("status", "region", "site_type")
    search_fields = ("name", "permit_number", "cadastral_number", "company__name", "company__tin")
    exclude = ("cadastral_document", "permit_document", "project_document")
    # Approve/reject goes through the review API (phase 5) so every decision is validated and tested.
    readonly_fields = ("company", "status", "rejection_reason", "cadastral_file", "permit_file", "project_file",
                       "created_at")

    # Names only, no links: files are served through permission-checked views (phase 5).
    @admin.display(description="Kadastr hujjati")
    def cadastral_file(self, site):
        return site.cadastral_document.name

    @admin.display(description="Ruxsatnoma hujjati")
    def permit_file(self, site):
        return site.permit_document.name

    @admin.display(description="Loyiha chizmalari")
    def project_file(self, site):
        return site.project_document.name or "—"


@admin.register(SiteReview)
class SiteReviewAdmin(admin.ModelAdmin):
    """The decision history: written only by the review API, never hand-edited here."""
    list_display = ("site", "decision", "reviewed_by", "reviewed_at")
    list_filter = ("decision",)
    search_fields = ("site__name", "site__permit_number", "reason")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(SiteChange)
class SiteChangeAdmin(admin.ModelAdmin):
    """Edits of approved sites: written only through the company's edit (phase 13), never hand-edited here."""
    list_display = ("site", "changed_by", "changed_at")
    search_fields = ("site__name", "site__permit_number", "reason")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False



@admin.register(CompanyMember)
class CompanyMemberAdmin(admin.ModelAdmin):
    """Staff accounts are managed by the company owner through the team API (18.4); here they are only viewed."""
    list_display = ("user", "company", "role", "must_change_password", "created_at")
    list_filter = ("role",)
    search_fields = ("user__username", "company__name", "company__tin")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
