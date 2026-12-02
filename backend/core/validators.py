"""Validators shared by several apps (company and site documents)."""
from pathlib import Path

from django.core.exceptions import ValidationError

MAX_DOCUMENT_SIZE = 10 * 1024 * 1024          # 10 MB: certificates, permits, cadastre, licence
MAX_PROJECT_DOCUMENT_SIZE = 50 * 1024 * 1024  # 50 MB: project drawings are large, and only PDF makes sense

# The type is decided by the file's first bytes, not by its name:
# renaming virus.exe to permit.pdf must not get through.
DOCUMENT_SIGNATURES = {
    "pdf": (b"%PDF-",),
    "png": (b"\x89PNG\r\n\x1a\n",),
    "jpg": (b"\xff\xd8\xff",),
}
EXTENSION_TYPES = {".pdf": "pdf", ".png": "png", ".jpg": "jpg", ".jpeg": "jpg"}


def detect_document_type(header: bytes) -> str | None:
    for doc_type, signatures in DOCUMENT_SIGNATURES.items():
        if header.startswith(signatures):
            return doc_type
    return None


def _check(file, max_size: int, allowed: tuple[str, ...], allowed_text: str) -> None:
    """The one place that checks a document: not empty, not too big, an allowed type, content matches the name."""
    if file.size == 0:
        raise ValidationError("Fayl bo'sh.", code="empty")
    if file.size > max_size:
        raise ValidationError(f"Fayl hajmi {max_size // (1024 * 1024)} MB dan oshmasligi kerak.", code="too_large")

    expected = EXTENSION_TYPES.get(Path(file.name).suffix.lower())
    if expected not in allowed:
        raise ValidationError(f"Faqat {allowed_text} fayl yuklash mumkin.", code="bad_extension")

    file.seek(0)
    actual = detect_document_type(file.read(8))
    file.seek(0)
    if actual != expected:
        raise ValidationError("Fayl mazmuni uning turiga mos emas.", code="content_mismatch")


# Migrations refer to these functions by name: keep the names.
def validate_document(file) -> None:
    """Certificates, permits, cadastre, licence: real PDF/JPG/PNG up to 10 MB."""
    _check(file, MAX_DOCUMENT_SIZE, ("pdf", "jpg", "png"), "PDF, JPG yoki PNG")


def validate_project_document(file) -> None:
    """Project drawings: real PDF only, up to 50 MB."""
    _check(file, MAX_PROJECT_DOCUMENT_SIZE, ("pdf",), "PDF")
