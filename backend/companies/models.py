from django.conf import settings
from django.core.validators import RegexValidator
from django.db import models

from core.storage import DocumentUploadPath
from core.validators import validate_document

TIN_PATTERN = r"^\d{9}$"
PHONE_PATTERN = r"^\+998\d{9}$"


class Company(models.Model):
    """A construction company. Its login account is `user`; the company data lives here."""

    class LegalForm(models.TextChoices):
        LLC = "llc", "MChJ"
        JSC = "jsc", "AJ"
        PE = "pe", "XK"
        SOLE = "sole", "YaTT"

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="company")
    name = models.CharField(max_length=255)
    legal_form = models.CharField(max_length=10, choices=LegalForm.choices)
    tin = models.CharField(
        "STIR", max_length=9, unique=True,
        validators=[RegexValidator(TIN_PATTERN, "STIR 9 ta raqamdan iborat bo'lishi kerak.")],
    )
    legal_address = models.CharField(max_length=500)
    director_full_name = models.CharField(max_length=255)
    phone = models.CharField(
        max_length=13,
        validators=[RegexValidator(PHONE_PATTERN, "Telefon +998XXXXXXXXX formatida bo'lishi kerak.")],
    )
    email = models.EmailField()
    registration_certificate = models.FileField(
        upload_to=DocumentUploadPath("certificates"), validators=[validate_document],
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "kompaniya"
        verbose_name_plural = "kompaniyalar"
        # Same rules again inside PostgreSQL, so data written outside Django forms is checked too.
        constraints = [
            models.CheckConstraint(condition=models.Q(tin__regex=TIN_PATTERN), name="company_tin_9_digits"),
            models.CheckConstraint(condition=models.Q(phone__regex=PHONE_PATTERN), name="company_phone_uz_format"),
            models.CheckConstraint(condition=models.Q(legal_form__in=["llc", "jsc", "pe", "sole"]),
                                   name="company_legal_form_valid"),
        ]

    def __str__(self):
        return f"{self.name} ({self.tin})"
