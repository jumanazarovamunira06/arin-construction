"""Validators shared by several apps (company and site documents)."""
from pathlib import Path

from django.core.exceptions import ValidationError

MAX_DOCUMENT_SIZE = 10 * 1024 * 1024  # 10 MB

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


def validate_document(file) -> None:
    """Accept only real PDF/JPG/PNG files up to MAX_DOCUMENT_SIZE."""
    if file.size == 0:
        raise ValidationError("Fayl bo'sh.", code="empty")
    if file.size > MAX_DOCUMENT_SIZE:
        raise ValidationError("Fayl hajmi 10 MB dan oshmasligi kerak.", code="too_large")

    expected = EXTENSION_TYPES.get(Path(file.name).suffix.lower())
    if expected is None:
        raise ValidationError("Faqat PDF, JPG yoki PNG fayl yuklash mumkin.", code="bad_extension")

    file.seek(0)
    actual = detect_document_type(file.read(8))
    file.seek(0)
    if actual != expected:
        raise ValidationError("Fayl mazmuni uning turiga mos emas.", code="content_mismatch")
