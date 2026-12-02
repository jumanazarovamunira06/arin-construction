"""Admin review API: application list, full application view, rejection input."""
from django.urls import reverse
from rest_framework import serializers

from companies.models import Company

from .models import MIN_REJECTION_REASON, ConstructionSite
from .satellite import satellite_view

# Document kind in the URL -> how to reach the file from a site.
DOCUMENT_KINDS = {
    "permit": lambda site: site.permit_document,
    "cadastre": lambda site: site.cadastral_document,
    "certificate": lambda site: site.company.registration_certificate,
}


class AdminSiteListSerializer(serializers.ModelSerializer):
    company_name = serializers.CharField(source="company.name")
    company_tin = serializers.CharField(source="company.tin")

    class Meta:
        model = ConstructionSite
        fields = ["id", "name", "company_name", "company_tin", "site_type", "region", "status", "created_at"]


class AdminCompanySerializer(serializers.ModelSerializer):
    class Meta:
        model = Company
        fields = ["name", "legal_form", "tin", "legal_address", "director_full_name", "phone", "email"]


class AdminSiteDetailSerializer(serializers.ModelSerializer):
    company = AdminCompanySerializer()
    reviewed_by = serializers.CharField(source="reviewed_by.username", default=None)
    documents = serializers.SerializerMethodField()
    satellite = serializers.SerializerMethodField()

    class Meta:
        model = ConstructionSite
        exclude = ["cadastral_document", "permit_document"]  # raw storage paths are never exposed

    def get_documents(self, site) -> dict:
        """Links to the permission-checked download endpoint, not to the files themselves."""
        request = self.context.get("request")
        links = {}
        for kind in DOCUMENT_KINDS:
            url = reverse("admin-site-document", kwargs={"pk": site.pk, "kind": kind})
            links[kind] = request.build_absolute_uri(url) if request else url
        return links

    def get_satellite(self, site) -> dict:
        return satellite_view(site.latitude, site.longitude)


class RejectSerializer(serializers.Serializer):
    reason = serializers.CharField(min_length=MIN_REJECTION_REASON, max_length=2000)
