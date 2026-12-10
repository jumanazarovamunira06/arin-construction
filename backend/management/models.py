"""Managing an approved site: floors (4D colours: grey / yellow / green / red), workers, daily attendance, materials,
the cost rates for the delay estimate, the site's BIM (IFC) model."""
import calendar
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation

from django.conf import settings
from django.core.exceptions import NON_FIELD_ERRORS, ValidationError
from django.core.files.base import ContentFile
from django.core.validators import MaxValueValidator, MinValueValidator, RegexValidator
from django.db import IntegrityError, models, transaction
from django.db.models import F, Min, Q, Sum
from django.db.models.functions import Coalesce, Lower
from django.utils import timezone

from companies.models import PHONE_PATTERN, Company
from core.storage import DocumentUploadPath
from core.validators import IFC_SCHEMAS, validate_document, validate_ifc
from sites.models import FLOORS_MAX, FLOORS_MIN, ConstructionSite

from . import budget
from .ifc import IfcError, read_ifc
from .payroll import Day, WorkerPay, site_shares, worker_pay

MIN_STOP_REASON = 5
MAX_STOP_REASON = 1000
ACCEPT_NEEDS_FULL_PROGRESS = "Qavatni qabul qilish uchun bajarilish 100% bo'lishi kerak."


class FloorStateError(Exception):
    """The action is not allowed in the floor's current status (the API answers 409)."""


class Floor(models.Model):
    class Status(models.TextChoices):
        PLAN = "plan", "Reja"                  # grey: work has not started
        ACTIVE = "active", "Jarayonda"         # yellow
        DONE = "done", "Qabul qilingan"        # green: accepted, final
        STOPPED = "stopped", "To'xtatilgan"    # red: a stop factor, blocks the floor above

    # related_name is not "floors": ConstructionSite.floors already holds the number of floors.
    site = models.ForeignKey(ConstructionSite, on_delete=models.CASCADE, related_name="floor_set")
    number = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(FLOORS_MIN), MaxValueValidator(FLOORS_MAX)])
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PLAN)
    progress = models.PositiveSmallIntegerField(  # whole percent: finer precision is not measurable on site
        default=0, validators=[MaxValueValidator(100)])
    stop_reason = models.TextField(blank=True)
    started_at = models.DateTimeField(null=True, blank=True)   # kept for the schedule forecast (7B)
    accepted_at = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "qavat"
        verbose_name_plural = "qavatlar"
        ordering = ["site", "number"]
        constraints = [
            models.UniqueConstraint(fields=["site", "number"], name="floor_unique_number_per_site"),
            models.CheckConstraint(condition=Q(number__gte=FLOORS_MIN, number__lte=FLOORS_MAX), name="floor_number_range"),
            models.CheckConstraint(condition=Q(progress__lte=100), name="floor_progress_max_100"),
            models.CheckConstraint(condition=Q(status__in=["plan", "active", "done", "stopped"]), name="floor_status_valid"),
            # Each status has a fixed shape, so a half-updated row cannot exist even if code has a bug.
            models.CheckConstraint(
                condition=(Q(status="plan", progress=0, started_at__isnull=True)
                           | (Q(status__in=["active", "stopped", "done"]) & Q(started_at__isnull=False))),
                name="floor_started_matches_status",
            ),
            models.CheckConstraint(
                condition=(Q(status="done", progress=100, accepted_at__isnull=False)
                           | (~Q(status="done") & Q(accepted_at__isnull=True))),
                name="floor_accepted_matches_status",
            ),
            models.CheckConstraint(
                condition=(Q(status="stopped") & ~Q(stop_reason="")) | (~Q(status="stopped") & Q(stop_reason="")),
                name="floor_stop_reason_matches_status",
            ),
        ]

    def __str__(self):
        return f"{self.site.name} — {self.number}-qavat"

    def clean(self):
        if self.status == self.Status.STOPPED and not self.stop_reason.strip():
            raise ValidationError({"stop_reason": "To'xtatish sababini yozing."})

    @classmethod
    def create_plan(cls, site) -> list["Floor"]:
        """One "plan" floor per storey (1..site.floors). Floors that already exist are kept as they are."""
        existing = set(cls.objects.filter(site=site).values_list("number", flat=True))
        return cls.objects.bulk_create(
            [cls(site=site, number=n) for n in range(1, site.floors + 1) if n not in existing])

    @classmethod
    def follow_site_edit(cls, site, changed: set) -> None:
        """Keep the floors in step with an edited site (13.4, E3): more floors -> new "plan" floors on top; fewer ->
        only if the floors that go were never started (work history is never lost). The start date moves only
        while no floor has started. ValidationError otherwise; the caller rolls the whole edit back."""
        if not changed & {"floors", "start_date"}:
            return
        # locked: no floor can start between this check and the commit
        floors = list(cls.objects.select_for_update().filter(site=site))
        if "start_date" in changed and any(f.status != cls.Status.PLAN for f in floors):
            raise ValidationError({"start_date": "Qurilish boshlangan (kamida bitta qavatda ish bor): "
                                                 "boshlanish sanasini o'zgartirib bo'lmaydi."})
        if "floors" in changed:
            going = [f for f in floors if f.number > site.floors]
            started = [f.number for f in going if f.status != cls.Status.PLAN]
            if started:
                top = max(started)
                raise ValidationError({"floors": f"{top}-qavatda ish boshlangan: qavatlar sonini {top} tadan "
                                                 "kam qilib bo'lmaydi."})
            cls.objects.filter(pk__in=[f.pk for f in going]).delete()
            cls.create_plan(site)

    # --- status changes --------------------------------------------------------------
    # Every change locks the floor row (SELECT ... FOR UPDATE), checks the rule on the fresh row
    # and saves inside one transaction, so two simultaneous requests cannot both pass a check.
    #
    #   plan ──start──> active ──accept──> done (final)
    #                    │  ^
    #                  stop resume
    #                    v  │
    #                  stopped

    def actions(self, below_done: bool) -> list[str]:
        """What the company may do with this floor now — mirrors the rules below, for showing buttons."""
        if self.status == self.Status.PLAN:
            return ["start"] if self.number == 1 or below_done else []
        if self.status == self.Status.ACTIVE:
            return ["progress", "accept", "stop"] if self.progress == 100 else ["progress", "stop"]
        if self.status == self.Status.STOPPED:
            return ["resume"]
        return []

    @classmethod
    def _change(cls, site_id: int, number: int, allowed: set, refusal: str, apply) -> "Floor":
        with transaction.atomic():
            floor = cls.objects.select_for_update().get(site_id=site_id, number=number)
            if floor.status not in allowed:
                raise FloorStateError(
                    f"{number}-qavat hozir «{floor.get_status_display()}» holatida: {refusal}")
            fields = apply(floor)
            floor.save(update_fields=[*fields, "updated_at"])
        return floor

    @classmethod
    def start(cls, site_id: int, number: int) -> "Floor":
        def apply(floor):
            # No lock needed on the floor below: "done" is final, so once seen it cannot change.
            if number > 1 and not cls.objects.filter(site_id=site_id, number=number - 1, status=cls.Status.DONE).exists():
                raise FloorStateError(f"Avval {number - 1}-qavat qabul qilinishi kerak.")
            floor.status, floor.started_at = cls.Status.ACTIVE, timezone.now()
            return ["status", "started_at"]
        return cls._change(site_id, number, {cls.Status.PLAN}, "faqat rejadagi qavatni boshlash mumkin.", apply)

    @classmethod
    def set_progress(cls, site_id: int, number: int, progress: int) -> "Floor":
        # bool is a subclass of int in Python: True must not become 1 %.
        if isinstance(progress, bool) or not isinstance(progress, int) or not 0 <= progress <= 100:
            raise ValidationError({"progress": "Foiz 0 dan 100 gacha butun son bo'lsin."})

        def apply(floor):
            floor.progress = progress
            return ["progress"]
        return cls._change(site_id, number, {cls.Status.ACTIVE},
                           "foizni faqat jarayondagi qavatda o'zgartirish mumkin.", apply)

    @classmethod
    def accept(cls, site_id: int, number: int) -> "Floor":
        def apply(floor):
            # checked under the row lock: a progress lowered at the same moment cannot slip through
            if floor.progress < 100:
                raise ValidationError({"progress": ACCEPT_NEEDS_FULL_PROGRESS})
            floor.status, floor.progress, floor.accepted_at = cls.Status.DONE, 100, timezone.now()
            return ["status", "progress", "accepted_at"]
        return cls._change(site_id, number, {cls.Status.ACTIVE},
                           "faqat jarayondagi qavatni qabul qilish mumkin.", apply)

    @classmethod
    def stop(cls, site_id: int, number: int, reason: str) -> "Floor":
        reason = reason.strip() if isinstance(reason, str) else ""   # a number or null from JSON is "no reason"
        if not MIN_STOP_REASON <= len(reason) <= MAX_STOP_REASON:
            raise ValidationError({"reason": f"To'xtatish sababini yozing ({MIN_STOP_REASON}–{MAX_STOP_REASON} belgi)."})

        def apply(floor):
            floor.status, floor.stop_reason = cls.Status.STOPPED, reason
            return ["status", "stop_reason"]
        return cls._change(site_id, number, {cls.Status.ACTIVE},
                           "faqat jarayondagi qavatni to'xtatish mumkin.", apply)

    @classmethod
    def resume(cls, site_id: int, number: int) -> "Floor":
        def apply(floor):
            floor.status, floor.stop_reason = cls.Status.ACTIVE, ""
            return ["status", "stop_reason"]
        return cls._change(site_id, number, {cls.Status.STOPPED},
                           "faqat to'xtatilgan qavatni davom ettirish mumkin.", apply)


# --- workers and attendance (7C) ----------------------------------------------------

HOURS_MIN_PRESENT, HOURS_MAX = Decimal("0.5"), Decimal("24")


class Worker(models.Model):
    """A person on the company's roster. Belongs to the company, not to one site, so it can move between sites.

    Only what the work needs is stored (no passport / PINFL): personal data is kept to a minimum.
    Never deleted, only archived (is_active=False), so the attendance history stays.
    """

    class Trade(models.TextChoices):
        CONCRETE = "concrete", "Betonchi"
        REBAR = "rebar", "Armaturachi"
        WELDER = "welder", "Payvandchi"
        CRANE = "crane_operator", "Kran operatori"
        ELECTRIC = "electrician", "Elektrik"
        MASON = "mason", "G'isht teruvchi"
        HELPER = "helper", "Yordamchi ishchi"
        OTHER = "other", "Boshqa"

    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name="workers")
    full_name = models.CharField("F.I.Sh.", max_length=150)
    trade = models.CharField(max_length=20, choices=Trade.choices)
    phone = models.CharField(max_length=13, blank=True, validators=[
        RegexValidator(PHONE_PATTERN, "Telefon +998XXXXXXXXX formatida bo'lishi kerak.")])
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "ishchi"
        verbose_name_plural = "ishchilar"
        ordering = ["full_name", "id"]
        constraints = [
            models.CheckConstraint(condition=Q(full_name__regex=r"\S"), name="worker_name_not_blank"),   # not only spaces
            models.CheckConstraint(condition=Q(trade__in=[
                "concrete", "rebar", "welder", "crane_operator", "electrician", "mason", "helper", "other",
            ]), name="worker_trade_valid"),
            models.CheckConstraint(condition=Q(phone="") | Q(phone__regex=PHONE_PATTERN), name="worker_phone_uz_format"),
        ]

    def __str__(self):
        return self.full_name

    def clean(self):
        name = " ".join(self.full_name.split())   # "  Ali   Valiyev " -> "Ali Valiyev"
        # Only spaces: an empty value already got the field's own "required" error — one message is enough.
        if self.full_name and not name:
            raise ValidationError({"full_name": "F.I.Sh. ni yozing."})
        # a name never needs them, and markup in a name is only ever an attack (the pages escape it anyway)
        if "<" in name or ">" in name:
            raise ValidationError({"full_name": "F.I.Sh. da < va > belgilari bo'lmasin."})
        self.full_name = name


class Attendance(models.Model):
    """One worker, one day, one site. "present" needs 0.5-24 hours; any other status has 0 hours."""

    class Status(models.TextChoices):
        PRESENT = "present", "Keldi"
        ABSENT = "absent", "Kelmadi"
        SICK = "sick", "Kasal"
        LEAVE = "leave", "Ta'tilda"

    # RESTRICT, not PROTECT: deleting a worker who has history is refused (archive instead), but removing
    # the whole company account still works, because its attendance is deleted with its sites anyway.
    worker = models.ForeignKey(Worker, on_delete=models.RESTRICT, related_name="attendance")
    site = models.ForeignKey(ConstructionSite, on_delete=models.CASCADE, related_name="attendance")
    date = models.DateField()
    status = models.CharField(max_length=10, choices=Status.choices)
    hours = models.DecimalField(max_digits=3, decimal_places=1, default=Decimal("0"))
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "davomat"
        verbose_name_plural = "davomat"
        ordering = ["-date", "worker__full_name"]
        constraints = [
            # also means: one site per worker per day — nobody works 8 h on two sites at once
            models.UniqueConstraint(fields=["worker", "date"], name="attendance_one_per_worker_per_day"),
            models.CheckConstraint(condition=Q(status__in=["present", "absent", "sick", "leave"]),
                                   name="attendance_status_valid"),
            models.CheckConstraint(
                condition=(Q(status="present", hours__gte=HOURS_MIN_PRESENT, hours__lte=HOURS_MAX)
                           | (~Q(status="present") & Q(hours=0))),
                name="attendance_hours_match_status",
            ),
        ]
        # Not expressible as CHECK (other tables / the clock), enforced in code (7C.2):
        # the worker belongs to the site's company, the worker is active, the date is not in the future.

    def __str__(self):
        return f"{self.worker} — {self.date} — {self.get_status_display()}"

    def clean(self):
        errors = {}
        if self.status == self.Status.PRESENT:
            if self.hours is None or not HOURS_MIN_PRESENT <= self.hours <= HOURS_MAX:
                errors["hours"] = "Kelgan ishchi uchun soat 0,5 dan 24 gacha bo'lsin."
            elif (self.hours * 2) % 1:
                errors["hours"] = "Soat yarim soat aniqligida bo'lsin (masalan 7,5)."
        elif self.hours:
            errors["hours"] = "Kelmagan ishchi uchun soat 0 bo'lishi kerak."
        if self.date and self.date > timezone.localdate():
            errors["date"] = "Kelajakdagi kun uchun davomat yozib bo'lmaydi."
        elif self.date and self.site_id and self.date < self.site.start_date:
            errors["date"] = before_start(self.site)
        if errors:
            raise ValidationError(errors)


def before_start(site) -> str:
    return f"Ob'ekt {site.start_date:%d.%m.%Y} da boshlangan: undan oldingi kun uchun davomat yozib bo'lmaydi."


# --- workforce rules (7C.2) ------------------------------------------------------------
# Same pattern as the floors: the API (7C.3) only calls these; it holds no rules itself.

WORKER_FIELDS = ("full_name", "trade", "phone")
DAY_LIMIT, WEEK_LIMIT = Decimal("8"), Decimal("40")    # normal working day / week (Labour Code)


def _worker_details(data) -> dict:
    """Only the editable fields; a non-text value (number, list, null from JSON) is a clean 400, not a 500."""
    if not isinstance(data, dict):
        raise ValidationError({"rows": ["Ma'lumot obyekt ko'rinishida yuborilsin."]})
    details, errors = {}, {}
    for field in WORKER_FIELDS:
        if field in data:
            if isinstance(data[field], str):
                details[field] = data[field].strip()
            else:
                errors[field] = "Matn ko'rinishida yozing."
    if errors:
        raise ValidationError(errors)
    return details


def _save_worker(worker: Worker, details: dict) -> Worker:
    for field, value in details.items():
        setattr(worker, field, value)
    worker.full_clean()
    worker.save()
    return worker


def add_worker(company, data) -> Worker:
    return _save_worker(Worker(company=company), _worker_details(data))


def edit_worker(company, worker_id: int, data) -> Worker:
    """Another company's worker raises Worker.DoesNotExist (404): its existence is not revealed."""
    details = _worker_details(data)
    with transaction.atomic():
        worker = Worker.objects.select_for_update().get(pk=worker_id, company=company)
        return _save_worker(worker, details)


def set_worker_active(company, worker_id: int, active: bool) -> Worker:
    """Archive (False) or bring back (True). Attendance history is kept either way."""
    with transaction.atomic():
        worker = Worker.objects.select_for_update().get(pk=worker_id, company=company)
        worker.is_active = active
        worker.save(update_fields=["is_active"])
    return worker


def _is_id(value) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _to_decimal(value) -> Decimal | None:
    """8, 7.5 or "7.5" -> Decimal; anything else (text, true, null, NaN) -> None. str() keeps 7.5 exact."""
    if isinstance(value, bool) or not isinstance(value, (int, float, str)):
        return None
    try:
        hours = Decimal(str(value).strip())
    except InvalidOperation:
        return None
    return hours if hours.is_finite() else None


def save_day(site, day, rows) -> list[Attendance]:
    """Save the whole attendance sheet of one site for one day.

    rows: [{"worker": id, "status": "present", "hours": 8}, ...]. The list IS the sheet: a worker who was
    marked on this site that day but is missing from the list loses the mark (so a mistake can be undone).
    All or nothing: if any row is wrong, nothing is written and every error is returned, keyed by worker id
    ("rows" for errors that belong to no single worker).
    """
    errors: dict[str, list[str]] = {}

    def fail(key, message):
        errors.setdefault(str(key), []).append(message)

    if site.status != ConstructionSite.Status.APPROVED:
        raise ValidationError({"site": "Davomat faqat tasdiqlangan ob'ekt uchun yuritiladi."})
    if day > timezone.localdate():
        raise ValidationError({"date": "Kelajakdagi kun uchun davomat yozib bo'lmaydi."})
    if day < site.start_date:
        raise ValidationError({"date": before_start(site)})
    if not isinstance(rows, list) or not all(isinstance(r, dict) for r in rows):
        raise ValidationError({"rows": "Qatorlar ro'yxat ko'rinishida yuborilsin."})

    ids = []
    for index, row in enumerate(rows, start=1):
        worker_id = row.get("worker")
        if not _is_id(worker_id):
            fail("rows", f"{index}-qator: ishchi ko'rsatilmagan.")
        elif worker_id in ids:
            fail(worker_id, "Ishchi ro'yxatda ikki marta bor.")
        else:
            ids.append(worker_id)
    if errors:
        raise ValidationError(errors)

    with transaction.atomic():
        # A closed month is final (P6). Locking its sheet also makes a parallel close_month wait for this save.
        sheet = PayrollMonth.objects.select_for_update().filter(company=site.company, month=month_start(day)).first()
        if sheet and sheet.is_closed:
            raise PayrollClosedError(_closed_message(sheet.month, "davomatni"))
        # Lock the workers (in id order, so two requests cannot deadlock): a parallel save on another site
        # waits here, then sees this day's row and is refused, instead of both passing the check.
        workers = {w.pk: w for w in Worker.objects.select_for_update().filter(
            pk__in=ids, company=site.company).order_by("pk")}
        taken = {a.worker_id: a for a in Attendance.objects.filter(worker_id__in=ids, date=day).select_related("site")}

        to_save = []
        for row in rows:
            worker_id = row["worker"]
            worker = workers.get(worker_id)
            if worker is None:                               # unknown, or another company's: same answer
                fail(worker_id, "Ishchi topilmadi.")
                continue
            existing = taken.get(worker_id)
            if existing and existing.site_id != site.pk:
                fail(worker_id, f"{worker.full_name} bu kuni boshqa ob'ektda belgilangan: {existing.site.name}.")
                continue
            if not worker.is_active and existing is None:   # an old mark of an archived worker may be kept
                fail(worker_id, f"{worker.full_name} arxivda: avval arxivdan qaytaring.")
                continue
            status, hours = row.get("status"), _to_decimal(row.get("hours", 0))
            if status not in Attendance.Status.values:
                fail(worker_id, "Holatni tanlang: keldi, kelmadi, kasal yoki ta'tilda.")
                continue
            if hours is None:
                fail(worker_id, "Soat son ko'rinishida yozilsin.")
                continue
            entry = existing or Attendance(worker=worker, site=site, date=day)
            entry.status, entry.hours = status, hours
            try:
                entry.full_clean(exclude=["worker", "site"], validate_unique=False, validate_constraints=False)
            except ValidationError as exc:
                for messages in exc.message_dict.values():
                    for message in messages:
                        fail(worker_id, message)
                continue
            to_save.append(entry)
        if errors:
            raise ValidationError(errors)

        Attendance.objects.filter(site=site, date=day).exclude(worker_id__in=ids).delete()
        for entry in to_save:
            entry.save()
    return to_save


def week_bounds(day) -> tuple:
    monday = day - timedelta(days=day.weekday())
    return monday, monday + timedelta(days=6)


def week_summary(site, day) -> list[dict]:
    """Hours of everyone marked on this site in the week (Mon-Sun) that contains `day`.

    The weekly total counts the worker's hours on all the company's sites, because the 40-hour limit is
    about the person, not the site. days: this site's hours by date.
    """
    monday, sunday = week_bounds(day)
    worker_ids = Attendance.objects.filter(site=site, date__range=(monday, sunday)).values("worker_id")
    rows = (Attendance.objects.filter(worker_id__in=worker_ids, date__range=(monday, sunday))
            .select_related("worker").order_by("worker__full_name", "worker_id", "date"))

    summary: dict[int, dict] = {}
    for row in rows:
        item = summary.setdefault(row.worker_id, {
            "worker": row.worker_id, "full_name": row.worker.full_name, "days": {},
            "other_sites_hours": Decimal("0"), "total_hours": Decimal("0"), "overtime_days": []})
        item["total_hours"] += row.hours
        if row.site_id == site.pk:
            item["days"][row.date] = row.hours
        else:
            item["other_sites_hours"] += row.hours
        if row.hours > DAY_LIMIT:
            item["overtime_days"].append(row.date)
    for item in summary.values():
        item["over_week_limit"] = item["total_hours"] > WEEK_LIMIT
    return list(summary.values())


# --- materials (7D) ------------------------------------------------------------------

class Supplier(models.Model):
    """A seller the company buys materials from. Belongs to the company, so every site can order from it.

    Never deleted, only archived (is_active=False): orders will point to it and their history must stay.
    """

    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name="suppliers")
    name = models.CharField("nomi", max_length=150)
    phone = models.CharField(max_length=13, blank=True, validators=[
        RegexValidator(PHONE_PATTERN, "Telefon +998XXXXXXXXX formatida bo'lishi kerak.")])
    note = models.CharField("izoh", max_length=500, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "yetkazib beruvchi"
        verbose_name_plural = "yetkazib beruvchilar"
        ordering = ["name", "id"]
        constraints = [
            models.CheckConstraint(condition=Q(name__regex=r"\S"), name="supplier_name_not_blank"),
            # "Sement Savdo" and "sement savdo" would split one seller's orders into two
            models.UniqueConstraint(Lower("name"), "company", name="supplier_unique_name_per_company",
                                    violation_error_message="Bu nomli yetkazib beruvchi bor."),
            models.CheckConstraint(condition=Q(phone="") | Q(phone__regex=PHONE_PATTERN),
                                   name="supplier_phone_uz_format"),
        ]

    def __str__(self):
        return self.name

    def clean(self):
        name = " ".join(self.name.split())
        if self.name and not name:
            raise ValidationError({"name": "Yetkazib beruvchi nomini yozing."})
        if "<" in name or ">" in name:
            raise ValidationError({"name": "Nomda < va > belgilari bo'lmasin."})
        self.name = name
        self.note = self.note.strip()


class Material(models.Model):
    """A material kept on one site (cement lies on a site, not in the company's head office).

    There is no stock field: the stock is always computed from the movements (received - used),
    so every change has a dated record and the number can never drift from its history.
    """

    class Unit(models.TextChoices):
        TON = "t", "t"
        KG = "kg", "kg"
        CUBIC_M = "m3", "m³"
        SQUARE_M = "m2", "m²"
        METRE = "m", "m"
        PIECE = "piece", "dona"
        THOUSAND = "thousand", "ming dona"
        LITRE = "litre", "litr"

    site = models.ForeignKey(ConstructionSite, on_delete=models.CASCADE, related_name="materials")
    name = models.CharField("nomi", max_length=100)
    unit = models.CharField("o'lchov birligi", max_length=10, choices=Unit.choices)
    # optional; per unit, for the delay-cost estimate (7E). Decimal: money must be exact.
    price_usd = models.DecimalField("narxi (USD, birlik uchun)", max_digits=12, decimal_places=2,
                                    null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "material"
        verbose_name_plural = "materiallar"
        ordering = ["name", "id"]
        constraints = [
            models.CheckConstraint(condition=Q(name__regex=r"\S"), name="material_name_not_blank"),
            # "Sement" and "sement" on one site would split one stock into two
            models.UniqueConstraint(Lower("name"), "site", name="material_unique_name_per_site",
                                    violation_error_message="Bu ob'ektda shu nomli material bor."),
            models.CheckConstraint(condition=Q(unit__in=["t", "kg", "m3", "m2", "m", "piece", "thousand", "litre"]),
                                   name="material_unit_valid"),
            models.CheckConstraint(condition=Q(price_usd__isnull=True) | Q(price_usd__gte=0),
                                   name="material_price_not_negative"),
        ]

    def __str__(self):
        return f"{self.name} ({self.get_unit_display()})"

    def clean(self):
        name = " ".join(self.name.split())
        if self.name and not name:
            raise ValidationError({"name": "Material nomini yozing."})
        self.name = name


class MaterialMovement(models.Model):
    """One dated entry in a material's book: so much arrived, or so much was used.

    CASCADE, not RESTRICT: a movement has no other path to the site, so RESTRICT would also block deleting
    the site or the whole company account. "A material with history is not deleted" is a rule in code (7D.2).
    Not expressible as CHECK (needs other rows), enforced in code (7D.2): the stock never goes below zero.
    """

    class Kind(models.TextChoices):
        RECEIPT = "receipt", "Keldi"
        USAGE = "usage", "Ishlatildi"

    material = models.ForeignKey(Material, on_delete=models.CASCADE, related_name="movements")
    kind = models.CharField(max_length=10, choices=Kind.choices)
    quantity = models.DecimalField("miqdor", max_digits=12, decimal_places=3)
    date = models.DateField("sana")
    note = models.CharField("izoh", max_length=300, blank=True)
    # receipts only: the unit price when it arrived (B2), so a later price change never rewrites past costs
    price_usd = models.DecimalField("kirim narxi (USD, birlik uchun)", max_digits=12, decimal_places=2,
                                    null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "material harakati"
        verbose_name_plural = "material harakatlari"
        ordering = ["-date", "-id"]
        constraints = [
            models.CheckConstraint(condition=Q(kind__in=["receipt", "usage"]), name="movement_kind_valid"),
            models.CheckConstraint(condition=Q(quantity__gt=0), name="movement_quantity_positive"),
            models.CheckConstraint(condition=Q(price_usd__isnull=True) | Q(kind="receipt", price_usd__gte=0),
                                   name="movement_price_receipt_only"),
        ]

    def __str__(self):
        return f"{self.material.name} — {self.date} — {self.get_kind_display()} {self.quantity}"

    def clean(self):
        errors = {}
        if self.quantity is not None and self.quantity <= 0:
            errors["quantity"] = "Miqdor 0 dan katta bo'lsin."
        if self.date and self.date > timezone.localdate():
            errors["date"] = "Kelajakdagi kun uchun yozib bo'lmaydi."
        if self.price_usd is not None and self.kind != self.Kind.RECEIPT:
            errors["price_usd"] = "Narx faqat kirim (keldi) uchun yoziladi."
        if errors:
            raise ValidationError(errors)


class PurchaseOrder(models.Model):
    """An order for one material from one supplier (16). It arrives in full or is cancelled — no partial delivery.

    No site field: the site is material.site, and a second copy could disagree with it.
    supplier RESTRICT: a supplier with orders is archived, not deleted; deleting the company account still works,
    because the same delete also reaches the orders (company -> site -> material -> order).
    movement RESTRICT: the receipt made by "arrived" cannot be deleted on its own, so the order and the stock
    book always agree; deleting the material deletes both together.
    Same-company material and supplier is a rule in code (16.3): a CHECK cannot look at other tables.
    """

    class Status(models.TextChoices):
        ORDERED = "ordered", "Buyurtma qilindi"
        RECEIVED = "received", "Keldi"
        CANCELLED = "cancelled", "Bekor qilindi"

    material = models.ForeignKey(Material, on_delete=models.CASCADE, related_name="orders")
    supplier = models.ForeignKey(Supplier, on_delete=models.RESTRICT, related_name="orders")
    quantity = models.DecimalField("miqdor", max_digits=12, decimal_places=3)
    price_usd = models.DecimalField("narxi (USD, birlik uchun)", max_digits=12, decimal_places=2)
    expected_date = models.DateField("kutilgan sana")
    note = models.CharField("izoh", max_length=300, blank=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.ORDERED)
    movement = models.OneToOneField(MaterialMovement, on_delete=models.RESTRICT, null=True, blank=True,
                                    related_name="order")
    cancelled_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "buyurtma"
        verbose_name_plural = "buyurtmalar"
        ordering = ["-created_at", "-id"]
        constraints = [
            models.CheckConstraint(condition=Q(status__in=["ordered", "received", "cancelled"]),
                                   name="order_status_valid"),
            models.CheckConstraint(condition=Q(quantity__gt=0), name="order_quantity_positive"),
            models.CheckConstraint(condition=Q(price_usd__gte=0), name="order_price_not_negative"),
            # each status has a fixed shape, so a half-done "arrived" or "cancelled" cannot exist
            models.CheckConstraint(
                condition=(Q(status="ordered", movement__isnull=True, cancelled_at__isnull=True)
                           | Q(status="received", movement__isnull=False, cancelled_at__isnull=True)
                           | Q(status="cancelled", movement__isnull=True, cancelled_at__isnull=False)),
                name="order_fields_match_status",
            ),
        ]

    def __str__(self):
        return f"{self.material.name} — {self.quantity} — {self.get_status_display()}"


# --- material rules (7D.2) -------------------------------------------------------------
# The API (7D.3) resolves the site (own company, else 404) and only calls these.

LOW_STOCK_DAYS = Decimal("3")     # fewer days of stock left than this: warning (same limit as the MVP)
USAGE_WINDOW_DAYS = 7             # average daily use is taken over the last week
QUANTITY_MAX = Decimal("999999999.999")
PRICE_MAX = Decimal("9999999999.99")
DUPLICATE_NAME = "Bu ob'ektda shu nomli material bor."


def qty_text(value: Decimal) -> str:
    """Decimal("12.500") -> "12,5" (Uzbek decimal comma, no trailing zeros)."""
    return f"{value.normalize():f}".replace(".", ",")


def _require_approved(site):
    if site.status != ConstructionSite.Status.APPROVED:
        raise ValidationError({"site": ["Materiallar faqat tasdiqlangan ob'ekt uchun yuritiladi."]})


def _decimal_places(value: Decimal) -> int:
    return max(0, -value.normalize().as_tuple().exponent)


def _price_or_error(raw) -> tuple[Decimal | None, str | None]:
    """A price in USD per unit: empty -> (None, None) (optional), else (price, None) or (None, Uzbek message)."""
    if raw is None or raw == "":
        return None, None
    price = _to_decimal(raw)
    if price is None:
        return None, "Narx son ko'rinishida yozilsin."
    if not Decimal("0") <= price <= PRICE_MAX or _decimal_places(price) > 2:
        return None, "Narx 0 yoki undan katta, ko'pi bilan 2 xonali kasr bo'lsin."
    return price, None


def _material_details(data) -> dict:
    """Only the editable fields, checked for type and precision here so every message is Uzbek and exact."""
    if not isinstance(data, dict):
        raise ValidationError({"material": ["Ma'lumot obyekt ko'rinishida yuborilsin."]})
    details, errors = {}, {}
    for field in ("name", "unit"):
        if field in data:
            if isinstance(data[field], str):
                details[field] = data[field].strip()
            else:
                errors[field] = "Matn ko'rinishida yozing."
    if "price_usd" in data:
        price, error = _price_or_error(data["price_usd"])
        if error:
            errors["price_usd"] = error
        else:
            details["price_usd"] = price                # None: price is optional
    if errors:
        raise ValidationError(errors)
    return details


def _save_named(obj, details: dict, duplicate: str):
    """Saves a Material or Supplier; its case-insensitive unique name is reported under "name"."""
    for field, value in details.items():
        setattr(obj, field, value)
    try:
        obj.full_clean()
    except ValidationError as exc:
        errors = exc.message_dict
        # the case-insensitive name rule is a table-level constraint: show its message under "name"
        if duplicate in errors.pop(NON_FIELD_ERRORS, []):
            errors.setdefault("name", []).append(duplicate)
        raise ValidationError(errors) from None
    try:
        with transaction.atomic():          # savepoint: a lost race on the name must not break the caller
            obj.save()
    except IntegrityError:
        raise ValidationError({"name": [duplicate]}) from None
    return obj


def _save_material(material: Material, details: dict) -> Material:
    return _save_named(material, details, DUPLICATE_NAME)


def add_material(site, data) -> Material:
    _require_approved(site)
    return _save_material(Material(site=site), _material_details(data))


def edit_material(site, material_id: int, data) -> Material:
    """A material of another site raises Material.DoesNotExist (404)."""
    _require_approved(site)
    details = _material_details(data)
    with transaction.atomic():
        material = Material.objects.select_for_update().get(pk=material_id, site=site)
        if "unit" in details and details["unit"] != material.unit and material.movements.exists():
            # the old "40" would silently turn from tonnes into kilograms
            raise ValidationError({"unit": ["Yozuvlari bor materialning birligini o'zgartirib bo'lmaydi."]})
        return _save_material(material, details)


def delete_material(site, material_id: int) -> None:
    """Only a material with no movements (e.g. added by mistake): history is never thrown away."""
    _require_approved(site)
    with transaction.atomic():
        material = Material.objects.select_for_update().get(pk=material_id, site=site)
        if material.movements.exists():
            raise ValidationError({"material": ["Yozuvlari bor materialni o'chirib bo'lmaydi."]})
        if material.orders.exists():
            raise ValidationError({"material": ["Buyurtmasi bor materialni o'chirib bo'lmaydi."]})
        material.delete()


def _day_balances(material: Material, without=None) -> list[tuple]:
    """End-of-day stock for every day that has movements: [(date, balance), ...] in date order.

    without: pk of a movement about to be deleted. A day with no movements of its own keeps the balance
    of the last earlier day, so these points are enough to know the stock on any day.
    """
    by_day = {}
    for m in material.movements.exclude(pk=without).only("date", "kind", "quantity"):
        sign = 1 if m.kind == MaterialMovement.Kind.RECEIPT else -1
        by_day[m.date] = by_day.get(m.date, Decimal("0")) + sign * m.quantity
    balance, result = Decimal("0"), []
    for day in sorted(by_day):
        balance += by_day[day]
        result.append((day, balance))
    return result


def _usable_on(material: Material, day) -> Decimal:
    """The most that can be used on `day` without the stock going below zero on that day or any later day."""
    balances = _day_balances(material)
    on_day = ([b for d, b in balances if d <= day] or [Decimal("0")])[-1]
    return min([on_day] + [b for d, b in balances if d > day])


def _parse_quantity(raw) -> Decimal:
    quantity = _to_decimal(raw)
    if quantity is None:
        raise ValidationError({"quantity": ["Miqdor son ko'rinishida yozilsin."]})
    if not Decimal("0") < quantity <= QUANTITY_MAX or _decimal_places(quantity) > 3:
        raise ValidationError({"quantity": ["Miqdor 0 dan katta, ko'pi bilan 3 xonali kasr bo'lsin."]})
    return quantity


def _parse_date(raw):
    if raw is None or raw == "":
        return timezone.localdate()
    if isinstance(raw, str) and len(raw) == 10:
        try:
            day = date.fromisoformat(raw)
        except ValueError:
            day = None
        if day and day.year >= 2000:
            return day
    raise ValidationError({"date": ["Sana YYYY-MM-DD formatida bo'lsin."]})


def record_movement(site, material_id: int, data) -> MaterialMovement:
    """data: {"kind": "receipt" | "usage", "quantity": 12.5, "date": "2026-12-02" (default today), "note": "",
    "price_usd": 95.5}. price_usd — receipts only, the unit price on arrival; left out -> the material's current price,
    null / "" -> unknown.

    The stock must not go below zero on ANY day, not only today: a back-dated use before the delivery
    arrived ("used on the 3rd" when it came on the 5th) would leave today's total right but the history false.
    """
    _require_approved(site)
    if not isinstance(data, dict):
        raise ValidationError({"material": ["Ma'lumot obyekt ko'rinishida yuborilsin."]})
    kind, note = data.get("kind"), data.get("note", "")
    if kind not in MaterialMovement.Kind.values:
        raise ValidationError({"kind": ["Turini tanlang: keldi yoki ishlatildi."]})
    if not isinstance(note, str):
        raise ValidationError({"note": ["Matn ko'rinishida yozing."]})
    quantity, day = _parse_quantity(data.get("quantity")), _parse_date(data.get("date"))
    price, price_error = _price_or_error(data.get("price_usd"))
    if kind == MaterialMovement.Kind.USAGE and (price is not None or price_error):
        raise ValidationError({"price_usd": ["Narx faqat kirim (keldi) uchun yoziladi."]})
    if price_error:
        raise ValidationError({"price_usd": [price_error]})
    with transaction.atomic():
        # the lock makes two simultaneous "used 5 t" on a 6 t stock wait for each other
        material = Material.objects.select_for_update().get(pk=material_id, site=site)
        if kind == MaterialMovement.Kind.RECEIPT and "price_usd" not in data:
            price = material.price_usd
        movement = MaterialMovement(material=material, kind=kind, quantity=quantity, date=day, note=note.strip(),
                                    price_usd=price)
        movement.full_clean()
        if kind == MaterialMovement.Kind.USAGE:
            usable = _usable_on(material, day)
            if quantity > usable:
                raise ValidationError({"quantity": [
                    f"Omborda yetarli emas: {day:%d.%m.%Y} sanasida ko'pi bilan "
                    f"{qty_text(max(usable, Decimal('0')))} {material.get_unit_display()} ishlatish mumkin."]})
        movement.save()
    return movement


def delete_movement(site, movement_id: int) -> None:
    """A wrong entry is deleted and written again (no editing). Refused if the stock would go below zero."""
    _require_approved(site)
    with transaction.atomic():
        material_id = MaterialMovement.objects.filter(pk=movement_id, material__site=site) \
            .values_list("material_id", flat=True).first()
        if material_id is None:
            raise MaterialMovement.DoesNotExist
        material = Material.objects.select_for_update().get(pk=material_id)   # lock first, then re-read
        movement = MaterialMovement.objects.filter(pk=movement_id, material=material).first()
        if movement is None:                                                   # deleted meanwhile
            raise MaterialMovement.DoesNotExist
        if PurchaseOrder.objects.filter(movement=movement).exists():
            # the order says "arrived": deleting its receipt alone would make the order and the stock disagree
            raise ValidationError({"movement": ["Bu yozuv buyurtmadan kelgan, uni o'chirib bo'lmaydi."]})
        for day, balance in _day_balances(material, without=movement.pk):
            if balance < 0:
                raise ValidationError({"movement": [
                    f"Bu yozuvni o'chirib bo'lmaydi: {day:%d.%m.%Y} kuni qoldiq manfiy bo'lib qoladi "
                    f"({qty_text(balance)} {material.get_unit_display()})."]})
        movement.delete()


def materials_overview(site, today=None, only=None) -> list[dict]:
    """Every material of the site with its stock and how many days it lasts at the recent pace.

    Average daily use = use in the window / days in the window. The window is the last 7 days (today
    included) but starts no earlier than the material's first movement: a material written in two days
    ago is divided by 2, not 7 — dividing by 7 would make the stock look longer-lasting than it is.
    days_left is None when nothing was used in the window: the pace is unknown, not "forever".
    only: one material id (the API answer about a single material).
    """
    today = today or timezone.localdate()
    window_start = today - timedelta(days=USAGE_WINDOW_DAYS - 1)
    receipt, usage = MaterialMovement.Kind.RECEIPT, MaterialMovement.Kind.USAGE
    upto_today = Q(movements__date__lte=today)
    materials = site.materials.filter(pk=only) if only is not None else site.materials.all()
    rows = materials.annotate(
        received=Sum("movements__quantity", filter=upto_today & Q(movements__kind=receipt)),
        used=Sum("movements__quantity", filter=upto_today & Q(movements__kind=usage)),
        used_recently=Sum("movements__quantity",
                          filter=upto_today & Q(movements__kind=usage, movements__date__gte=window_start)),
        first_day=Min("movements__date"),
    ).order_by(Lower("name"), "id")   # Meta.ordering is not applied to GROUP BY queries
    result = []
    for m in rows:
        stock = (m.received or Decimal("0")) - (m.used or Decimal("0"))
        daily_use = days_left = None
        if m.used_recently:
            days = (today - max(window_start, m.first_day)).days + 1
            daily_use = m.used_recently / days
            days_left = stock / daily_use
        result.append({"material": m, "stock": stock, "daily_use": daily_use, "days_left": days_left,
                       "low": days_left is not None and days_left < LOW_STOCK_DAYS})
    return result


# --- suppliers and purchase orders (16.3) ---------------------------------------------------
# The API (16.4) resolves the company / site (own, else 404) and only calls these.

DUPLICATE_SUPPLIER = "Bu nomli yetkazib beruvchi bor."
CHOOSE_SUPPLIER = "Yetkazib beruvchini tanlang."


class OrderStateError(Exception):
    """The order is no longer open (arrived or cancelled): the API answers 409, like FloorStateError."""


def _text_fields(data, fields, what: str) -> dict:
    if not isinstance(data, dict):
        raise ValidationError({what: ["Ma'lumot obyekt ko'rinishida yuborilsin."]})
    details, errors = {}, {}
    for field in fields:
        if field in data:
            if isinstance(data[field], str):
                details[field] = data[field].strip()
            else:
                errors[field] = "Matn ko'rinishida yozing."
    if errors:
        raise ValidationError(errors)
    return details


def add_supplier(company, data) -> Supplier:
    return _save_named(Supplier(company=company), _text_fields(data, ("name", "phone", "note"), "supplier"),
                       DUPLICATE_SUPPLIER)


def edit_supplier(company, supplier_id: int, data) -> Supplier:
    """A supplier of another company raises Supplier.DoesNotExist (404)."""
    details = _text_fields(data, ("name", "phone", "note"), "supplier")
    with transaction.atomic():
        supplier = Supplier.objects.select_for_update().get(pk=supplier_id, company=company)
        return _save_named(supplier, details, DUPLICATE_SUPPLIER)


def set_supplier_active(company, supplier_id: int, active) -> Supplier:
    """Archive (False) or bring back (True). Open orders of an archived supplier can still arrive."""
    if not isinstance(active, bool):
        raise ValidationError({"is_active": ["true yoki false bo'lsin."]})
    supplier = Supplier.objects.get(pk=supplier_id, company=company)
    supplier.is_active = active
    supplier.save(update_fields=["is_active"])
    return supplier


def _order_supplier(site, raw) -> Supplier:
    """Another company's id and an archived supplier get the same answer: whether that id exists is not ours to tell."""
    supplier = None
    if isinstance(raw, str) and raw.isdigit():
        raw = int(raw)
    if isinstance(raw, int) and not isinstance(raw, bool):
        supplier = Supplier.objects.filter(pk=raw, company_id=site.company_id, is_active=True).first()
    if supplier is None:
        raise ValidationError({"supplier": [CHOOSE_SUPPLIER]})
    return supplier


def place_order(site, material_id: int, data) -> PurchaseOrder:
    """data: {"supplier": id, "quantity": 20, "price_usd": 92.5, "expected_date": "2026-12-12", "note": ""}.
    A material of another site raises Material.DoesNotExist (404). All field errors are returned at once."""
    _require_approved(site)
    material = Material.objects.get(pk=material_id, site=site)
    if not isinstance(data, dict):
        raise ValidationError({"order": ["Ma'lumot obyekt ko'rinishida yuborilsin."]})
    errors, values = {}, {}
    try:
        values["supplier"] = _order_supplier(site, data.get("supplier"))
    except ValidationError as exc:
        errors.update(exc.message_dict)
    try:
        values["quantity"] = _parse_quantity(data.get("quantity"))
    except ValidationError as exc:
        errors.update(exc.message_dict)
    price, price_error = _price_or_error(data.get("price_usd"))
    if price is None:
        errors["price_usd"] = [price_error or "Narxni yozing."]
    raw_day = data.get("expected_date")
    if raw_day is None or raw_day == "":
        errors["expected_date"] = ["Kutilgan sanani tanlang."]
    else:
        try:
            day = _parse_date(raw_day)
        except ValidationError:
            errors["expected_date"] = ["Sana YYYY-MM-DD formatida bo'lsin."]
        else:
            if day < timezone.localdate():
                errors["expected_date"] = ["Kutilgan sana bugundan oldin bo'lmasin."]
            values["expected_date"] = day
    note = data.get("note", "")
    if not isinstance(note, str):
        errors["note"] = ["Matn ko'rinishida yozing."]
    if errors:
        raise ValidationError(errors)
    order = PurchaseOrder(material=material, price_usd=price, note=note.strip(), **values)
    order.full_clean()
    order.save()
    return order


def _open_order(site, order_id: int) -> PurchaseOrder:
    """Locks the order row (only it: of=self) so two "arrived" clicks cannot both pass the check."""
    order = PurchaseOrder.objects.select_for_update(of=("self",)).select_related("material", "supplier") \
        .get(pk=order_id, material__site=site)
    if order.status != PurchaseOrder.Status.ORDERED:
        raise OrderStateError(f"Buyurtma «{order.get_status_display()}» holatida: uni o'zgartirib bo'lmaydi.")
    return order


def receive_order(site, order_id: int, data=None) -> PurchaseOrder:
    """The whole order arrived: one receipt with the order's quantity and price, in the same transaction.
    data: {"date": "2026-12-10"} — default today; not in the future, not before the order was placed."""
    _require_approved(site)
    data = {} if data is None else data
    if not isinstance(data, dict):
        raise ValidationError({"order": ["Ma'lumot obyekt ko'rinishida yuborilsin."]})
    day = _parse_date(data.get("date"))
    if day > timezone.localdate():
        raise ValidationError({"date": ["Kelajakdagi kun uchun yozib bo'lmaydi."]})
    with transaction.atomic():
        order = _open_order(site, order_id)
        ordered_on = timezone.localtime(order.created_at).date()
        if day < ordered_on:
            raise ValidationError({"date": [
                f"Kelgan sana buyurtma berilgan kundan ({ordered_on:%d.%m.%Y}) oldin bo'lmasin."]})
        order.movement = MaterialMovement.objects.create(
            material=order.material, kind=MaterialMovement.Kind.RECEIPT, quantity=order.quantity, date=day,
            price_usd=order.price_usd, note=f"Buyurtma #{order.pk} — {order.supplier.name}"[:300])
        order.status = PurchaseOrder.Status.RECEIVED
        order.save(update_fields=["status", "movement"])
    return order


def cancel_order(site, order_id: int) -> PurchaseOrder:
    _require_approved(site)
    with transaction.atomic():
        order = _open_order(site, order_id)
        order.status, order.cancelled_at = PurchaseOrder.Status.CANCELLED, timezone.now()
        order.save(update_fields=["status", "cancelled_at"])
    return order


# --- cost rates (7E) -------------------------------------------------------------------

class SiteCostRates(models.Model):
    """The site's prices for the delay-cost estimate (7E), set by the company from its own contracts.

    Every rate is optional: a missing one makes its part of the estimate "unknown", never 0 —
    an empty field must not read as "this delay costs nothing".
    """

    site = models.OneToOneField(ConstructionSite, on_delete=models.CASCADE, related_name="cost_rates")
    labor_usd_hour = models.DecimalField("ishchi soati narxi, $", max_digits=10, decimal_places=2,
                                         null=True, blank=True)
    machinery_usd_day = models.DecimalField("texnika ijarasi, $ / kun", max_digits=12, decimal_places=2,
                                            null=True, blank=True)
    penalty_usd_day = models.DecimalField("jarima, $ / kechikkan kun", max_digits=12, decimal_places=2,
                                          null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "ob'ekt narxlari"
        verbose_name_plural = "ob'ekt narxlari"
        constraints = [
            models.CheckConstraint(condition=Q(labor_usd_hour__isnull=True) | Q(labor_usd_hour__gte=0),
                                   name="rates_labor_not_negative"),
            models.CheckConstraint(condition=Q(machinery_usd_day__isnull=True) | Q(machinery_usd_day__gte=0),
                                   name="rates_machinery_not_negative"),
            models.CheckConstraint(condition=Q(penalty_usd_day__isnull=True) | Q(penalty_usd_day__gte=0),
                                   name="rates_penalty_not_negative"),
        ]

    def __str__(self):
        return f"{self.site.name} — narxlar"


# --- delay cost input (7E.2) ---------------------------------------------------------------

LABOR_WINDOW_DAYS = 7


def labor_hours_per_day(site, today=None) -> Decimal | None:
    """Worked hours per CALENDAR day on the site, over the last 7 complete days (the input of costs.delay_cost).

    Calendar days, not working days: the forecast delay is counted in calendar days, so Sundays must
    dilute the average — dividing by working days would overstate the labor cost of a delay by ~7/6.
    Today is left out (its sheet may still be half filled). The window starts no earlier than the site's
    first attendance record, so a site that began two days ago is divided by 2, not 7.
    None when there is no complete day of attendance yet: unknown, not "no labor".
    """
    today = today or timezone.localdate()
    end = today - timedelta(days=1)
    first = site.attendance.aggregate(first=Min("date"))["first"]
    if first is None or first > end:
        return None
    start = max(end - timedelta(days=LABOR_WINDOW_DAYS - 1), first)
    worked = site.attendance.filter(date__range=(start, end), status=Attendance.Status.PRESENT) \
        .aggregate(total=Sum("hours"))["total"] or Decimal("0")
    return worked / ((end - start).days + 1)


# --- cost rates rule (7E.4) -------------------------------------------------------------------

RATE_LIMITS = {   # = the columns' max_digits, so a valid number always fits
    "labor_usd_hour": Decimal("99999999.99"),
    "machinery_usd_day": Decimal("9999999999.99"),
    "penalty_usd_day": Decimal("9999999999.99"),
}


def save_cost_rates(site, data) -> SiteCostRates:
    """PUT semantics: the three rates as sent; a missing or empty one is cleared (= "not known")."""
    if site.status != ConstructionSite.Status.APPROVED:
        raise ValidationError({"site": ["Narxlar faqat tasdiqlangan ob'ekt uchun kiritiladi."]})
    if not isinstance(data, dict):
        raise ValidationError({"rates": ["Ma'lumot obyekt ko'rinishida yuborilsin."]})
    values, errors = {}, {}
    for field, limit in RATE_LIMITS.items():
        raw = data.get(field)
        if raw is None or raw == "":
            values[field] = None
            continue
        value = _to_decimal(raw)
        if value is None:
            errors[field] = "Son ko'rinishida yozilsin."
        elif not Decimal("0") <= value <= limit or _decimal_places(value) > 2:
            errors[field] = "0 yoki undan katta, ko'pi bilan 2 xonali kasr bo'lsin."
        else:
            values[field] = value
    if errors:
        raise ValidationError(errors)
    # update_or_create retries on the unique site_id, so two first saves at once still leave one row
    rates, _ = SiteCostRates.objects.update_or_create(site=site, defaults=values)
    return rates


# --- BIM model (Faza 9) --------------------------------------------------------------------------

class BimModel(models.Model):
    """The site's IFC model: the file itself, and what was read from it (management/ifc.py).

    `storeys` lists the chosen building's storeys from the lowest up, so storeys[n - 1] is floor n:
    [{"name": "1-qavat", "elevation": 0.0, "elements": {"wall": 12, "column": 8}}, ...]
    """

    site = models.OneToOneField(ConstructionSite, on_delete=models.CASCADE, related_name="bim")
    file = models.FileField("IFC fayl", upload_to=DocumentUploadPath("bim"), validators=[validate_ifc])
    schema = models.CharField("IFC sxemasi", max_length=10)
    building_key = models.CharField(max_length=64, blank=True)   # IFC GlobalId; empty when the file names none
    building_name = models.CharField("bino", max_length=255)
    storeys = models.JSONField(default=list)
    uploaded_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "BIM model"
        verbose_name_plural = "BIM modellar"
        constraints = [
            models.CheckConstraint(condition=Q(schema__in=IFC_SCHEMAS), name="bim_schema_supported"),
            models.CheckConstraint(condition=~Q(building_name=""), name="bim_building_named"),
        ]

    def __str__(self):
        return f"{self.site.name} — {self.building_name}"


class BimBuildingChoice(Exception):
    """The file holds several buildings and none was chosen: the caller shows these and asks again."""

    def __init__(self, buildings):
        super().__init__("building choice needed")
        self.buildings = buildings


def save_bim(site, upload, building_key=None, *, author=None, note="", restored_from=None) -> BimModel:
    """Upload or replace the site's IFC model; every accepted file becomes the model's next version (21.2).

    The model's storeys must match the site's floors one to one (storey n = floor n), so a model with another
    number of storeys is refused rather than half-matched. Earlier files are kept: they belong to earlier versions.
    If anything fails, the file this request wrote is removed and the model stays as it was.
    """
    note = (note or "").strip()
    if len(note) > MAX_VERSION_NOTE:
        raise ValidationError({"note": [f"Izoh {MAX_VERSION_NOTE} belgidan oshmasin."]})
    if site.status != ConstructionSite.Status.APPROVED:
        raise ValidationError({"site": ["BIM model faqat tasdiqlangan ob'ekt uchun yuklanadi."]})
    if not upload:
        raise ValidationError({"file": ["IFC faylni tanlang."]})
    try:
        validate_ifc(upload)
        upload.seek(0)
        model = read_ifc(upload.read())
        upload.seek(0)
    except (ValidationError, IfcError) as exc:
        raise ValidationError({"file": exc.messages if isinstance(exc, ValidationError) else [str(exc)]}) from None

    building = _chosen_building(model.buildings, building_key)
    if len(building.storeys) != site.floors:
        raise ValidationError({"file": [
            f"\"{building.name}\" modelida {len(building.storeys)} ta qavat, ob'ektda esa {site.floors} ta. "
            "Qavatlar soni bir xil bo'lishi kerak."]})

    with transaction.atomic():
        ConstructionSite.objects.select_for_update().get(pk=site.pk)   # two uploads at once: one after the other
        bim = BimModel.objects.filter(site=site).first() or BimModel(site=site)
        old_name = bim.file.name if bim.pk else ""
        bim.file = upload
        bim.schema = model.schema.split("_")[0]
        bim.building_key = building.key[:64]
        bim.building_name = building.name[:255]
        bim.storeys = [{"name": s.name, "elevation": s.elevation, "step_id": s.step_id, "elements": s.elements}
                       for s in building.storeys]
        try:
            bim.save()
            snapshot = element_snapshot(building)
            sync_elements(bim, snapshot)
            last = bim.versions.aggregate(last=models.Max("number"))["last"] or 0
            BimVersion.objects.create(   # the same stored file as the model: one copy on disk
                bim=bim, number=last + 1, file=bim.file.name, schema=bim.schema, building_key=bim.building_key,
                building_name=bim.building_name, storeys=bim.storeys, elements=snapshot, note=note,
                uploaded_by=author, restored_from=restored_from)
        except Exception:
            if bim.file._committed and bim.file.name != old_name:   # _committed: this request wrote it to disk
                bim.file.storage.delete(bim.file.name)   # the database rolls back, the disk does not
            raise
    return bim


def _chosen_building(buildings, building_key):
    if building_key:
        for building in buildings:
            if building.key == building_key:
                return building
        raise ValidationError({"building": ["Faylda bunday bino yo'q. Ro'yxatdan qayta tanlang."]})
    if len(buildings) == 1:
        return buildings[0]
    raise BimBuildingChoice(buildings)


# --- BIM model versions (Faza 21) -------------------------------------------------------------------
#
# Every accepted upload is kept as a numbered version: its file, what was read from it and its elements with their
# fingerprints, so any two versions can be compared later. The model (BimModel) is always the latest version;
# going back to an old one uploads its file again as a new version, so the history only grows.

MAX_VERSION_NOTE = 500


class BimVersion(models.Model):
    bim = models.ForeignKey(BimModel, on_delete=models.CASCADE, related_name="versions")
    number = models.PositiveIntegerField()
    # the latest version shares its stored file with BimModel.file; nothing removes a version's file
    file = models.FileField("IFC fayl", upload_to=DocumentUploadPath("bim"), validators=[validate_ifc])
    schema = models.CharField("IFC sxemasi", max_length=10)
    building_key = models.CharField(max_length=64, blank=True)
    building_name = models.CharField("bino", max_length=255)
    storeys = models.JSONField(default=list)
    elements = models.JSONField(default=dict)   # see element_snapshot
    note = models.CharField("izoh", max_length=MAX_VERSION_NOTE, blank=True)
    # empty only for the version made from a model uploaded before Faza 21, whose uploader was not recorded.
    # RESTRICT: the uploader cannot be deleted while on record, unless the versions go too in the same deletion
    # (the whole company: user -> company -> site -> model -> versions)
    uploaded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.RESTRICT, null=True, blank=True,
                                    related_name="bim_versions")
    restored_from = models.PositiveIntegerField(null=True, blank=True)   # the version whose file this is again
    uploaded_at = models.DateTimeField(default=timezone.now)

    class Meta:
        verbose_name = "BIM model versiyasi"
        verbose_name_plural = "BIM model versiyalari"
        ordering = ["bim", "number"]
        constraints = [
            models.UniqueConstraint(fields=["bim", "number"], name="bim_version_number_unique"),
            models.CheckConstraint(condition=Q(number__gte=1), name="bim_version_number_positive"),
            models.CheckConstraint(condition=Q(restored_from__isnull=True) | Q(restored_from__lt=F("number")),
                                   name="bim_version_restored_from_earlier"),
        ]

    def __str__(self):
        return f"{self.bim} — v{self.number}"


def compare_versions(old: BimVersion, new: BimVersion) -> dict:
    """What changed from one version to another, element by element (matched by GlobalId).

    "shape" means the fingerprint differs — geometry, placement or another attribute; a version made before
    fingerprints existed has none, so its shapes are not compared. Nothing is changed here: an element whose work is
    under review or accepted and whose shape, type or floor changed (or which was removed) only gets
    "attention": True, for a person to look at."""
    statuses = dict(BimElement.objects.filter(bim=old.bim).values_list("global_id", "status"))
    watched = {BimElement.Status.UNDER_REVIEW, BimElement.Status.COMPLETED}

    def row(key, data, changes=()):
        status = statuses.get(key, BimElement.Status.NOT_STARTED)
        serious = not changes or set(changes) - {"name"}   # removed, or more than a new name
        return {"global_id": key, "ifc_type": data[0], "name": data[1], "floor": data[2], "status": status,
                "changes": list(changes), "attention": bool(serious) and status in watched}

    added, changed = [], []
    for key, now in new.elements.items():
        before = old.elements.get(key)
        if before is None:
            added.append({**row(key, now), "attention": False})
            continue
        changes = [field for field, index in (("shape", 3), ("type", 0), ("floor", 2), ("name", 1))
                   if before[index] != now[index] and (field != "shape" or (before[3] and now[3]))]
        if changes:
            changed.append({**row(key, now, changes), "before": {"ifc_type": before[0], "name": before[1],
                                                                 "floor": before[2]}})
    removed = [row(key, data) for key, data in old.elements.items() if key not in new.elements]
    order = lambda r: (r["floor"], r["ifc_type"], r["name"], r["global_id"])   # noqa: E731
    return {"from": old.number, "to": new.number,
            "added": sorted(added, key=order), "removed": sorted(removed, key=order),
            "changed": sorted(changed, key=order),
            "unchanged": len(new.elements) - len(added) - len(changed)}


def restore_bim_version(version: BimVersion, author, note="") -> BimModel:
    """Make an old version current again: its file is uploaded anew as the next version (with the same building),
    so nothing in the history is rewritten. The usual checks apply, e.g. the site's floor count."""
    latest = version.bim.versions.order_by("-number").first()
    if version.pk == latest.pk:
        raise BimStateError("Bu versiya allaqachon joriy.")
    try:
        with version.file.open("rb") as handle:
            data = handle.read()
    except OSError:
        raise ValidationError({"file": [f"{version.number}-versiya fayli topilmadi."]}) from None
    return save_bim(version.bim.site, ContentFile(data, name="model.ifc"), version.building_key or None,
                    author=author, note=note or f"{version.number}-versiya tiklandi", restored_from=version.number)


# --- BIM elements, inspections and evidence (Faza 20) ----------------------------------------------
#
# Every element of the model (with its IFC GlobalId) is a row, so a status and its history can hang on it. A new
# upload of the model keeps the rows: elements are matched by GlobalId, an element missing from the new file stays
# with its history but is marked "not in the model". The final word (completed / rejected) is always a person's:
# only the site's owner gives it, nothing in the system sets it on its own.

MAX_INSPECTION_NOTE = 2000
MAX_EVIDENCE_FILES = 5
MAX_BULK_ELEMENTS = 500


class BimStateError(Exception):
    """The change is not allowed from the element's current status (the API answers 409)."""


class BimElement(models.Model):
    class Status(models.TextChoices):
        NOT_STARTED = "not_started", "Boshlanmagan"
        IN_PROGRESS = "in_progress", "Jarayonda"
        UNDER_REVIEW = "under_review", "Tekshiruvda"
        COMPLETED = "completed", "Tugagan"
        REJECTED = "rejected", "Rad etilgan"

    bim = models.ForeignKey(BimModel, on_delete=models.CASCADE, related_name="elements")
    global_id = models.CharField("GlobalId", max_length=64)
    ifc_type = models.CharField("IFC turi", max_length=64)
    name = models.CharField("nomi", max_length=255, blank=True)
    floor = models.PositiveSmallIntegerField("qavat")   # the model's storey n = the site's floor n
    in_model = models.BooleanField("hozirgi modelda", default=True)
    status = models.CharField("holat", max_length=16, choices=Status.choices, default=Status.NOT_STARTED)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "BIM element"
        verbose_name_plural = "BIM elementlar"
        ordering = ["floor", "id"]
        constraints = [
            models.UniqueConstraint(fields=["bim", "global_id"], name="bim_element_unique_global_id"),
            models.CheckConstraint(condition=Q(status__in=["not_started", "in_progress", "under_review", "completed",
                                                           "rejected"]), name="bim_element_status_valid"),
            models.CheckConstraint(condition=~Q(global_id=""), name="bim_element_has_global_id"),
        ]

    def __str__(self):
        return f"{self.name or self.ifc_type} ({self.global_id})"


# (from, to) -> who may: "staff" = the owner and the site's foreman; "owner" = the site's owner only.
# "owner+note" also needs a note: a rejection or a reopened element must say why. Plain strings: the status read
# from the database is a str, and an enum member is not a safe dictionary key for it.
TRANSITIONS = {
    ("not_started", "in_progress"): "staff",
    ("in_progress", "under_review"): "staff",
    ("rejected", "in_progress"): "staff",
    ("under_review", "completed"): "owner",
    ("under_review", "rejected"): "owner+note",
    ("completed", "in_progress"): "owner+note",
}


class BimInspection(models.Model):
    """One entry of an element's history: a status change or a note (with evidence), who wrote it and when."""

    element = models.ForeignKey(BimElement, on_delete=models.CASCADE, related_name="inspections")
    previous_status = models.CharField(max_length=16, choices=BimElement.Status.choices)
    status = models.CharField(max_length=16, choices=BimElement.Status.choices)
    note = models.TextField(blank=True)
    # RESTRICT: whoever wrote it stays on record (archive the account instead of deleting it); only deleting the
    # whole company (user -> company -> site -> model -> elements -> entries) takes the entries along (22.0)
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.RESTRICT, related_name="bim_inspections")
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        verbose_name = "BIM tekshiruv"
        verbose_name_plural = "BIM tekshiruvlar"
        ordering = ["created_at", "id"]
        constraints = [
            models.CheckConstraint(condition=~Q(status="rejected") | Q(note__regex=r"\S"),
                                   name="bim_inspection_rejection_has_note"),
        ]


class BimEvidence(models.Model):
    """A photo or document attached to an inspection entry; served only through the API, never as a public link."""

    inspection = models.ForeignKey(BimInspection, on_delete=models.CASCADE, related_name="evidence")
    file = models.FileField("fayl", upload_to=DocumentUploadPath("bim-evidence"), validators=[validate_document])
    name = models.CharField("asl nomi", max_length=255)   # shown to people only; the stored name is random
    size = models.PositiveIntegerField()

    class Meta:
        verbose_name = "BIM dalil"
        verbose_name_plural = "BIM dalillar"
        ordering = ["id"]


def element_snapshot(building) -> dict[str, list]:
    """GlobalId -> [ifc_type, name, floor, fingerprint] for the chosen building: what a version keeps of its
    elements and what the rows follow. A GlobalId repeated in a broken file counts once (its first place)."""
    seen: dict[str, list] = {}
    for number, storey in enumerate(building.storeys, start=1):
        for item in storey.items:
            if len(item.key) <= 64:
                seen.setdefault(item.key, [item.ifc_type[:64], item.name[:255], number, item.fingerprint])
    return seen


def sync_elements(bim: BimModel, snapshot: dict[str, list]) -> None:
    """The model's elements as rows (called inside save_bim's transaction). Matched by GlobalId: a known element
    keeps its status and history (its type, name and floor follow the file); a new one starts "not started"; one
    no longer in the file is kept and marked in_model=False."""
    existing = {e.global_id: e for e in BimElement.objects.filter(bim=bim)}
    changed, new = [], []
    for key, (ifc_type, name, number, _) in snapshot.items():
        element = existing.get(key)
        if element is None:
            new.append(BimElement(bim=bim, global_id=key, ifc_type=ifc_type, name=name, floor=number))
        elif (element.ifc_type, element.name, element.floor, element.in_model) != (ifc_type, name, number, True):
            element.ifc_type, element.name, element.floor, element.in_model = ifc_type, name, number, True
            changed.append(element)
    for key, element in existing.items():
        if key not in snapshot and element.in_model:
            element.in_model = False
            changed.append(element)
    BimElement.objects.bulk_create(new, batch_size=1000)
    BimElement.objects.bulk_update(changed, ["ifc_type", "name", "floor", "in_model", "updated_at"], batch_size=1000)


def record_inspection(bim: BimModel, global_ids, author, status, note="", files=(), may_decide=False):
    """Writes one history entry on each of the given elements and moves them to `status` (the same status: a note
    or evidence only). may_decide: the author is the site's owner (completed / rejected / reopen). All or nothing:
    one element that cannot change refuses the whole request. Returns the entries."""
    ids = global_ids if isinstance(global_ids, list) else []
    ids = list(dict.fromkeys(i for i in ids if isinstance(i, str) and i))
    if not ids:
        raise ValidationError({"global_ids": ["Elementni tanlang."]})
    if len(ids) > MAX_BULK_ELEMENTS:
        raise ValidationError({"global_ids": [f"Bir martada ko'pi bilan {MAX_BULK_ELEMENTS} ta element."]})
    if status not in BimElement.Status.values:
        raise ValidationError({"status": ["Holatni ro'yxatdan tanlang."]})
    note = note.strip() if isinstance(note, str) else ""
    if len(note) > MAX_INSPECTION_NOTE:
        raise ValidationError({"note": [f"Izoh ko'pi bilan {MAX_INSPECTION_NOTE} belgi."]})
    files = list(files)
    if files and len(ids) > 1:
        raise ValidationError({"files": ["Dalil fayli bitta elementga biriktiriladi."]})
    if len(files) > MAX_EVIDENCE_FILES:
        raise ValidationError({"files": [f"Ko'pi bilan {MAX_EVIDENCE_FILES} ta fayl."]})
    for upload in files:
        try:
            validate_document(upload)
        except ValidationError as exc:
            raise ValidationError({"files": [f"{upload.name}: {m}" for m in exc.messages]}) from None

    written = []   # files this request put on disk: removed again if the database rolls back
    try:
        with transaction.atomic():
            elements = list(BimElement.objects.select_for_update().filter(bim=bim, global_id__in=ids).order_by("id"))
            if len(elements) != len(ids):
                raise ValidationError({"global_ids": ["Element modelda topilmadi."]})
            for element in elements:
                _check_transition(element, status, note, bool(files), may_decide, single=len(ids) == 1)
            entries = []
            now = timezone.now()
            for element in elements:
                entries.append(BimInspection.objects.create(
                    element=element, previous_status=element.status, status=status, note=note, author=author,
                    created_at=now))
                if element.status != status:
                    element.status = status
                    element.save(update_fields=["status", "updated_at"])
            for upload in files:
                evidence = BimEvidence(inspection=entries[0], name=(upload.name or "fayl")[-255:], size=upload.size)
                evidence.file.save(upload.name, upload, save=False)
                written.append(evidence.file.name)
                evidence.save()
    except Exception:
        for name in written:
            BimEvidence.file.field.storage.delete(name)
        raise
    return entries


def allowed_targets(element: BimElement, may_decide: bool) -> list[str]:
    """The statuses this person may move the element to now (the page shows only these buttons)."""
    if not element.in_model:
        return []
    return [to for (frm, to), rule in TRANSITIONS.items()
            if frm == element.status and (rule == "staff" or may_decide)]


def _check_transition(element: BimElement, status: str, note: str, has_files: bool, may_decide: bool,
                      single: bool) -> None:
    label = element.name or element.global_id
    if not element.in_model:
        raise BimStateError(f"«{label}» hozirgi modelda yo'q: uning holatini o'zgartirib bo'lmaydi.")
    if element.status == status and not single:   # a group moves together; a note alone is for one element
        raise BimStateError(f"«{label}» allaqachon «{element.get_status_display()}» holatida.")
    if element.status == status:
        if not note and not has_files:
            raise ValidationError({"note": ["Izoh yozing yoki dalil faylini biriktiring."]})
        return
    rule = TRANSITIONS.get((element.status, status))
    target = BimElement.Status(status).label
    if rule is None:
        raise BimStateError(f"«{label}» «{element.get_status_display()}» holatida: uni «{target}» ga o'tkazib bo'lmaydi.")
    if rule.startswith("owner") and not may_decide:
        raise BimStateError(f"«{target}» qarorini faqat ob'ekt egasi qabul qiladi.")
    if rule.endswith("+note") and not note:
        raise ValidationError({"note": ["Sababini izohda yozing."]})


# --- payroll (Faza 10) -----------------------------------------------------------------------

SALARY_MAX_UZS = Decimal("1000000000")   # 1 mlrd so'm a month: anything above is a typing error (an extra zero)


class WorkerSalary(models.Model):
    """A worker's monthly salary in so'm, valid from `month` until the worker's next record (P2).

    History is kept, never overwritten: a raise must not change what was earned in earlier months.
    `month` is always the 1st day of a month — one salary per worker per month.
    """

    # CASCADE: workers are archived, not deleted; this only goes with the whole company account.
    worker = models.ForeignKey(Worker, on_delete=models.CASCADE, related_name="salaries")
    month = models.DateField("oy")
    monthly_uzs = models.DecimalField("oylik, so'm", max_digits=12, decimal_places=2, validators=[
        MinValueValidator(Decimal("0.01")), MaxValueValidator(SALARY_MAX_UZS)])
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "ishchi oyligi"
        verbose_name_plural = "ishchilar oyligi"
        ordering = ["worker", "-month"]
        constraints = [
            models.UniqueConstraint(fields=["worker", "month"], name="salary_one_per_worker_month"),
            models.CheckConstraint(condition=Q(month__day=1), name="salary_month_first_day"),
            models.CheckConstraint(condition=Q(monthly_uzs__gt=0, monthly_uzs__lte=SALARY_MAX_UZS),
                                   name="salary_amount_in_range"),
        ]

    def __str__(self):
        return f"{self.worker} — {self.month:%m.%Y} dan — {self.monthly_uzs} so'm"

    def clean(self):
        if self.month and self.month.day != 1:
            raise ValidationError({"month": "Oylik oy boshidan kuchga kiradi: sana oyning 1-kuni bo'lishi kerak."})


OVERTIME_COEFFICIENT_MIN, OVERTIME_COEFFICIENT_MAX = Decimal("1"), Decimal("5")
WORK_DAYS_MIN, WORK_DAYS_MAX = 1, 31


class PayrollMonth(models.Model):
    """The company's payroll sheet for one month: its working-day count (P4), overtime coefficient (P5), and whether
    it is closed (P6). While open, the amounts are calculated live; closing stores them in PayrollLine for good."""

    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name="payroll_months")
    month = models.DateField("oy")
    work_days = models.PositiveSmallIntegerField("ish kunlari", validators=[
        MinValueValidator(WORK_DAYS_MIN), MaxValueValidator(WORK_DAYS_MAX)])
    overtime_coefficient = models.DecimalField("ortiqcha ish koeffitsienti", max_digits=3, decimal_places=2,
                                               default=OVERTIME_COEFFICIENT_MIN, validators=[
        MinValueValidator(OVERTIME_COEFFICIENT_MIN), MaxValueValidator(OVERTIME_COEFFICIENT_MAX)])
    closed_at = models.DateTimeField("yopilgan", null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "ish haqi oyi"
        verbose_name_plural = "ish haqi oylari"
        ordering = ["company", "-month"]
        constraints = [
            models.UniqueConstraint(fields=["company", "month"], name="payroll_one_per_company_month"),
            models.CheckConstraint(condition=Q(month__day=1), name="payroll_month_first_day"),
            models.CheckConstraint(condition=Q(work_days__gte=WORK_DAYS_MIN, work_days__lte=WORK_DAYS_MAX),
                                   name="payroll_work_days_range"),
            models.CheckConstraint(condition=Q(overtime_coefficient__gte=OVERTIME_COEFFICIENT_MIN,
                                               overtime_coefficient__lte=OVERTIME_COEFFICIENT_MAX),
                                   name="payroll_overtime_coefficient_range"),
        ]
        # Not a CHECK (needs calendar arithmetic), enforced in clean(): work_days <= the days of that month.

    def __str__(self):
        return f"{self.company} — {self.month:%m.%Y}"

    @property
    def is_closed(self) -> bool:
        return self.closed_at is not None

    def clean(self):
        if not self.month:
            return
        if self.month.day != 1:
            raise ValidationError({"month": "Oy sanasi oyning 1-kuni bo'lishi kerak."})
        days_in_month = calendar.monthrange(self.month.year, self.month.month)[1]
        if self.work_days and self.work_days > days_in_month:
            raise ValidationError({"work_days": f"Bu oyda {days_in_month} kun bor: ish kunlari undan ko'p bo'lolmaydi."})


class PayrollLine(models.Model):
    """One worker's amounts of a closed month, stored at closing so that a paid sum never changes afterwards (P6).

    base = salary × present days ÷ work days (P3); overtime = hours over 8 a day × hourly equivalent × coefficient (P5).
    """

    payroll_month = models.ForeignKey(PayrollMonth, on_delete=models.CASCADE, related_name="lines")
    # RESTRICT (as attendance): a worker with paid history is archived, not deleted; the company account still can be.
    worker = models.ForeignKey(Worker, on_delete=models.RESTRICT, related_name="payroll_lines")
    monthly_uzs = models.DecimalField("oylik, so'm", max_digits=12, decimal_places=2)
    present_days = models.PositiveSmallIntegerField("kelgan kunlar")
    overtime_hours = models.DecimalField("ortiqcha soat", max_digits=5, decimal_places=1)
    base_uzs = models.DecimalField("asosiy, so'm", max_digits=14, decimal_places=2)
    overtime_uzs = models.DecimalField("ortiqcha ish, so'm", max_digits=14, decimal_places=2)
    total_uzs = models.DecimalField("jami, so'm", max_digits=14, decimal_places=2)

    class Meta:
        verbose_name = "ish haqi qatori"
        verbose_name_plural = "ish haqi qatorlari"
        ordering = ["payroll_month", "worker__full_name", "worker_id"]
        constraints = [
            models.UniqueConstraint(fields=["payroll_month", "worker"], name="payroll_line_one_per_worker"),
            models.CheckConstraint(condition=Q(monthly_uzs__gt=0), name="payroll_line_salary_positive"),
            models.CheckConstraint(condition=Q(present_days__lte=WORK_DAYS_MAX), name="payroll_line_days_range"),
            models.CheckConstraint(condition=Q(overtime_hours__gte=0, base_uzs__gte=0, overtime_uzs__gte=0),
                                   name="payroll_line_not_negative"),
            models.CheckConstraint(condition=Q(total_uzs=F("base_uzs") + F("overtime_uzs")),
                                   name="payroll_line_total_is_sum"),
        ]

    def __str__(self):
        return f"{self.payroll_month} — {self.worker} — {self.total_uzs} so'm"


# --- payroll rules (10.5) ---------------------------------------------------------------------

class PayrollClosedError(Exception):
    """The month is closed: its attendance, salaries and settings no longer change (the API answers 409)."""


def month_start(day: date) -> date:
    return day.replace(day=1)


def month_end(month: date) -> date:
    return month.replace(day=calendar.monthrange(month.year, month.month)[1])


def parse_month(raw) -> date:
    """"2026-01" -> date(2026, 1, 1); anything else is a 400 on "month"."""
    try:
        month = datetime.strptime(raw, "%Y-%m").date() if isinstance(raw, str) else None
    except ValueError:
        month = None
    if month is None:
        raise ValidationError({"month": "Oy YYYY-MM ko'rinishida bo'lsin."})
    if not 2000 <= month.year <= 2100:
        raise ValidationError({"month": "Oy 2000–2100 yillar oralig'ida bo'lsin."})
    return month


def suggested_work_days(month: date) -> int:
    """Monday to Saturday days of the month (a 6-day week, P4); the company corrects it for holidays."""
    return sum(1 for d in range(1, month_end(month).day + 1) if month.replace(day=d).weekday() < 6)


def salaries_in_effect(company, month: date) -> dict[int, Decimal]:
    """worker id -> the salary valid in `month` (the worker's latest record from that month or before)."""
    rows = (WorkerSalary.objects.filter(worker__company=company, month__lte=month)
            .order_by("worker_id", "-month").distinct("worker_id").values_list("worker_id", "monthly_uzs"))
    return dict(rows)


def payroll_sheet(company, month: date) -> PayrollMonth:
    """The month's sheet; a month never saved yet comes back unsaved, with suggested values: the Mon–Sat day count
    and the coefficient of the company's latest earlier month (1 when there is none)."""
    sheet = PayrollMonth.objects.filter(company=company, month=month).first()
    if sheet:
        return sheet
    earlier = PayrollMonth.objects.filter(company=company, month__lt=month).order_by("-month").first()
    return PayrollMonth(company=company, month=month, work_days=suggested_work_days(month),
                        overtime_coefficient=earlier.overtime_coefficient if earlier else OVERTIME_COEFFICIENT_MIN)


def _closed_message(month: date, what: str) -> str:
    return f"{month:%m.%Y} oyi yopilgan: {what} o'zgartirib bo'lmaydi."


def set_salary(company, worker_id: int, data) -> WorkerSalary:
    """{"month": "2026-01", "monthly_uzs": 6000000} -> the worker's salary from that month on (replaces that
    month's record). Refused (409) when the month or any later month is closed: that would rewrite paid months.
    Another company's worker raises Worker.DoesNotExist (404)."""
    if not isinstance(data, dict):
        raise ValidationError({"month": "Ma'lumot obyekt ko'rinishida yuborilsin."})
    month = parse_month(data.get("month"))
    amount = _to_decimal(data.get("monthly_uzs"))
    if amount is None:
        raise ValidationError({"monthly_uzs": "Oylikni son ko'rinishida yozing."})
    with transaction.atomic():
        worker = Worker.objects.get(pk=worker_id, company=company)
        # lock the sheets this salary would reach, so a month cannot be closed meanwhile (same order as close_month)
        later = list(PayrollMonth.objects.select_for_update().filter(company=company, month__gte=month).order_by("month"))
        closed = next((s for s in later if s.is_closed), None)
        if closed:
            raise PayrollClosedError(_closed_message(closed.month, "undan oldingi oylarning oyligini"))
        salary = WorkerSalary.objects.filter(worker=worker, month=month).first() or WorkerSalary(worker=worker, month=month)
        salary.monthly_uzs = amount
        salary.full_clean(exclude=["worker"], validate_unique=False)
        salary.save()
    return salary


def save_month_settings(company, month: date, data) -> PayrollMonth:
    """{"work_days": 26, "overtime_coefficient": 1.5} -> the saved sheet; 409 when the month is closed."""
    if not isinstance(data, dict):
        raise ValidationError({"work_days": "Ma'lumot obyekt ko'rinishida yuborilsin."})
    work_days, coefficient = data.get("work_days"), _to_decimal(data.get("overtime_coefficient", 1))
    errors = {}
    if not _is_id(work_days):
        errors["work_days"] = "Ish kunlari butun son bo'lsin."
    if coefficient is None:
        errors["overtime_coefficient"] = "Koeffitsient son bo'lsin."
    if errors:
        raise ValidationError(errors)
    with transaction.atomic():
        sheet = PayrollMonth.objects.select_for_update().filter(company=company, month=month).first()
        if sheet and sheet.is_closed:
            raise PayrollClosedError(_closed_message(month, "ish kunlari va koeffitsientni"))
        sheet = sheet or PayrollMonth(company=company, month=month)
        sheet.work_days, sheet.overtime_coefficient = work_days, coefficient
        sheet.full_clean(exclude=["company"], validate_unique=False)
        sheet.save()
    return sheet


def _month_days(company, month: date) -> dict[int, list[Day]]:
    """worker id -> the worker's attendance in the month, on any of the company's sites."""
    days: dict[int, list[Day]] = defaultdict(list)
    for a in Attendance.objects.filter(worker__company=company, date__range=(month, month_end(month))):
        days[a.worker_id].append(Day(a.site_id, a.status, a.hours))
    return days


def month_pay(company, sheet: PayrollMonth) -> list[tuple[Worker, WorkerPay]]:
    """Live pay of the month for every worker who has attendance in it, or is active and has a salary."""
    days = _month_days(company, sheet.month)
    salaries = salaries_in_effect(company, sheet.month)
    workers = Worker.objects.filter(company=company).filter(Q(pk__in=days) | Q(is_active=True, pk__in=salaries))
    return [(w, worker_pay(salaries.get(w.pk), sheet.work_days, sheet.overtime_coefficient, days[w.pk]))
            for w in workers]


def close_month(company, month: date, today=None) -> PayrollMonth:
    """Store every worker's amounts in PayrollLine and lock the month (P6), all in one transaction.

    Only after the month has ended, only with saved work days, and only when everybody who came to work has a
    salary — otherwise their pay would silently be left out."""
    today = today or timezone.localdate()
    if month_end(month) >= today:
        raise ValidationError({"month": "Oy tugamaguncha uni yopib bo'lmaydi."})
    with transaction.atomic():
        sheet = PayrollMonth.objects.select_for_update().filter(company=company, month=month).first()
        if sheet is None:
            raise ValidationError({"work_days": "Avval oyning ish kunlarini saqlang."})
        if sheet.is_closed:
            raise PayrollClosedError(f"{month:%m.%Y} oyi allaqachon yopilgan.")
        pays = month_pay(company, sheet)
        missing = [w.full_name for w, pay in pays if pay.salary_missing and pay.present_days]
        if missing:
            raise ValidationError({"salary": f"Oylik kiritilmagan: {', '.join(missing)}."})
        PayrollLine.objects.bulk_create([
            PayrollLine(payroll_month=sheet, worker=w, monthly_uzs=pay.monthly_uzs, present_days=pay.present_days,
                        overtime_hours=pay.overtime_hours, base_uzs=pay.base_uzs, overtime_uzs=pay.overtime_uzs,
                        total_uzs=pay.total_uzs)
            for w, pay in pays if not pay.salary_missing])
        sheet.closed_at = timezone.now()
        sheet.save(update_fields=["closed_at"])
    return sheet


@dataclass(frozen=True)
class SitePayrollMonth:
    month: date
    closed: bool             # False: a live estimate ("hisoblanmoqda"), not part of the actual cost (B4)
    total_uzs: Decimal       # this site's share; workers without a salary are not in it
    salary_missing: int      # open month only: workers present on the site who have no salary yet


def site_payroll(site) -> list[SitePayrollMonth]:
    """The site's share of the company payroll, month by month (only months with someone present on the site).

    Closed month: every stored PayrollLine is split over the worker's sites (base by days, overtime by hours, B4),
    so the shares of one line add up to its total exactly; the attendance of a closed month cannot change, so the
    split never changes either. Open month: the live pay of the month, split the same way."""
    company = site.company
    months = list(Attendance.objects.filter(site=site, status=Attendance.Status.PRESENT).dates("date", "month"))
    closed = {m.month: m for m in PayrollMonth.objects.filter(company=company, month__in=months,
                                                               closed_at__isnull=False)}
    result = []
    for month in months:
        if month in closed:
            days = _month_days(company, month)
            shares = [site_shares(line.base_uzs, line.overtime_uzs, days[line.worker_id])
                      for line in closed[month].lines.all()]
        else:
            shares = [pay.sites for _, pay in month_pay(company, payroll_sheet(company, month))]
        mine = [s for worker_shares in shares for s in worker_shares if s.site_id == site.pk]
        result.append(SitePayrollMonth(
            month, month in closed,
            sum((s.total_uzs for s in mine if s.total_uzs is not None), Decimal("0.00")),
            sum(1 for s in mine if s.total_uzs is None)))
    return result


# --- payments (10.6) --------------------------------------------------------------------------

class PayrollPayment(models.Model):
    """Money handed to a worker for a closed month. The balance (total − paid) is computed, never stored."""

    line = models.ForeignKey(PayrollLine, on_delete=models.CASCADE, related_name="payments")
    amount_uzs = models.DecimalField("summa, so'm", max_digits=14, decimal_places=2,
                                     validators=[MinValueValidator(Decimal("0.01"))])
    paid_on = models.DateField("to'langan sana")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "ish haqi to'lovi"
        verbose_name_plural = "ish haqi to'lovlari"
        ordering = ["line", "paid_on", "id"]
        constraints = [models.CheckConstraint(condition=Q(amount_uzs__gt=0), name="payroll_payment_amount_positive")]

    def __str__(self):
        return f"{self.line.worker} — {self.amount_uzs} so'm ({self.paid_on})"


def lines_with_balance(sheet: PayrollMonth):
    """The month's lines with paid_uzs (sum of payments) and balance_uzs (total − paid)."""
    money_field = models.DecimalField(max_digits=14, decimal_places=2)
    return (sheet.lines.select_related("worker")
            .annotate(paid_uzs=Coalesce(Sum("payments__amount_uzs"), Decimal("0"), output_field=money_field))
            .annotate(balance_uzs=F("total_uzs") - F("paid_uzs")))


def add_payment(company, line_id: int, data, today=None) -> PayrollPayment:
    """{"amount_uzs": 2000000, "paid_on": "2026-02-05"} -> a payment on a closed month's line.

    The paid total never exceeds the line's total: the line row is locked, so two payments at once cannot both
    pass the check. Another company's line raises PayrollLine.DoesNotExist (404)."""
    if not isinstance(data, dict):
        raise ValidationError({"amount_uzs": "Ma'lumot obyekt ko'rinishida yuborilsin."})
    today = today or timezone.localdate()
    amount = _to_decimal(data.get("amount_uzs"))
    if amount is None:
        raise ValidationError({"amount_uzs": "Summani son ko'rinishida yozing."})
    try:
        paid_on = _parse_date(data.get("paid_on")) if data.get("paid_on") not in (None, "") else today
    except ValidationError:
        raise ValidationError({"paid_on": "Sana YYYY-MM-DD formatida bo'lsin."}) from None
    if paid_on > today:
        raise ValidationError({"paid_on": "To'lov sanasi kelajakda bo'lolmaydi."})
    with transaction.atomic():
        line = (PayrollLine.objects.select_for_update().select_related("payroll_month")
                .get(pk=line_id, payroll_month__company=company))
        if not line.payroll_month.is_closed:
            raise ValidationError({"line": "To'lov faqat yopilgan oy uchun yoziladi."})
        if paid_on < line.payroll_month.month:
            raise ValidationError({"paid_on": "To'lov sanasi ish haqi oyidan oldin bo'lolmaydi."})
        payment = PayrollPayment(line=line, amount_uzs=amount, paid_on=paid_on)
        payment.full_clean(exclude=["line"])
        paid = line.payments.aggregate(total=Sum("amount_uzs"))["total"] or Decimal("0")
        balance = line.total_uzs - paid
        if amount > balance:
            raise ValidationError({"amount_uzs": "To'liq to'langan." if balance == 0 else
                                   f"Qoldiq {balance} so'm: undan ko'p to'lab bo'lmaydi."})
        payment.save()
    return payment


# --- exchange rate (11.2) ---------------------------------------------------------------------

RATE_MIN_UZS, RATE_MAX_UZS = Decimal("1"), Decimal("1000000")   # so'm for 1 $: a wide band, catches only nonsense


class ExchangeRate(models.Model):
    """The company's rate for one month: 1 $ = uzs_per_usd so'm (B1). So'm costs of that month are converted with it
    to compare them with the site budget (USD). Entered by the company; no outside service."""

    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name="exchange_rates")
    month = models.DateField("oy")
    uzs_per_usd = models.DecimalField("1 $ necha so'm", max_digits=12, decimal_places=2, validators=[
        MinValueValidator(RATE_MIN_UZS), MaxValueValidator(RATE_MAX_UZS)])
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "valyuta kursi"
        verbose_name_plural = "valyuta kurslari"
        ordering = ["company", "-month"]
        constraints = [
            models.UniqueConstraint(fields=["company", "month"], name="rate_one_per_company_month"),
            models.CheckConstraint(condition=Q(month__day=1), name="rate_month_first_day"),
            models.CheckConstraint(condition=Q(uzs_per_usd__gte=RATE_MIN_UZS, uzs_per_usd__lte=RATE_MAX_UZS),
                                   name="rate_in_range"),
        ]

    def __str__(self):
        return f"{self.company} — {self.month:%m.%Y}: 1 $ = {self.uzs_per_usd} so'm"

    def clean(self):
        if self.month and self.month.day != 1:
            raise ValidationError({"month": "Kurs oy uchun kiritiladi: sana oyning 1-kuni bo'lishi kerak."})


def set_rate(company, month: date, data) -> ExchangeRate:
    """{"uzs_per_usd": 12800} -> the month's rate (replaces an earlier one). Refused (409) once the month's payroll is
    closed: its so'm amounts are final, so their dollar value must not move either."""
    if not isinstance(data, dict):
        raise ValidationError({"uzs_per_usd": "Ma'lumot obyekt ko'rinishida yuborilsin."})
    value = _to_decimal(data.get("uzs_per_usd"))
    if value is None:
        raise ValidationError({"uzs_per_usd": "Kursni son ko'rinishida yozing."})
    with transaction.atomic():
        # the same row lock as attendance and closing: a rate cannot slip in while the month is being closed
        sheet = PayrollMonth.objects.select_for_update().filter(company=company, month=month).first()
        if sheet and sheet.is_closed:
            raise PayrollClosedError(_closed_message(month, "kursni"))
        rate = (ExchangeRate.objects.filter(company=company, month=month).first()
                or ExchangeRate(company=company, month=month))
        rate.uzs_per_usd = value
        rate.full_clean(exclude=["company"], validate_unique=False)
        rate.save()
    return rate


# --- other site expenses (11.4) ---------------------------------------------------------------

EXPENSE_MAX_UZS = Decimal("100000000000")   # 100 mlrd so'm in one entry: more is a typing error (extra zeros)


class SiteExpense(models.Model):
    """Money spent on a site besides wages and materials (B3): machinery hire, subcontractors, transport, other.
    In so'm; converted with the month's rate for the budget (B1). A wrong entry is deleted and written again."""

    class Kind(models.TextChoices):
        EQUIPMENT = "equipment", "Texnika"
        SUBCONTRACT = "subcontract", "Subpudrat"
        TRANSPORT = "transport", "Transport"
        OTHER = "other", "Boshqa"

    site = models.ForeignKey(ConstructionSite, on_delete=models.CASCADE, related_name="expenses")
    date = models.DateField("sana")
    kind = models.CharField("turi", max_length=20, choices=Kind.choices)
    amount_uzs = models.DecimalField("summa, so'm", max_digits=14, decimal_places=2, validators=[
        MinValueValidator(Decimal("0.01")), MaxValueValidator(EXPENSE_MAX_UZS)])
    note = models.CharField("izoh", max_length=300, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "ob'ekt xarajati"
        verbose_name_plural = "ob'ekt xarajatlari"
        ordering = ["-date", "-id"]
        constraints = [
            models.CheckConstraint(condition=Q(kind__in=["equipment", "subcontract", "transport", "other"]),
                                   name="expense_kind_valid"),
            models.CheckConstraint(condition=Q(amount_uzs__gt=0, amount_uzs__lte=EXPENSE_MAX_UZS),
                                   name="expense_amount_in_range"),
        ]

    def __str__(self):
        return f"{self.site} — {self.date} — {self.get_kind_display()} {self.amount_uzs} so'm"

    def clean(self):
        if self.date and self.date > timezone.localdate():
            raise ValidationError({"date": "Kelajakdagi kun uchun xarajat yozib bo'lmaydi."})


def _require_approved_for_expenses(site):
    if site.status != ConstructionSite.Status.APPROVED:
        raise ValidationError({"site": ["Xarajatlar faqat tasdiqlangan ob'ekt uchun yoziladi."]})


def add_expense(site, data) -> SiteExpense:
    """{"kind": "equipment", "amount_uzs": 2500000, "date": "2026-12-05" (default today), "note": "kran, 2 kun"}."""
    _require_approved_for_expenses(site)
    if not isinstance(data, dict):
        raise ValidationError({"kind": ["Ma'lumot obyekt ko'rinishida yuborilsin."]})
    errors = {}
    kind, note = data.get("kind"), data.get("note", "")
    if kind not in SiteExpense.Kind.values:
        errors["kind"] = ["Turini tanlang: texnika, subpudrat, transport yoki boshqa."]
    amount = _to_decimal(data.get("amount_uzs"))
    if amount is None:
        errors["amount_uzs"] = ["Summani son ko'rinishida yozing."]
    if not isinstance(note, str):
        errors["note"] = ["Matn ko'rinishida yozing."]
    if errors:
        raise ValidationError(errors)
    expense = SiteExpense(site=site, kind=kind, amount_uzs=amount, date=_parse_date(data.get("date")),
                          note=" ".join(note.split()))
    expense.full_clean(exclude=["site"])
    expense.save()
    return expense


def delete_expense(site, expense_id: int) -> None:
    """A wrong entry. Another site's (or another company's) entry raises SiteExpense.DoesNotExist (404)."""
    _require_approved_for_expenses(site)
    SiteExpense.objects.get(pk=expense_id, site=site).delete()


# --- budget (11.6) ----------------------------------------------------------------------------

def built_percent(site) -> Decimal:
    """Average of the floor percentages, 1 decimal — the same figure the floors page shows."""
    progress = list(Floor.objects.filter(site=site).values_list("progress", flat=True))
    return Decimal(str(round(sum(progress) / len(progress), 1))) if progress else Decimal("0")


def budget_of(site) -> budget.Budget:
    """Collect the site's costs from the database and hand them to the pure budget calculation."""
    receipts = [budget.Receipt(month_start(m.date), m.material.name, m.quantity, m.price_usd)
                for m in MaterialMovement.objects.filter(material__site=site, kind=MaterialMovement.Kind.RECEIPT)
                .select_related("material")]
    payroll = [budget.PayrollShare(p.month, p.closed, p.total_uzs, p.salary_missing) for p in site_payroll(site)]
    expenses = [budget.Expense(month_start(e.date), e.kind, e.amount_uzs) for e in SiteExpense.objects.filter(site=site)]
    rates = dict(ExchangeRate.objects.filter(company=site.company).values_list("month", "uzs_per_usd"))
    ordered = [o.quantity * o.price_usd for o in PurchaseOrder.objects.filter(
        material__site=site, status=PurchaseOrder.Status.ORDERED).only("quantity", "price_usd")]
    return budget.site_budget(site.budget_usd, built_percent(site), receipts, payroll, expenses, rates, ordered)
