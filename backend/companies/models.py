from django.conf import settings
from django.core.exceptions import ValidationError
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
    # Construction licence (8.3) — optional until its legal requirement is confirmed. Number and document come
    # together: a number the admin cannot check against a document proves nothing.
    license_number = models.CharField("litsenziya raqami", max_length=50, blank=True, default="")
    license_document = models.FileField(
        "litsenziya hujjati", upload_to=DocumentUploadPath("licenses"), validators=[validate_document], blank=True,
    )
    license_valid_until = models.DateField("litsenziya amal qilish muddati", null=True, blank=True)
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
            models.CheckConstraint(
                condition=(models.Q(license_number="", license_document="", license_valid_until__isnull=True)
                           | (~models.Q(license_number="") & ~models.Q(license_document=""))),
                name="company_license_complete",
                violation_error_message="Litsenziya raqami va hujjati birga bo'lishi kerak.",
            ),
            # "  " or " AL-1" would pass the rules above and defeat the unique number below
            models.CheckConstraint(condition=models.Q(license_number__regex=r"^(\S(.*\S)?)?$"),
                                   name="company_license_number_trimmed"),
            models.UniqueConstraint(
                fields=["license_number"], condition=~models.Q(license_number=""), name="company_license_unique",
                violation_error_message="Bu litsenziya raqami boshqa kompaniyada ro'yxatdan o'tgan.",
            ),
        ]

    def clean(self):
        super().clean()
        self.license_number = self.license_number.strip()
        has_number, has_document = bool(self.license_number), bool(self.license_document)
        errors = {}
        if has_number and not has_document:
            errors["license_document"] = "Litsenziya raqami bilan birga uning hujjati ham yuklansin."
        if has_document and not has_number:
            errors["license_number"] = "Litsenziya hujjati bilan birga uning raqami ham yozilsin."
        # The conditional UNIQUE constraint can only report a form-wide error; checking here puts it under the field.
        # The constraint stays as the guarantee against two simultaneous registrations.
        if has_number and Company.objects.filter(license_number=self.license_number).exclude(pk=self.pk).exists():
            errors["license_number"] = "Bu litsenziya raqami boshqa kompaniyada ro'yxatdan o'tgan."
        if self.license_valid_until and not has_number:
            errors["license_valid_until"] = "Amal qilish muddati faqat litsenziya bilan birga kiritiladi."
        if errors:
            raise ValidationError(errors)

    def __str__(self):
        return f"{self.name} ({self.tin})"
