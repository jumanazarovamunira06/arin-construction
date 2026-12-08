"""The construction-site part of an application, in one place: registration sends the first site with the company,
a company adds more sites later (12.4) and fixes a rejected one (12.5) — all with the same fields and rules."""
from django.core.exceptions import NON_FIELD_ERRORS
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404
from rest_framework import serializers

from core.storage import delete_stored_files

from .models import ConstructionSite, SiteNotRejected

PERMIT_TAKEN = "Bu ruxsatnoma raqami bilan ariza allaqachon yuborilgan."

# Request field -> model field. Flat names because nested objects don't work well with multipart file uploads.
SITE_FIELDS = {
    "site_name": "name",
    "site_type": "site_type",
    "site_region": "region",
    "site_district": "district",
    "site_address": "address",
    "site_latitude": "latitude",
    "site_longitude": "longitude",
    "site_cadastral_number": "cadastral_number",
    "site_cadastral_document": "cadastral_document",
    "site_permit_number": "permit_number",
    "site_permit_date": "permit_date",
    "site_permit_document": "permit_document",
    "site_floors": "floors",
    "site_total_area_m2": "total_area_m2",
    "site_start_date": "start_date",
    "site_deadline": "deadline",
    "site_budget_usd": "budget_usd",
    "site_project_document": "project_document",             # drawings (8.5): optional
}
FILE_FIELDS = {"site_cadastral_document": "cadastral_document", "site_permit_document": "permit_document",
               "site_project_document": "project_document"}


def prefixed_errors(error: DjangoValidationError, field_map: dict, prefix: str) -> dict:
    """Model errors ("tin") -> request field names ("company_tin")."""
    reverse = {model: request for request, model in field_map.items()}
    result = {}
    for field, messages in error.message_dict.items():
        key = f"{prefix}_non_field_errors" if field == NON_FIELD_ERRORS else reverse.get(field, f"{prefix}_{field}")
        result[key] = messages
    return result


class SiteApplicationSerializer(serializers.Serializer):
    """Parses the site's fields (types only); the rules are the model's own full_clean(), so they live in one place."""

    site_name = serializers.CharField(write_only=True)
    site_type = serializers.CharField(write_only=True)
    site_region = serializers.CharField(write_only=True)
    site_district = serializers.CharField(write_only=True)
    site_address = serializers.CharField(write_only=True)
    site_latitude = serializers.DecimalField(max_digits=9, decimal_places=6, write_only=True)
    site_longitude = serializers.DecimalField(max_digits=9, decimal_places=6, write_only=True)
    site_cadastral_number = serializers.CharField(write_only=True)
    site_cadastral_document = serializers.FileField(write_only=True)
    site_permit_number = serializers.CharField(write_only=True)
    site_permit_date = serializers.DateField(write_only=True)
    site_permit_document = serializers.FileField(write_only=True)
    site_floors = serializers.IntegerField(write_only=True)
    site_total_area_m2 = serializers.DecimalField(max_digits=12, decimal_places=2, write_only=True)
    site_start_date = serializers.DateField(write_only=True)
    site_deadline = serializers.DateField(write_only=True)
    site_budget_usd = serializers.DecimalField(max_digits=14, decimal_places=2, write_only=True)
    site_project_document = serializers.FileField(write_only=True, required=False)

    def check_site(self, attrs, site=None) -> tuple[ConstructionSite, dict]:
        """The site built from the request (not saved) and its errors under the request's field names ({} if none).
        `site`: an existing application to update instead of a new one."""
        site = site or ConstructionSite()
        for request_name, model_name in SITE_FIELDS.items():
            if request_name in attrs:
                setattr(site, model_name, attrs[request_name])
        # A file not sent is either optional or already stored; checking a stored one opens it and keeps it open.
        not_sent = [model for request, model in FILE_FIELDS.items() if request not in attrs]
        try:
            site.full_clean(exclude=["company", "status", "rejection_reason", *not_sent])
        except DjangoValidationError as e:
            return site, prefixed_errors(e, SITE_FIELDS, "site")
        return site, {}


def site_summary(site) -> dict:
    """The same shape as an entry of /api/auth/me/ "sites"."""
    return {"id": site.id, "name": site.name, "status": site.status, "rejection_reason": site.rejection_reason}


class NewSiteSerializer(SiteApplicationSerializer):
    """12.4: a company's next site, after registration. Same fields and rules as the first one; it goes to the admin
    as pending, and once approved its floors are made by the usual signal. Use: is_valid(), then save(company=...)."""

    def validate(self, attrs):
        site, errors = self.check_site(attrs)
        if errors:
            raise serializers.ValidationError(errors)
        self._site = site
        return attrs

    def create(self, validated_data):
        site = self._site
        site.company = validated_data["company"]
        try:
            with transaction.atomic():
                site.save()
        except Exception as exc:
            # the row is rolled back, the files already written are not
            delete_stored_files(site.cadastral_document, site.permit_document, site.project_document)
            if isinstance(exc, IntegrityError):
                # another request took the same permit number between validate() and save()
                raise serializers.ValidationError({"site_permit_number": [PERMIT_TAKEN]}) from exc
            raise
        return site

    def to_representation(self, site):
        return site_summary(site)


class ResubmitSiteSerializer(SiteApplicationSerializer):
    """12.5: the fixed version of a rejected application. Same fields and rules; the documents may stay as they are
    (R3), so they are optional here."""

    site_cadastral_document = serializers.FileField(write_only=True, required=False)
    site_permit_document = serializers.FileField(write_only=True, required=False)


def resubmit_site(company, site_id: int, data) -> ConstructionSite:
    """The company fixes its own rejected application and sends it again (R1): the same row goes back to pending,
    the old decision stays in SiteReview (R2). Replaced documents are deleted only after the commit (R3).

    Http404: not this company's site. SiteNotRejected: pending or approved. ValidationError: bad data."""
    serializer = ResubmitSiteSerializer(data=data)
    serializer.is_valid(raise_exception=True)
    attrs = serializer.validated_data
    replaced = [model for request, model in FILE_FIELDS.items() if request in attrs]
    with transaction.atomic():
        # locked: a second resubmission (or an admin decision) waits, then sees this one
        site = get_object_or_404(ConstructionSite.objects.select_for_update(), pk=site_id, company=company)
        if site.status != ConstructionSite.Status.REJECTED:
            raise SiteNotRejected(site.status)
        old_files = [getattr(site, model) for model in replaced if getattr(site, model)]
        old_files = [(f.storage, f.name) for f in old_files]
        site, errors = serializer.check_site(attrs, site)
        if errors:
            raise serializers.ValidationError(errors)
        site.status = ConstructionSite.Status.PENDING
        site.rejection_reason = ""
        site.reviewed_by = None
        site.reviewed_at = None
        try:
            with transaction.atomic():
                site.save()
        except Exception as exc:
            delete_stored_files(*(getattr(site, model) for model in replaced))   # the new ones only
            if isinstance(exc, IntegrityError):
                raise serializers.ValidationError({"site_permit_number": [PERMIT_TAKEN]}) from exc
            raise
        transaction.on_commit(lambda: [storage.delete(name) for storage, name in old_files])
    return site


def application_payload(site) -> dict:
    """What the company sees of its own application (12.6): the fields under the same names the form sends, which
    documents are stored (not their paths), and every admin decision so far, oldest first (R2)."""
    fields = SiteApplicationSerializer().fields
    values = {request: fields[request].to_representation(getattr(site, model))
              for request, model in SITE_FIELDS.items() if request not in FILE_FIELDS}
    return {
        **site_summary(site),
        "fields": values,
        "documents": {request: bool(getattr(site, model)) for request, model in FILE_FIELDS.items()},
        "history": [{"decision": r.decision, "reason": r.reason, "reviewed_at": r.reviewed_at.isoformat()}
                    for r in site.reviews.all()],
        "can_resubmit": site.status == ConstructionSite.Status.REJECTED,
    }

