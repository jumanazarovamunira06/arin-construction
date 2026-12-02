"""core.validators: type is checked by content, size limit is enforced.
validate_document — PDF/JPG/PNG up to 10 MB; validate_project_document (8.2) — PDF only, up to 50 MB."""
import pytest
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile

from core.validators import (MAX_DOCUMENT_SIZE, MAX_PROJECT_DOCUMENT_SIZE, validate_document,
                             validate_project_document)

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


def test_messages_stay_the_same():
    """The shared check was split out in 8.2: what users read must not change."""
    for file, message in [
        (upload("bo'sh.pdf", b""), "Fayl bo'sh."),
        (upload("katta.pdf", PDF + b"0" * MAX_DOCUMENT_SIZE), "Fayl hajmi 10 MB dan oshmasligi kerak."),
        (upload("hujjat.docx", PDF), "Faqat PDF, JPG yoki PNG fayl yuklash mumkin."),
        (upload("ruxsatnoma.pdf", EXE), "Fayl mazmuni uning turiga mos emas."),
    ]:
        with pytest.raises(ValidationError) as exc:
            validate_document(file)
        assert exc.value.messages == [message]


# --- project drawings (8.2) ------------------------------------------------------------------------

def project_error(file) -> tuple[str, list[str]]:
    with pytest.raises(ValidationError) as exc:
        validate_project_document(file)
    return exc.value.code, exc.value.messages


def test_project_pdf_is_accepted_and_file_position_reset():
    file = upload("chizmalar.PDF", PDF + b"body")
    validate_project_document(file)
    assert file.read() == PDF + b"body"


def test_project_pdf_exactly_at_50_mb_is_accepted():
    assert MAX_PROJECT_DOCUMENT_SIZE == 50 * 1024 * 1024
    validate_project_document(upload("chizmalar.pdf", PDF + b"0" * (MAX_PROJECT_DOCUMENT_SIZE - len(PDF))))


def test_project_pdf_one_byte_over_50_mb_is_rejected():
    file = upload("chizmalar.pdf", PDF + b"0" * (MAX_PROJECT_DOCUMENT_SIZE - len(PDF) + 1))
    assert project_error(file) == ("too_large", ["Fayl hajmi 50 MB dan oshmasligi kerak."])


def test_project_pdf_between_10_and_50_mb_is_accepted_but_not_as_a_permit():
    file = upload("chizmalar.pdf", PDF + b"0" * (MAX_DOCUMENT_SIZE + 1))
    validate_project_document(file)
    assert error_code(file) == "too_large"


@pytest.mark.parametrize("name, content", [("chizma.png", PNG + b"body"), ("chizma.jpg", JPG + b"body"),
                                           ("chizma.dwg", PDF + b"body"), ("chizma", PDF + b"body")])
def test_project_document_must_be_pdf(name, content):
    assert project_error(upload(name, content)) == ("bad_extension", ["Faqat PDF fayl yuklash mumkin."])


@pytest.mark.parametrize("content", [EXE + b"payload", PNG + b"body"])
def test_project_document_content_must_really_be_pdf(content):
    assert project_error(upload("chizmalar.pdf", content))[0] == "content_mismatch"


def test_empty_project_document_is_rejected():
    assert project_error(upload("chizmalar.pdf", b"")) == ("empty", ["Fayl bo'sh."])
