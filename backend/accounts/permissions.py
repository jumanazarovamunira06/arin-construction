"""Role-based API permissions. They check `role`, not is_staff/is_superuser (those govern the Django admin panel)."""
from rest_framework.permissions import BasePermission


class IsPlatformAdmin(BasePermission):
    """Platform administrators who review company applications."""

    message = "Bu amal faqat platforma administratori uchun."

    def has_permission(self, request, view):
        user = request.user
        return bool(user and user.is_authenticated and user.is_active and user.role == user.Role.ADMIN)


class IsCompany(BasePermission):
    """Construction company accounts that have a company profile."""

    message = "Bu amal faqat qurilish kompaniyasi uchun."

    def has_permission(self, request, view):
        user = request.user
        return bool(
            user and user.is_authenticated and user.is_active
            and user.role == user.Role.COMPANY and hasattr(user, "company")
        )
