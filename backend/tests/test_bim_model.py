"""9.4: BimModel — one IFC model per site, and its database rules."""
from pathlib import Path

import pytest
from django.contrib.admin.sites import site as admin_site
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError, transaction
from django.test import RequestFactory

from accounts.models import User
from accounts.serializers import RegistrationSerializer
from management.models import BimModel
from registration_payload import registration_data

pytestmark = pytest.mark.django_db
SAMPLE = Path(__file__).resolve().parents[2] / "samples" / "namuna_bino.ifc"
STOREYS = [{"name": "1-qavat", "elevation": 0.0, "elements": {"wall": 4}}]


@pytest.fixture(autouse=True)
def temp_media(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path


@pytest.fixture
def site():
    serializer = RegistrationSerializer(data=registration_data())
    assert serializer.is_valid(), serializer.errors
    return serializer.save()


def model_file(name="model.ifc", content=None):
    return SimpleUploadedFile(name, SAMPLE.read_bytes() if content is None else content)


def bim(site, **fields) -> BimModel:
    data = {"site": site, "file": model_file(), "schema": "IFC2X3", "building_key": "B1",
            "building_name": "Blok A", "storeys": STOREYS}
    data.update(fields)
    return BimModel(**data)


def test_model_is_saved_with_its_file_and_storeys(site, tmp_path):
    saved = bim(site)
    saved.full_clean()
    saved.save()
    stored = BimModel.objects.get(site=site)
    assert site.bim == stored and str(stored) == f"{site.name} — Blok A"
    assert stored.storeys == STOREYS
    assert stored.file.name.startswith("documents/bim/") and stored.file.name.endswith(".ifc")
    assert (tmp_path / stored.file.name).read_bytes() == SAMPLE.read_bytes()
    assert stored.uploaded_at is not None


def test_one_model_per_site_in_postgresql(site):
    bim(site).save()
    with pytest.raises(IntegrityError), transaction.atomic():
        bim(site, building_name="Ikkinchi").save()
    assert BimModel.objects.count() == 1


def test_model_is_deleted_with_its_site(site):
    bim(site).save()
    site.delete()
    assert not BimModel.objects.exists()


@pytest.mark.parametrize("schema", ["IFC4X3", "IFC2X3_TC1", "", "ifc4"])
def test_postgresql_keeps_only_the_base_schema_names(site, schema):
    with pytest.raises(IntegrityError), transaction.atomic():
        BimModel.objects.create(site=site, file="documents/bim/x.ifc", schema=schema, building_name="Blok")


def test_postgresql_requires_a_building_name(site):
    with pytest.raises(IntegrityError), transaction.atomic():
        BimModel.objects.create(site=site, file="documents/bim/x.ifc", schema="IFC4", building_name="")


def test_both_schemas_are_allowed(site):
    BimModel.objects.create(site=site, file="documents/bim/x.ifc", schema="IFC4", building_name="Blok")
    BimModel.objects.filter(site=site).update(schema="IFC2X3")


def test_file_is_checked_by_the_ifc_validator(site):
    with pytest.raises(ValidationError) as exc:
        bim(site, file=model_file("model.pdf", b"%PDF-1.7\n")).full_clean()
    assert exc.value.message_dict == {"file": ["Faqat IFC fayl yuklash mumkin."]}


def test_admin_shows_the_file_name_only_and_cannot_change_anything(site):
    saved = bim(site)
    saved.save()
    model_admin = admin_site._registry[BimModel]
    request = RequestFactory().get("/")
    request.user = User.objects.create_superuser(username="root", password="Str0ngPass!")
    assert not model_admin.has_add_permission(request)
    assert not model_admin.has_change_permission(request, saved)
    assert not model_admin.has_delete_permission(request, saved)
    assert "file" not in model_admin.get_fields(request, saved)
    assert model_admin.ifc_file(saved) == saved.file.name
