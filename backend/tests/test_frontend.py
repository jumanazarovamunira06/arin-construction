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


def test_csp_allows_webassembly_but_not_eval(client):
    """17.2: web-ifc compiles WebAssembly; JavaScript eval and inline scripts stay forbidden."""
    csp = client.get("/")["Content-Security-Policy"]
    assert "script-src 'self' 'wasm-unsafe-eval';" in csp
    assert "'unsafe-eval'" not in csp and "unsafe-inline" not in csp


@pytest.mark.parametrize("path", ["vendor/three/three.module.js", "vendor/three/three.core.js",
                                  "vendor/three/OrbitControls.js", "vendor/web-ifc/web-ifc-api.js",
                                  "vendor/web-ifc/web-ifc.wasm", "licenses/THREE-MIT.txt", "licenses/WEB-IFC-MPL-2.0.md"])
def test_3d_libraries_are_in_the_project(path):
    """17.1: served from our origin (no CDN), with their licences next to them."""
    assert finders.find(path) is not None


def test_orbit_controls_import_three_from_the_project():
    source = open(finders.find("vendor/three/OrbitControls.js"), encoding="utf-8").read()
    assert "from './three.module.js'" in source and "from 'three'" not in source


@pytest.mark.django_db
def test_wasm_is_served_as_application_wasm(client, settings):
    """Browsers compile WebAssembly by streaming only when the type is application/wasm."""
    settings.DEBUG = True        # static files are served by Django only in development (production: web server)
    from django.contrib.staticfiles.views import serve
    from django.test import RequestFactory
    response = serve(RequestFactory().get("/static/vendor/web-ifc/web-ifc.wasm"), "vendor/web-ifc/web-ifc.wasm")
    assert response["Content-Type"] == "application/wasm"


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
