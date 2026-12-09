"""Events other apps can react to without `sites` importing them (keeps dependencies one-way).

Receivers run synchronously inside the transaction that sent the signal: if one raises,
the whole decision is rolled back.
"""
from django.dispatch import Signal

# Sent by ConstructionSite.review() right after a site becomes approved. Argument: site.
site_approved = Signal()

# Sent by sites.editing.edit_site() after an approved site's work fields are saved, before the change is recorded
# (phase 13). Arguments: site (with the new values), changed (set of field names). A receiver may refuse with a
# django ValidationError keyed by field: the edit is then rolled back and the company sees the message.
site_edited = Signal()
