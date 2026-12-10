"""Faza 22: who entered what — one entry per successful change made through the API (attendance, materials,
orders, floors, workers, payroll, rates, expenses, suppliers, team). An entry is written by `record()` inside the
same transaction as the change: a change that fails leaves no entry, and an entry that cannot be saved undoes the
change. Entries are never edited or deleted; only deleting the whole company takes them along.
"""
from django.conf import settings
from django.db import models, transaction
from django.db.models import Q
from django.utils import timezone

from companies.models import Company
from sites.models import ConstructionSite
from sites.permissions import FOREMAN, OWNER, company_of, role_of

MAX_SUMMARY = 500
ROLE_LABELS = {OWNER: "Ob'ekt egasi", FOREMAN: "Prorab", "accountant": "Hisobchi"}


class ImmutableEntry(Exception):
    """A journal entry cannot be changed or deleted on its own."""


class ActivityEntry(models.Model):
    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name="activity")
    # SET_NULL + the name kept: the history of a site stays readable even if the site itself is ever removed
    site = models.ForeignKey(ConstructionSite, on_delete=models.SET_NULL, null=True, blank=True,
                             related_name="activity")
    site_name = models.CharField(max_length=255, blank=True)
    # RESTRICT, as BimVersion.uploaded_by: an author on record is archived, not deleted (unless the company goes)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.RESTRICT, related_name="activity")
    actor_name = models.CharField(max_length=150)   # as it was then: a later rename does not rewrite the past
    actor_role = models.CharField(max_length=20, choices=list(ROLE_LABELS.items()))
    action = models.CharField(max_length=64)        # e.g. "material.movement_added", see activity.kinds
    summary = models.CharField(max_length=MAX_SUMMARY)
    details = models.JSONField(default=dict, blank=True)   # e.g. {"changes": {"field": [old, new]}}
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        verbose_name = "Jurnal yozuvi"
        verbose_name_plural = "Faoliyat jurnali"
        ordering = ["-created_at", "-id"]
        indexes = [
            models.Index(fields=["company", "-created_at"], name="activity_company_time"),
            models.Index(fields=["site", "-created_at"], name="activity_site_time"),
        ]
        constraints = [
            models.CheckConstraint(condition=~Q(action=""), name="activity_action_not_empty"),
            models.CheckConstraint(condition=~Q(summary=""), name="activity_summary_not_empty"),
            models.CheckConstraint(condition=Q(actor_role__in=list(ROLE_LABELS)), name="activity_actor_role_valid"),
        ]

    def __str__(self):
        return f"{self.created_at:%Y-%m-%d %H:%M} {self.actor_name}: {self.summary}"

    def save(self, *args, **kwargs):
        if self.pk is not None:
            raise ImmutableEntry("Jurnal yozuvini o'zgartirib bo'lmaydi.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ImmutableEntry("Jurnal yozuvini o'chirib bo'lmaydi.")


def record(actor, action: str, summary: str, *, site=None, details=None) -> ActivityEntry:
    """Write one entry for a change `actor` has just made. Call it inside the change's transaction (the views wrap
    both in transaction.atomic), so the change and its entry are saved together or not at all."""
    role = role_of(actor)
    if role is None:
        raise ValueError("Jurnal faqat kompaniya akkauntlari amallarini yozadi.")
    member = getattr(actor, "membership", None)
    company = site.company if site is not None else company_of(actor)
    return ActivityEntry.objects.create(
        company=company, site=site, site_name=site.name if site is not None else "",
        actor=actor, actor_name=member.full_name if member is not None else actor.username, actor_role=role,
        action=action, summary=summary[:MAX_SUMMARY], details=details or {})


def changes(before: dict, after: dict) -> dict:
    """{"field": [old, new]} for the fields whose value differs; {} when nothing changed."""
    return {key: [before.get(key), value] for key, value in after.items() if before.get(key) != value}


def logged(request, action: str, change, describe, site=None):
    """Runs change() and writes its journal entry in one transaction: a refused change leaves no entry, and an entry
    that cannot be saved undoes the change. describe(result) -> (summary, details), or None when nothing actually
    changed. Errors of change() pass through to the view as before."""
    with transaction.atomic():
        result = change()
        described = describe(result)
        if described:
            record(request.user, action, described[0], site=site, details=described[1])
    return result
