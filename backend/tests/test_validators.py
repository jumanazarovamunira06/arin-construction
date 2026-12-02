"""core.validators: type is checked by content, size limit is enforced.
validate_document — PDF/JPG/PNG up to 10 MB; validate_project_document (8.2) — PDF only, up to 50 MB;
validate_ifc (9.2) — IFC2X3 / IFC4 STEP file up to 50 MB."""
from pathlib import Path

import pytest
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile

from core.validators import (MAX_DOCUMENT_SIZE, MAX_PROJECT_DOCUMENT_SIZE, validate_document,
                             validate_ifc, validate_project_document)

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


# --- IFC model (9.2) -------------------------------------------------------------------------------

SAMPLES = Path(__file__).resolve().parents[2] / "samples"


def ifc(schema: str = "IFC2X3", body: bytes = b"DATA;\n#1=IFCPROJECT('x',$,'P',$,$,$,$,$,$);\nENDSEC;\n") -> bytes:
    return (b"ISO-10303-21;\nHEADER;\nFILE_DESCRIPTION(('ViewDefinition [CoordinationView]'),'2;1');\n"
            b"FILE_NAME('m.ifc','2026-12-02T10:00:00',('A'),('B'),'','X','');\n"
            b"FILE_SCHEMA(('" + schema.encode() + b"'));\nENDSEC;\n" + body + b"END-ISO-10303-21;\n")


def ifc_error(file) -> tuple[str, list[str]]:
    with pytest.raises(ValidationError) as exc:
        validate_ifc(file)
    return exc.value.code, exc.value.messages


@pytest.mark.parametrize("sample", ["namuna_bino.ifc", "navroz_majmuasi.ifc"])
def test_sample_models_are_accepted(sample):
    validate_ifc(upload(sample, (SAMPLES / sample).read_bytes()))


@pytest.mark.parametrize("schema", ["IFC2X3", "IFC4", "ifc4", "IFC2X3_TC1", "IFC4_ADD2"])
def test_supported_schemas_are_accepted(schema):
    validate_ifc(upload("model.IFC", ifc(schema)))


@pytest.mark.parametrize("schema", ["IFC4X3", "IFC4X3_ADD2", "IFC2X2_FINAL", "CONFIG_CONTROL_DESIGN"])
def test_other_schemas_are_rejected_with_their_name(schema):
    assert ifc_error(upload("model.ifc", ifc(schema))) == (
        "bad_schema", [f"IFC sxemasi {schema} qo'llab-quvvatlanmaydi: faqat IFC2X3 yoki IFC4."])


def test_missing_schema_is_rejected():
    content = ifc().replace(b"FILE_SCHEMA(('IFC2X3'));\n", b"")
    assert ifc_error(upload("model.ifc", content)) == ("no_schema", ["IFC sxemasi (FILE_SCHEMA) topilmadi."])


def test_byte_order_mark_and_leading_blank_lines_are_tolerated():
    validate_ifc(upload("model.ifc", b"\xef\xbb\xbf\r\n" + ifc()))


@pytest.mark.parametrize("name", ["model.pdf", "model.txt", "model.ifczip", "model"])
def test_ifc_must_have_ifc_extension(name):
    assert ifc_error(upload(name, ifc())) == ("bad_extension", ["Faqat IFC fayl yuklash mumkin."])


@pytest.mark.parametrize("content", [PDF + b"body", EXE + b"body", b"FILE_SCHEMA(('IFC2X3'));", b"ISO-10303-2"])
def test_ifc_content_must_really_be_step(content):
    assert ifc_error(upload("model.ifc", content)) == ("content_mismatch", ["Fayl mazmuni uning turiga mos emas."])


def test_empty_ifc_is_rejected():
    assert ifc_error(upload("model.ifc", b"")) == ("empty", ["Fayl bo'sh."])


FIFTY_MB = 50 * 1024 * 1024   # decision E, written out so a changed constant is noticed


def test_ifc_exactly_at_50_mb_is_accepted():
    head = ifc()
    validate_ifc(upload("model.ifc", head + b"0" * (FIFTY_MB - len(head))))


def test_ifc_one_byte_over_50_mb_is_rejected():
    head = ifc()
    assert ifc_error(upload("model.ifc", head + b"0" * (FIFTY_MB - len(head) + 1))) == (
        "too_large", ["Fayl hajmi 50 MB dan oshmasligi kerak."])


def test_schema_after_the_header_scan_is_not_found():
    """Only the header is read: a schema buried deep in the data section does not count."""
    content = b"ISO-10303-21;\nHEADER;\n/*" + b" " * (64 * 1024) + b"*/\nFILE_SCHEMA(('IFC2X3'));\nENDSEC;\n"
    assert ifc_error(upload("model.ifc", content))[0] == "no_schema"


def test_ifc_file_position_is_reset():
    file = upload("model.ifc", ifc())
    file.read(5)
    validate_ifc(file)
    assert file.read() == ifc()
