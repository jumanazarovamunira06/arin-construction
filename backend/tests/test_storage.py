"""core.storage.DocumentUploadPath: random names, safe paths, files land in MEDIA_ROOT."""
import re
from pathlib import Path

import pytest
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage

from core.storage import DocumentUploadPath

UUID_NAME = re.compile(r"^documents/permits/[0-9a-f]{32}\.pdf$")


def test_original_name_is_replaced_by_uuid():
    path = DocumentUploadPath("permits")(None, "ruxsatnoma_GoldenHouse.pdf")
    assert UUID_NAME.match(path)
    assert "GoldenHouse" not in path


def test_extension_is_kept_and_lowercased():
    assert DocumentUploadPath("cadastre")(None, "KADASTR.PNG").endswith(".png")


def test_each_upload_gets_a_different_name():
    upload_to = DocumentUploadPath("permits")
    assert upload_to(None, "a.pdf") != upload_to(None, "a.pdf")


@pytest.mark.parametrize("evil_name", [
    "../../config/settings.pdf",
    "..\\..\\config\\settings.pdf",
    "/etc/passwd.pdf",
])
def test_path_traversal_names_stay_inside_category_folder(evil_name):
    path = DocumentUploadPath("permits")(None, evil_name)
    assert UUID_NAME.match(path)
    assert ".." not in path


def test_ifc_model_keeps_its_extension():
    assert re.match(r"^documents/bim/[0-9a-f]{32}\.ifc$", DocumentUploadPath("bim")(None, "Model.IFC"))


def test_unknown_extension_is_dropped():
    path = DocumentUploadPath("permits")(None, "virus.exe")
    assert re.match(r"^documents/permits/[0-9a-f]{32}$", path)


def test_upload_path_can_be_serialized_into_migrations():
    path, args, kwargs = DocumentUploadPath("permits").deconstruct()
    assert path == "core.storage.DocumentUploadPath"
    assert args == ("permits",)


def test_file_is_saved_under_media_root(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path
    name = default_storage.save(DocumentUploadPath("permits")(None, "x.pdf"), ContentFile(b"%PDF-1.7"))
    saved = Path(tmp_path) / name
    assert saved.is_file()
    assert saved.resolve().is_relative_to(Path(tmp_path).resolve())
