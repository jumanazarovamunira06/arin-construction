"""The company's own site applications (/api/sites/...). The site's work pages (floors, materials, ...) are in
management.urls under the same prefix; Django tries this list first and falls through to those."""
from django.urls import path

from .views import SiteApplicationCreateView, SiteApplicationView

urlpatterns = [
    path("", SiteApplicationCreateView.as_view(), name="site-application-create"),
    path("<int:pk>/application/", SiteApplicationView.as_view(), name="site-application"),
]
