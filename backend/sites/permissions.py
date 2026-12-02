"""Access to a construction site's project-management API (future phases)."""
from accounts.permissions import IsCompany

from .models import ConstructionSite


class HasApprovedSite(IsCompany):
    """Only the owning company, and only after an admin approved the site."""

    message = "Bu ob'ekt hali tasdiqlanmagan yoki sizga tegishli emas."

    def has_object_permission(self, request, view, site: ConstructionSite):
        return site.company_id == request.user.company.id and site.status == ConstructionSite.Status.APPROVED
