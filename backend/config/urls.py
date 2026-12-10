"""
URL configuration for config project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/6.1/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.conf import settings
from django.contrib import admin
from django.urls import include, path

from .views import frontend_index

urlpatterns = [
    path('', frontend_index, name='frontend'),
    path(settings.ADMIN_URL, admin.site.urls),   # DJANGO_ADMIN_URL (14.3)
    path('api/auth/', include('accounts.urls')),
    path('api/admin/', include('sites.urls')),
    path('api/sites/', include('sites.company_urls')),   # new / resubmitted applications
    path('api/team/', include('sites.team_urls')),       # the owner's staff accounts (phase 18)
    path('api/activity/', include('activity.urls')),     # who entered what (phase 22)
    path('api/', include('management.urls')),   # sites/{id}/floors|attendance/, workers/
]
