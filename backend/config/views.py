from django.conf import settings
from django.http import FileResponse

# Scripts and styles only from our own origin; satellite images also from Esri.
# Even if some text slipped through escaping, the browser would refuse to run injected scripts.
CONTENT_SECURITY_POLICY = (
    "default-src 'self'; "
    "img-src 'self' data: blob: https://server.arcgisonline.com; "
    "object-src 'none'; base-uri 'self'; frame-ancestors 'none'; form-action 'self'"
)


def frontend_index(request):
    """GET / — the single-page frontend (pages switch by #hash, so this one URL is enough)."""
    response = FileResponse(open(settings.FRONTEND_DIR / "index.html", "rb"), content_type="text/html; charset=utf-8")
    response["Content-Security-Policy"] = CONTENT_SECURITY_POLICY
    response["Cache-Control"] = "no-cache"  # always pick up a new frontend version
    return response
