from django.contrib.auth.models import AbstractUser, UserManager
from django.db import models


class AccountManager(UserManager):
    """Superusers created with `createsuperuser` are platform admins."""

    def create_superuser(self, username, email=None, password=None, **extra_fields):
        extra_fields.setdefault("role", User.Role.ADMIN)
        return super().create_superuser(username, email, password, **extra_fields)


class User(AbstractUser):
    """Login account. Company details live in the `companies` app, not here."""

    class Role(models.TextChoices):
        ADMIN = "admin", "Admin"
        COMPANY = "company", "Qurilish kompaniyasi"

    role = models.CharField(max_length=20, choices=Role.choices, default=Role.COMPANY)

    objects = AccountManager()

    class Meta:
        constraints = [
            # Enforced in PostgreSQL too, so an invalid role cannot be saved even outside Django forms.
            models.CheckConstraint(condition=models.Q(role__in=["admin", "company"]), name="user_role_valid"),
        ]

    @property
    def is_platform_admin(self) -> bool:
        return self.role == self.Role.ADMIN

    def end_sessions(self):
        """Every refresh token of this account stops working at once (archive, password reset or change)."""
        from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken
        for token in OutstandingToken.objects.filter(user=self):
            BlacklistedToken.objects.get_or_create(token=token)
