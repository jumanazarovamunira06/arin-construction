"""Admin review API (/api/admin/sites/...). Every view requires role == admin."""
import mimetypes
from pathlib import PurePath

from django.db.models import Q
from django.http import FileResponse, Http404
from rest_framework import generics, status
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import IsPlatformAdmin

from .models import ConstructionSite, SiteAlreadyReviewed
from .serializers import DOCUMENT_KINDS, AdminSiteDetailSerializer, AdminSiteListSerializer, RejectSerializer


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
