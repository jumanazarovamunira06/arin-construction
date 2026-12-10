"""Admin review API: application list, full application view, rejection input."""
from django.urls import reverse
from rest_framework import serializers

from companies.models import Company

from .editing import changes_payload
from .models import MIN_REJECTION_REASON, ConstructionSite
from .satellite import satellite_view

# Document kind in the URL -> how to reach the file from a site.
DOCUMENT_KINDS = {
    "permit": lambda site: site.permit_document,
    "cadastre": lambda site: site.cadastral_document,
    "certificate": lambda site: site.company.registration_certificate,
    "license": lambda site: site.company.license_document,     # optional
    "project": lambda site: site.project_document,             # optional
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
        fields = ["name", "legal_form", "tin", "legal_address", "director_full_name", "phone", "email",
                  "license_number", "license_valid_until"]


class AdminSiteDetailSerializer(serializers.ModelSerializer):
    company = AdminCompanySerializer()
    reviewed_by = serializers.CharField(source="reviewed_by.username", default=None)
    documents = serializers.SerializerMethodField()
    satellite = serializers.SerializerMethodField()
    reviews = serializers.SerializerMethodField()
    changes = serializers.SerializerMethodField()

    class Meta:
        model = ConstructionSite
        exclude = ["cadastral_document", "permit_document", "project_document"]  # raw storage paths are never exposed

    def get_documents(self, site) -> dict:
        """Links to the permission-checked download endpoint, not to the files themselves.

        None means the document was not submitted (optional documents, and applications made before they existed).
        """
        request = self.context.get("request")
        links = {}
        for kind, get_file in DOCUMENT_KINDS.items():
            if not get_file(site):
                links[kind] = None
                continue
            url = reverse("admin-site-document", kwargs={"pk": site.pk, "kind": kind})
            links[kind] = request.build_absolute_uri(url) if request else url
        return links

    def get_satellite(self, site) -> dict:
        return satellite_view(site.latitude, site.longitude)

    def get_changes(self, site) -> list:
        """The company's edits of the approved site (phase 13), newest first, with who made them."""
        return changes_payload(site)

    def get_reviews(self, site) -> list:
        """Every decision so far, oldest first (12.2): a resubmitted application shows why it was rejected before."""
        return [{"decision": r.decision, "reason": r.reason, "reviewed_by": r.reviewed_by.username,
                 "reviewed_at": r.reviewed_at.isoformat()}
                for r in site.reviews.select_related("reviewed_by")]


class RejectSerializer(serializers.Serializer):
    reason = serializers.CharField(min_length=MIN_REJECTION_REASON, max_length=2000)


def member_row(member) -> dict:
    """One staff account as the owner sees it on the team page (18.4). Never the password or its hash."""
    return {
        "id": member.pk,
        "username": member.user.username,
        "full_name": member.full_name,
        "role": member.role,
        "role_label": member.get_role_display(),
        "sites": [{"id": s.pk, "name": s.name} for s in member.sites.order_by("name", "pk")],
        "is_active": member.user.is_active,
        "must_change_password": member.must_change_password,
        "created_at": member.created_at.isoformat(),
    }
