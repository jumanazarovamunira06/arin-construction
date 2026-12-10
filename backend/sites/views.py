"""Site application API: the admin's review (/api/admin/sites/..., role == admin) and the company's own
applications (/api/sites/..., role == company)."""
import mimetypes
from pathlib import PurePath

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import Q
from django.http import FileResponse, Http404
from rest_framework import generics, status
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from accounts.permissions import IsPlatformAdmin
from activity.models import logged

from . import journal
from .application import NewSiteSerializer, application_payload, resubmit_site
from .editing import changes_payload, details_payload, edit_site
from .models import (CompanyMember, ConstructionSite, SiteAlreadyReviewed, SiteNotApproved, SiteNotRejected, add_member,
                     edit_member, reset_member_password, set_member_active)
from .permissions import OFFICE, CompanyRole, HasApprovedSite, company_of, sites_of
from .serializers import (DOCUMENT_KINDS, AdminSiteDetailSerializer, AdminSiteListSerializer, RejectSerializer,
                          member_row)


class AdminSiteListView(generics.ListAPIView):
    """GET /api/admin/sites/?status=pending&region=...&search=... — paginated, newest first."""

    permission_classes = [IsPlatformAdmin]
    serializer_class = AdminSiteListSerializer

    def get_queryset(self):
        # id breaks created_at ties; without it a page boundary could repeat or skip a site
        qs = ConstructionSite.objects.select_related("company").order_by("-created_at", "-id")
        params = self.request.query_params
        if params.get("status"):
            qs = qs.filter(status=params["status"])
        if params.get("region"):
            qs = qs.filter(region=params["region"])
        if params.get("search"):
            term = params["search"].strip()
            qs = qs.filter(Q(name__icontains=term) | Q(permit_number__icontains=term)
                           | Q(cadastral_number__icontains=term) | Q(company__tin=term)
                           | Q(company__name__icontains=term))
        return qs


class AdminSiteDetailView(generics.RetrieveAPIView):
    """GET /api/admin/sites/{id}/ — the whole application, with links to its documents."""

    permission_classes = [IsPlatformAdmin]
    serializer_class = AdminSiteDetailSerializer
    queryset = ConstructionSite.objects.select_related("company", "reviewed_by")


class AdminSiteDocumentView(APIView):
    """GET /api/admin/sites/{id}/documents/{permit|cadastre|certificate|license|project}/ — the only way to read a document."""

    permission_classes = [IsPlatformAdmin]

    def get(self, request, pk, kind):
        if kind not in DOCUMENT_KINDS:
            raise Http404
        site = generics.get_object_or_404(ConstructionSite.objects.select_related("company"), pk=pk)
        field_file = DOCUMENT_KINDS[kind](site)
        if not field_file or not field_file.storage.exists(field_file.name):
            raise Http404
        ext = PurePath(field_file.name).suffix
        response = FileResponse(
            field_file.open("rb"), as_attachment=True, filename=f"{kind}-{site.pk}{ext}",
            content_type=mimetypes.types_map.get(ext, "application/octet-stream"),
        )
        response["X-Content-Type-Options"] = "nosniff"  # never let the browser reinterpret the file type
        response["Cache-Control"] = "private, no-store"
        return response


class _ReviewView(APIView):
    permission_classes = [IsPlatformAdmin]
    approve = True

    def decide(self, request, pk, reason=""):
        try:
            site = ConstructionSite.review(pk, request.user, approve=self.approve, reason=reason)
        except ConstructionSite.DoesNotExist:
            raise Http404
        except SiteAlreadyReviewed as exc:
            label = ConstructionSite.Status(exc.status).label   # "Tasdiqlangan", not the code "approved"
            return Response({"detail": f"Ariza allaqachon ko'rib chiqilgan (holati: {label})."},
                            status=status.HTTP_409_CONFLICT)
        return Response(AdminSiteDetailSerializer(site, context={"request": request}).data)


class AdminSiteApproveView(_ReviewView):
    """POST /api/admin/sites/{id}/approve/"""

    def post(self, request, pk):
        return self.decide(request, pk)


class AdminSiteRejectView(_ReviewView):
    """POST /api/admin/sites/{id}/reject/ {"reason": "..."}"""

    approve = False

    def post(self, request, pk):
        serializer = RejectSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return self.decide(request, pk, reason=serializer.validated_data["reason"])


class SiteApplicationCreateView(APIView):
    """POST /api/sites/ (multipart) — the company applies for another site; it waits for the admin as pending."""

    permission_classes = [CompanyRole]
    parser_classes = [MultiPartParser, FormParser]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "site_application"     # shared with resubmission: one budget of uploads per user

    def post(self, request):
        serializer = NewSiteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save(company=company_of(request.user))
        return Response(serializer.data, status=status.HTTP_201_CREATED)


class SiteApplicationView(APIView):
    """GET /api/sites/{id}/application/ — the company's own application in any state, with its decisions.
    PUT (multipart) — fix a rejected one and send it again; documents not sent stay as they are."""

    permission_classes = [CompanyRole]
    parser_classes = [MultiPartParser, FormParser]
    throttle_scope = "site_application"

    def get_throttles(self):
        # only sending counts; reading the application does not upload anything
        return [ScopedRateThrottle()] if self.request.method == "PUT" else []

    def get(self, request, pk):
        site = generics.get_object_or_404(ConstructionSite, pk=pk, company=company_of(request.user))
        return Response(application_payload(site))

    def put(self, request, pk):
        try:
            site = resubmit_site(company_of(request.user), pk, request.data)
        except SiteNotRejected as exc:
            label = ConstructionSite.Status(exc.status).label
            return Response({"detail": f"Faqat rad etilgan arizani tuzatib yuborish mumkin (holati: {label})."},
                            status=status.HTTP_409_CONFLICT)
        return Response(application_payload(site))


class _ApprovedOwnSiteView(APIView):
    """The company's own approved site: another company's is a plain 404, an own one not approved yet is 403
    (the same rule as the site's work pages)."""

    permission_classes = [HasApprovedSite]

    def get_site(self, pk) -> ConstructionSite:
        site = generics.get_object_or_404(sites_of(self.request.user), pk=pk)
        self.check_object_permissions(self.request, site)
        return site


class SiteDetailsView(_ApprovedOwnSiteView):
    """GET /api/sites/{id}/details/ — the editable values and what stays fixed.
    PATCH {"budget_usd"?, "deadline"?, "start_date"?, "floors"?, "total_area_m2"?, "name"?, "reason"} — takes effect at
    once and is recorded (phase 13); the answer is the fresh GET."""
    roles = {"GET": OFFICE}

    def get(self, request, pk):
        return Response(details_payload(self.get_site(pk)))

    def patch(self, request, pk):
        # edit_site checks the owner (404) and the status under the row lock, so no separate get_site() here
        try:
            site, _ = edit_site(company_of(request.user), pk, request.data, request.user)
        except SiteNotApproved:   # an own site that is not approved: the same 403 as GET
            return Response({"detail": HasApprovedSite.message}, status=status.HTTP_403_FORBIDDEN)
        return Response(details_payload(site))


class SiteChangesView(_ApprovedOwnSiteView):
    """GET /api/sites/{id}/changes/ — the site's edits, newest first."""
    roles = {"GET": OFFICE}

    def get(self, request, pk):
        return Response(changes_payload(self.get_site(pk)))



class TeamListView(APIView):
    """GET /api/team/ — the company's staff accounts (owner only, like everything below).
    POST {"username", "full_name", "role": "foreman"|"accountant", "sites": [ids]} -> 201 + "temporary_password",
    shown this once."""

    permission_classes = [CompanyRole]

    def get(self, request):
        members = CompanyMember.objects.filter(company=company_of(request.user)).select_related("user")
        return Response([member_row(m) for m in members.prefetch_related("sites")])

    def post(self, request):
        try:
            member, password = logged(request, journal.MEMBER_ADDED, lambda: add_member(company_of(request.user), request.data),
                                      lambda done: journal.member_added(done[0]))
        except DjangoValidationError as exc:
            return Response(exc.message_dict, status=status.HTTP_400_BAD_REQUEST)
        return Response(member_row(member) | {"temporary_password": password}, status=status.HTTP_201_CREATED)


class TeamMemberView(APIView):
    """PATCH /api/team/{id}/ {"full_name"?, "role"?, "sites"?} — only the fields sent change."""

    permission_classes = [CompanyRole]

    def patch(self, request, member_id):
        current = generics.get_object_or_404(CompanyMember, pk=member_id, company=company_of(request.user))
        try:
            member = logged(request, journal.MEMBER_EDITED,
                            lambda: edit_member(company_of(request.user), member_id, request.data),
                            journal.member_edited(journal.member_state(current)))
        except CompanyMember.DoesNotExist:
            raise Http404
        except DjangoValidationError as exc:
            return Response(exc.message_dict, status=status.HTTP_400_BAD_REQUEST)
        return Response(member_row(member))


class TeamActionView(APIView):
    """POST /api/team/{id}/archive/ | restore/ | reset-password/ (the last answers with a new "temporary_password")."""

    permission_classes = [CompanyRole]

    def post(self, request, member_id, action):
        company = company_of(request.user)
        current = generics.get_object_or_404(CompanyMember.objects.select_related("user"), pk=member_id, company=company)
        if action in ("archive", "restore"):
            code = journal.MEMBER_RESTORED if action == "restore" else journal.MEMBER_ARCHIVED
            member = logged(request, code, lambda: set_member_active(company, member_id, action == "restore"),
                            journal.member_active(current.user.is_active))
            return Response(member_row(member))
        if action == "reset-password":
            member, password = logged(request, journal.MEMBER_PASSWORD_RESET,
                                      lambda: reset_member_password(company, member_id),
                                      lambda done: journal.password_reset(done[0]))
            return Response(member_row(member) | {"temporary_password": password})
        raise Http404
