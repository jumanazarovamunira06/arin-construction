"""The frontend is served by Django at / without disturbing /api/ and /admin/."""
import pytest
from django.contrib.staticfiles import finders


def test_root_serves_frontend_html(client):
    response = client.get("/")
    assert response.status_code == 200
    assert response["Content-Type"] == "text/html; charset=utf-8"
    body = b"".join(response.streaming_content).decode()
    assert 'id="app"' in body
    assert '<html lang="uz">' in body


def test_index_has_content_security_policy(client):
    csp = client.get("/")["Content-Security-Policy"]
    assert "default-src 'self'" in csp
    assert "https://server.arcgisonline.com" in csp
    assert "object-src 'none'" in csp
    assert "unsafe-inline" not in csp


def test_index_is_not_cached(client):
    assert client.get("/")["Cache-Control"] == "no-cache"


def test_frontend_css_is_found_as_static_file():
    assert finders.find("css/app.css") is not None


def test_django_admin_static_still_resolves():
    assert finders.find("admin/css/base.css") is not None


@pytest.mark.django_db
def test_api_and_admin_are_unaffected(client):
    assert client.get("/api/auth/me/").status_code == 401
    assert client.get("/admin/login/").status_code == 200


def test_unknown_path_is_404_not_the_frontend(client):
    assert client.get("/no-such-page/").status_code == 404
