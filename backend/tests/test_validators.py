"""core.validators.validate_document: type is checked by content, size limit is enforced."""
import pytest
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile

from core.validators import MAX_DOCUMENT_SIZE, validate_document

PDF = b"%PDF-1.7\n"
PNG = b"\x89PNG\r\n\x1a\n"
JPG = b"\xff\xd8\xff\xe0"
EXE = b"MZ\x90\x00"


def upload(name: str, content: bytes) -> SimpleUploadedFile:
    return SimpleUploadedFile(name, content)


def error_code(file) -> str:
    with pytest.raises(ValidationError) as exc:
        validate_document(file)
    return exc.value.code


@pytest.mark.parametrize("name, content", [
    ("ruxsatnoma.pdf", PDF + b"body"),
    ("kadastr.png", PNG + b"body"),
    ("guvohnoma.jpg", JPG + b"body"),
    ("guvohnoma.jpeg", JPG + b"body"),
    ("RUXSATNOMA.PDF", PDF + b"body"),
])
def test_valid_documents_are_accepted(name, content):
    validate_document(upload(name, content))


def test_exe_renamed_to_pdf_is_rejected():
    assert error_code(upload("ruxsatnoma.pdf", EXE + b"payload")) == "content_mismatch"


def test_pdf_content_with_png_name_is_rejected():
    assert error_code(upload("kadastr.png", PDF + b"body")) == "content_mismatch"


@pytest.mark.parametrize("name", ["hujjat.exe", "hujjat.docx", "hujjat"])
def test_disallowed_extensions_are_rejected(name):
    assert error_code(upload(name, PDF + b"body")) == "bad_extension"


def test_empty_file_is_rejected():
    assert error_code(upload("bo'sh.pdf", b"")) == "empty"


def test_file_exactly_at_limit_is_accepted():
    validate_document(upload("katta.pdf", PDF + b"0" * (MAX_DOCUMENT_SIZE - len(PDF))))


def test_file_one_byte_over_limit_is_rejected():
    assert error_code(upload("katta.pdf", PDF + b"0" * (MAX_DOCUMENT_SIZE - len(PDF) + 1))) == "too_large"


def test_file_position_is_reset_after_validation():
    file = upload("ruxsatnoma.pdf", PDF + b"body")
    validate_document(file)
    assert file.read() == PDF + b"body"
