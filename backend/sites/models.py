import secrets
from decimal import Decimal

from django.conf import settings
from django.contrib.auth.validators import UnicodeUsernameValidator
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import IntegrityError, models, transaction
from django.db.models import F, Q
from django.utils import timezone

from companies.models import Company
from core.storage import DocumentUploadPath
from core.validators import validate_document, validate_project_document

from .signals import site_approved

# Uzbekistan's bounding box: a site outside it is a typo or a fake application.
LAT_MIN, LAT_MAX = Decimal("37.1"), Decimal("45.6")
LON_MIN, LON_MAX = Decimal("55.9"), Decimal("73.2")
FLOORS_MIN, FLOORS_MAX = 1, 200
MIN_REJECTION_REASON = 10
# What a company may change on its approved site (E2, phase 13); permit, cadastre, address and type were checked by
# the admin and stay as they are.
EDITABLE_FIELDS = ("name", "budget_usd", "deadline", "start_date", "floors", "total_area_m2")
MIN_CHANGE_REASON = 5


class SiteAlreadyReviewed(Exception):
    """An admin tried to decide on an application that already has a decision."""

    def __init__(self, status: str):
        super().__init__(status)
        self.status = status


class SiteNotRejected(Exception):
    """A company tried to resubmit an application that is not rejected (pending or approved): nothing to fix."""

    def __init__(self, status: str):
        super().__init__(status)
        self.status = status


class SiteNotApproved(Exception):
    """Only an approved site is edited (phase 13); a pending or rejected one is still an application."""

    def __init__(self, status: str):
        super().__init__(status)
        self.status = status


class ConstructionSite(models.Model):
    """A construction project submitted by a company; an admin approves or rejects it."""

    class SiteType(models.TextChoices):
        RESIDENTIAL = "residential", "Turar-joy"
        COMMERCIAL = "commercial", "Savdo"
        SOCIAL = "social", "Ijtimoiy"
        INDUSTRIAL = "industrial", "Sanoat"

    class Region(models.TextChoices):
        TASHKENT_CITY = "tashkent_city", "Toshkent shahri"
        TASHKENT = "tashkent", "Toshkent viloyati"
        ANDIJAN = "andijan", "Andijon"
        NAMANGAN = "namangan", "Namangan"
        FERGANA = "fergana", "Farg'ona"
        SAMARKAND = "samarkand", "Samarqand"
        JIZZAKH = "jizzakh", "Jizzax"
        SYRDARYA = "syrdarya", "Sirdaryo"
        BUKHARA = "bukhara", "Buxoro"
        NAVOI = "navoi", "Navoiy"
        KASHKADARYA = "kashkadarya", "Qashqadaryo"
        SURKHANDARYA = "surkhandarya", "Surxondaryo"
        KHOREZM = "khorezm", "Xorazm"
        KARAKALPAKSTAN = "karakalpakstan", "Qoraqalpog'iston"

    class Status(models.TextChoices):
        PENDING = "pending", "Tekshiruvda"
        APPROVED = "approved", "Tasdiqlangan"
        REJECTED = "rejected", "Rad etilgan"

    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name="sites")
    name = models.CharField(max_length=255)
    site_type = models.CharField(max_length=20, choices=SiteType.choices)

    region = models.CharField(max_length=20, choices=Region.choices)
    district = models.CharField(max_length=100)
    address = models.CharField(max_length=500)
    latitude = models.DecimalField(
        max_digits=9, decimal_places=6, validators=[MinValueValidator(LAT_MIN), MaxValueValidator(LAT_MAX)])
    longitude = models.DecimalField(
        max_digits=9, decimal_places=6, validators=[MinValueValidator(LON_MIN), MaxValueValidator(LON_MAX)])

    cadastral_number = models.CharField(max_length=50)
    cadastral_document = models.FileField(upload_to=DocumentUploadPath("cadastre"), validators=[validate_document])
    permit_number = models.CharField("ruxsatnoma raqami", max_length=50, unique=True)
    permit_date = models.DateField()
    permit_document = models.FileField(upload_to=DocumentUploadPath("permits"), validators=[validate_document])
    # Project drawings (8.4): optional, one PDF up to 50 MB, for the admin reviewer.
    project_document = models.FileField(
        "loyiha chizmalari", upload_to=DocumentUploadPath("projects"), validators=[validate_project_document],
        blank=True)

    floors = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(FLOORS_MIN), MaxValueValidator(FLOORS_MAX)])
    total_area_m2 = models.DecimalField(
        max_digits=12, decimal_places=2, validators=[MinValueValidator(Decimal("0.01"))])
    start_date = models.DateField()
    deadline = models.DateField()
    budget_usd = models.DecimalField(  # Decimal, not float: money must be exact
        max_digits=14, decimal_places=2, validators=[MinValueValidator(Decimal("0.01"))])

    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING, db_index=True)
    rejection_reason = models.TextField(blank=True)
    # PROTECT: an admin who made decisions cannot be deleted (deactivate instead), so the audit trail stays.
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="reviewed_sites")
    reviewed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "qurilish ob'ekti"
        verbose_name_plural = "qurilish ob'ektlari"
        ordering = ["-created_at"]
        constraints = [
            models.CheckConstraint(condition=Q(latitude__gte=LAT_MIN, latitude__lte=LAT_MAX), name="site_latitude_in_uz"),
            models.CheckConstraint(condition=Q(longitude__gte=LON_MIN, longitude__lte=LON_MAX), name="site_longitude_in_uz"),
            models.CheckConstraint(condition=Q(floors__gte=FLOORS_MIN, floors__lte=FLOORS_MAX), name="site_floors_range"),
            models.CheckConstraint(condition=Q(total_area_m2__gt=0), name="site_area_positive"),
            models.CheckConstraint(condition=Q(budget_usd__gt=0), name="site_budget_positive"),
            models.CheckConstraint(condition=Q(deadline__gt=F("start_date")), name="site_deadline_after_start"),
            models.CheckConstraint(condition=~Q(status="rejected") | ~Q(rejection_reason=""),
                                   name="site_rejection_has_reason"),
            models.CheckConstraint(condition=Q(status__in=["pending", "approved", "rejected"]), name="site_status_valid"),
            models.CheckConstraint(condition=Q(site_type__in=["residential", "commercial", "social", "industrial"]),
                                   name="site_type_valid"),
            models.CheckConstraint(
                condition=(Q(status="pending", reviewed_by__isnull=True, reviewed_at__isnull=True)
                           | Q(status__in=["approved", "rejected"], reviewed_by__isnull=False, reviewed_at__isnull=False)),
                name="site_review_matches_status",
            ),
            models.CheckConstraint(condition=Q(region__in=[
                "tashkent_city", "tashkent", "andijan", "namangan", "fergana", "samarkand", "jizzakh",
                "syrdarya", "bukhara", "navoi", "kashkadarya", "surkhandarya", "khorezm", "karakalpakstan",
            ]), name="site_region_valid"),
        ]

    def clean(self):
        errors = {}
        if self.start_date and self.deadline and self.deadline <= self.start_date:
            errors["deadline"] = "Tugash muddati boshlanish sanasidan keyin bo'lishi kerak."
        # localdate(), not date.today(): the date in settings.TIME_ZONE, not in the server's OS zone
        if self.permit_date and self.permit_date > timezone.localdate():
            errors["permit_date"] = "Ruxsatnoma sanasi kelajakda bo'lishi mumkin emas."
        if self.status == self.Status.REJECTED and not self.rejection_reason.strip():
            errors["rejection_reason"] = "Rad etish sababini yozing."
        if errors:
            raise ValidationError(errors)

    @classmethod
    def review(cls, site_id: int, admin, approve: bool, reason: str = "") -> "ConstructionSite":
        """Record an admin decision. Only pending -> approved / rejected is allowed.

        The row is locked (SELECT ... FOR UPDATE) so two admins deciding at the same moment
        cannot both succeed: the second one waits, then sees the first decision.
        """
        with transaction.atomic():
            site = cls.objects.select_for_update().get(pk=site_id)
            if site.status != cls.Status.PENDING:
                raise SiteAlreadyReviewed(site.status)
            site.status = cls.Status.APPROVED if approve else cls.Status.REJECTED
            site.rejection_reason = "" if approve else reason.strip()
            site.reviewed_by = admin
            site.reviewed_at = timezone.now()
            # Stored files were checked on upload; validating them again would open them and leave the handles open.
            site.full_clean(exclude=["cadastral_document", "permit_document", "project_document"])
            site.save(update_fields=["status", "rejection_reason", "reviewed_by", "reviewed_at"])
            # the site keeps only the latest decision (a resubmission clears it); the history keeps them all (R2)
            SiteReview.objects.create(site=site, decision=site.status, reason=site.rejection_reason,
                                      reviewed_by=admin, reviewed_at=site.reviewed_at)
            if approve:
                site_approved.send(sender=cls, site=site)   # e.g. management creates the floors
        return site

    def __str__(self):
        return f"{self.name} — {self.get_status_display()}"


class SiteReview(models.Model):
    """One admin decision on an application, kept for good (R2): the reviewer of a resubmitted application sees
    why it was rejected before, and so does the company. Written only by ConstructionSite.review()."""

    class Decision(models.TextChoices):
        APPROVED = "approved", "Tasdiqlandi"
        REJECTED = "rejected", "Rad etildi"

    site = models.ForeignKey(ConstructionSite, on_delete=models.CASCADE, related_name="reviews")
    decision = models.CharField(max_length=10, choices=Decision.choices)
    reason = models.TextField(blank=True)
    # PROTECT, as ConstructionSite.reviewed_by: an admin with decisions on record is deactivated, not deleted
    reviewed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="site_reviews")
    reviewed_at = models.DateTimeField()

    class Meta:
        verbose_name = "tekshiruv qarori"
        verbose_name_plural = "tekshiruv tarixi"
        ordering = ["reviewed_at", "id"]
        constraints = [
            models.CheckConstraint(condition=Q(decision__in=["approved", "rejected"]), name="review_decision_valid"),
            # a rejection says why; an approval has nothing to explain
            models.CheckConstraint(condition=(Q(decision="rejected") & ~Q(reason="")) | Q(decision="approved", reason=""),
                                   name="review_reason_matches_decision"),
            # approval is final: an approved application is never reviewed again
            models.UniqueConstraint(fields=["site"], condition=Q(decision="approved"), name="review_one_approval"),
        ]

    def __str__(self):
        return f"{self.site.name} — {self.get_decision_display()} ({self.reviewed_at:%d.%m.%Y})"


class SiteChange(models.Model):
    """One saved edit of an approved site (E1): what changed, from what to what, why, by whom and when. The change
    takes effect at once; this is the record the company and the admin look back at."""

    site = models.ForeignKey(ConstructionSite, on_delete=models.CASCADE, related_name="changes")
    # {"budget_usd": ["4500000.00", "5000000.00"], ...}: field -> [old, new], as the API shows them (JSON-safe)
    changes = models.JSONField()
    reason = models.TextField()
    # PROTECT: whoever changed a site stays on record (deactivate the account instead of deleting it)
    changed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="site_changes")
    changed_at = models.DateTimeField(default=timezone.now)

    class Meta:
        verbose_name = "ob'ekt o'zgarishi"
        verbose_name_plural = "ob'ekt o'zgarishlari tarixi"
        ordering = ["changed_at", "id"]
        constraints = [
            models.CheckConstraint(condition=~Q(changes={}), name="site_change_not_empty"),
            models.CheckConstraint(condition=Q(reason__regex=r"\S"), name="site_change_has_reason"),
        ]

    def clean(self):
        errors = {}
        if not isinstance(self.changes, dict):      # an empty {} is already refused by the field itself (blank)
            errors["changes"] = "O'zgarishlar {maydon: [eski, yangi]} ko'rinishida bo'lishi kerak."
        else:
            for field, pair in self.changes.items():
                if field not in EDITABLE_FIELDS:
                    errors["changes"] = f"\"{field}\" maydonini o'zgartirib bo'lmaydi."
                elif not isinstance(pair, list) or len(pair) != 2:
                    errors["changes"] = f"\"{field}\": [eski, yangi] ko'rinishida bo'lishi kerak."
                elif pair[0] == pair[1]:
                    errors["changes"] = f"\"{field}\": eski va yangi qiymat bir xil."
        if len((self.reason or "").strip()) < MIN_CHANGE_REASON:
            errors["reason"] = f"Sabab kamida {MIN_CHANGE_REASON} ta belgidan iborat bo'lsin."
        if errors:
            raise ValidationError(errors)

    def __str__(self):
        return f"{self.site.name} — {', '.join(self.changes)} ({self.changed_at:%d.%m.%Y})"



class CompanyMember(models.Model):
    """A staff account of a company (phase 18). The owner is `Company.user`, not a member: one owner per company is
    then guaranteed by that OneToOne, and nothing about existing companies had to be copied."""

    class Role(models.TextChoices):
        FOREMAN = "foreman", "Prorab"
        ACCOUNTANT = "accountant", "Hisobchi"

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="membership")
    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name="members")
    full_name = models.CharField("F.I.Sh.", max_length=150)
    role = models.CharField(max_length=20, choices=Role.choices)
    # A foreman works only on these sites; an accountant sees every site of the company and has none here.
    sites = models.ManyToManyField(ConstructionSite, blank=True, related_name="foremen")
    # Set while the owner-given temporary password is still in use (18.5).
    must_change_password = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "kompaniya xodimi"
        verbose_name_plural = "kompaniya xodimlari"
        ordering = ["created_at", "id"]
        constraints = [
            models.CheckConstraint(condition=Q(role__in=["foreman", "accountant"]), name="company_member_role_valid"),
            models.CheckConstraint(condition=Q(full_name__regex=r"\S"), name="company_member_has_name"),
        ]

    def __str__(self):
        return f"{self.user.username} — {self.get_role_display()} ({self.company.name})"


# --- the company's team (18.4): only the owner calls these (views check it) ---------------------------------------

TEMP_PASSWORD_BYTES = 9            # secrets.token_urlsafe(9) -> 12 characters
FULL_NAME_MAX = 150
DUPLICATE_USERNAME = "Bu login band — boshqasini tanlang."
CHOOSE_SITES = "Ob'ektlarni ro'yxatdan tanlang."


def _temporary_password() -> str:
    """Made by the server, not typed by the owner, so it is never a weak one; shown once, changed at first login."""
    return secrets.token_urlsafe(TEMP_PASSWORD_BYTES)


def _member_text(data, errors) -> dict:
    values = {}
    for field in ("username", "full_name", "role"):
        if field in data:
            if isinstance(data[field], str):
                values[field] = data[field].strip()
            else:
                errors[field] = ["Matn ko'rinishida yozing."]
    if "full_name" in values:
        name = values["full_name"]
        if not name:
            errors["full_name"] = ["F.I.Sh. ni yozing."]
        elif len(name) > FULL_NAME_MAX:
            errors["full_name"] = [f"F.I.Sh. {FULL_NAME_MAX} belgidan oshmasin."]
        elif "<" in name or ">" in name:
            errors["full_name"] = ["F.I.Sh. da < va > belgilari bo'lmasin."]
    if "role" in values and values["role"] not in CompanyMember.Role.values:
        errors["role"] = ["Rolni tanlang: prorab yoki hisobchi."]
    return values


def _member_sites(company, role, raw, errors) -> list:
    """A foreman: one or more approved sites of this company. An accountant: none (they see every site)."""
    if role == CompanyMember.Role.ACCOUNTANT:
        if raw:
            errors["sites"] = ["Hisobchi barcha ob'ektlarni ko'radi — ob'ekt tanlanmaydi."]
        return []
    if not isinstance(raw, list) or not all(isinstance(i, int) and not isinstance(i, bool) for i in raw):
        errors["sites"] = [CHOOSE_SITES]
        return []
    if not raw:
        errors["sites"] = ["Prorabga kamida bitta ob'ekt biriktiring."]
        return []
    sites = list(company.sites.filter(pk__in=raw, status=ConstructionSite.Status.APPROVED))
    if len(sites) != len(set(raw)):            # another company's id gets the same answer as a wrong one
        errors["sites"] = [CHOOSE_SITES]
    return sites


def add_member(company, data) -> tuple["CompanyMember", str]:
    """data: {"username", "full_name", "role", "sites": [ids]}. Returns the member and its temporary password.
    All field errors are returned at once."""
    from django.contrib.auth import get_user_model   # not at the top: models load before the user model is ready
    User = get_user_model()
    if not isinstance(data, dict):
        raise ValidationError({"member": ["Ma'lumot obyekt ko'rinishida yuborilsin."]})
    errors = {}
    values = _member_text(data, errors)
    for field, message in (("username", "Login yozing."), ("full_name", "F.I.Sh. ni yozing."),
                           ("role", "Rolni tanlang: prorab yoki hisobchi.")):
        if not values.get(field) and field not in errors:
            errors[field] = [message]
    username = values.get("username", "")
    if username and "username" not in errors:
        try:
            UnicodeUsernameValidator()(username)
            if len(username) > 150:
                raise ValidationError("long")
        except ValidationError:
            errors["username"] = ["Login faqat harf, raqam va @ . + - _ belgilaridan iborat bo'lsin (150 gacha)."]
        else:
            if User.objects.filter(username__iexact=username).exists():
                errors["username"] = [DUPLICATE_USERNAME]
    sites = _member_sites(company, values.get("role"), data.get("sites", []), errors) if "role" not in errors else []
    if errors:
        raise ValidationError(errors)
    password = _temporary_password()
    try:
        with transaction.atomic():
            user = User.objects.create_user(username=username, password=password)
            member = CompanyMember.objects.create(user=user, company=company, full_name=values["full_name"],
                                                  role=values["role"])
            member.sites.set(sites)
    except IntegrityError:                     # the same login taken a moment ago by someone else
        raise ValidationError({"username": [DUPLICATE_USERNAME]})
    return member, password


def edit_member(company, member_id: int, data) -> "CompanyMember":
    """Only the fields sent change. A member of another company raises CompanyMember.DoesNotExist (404).
    Becoming an accountant drops the sites; becoming a foreman needs them."""
    if not isinstance(data, dict):
        raise ValidationError({"member": ["Ma'lumot obyekt ko'rinishida yuborilsin."]})
    errors = {}
    values = _member_text({k: v for k, v in data.items() if k in ("full_name", "role")}, errors)
    with transaction.atomic():
        member = CompanyMember.objects.select_for_update().get(pk=member_id, company=company)
        role = values.get("role", member.role)
        sites = None
        if "role" not in errors and ("sites" in data or role != member.role):
            kept = [] if role == CompanyMember.Role.ACCOUNTANT else list(member.sites.values_list("pk", flat=True))
            raw = data.get("sites", kept)
            sites = _member_sites(company, role, raw, errors)
        if errors:
            raise ValidationError(errors)
        member.full_name = values.get("full_name", member.full_name)
        member.role = role
        member.save(update_fields=["full_name", "role"])
        if sites is not None:
            member.sites.set(sites)
    return member


def set_member_active(company, member_id: int, active: bool) -> "CompanyMember":
    """Archive (False): the account is locked out at once, its history stays. Restore (True): it can log in again."""
    member = CompanyMember.objects.select_related("user").get(pk=member_id, company=company)
    member.user.is_active = active
    member.user.save(update_fields=["is_active"])
    if not active:
        member.user.end_sessions()
    return member


def reset_member_password(company, member_id: int) -> tuple["CompanyMember", str]:
    """A forgotten password: a new temporary one, to be changed at the next login; open sessions end."""
    member = CompanyMember.objects.select_related("user").get(pk=member_id, company=company)
    password = _temporary_password()
    with transaction.atomic():
        member.user.set_password(password)
        member.user.save(update_fields=["password"])
        member.must_change_password = True
        member.save(update_fields=["must_change_password"])
    member.user.end_sessions()
    return member, password
