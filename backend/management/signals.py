"""Reactions to events from other apps."""
from django.dispatch import receiver

from sites.signals import site_approved

from .models import Floor


@receiver(site_approved, dispatch_uid="management.create_floors_on_approval")
def create_floors_on_approval(sender, site, **kwargs):
    Floor.create_plan(site)
