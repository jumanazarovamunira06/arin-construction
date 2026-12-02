"""Events other apps can react to without `sites` importing them (keeps dependencies one-way).

Receivers run synchronously inside the transaction that sent the signal: if one raises,
the whole decision is rolled back.
"""
from django.dispatch import Signal

# Sent by ConstructionSite.review() right after a site becomes approved. Argument: site.
site_approved = Signal()
