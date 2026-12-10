"""GET /api/activity/ — the activity journal of the caller's company (Faza 22), newest first, 50 per page.

Filters (all optional): site (id), actor (user id), kind (e.g. "material"), from / to (YYYY-MM-DD, Tashkent days),
page (1, 2, ...). The owner and the accountant see every entry of the company; a foreman only the entries of the sites
assigned to him (company-level entries such as payroll are not his). Another company's entries never appear."""
from datetime import datetime, time, timedelta

from django.utils import timezone
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from sites.permissions import EVERYONE, FOREMAN, CompanyRole, company_of, role_of, sites_of

from .models import ROLE_LABELS, ActivityEntry

PAGE_SIZE = 50
KINDS = {   # the part of an action code before the dot -> what the filter shows
    "attendance": "Davomat", "floor": "Qavatlar", "material": "Materiallar", "order": "Buyurtmalar",
    "worker": "Ishchilar", "payroll": "Ish haqi", "rate": "Valyuta kursi", "expense": "Xarajatlar",
    "cost_rates": "Kechikish stavkalari", "supplier": "Ta'minotchilar", "team": "Jamoa",
}


def _day(value: str, key: str):
    try:
        day = datetime.strptime(value, "%Y-%m-%d").date()
    except ValueError:
        raise _Invalid(key, "Sana YYYY-MM-DD formatida bo'lsin.") from None
    if not 2000 <= day.year <= 2100:
        raise _Invalid(key, "Sana 2000–2100 yillar oralig'ida bo'lsin.")
    return day


def _number(value: str, key: str, message: str) -> int:
    if not value.isdigit() or not 0 < int(value) < 2 ** 31:
        raise _Invalid(key, message)
    return int(value)


class _Invalid(Exception):
    def __init__(self, key, message):
        super().__init__(message)
        self.key, self.message = key, message


def entry_row(entry) -> dict:
    return {
        "id": entry.pk,
        "created_at": entry.created_at.isoformat(),
        "actor": {"id": entry.actor_id, "name": entry.actor_name, "role": entry.actor_role,
                  "role_label": ROLE_LABELS[entry.actor_role]},
        "site": {"id": entry.site_id, "name": entry.site_name} if entry.site_name else None,
        "action": entry.action,
        "kind": entry.action.split(".")[0],
        "summary": entry.summary,
        "details": entry.details,
    }


class ActivityListView(APIView):
    permission_classes = [CompanyRole]
    roles = {"GET": EVERYONE}

    def get(self, request):
        visible = ActivityEntry.objects.filter(company=company_of(request.user))
        if role_of(request.user) == FOREMAN:
            visible = visible.filter(site__in=sites_of(request.user))
        try:
            entries, page = self.filtered(visible, request.query_params)
        except _Invalid as exc:
            return Response({exc.key: [exc.message]}, status=status.HTTP_400_BAD_REQUEST)
        rows = list(entries[(page - 1) * PAGE_SIZE: page * PAGE_SIZE + 1])
        return Response({
            "entries": [entry_row(e) for e in rows[:PAGE_SIZE]],
            "next_page": page + 1 if len(rows) > PAGE_SIZE else None,
            "filters": self.choices(visible),
        })

    @staticmethod
    def filtered(entries, params):
        if params.get("site"):
            entries = entries.filter(site_id=_number(params["site"], "site", "Ob'ektni ro'yxatdan tanlang."))
        if params.get("actor"):
            entries = entries.filter(actor_id=_number(params["actor"], "actor", "Xodimni ro'yxatdan tanlang."))
        if params.get("kind"):
            if params["kind"] not in KINDS:
                raise _Invalid("kind", "Amal turini ro'yxatdan tanlang.")
            entries = entries.filter(action__startswith=params["kind"] + ".")
        start = _day(params["from"], "from") if params.get("from") else None
        end = _day(params["to"], "to") if params.get("to") else None
        if start and end and start > end:
            raise _Invalid("to", "Oxirgi sana boshlanish sanasidan oldin bo'lmasin.")
        zone = timezone.get_current_timezone()
        if start:
            entries = entries.filter(created_at__gte=datetime.combine(start, time.min, zone))
        if end:
            entries = entries.filter(created_at__lt=datetime.combine(end + timedelta(days=1), time.min, zone))
        page = _number(params.get("page", "1"), "page", "Sahifa raqami noto'g'ri.")
        return entries.order_by("-created_at", "-id"), page

    @staticmethod
    def choices(visible) -> dict:
        """What the filters can offer: only sites and people that appear in the caller's own journal."""
        def once(pairs):                       # a renamed site or person is offered once, under one of its names
            seen = {}
            for key, name in pairs:
                seen.setdefault(key, name)
            return [{"id": key, "name": name} for key, name in seen.items()]
        return {
            "sites": once(visible.exclude(site=None).values_list("site_id", "site_name").distinct().order_by("site_name")),
            "actors": once(visible.values_list("actor_id", "actor_name").distinct().order_by("actor_name")),
            "kinds": [{"id": k, "name": v} for k, v in KINDS.items()],
        }
