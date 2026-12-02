from django.urls import path

from .views import (AdminSiteApproveView, AdminSiteDetailView, AdminSiteDocumentView, AdminSiteListView,
                    AdminSiteRejectView)

urlpatterns = [
    path("sites/", AdminSiteListView.as_view(), name="admin-site-list"),
    path("sites/<int:pk>/", AdminSiteDetailView.as_view(), name="admin-site-detail"),
    path("sites/<int:pk>/documents/<str:kind>/", AdminSiteDocumentView.as_view(), name="admin-site-document"),
    path("sites/<int:pk>/approve/", AdminSiteApproveView.as_view(), name="admin-site-approve"),
    path("sites/<int:pk>/reject/", AdminSiteRejectView.as_view(), name="admin-site-reject"),
]
