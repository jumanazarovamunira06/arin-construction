from django.contrib import admin

from .models import Company


@admin.register(Company)
class CompanyAdmin(admin.ModelAdmin):
    list_display = ("name", "legal_form", "tin", "director_full_name", "phone", "created_at")
    list_filter = ("legal_form",)
    search_fields = ("name", "tin")
    exclude = ("registration_certificate", "license_document")
    readonly_fields = ("user", "certificate_file", "license_file", "created_at")

    @admin.display(description="Guvohnoma fayli")
    def certificate_file(self, company):
        # Name only, no link: files are served through permission-checked views (phase 5).
        return company.registration_certificate.name

    @admin.display(description="Litsenziya fayli")
    def license_file(self, company):
        return company.license_document.name or "—"
