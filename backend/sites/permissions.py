"""Who may do what in a company's API (phase 18): the owner everything; staff by role and, a foreman, only on the
sites assigned to them. Checked here on the server — the frontend only hides what a role cannot use."""
from rest_framework.permissions import BasePermission

from companies.models import Company

from .models import ConstructionSite

OWNER, FOREMAN, ACCOUNTANT = "owner", "foreman", "accountant"
EVERYONE = frozenset({OWNER, FOREMAN, ACCOUNTANT})
SITE_STAFF = frozenset({OWNER, FOREMAN})        # work on the site: floors, attendance, materials
OFFICE = frozenset({OWNER, ACCOUNTANT})         # money: payroll, budget, suppliers, orders, cost rates
OWNER_ONLY = frozenset({OWNER})

NOT_COMPANY = "Bu amal faqat qurilish kompaniyasi uchun."
ROLE_FORBIDDEN = "Bu amal sizning rolingiz uchun ruxsat etilmagan."
# a dict, so the frontend can tell it apart from other 403s by its code and open the password form
PASSWORD_CHANGE_REQUIRED = {"detail": "Avval vaqtinchalik parolni o'zgartiring.", "code": "password_change_required"}


def role_of(user) -> str | None:
    """owner / foreman / accountant, or None for anyone who is not an active company account."""
    if not (user and user.is_authenticated and user.is_active and user.role == user.Role.COMPANY):
        return None
    if hasattr(user, "company"):
        return OWNER
    member = getattr(user, "membership", None)
    return member.role if member else None


def company_of(user) -> Company:
    """The company `user` works for — the one place that answers it. Call only for a company account (role_of)."""
    return user.company if hasattr(user, "company") else user.membership.company


def sites_of(user):
    """The sites `user` may open: all of the company's, or only the assigned ones for a foreman. Every site lookup goes
    through this, so a site outside it is a plain 404 and its existence is not revealed."""
    sites = ConstructionSite.objects.filter(company=company_of(user))
    if role_of(user) == FOREMAN:
        sites = sites.filter(foremen__user=user)
    return sites


def allowed_roles(view, request) -> frozenset:
    if hasattr(view, "allowed_roles"):          # when it depends on more than the method (e.g. the order action)
        return view.allowed_roles(request)
    method = "GET" if request.method in ("HEAD", "OPTIONS") else request.method
    return getattr(view, "roles", {}).get(method, OWNER_ONLY)


class CompanyRole(BasePermission):
    """A company account whose role may use this method of the view. A view lists them per method in `roles`;
    anything not listed is the owner's only, so a new view stays closed to staff until someone decides otherwise."""

    message = ROLE_FORBIDDEN

    def has_permission(self, request, view):
        role = role_of(request.user)
        if role is None:
            self.message = NOT_COMPANY
            return False
        if role != OWNER and request.user.membership.must_change_password:
            self.message = PASSWORD_CHANGE_REQUIRED
            return False
        if role not in allowed_roles(view, request):
            self.message = ROLE_FORBIDDEN
            return False
        return True


class HasApprovedSite(CompanyRole):
    """The caller's role may use the view, and the site is their company's and approved by an admin."""

    message = "Bu ob'ekt hali tasdiqlanmagan yoki sizga tegishli emas."

    def has_object_permission(self, request, view, site: ConstructionSite):
        return site.company_id == company_of(request.user).id and site.status == ConstructionSite.Status.APPROVED
