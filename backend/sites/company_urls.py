"""The company's own site applications (/api/sites/...). The site's work pages (floors, materials, ...) are in
management.urls under the same prefix; Django tries this list first and falls through to those."""
from django.urls import path

from .views import SiteApplicationCreateView, SiteApplicationView, SiteChangesView, SiteDetailsView

urlpatterns = [
    path("", SiteApplicationCreateView.as_view(), name="site-application-create"),
    path("<int:pk>/application/", SiteApplicationView.as_view(), name="site-application"),
    path("<int:pk>/details/", SiteDetailsView.as_view(), name="site-details"),
    path("<int:pk>/changes/", SiteChangesView.as_view(), name="site-changes"),
]
