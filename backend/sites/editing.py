"""A company edits its own approved site (phase 13): the work fields only (E2), at once (E1), each save on record."""
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework import serializers

from .models import EDITABLE_FIELDS, MIN_CHANGE_REASON, ConstructionSite, SiteChange, SiteNotApproved
from .signals import site_edited
NOT_EDITABLE = "Bu maydonni tasdiqlangan ob'ektda o'zgartirib bo'lmaydi."
NOTHING_CHANGED = "Hech narsa o'zgarmadi."
FILE_FIELDS = ("cadastral_document", "permit_document", "project_document")


class SiteEditSerializer(serializers.Serializer):
    """Types of the editable fields (all optional: only what is sent changes) and the reason (always required).
    The rules themselves are the model's full_clean(), as for an application."""

    name = serializers.CharField(max_length=255, required=False)
    budget_usd = serializers.DecimalField(max_digits=14, decimal_places=2, required=False)
    deadline = serializers.DateField(required=False)
    start_date = serializers.DateField(required=False)
    floors = serializers.IntegerField(required=False)
    total_area_m2 = serializers.DecimalField(max_digits=12, decimal_places=2, required=False)
    reason = serializers.CharField(min_length=MIN_CHANGE_REASON, max_length=1000)

    def validate(self, attrs):
        # a field we do not edit must not be silently ignored: the company would think it was saved
        refused = {name: [NOT_EDITABLE] for name in self.initial_data if name not in self.fields}
        if refused:
            raise serializers.ValidationError(refused)
        return attrs


def _shown(field: str, value):
    """The value as the API shows it (JSON-safe), so the history reads like the form."""
    return SiteEditSerializer().fields[field].to_representation(value)


def edit_site(company, site_id: int, data, user) -> tuple[ConstructionSite, SiteChange]:
    """Apply the sent work fields to the company's approved site and record the change.

    Http404: not this company's site. SiteNotApproved: pending or rejected. ValidationError: bad data or nothing changed.
    """
    serializer = SiteEditSerializer(data=data)
    serializer.is_valid(raise_exception=True)
    attrs = dict(serializer.validated_data)
    reason = attrs.pop("reason")
    assert set(attrs) <= set(EDITABLE_FIELDS)
    with transaction.atomic():
        # locked: a second edit waits and then compares against this one's result, so the history stays a chain
        site = get_object_or_404(ConstructionSite.objects.select_for_update(), pk=site_id, company=company)
        if site.status != ConstructionSite.Status.APPROVED:
            raise SiteNotApproved(site.status)
        changes = {field: [_shown(field, getattr(site, field)), _shown(field, value)]
                   for field, value in attrs.items() if getattr(site, field) != value}
        if not changes:
            raise serializers.ValidationError({"non_field_errors": [NOTHING_CHANGED]})
        for field in changes:
            setattr(site, field, attrs[field])
        try:
            # stored files were checked on upload; checking them again would open them
            site.full_clean(exclude=["company", *FILE_FIELDS])
            site.save(update_fields=list(changes))
            # floors follow the new count / start date (management, 13.4); a refusal rolls this whole edit back
            site_edited.send(sender=ConstructionSite, site=site, changed=set(changes))
        except DjangoValidationError as e:
            raise serializers.ValidationError(e.message_dict) from e
        change = SiteChange(site=site, changes=changes, reason=reason, changed_by=user)
        change.full_clean()
        change.save()
    return site, change


def details_payload(site) -> dict:
    """The approved site as its edit form shows it: the editable values (as the API takes them back) and, read-only,
    what the admin checked."""
    return {
        "id": site.id,
        "status": site.status,
        "values": {field: _shown(field, getattr(site, field)) for field in EDITABLE_FIELDS},
        "fixed": {"permit_number": site.permit_number, "cadastral_number": site.cadastral_number,
                  "address": site.address, "site_type": site.site_type, "region": site.region,
                  "district": site.district},
    }


def changes_payload(site) -> list:
    """The site's edits, newest first (a log of what happened lately), with the account that made each."""
    return [{"changes": c.changes, "reason": c.reason, "changed_at": c.changed_at.isoformat(),
             "changed_by": c.changed_by.username}
            for c in site.changes.select_related("changed_by").order_by("-changed_at", "-id")]

