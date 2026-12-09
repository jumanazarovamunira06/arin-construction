"""14.3: the Django admin's address comes from DJANGO_ADMIN_URL (default admin/)."""
import os
import subprocess
import sys
from pathlib import Path

import pytest
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.urls import reverse

from config.settings import admin_url

BACKEND = Path(__file__).resolve().parent.parent


@pytest.mark.parametrize("raw, expected", [
    ("admin", "admin/"), ("/boshqaruv/", "boshqaruv/"), ("  boshqaruv-7f3k ", "boshqaruv-7f3k/"),
    ("ichki/panel", "ichki/panel/"),
])
def test_the_value_is_normalised_to_a_path_with_one_trailing_slash(raw, expected):
    assert admin_url(raw) == expected


@pytest.mark.parametrize("raw", ["", "  ", "/", "api", "/api/", "api/boshqaruv"])
def test_an_empty_value_or_one_under_api_is_refused(raw):
    with pytest.raises(ImproperlyConfigured):
        admin_url(raw)


def test_the_admin_is_mounted_at_the_configured_address():
    assert reverse("admin:index") == "/" + settings.ADMIN_URL


# A fresh process, because the URL list is built once at import: there /admin/ must be gone and the new address live.
CHECK = """
import django
django.setup()
from django.test.utils import setup_test_environment
setup_test_environment()
from django.test import Client
c = Client()
print(c.get('/admin/').status_code, c.get('/boshqaruv-sinov/').status_code, c.get('/boshqaruv-sinov/').get('Location'))
"""


def test_with_another_address_the_default_admin_path_is_404():
    env = {**os.environ, "DJANGO_ADMIN_URL": "boshqaruv-sinov", "DJANGO_SETTINGS_MODULE": "config.settings"}
    out = subprocess.run([sys.executable, "-c", CHECK], cwd=BACKEND, env=env, capture_output=True, text=True, check=True)
    old, new, location = out.stdout.split()
    assert (old, new) == ("404", "302")
    assert location.startswith("/boshqaruv-sinov/login/")
