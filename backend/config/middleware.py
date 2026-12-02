"""Refuse an oversized request before Django reads its body.

Django writes uploaded files to disk first and validates them afterwards, so without this a single 2 GB request
could fill the server's disk. The size is taken from the Content-Length header, which the client sends before the
body; without that header Django reads no body at all.
"""
from django.conf import settings
from django.http import JsonResponse


class RequestSizeLimitMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        try:
            length = int(request.META.get("CONTENT_LENGTH") or 0)
        except ValueError:
            length = 0   # Django itself treats a broken header as an empty body
        limit = settings.MAX_REQUEST_BYTES
        if length > limit:
            return JsonResponse({"detail": f"So'rov hajmi {limit // (1024 * 1024)} MB dan oshmasligi kerak."},
                                status=413)
        return self.get_response(request)
