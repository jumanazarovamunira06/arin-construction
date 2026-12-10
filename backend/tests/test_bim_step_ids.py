"""17.4: every stored storey carries its IFC step id (#n) — the 3D viewer finds the storey's elements by it.
Also the data migration that fills it in for models uploaded before, and the sample file with real geometry."""
import importlib
import re

import pytest
from django.apps import apps

from management.ifc import read_ifc
from management.models import BimModel, save_bim
from test_bim_rules import NAMUNA, NAVROZ, SAMPLES, SCHOOL_KEY, make_site, upload

pytestmark = pytest.mark.django_db
GEOMETRY = (SAMPLES / "geometriya_bino.ifc").read_bytes()   # IFC4, 1 building, 5 storeys, every element a 3D shape
MIGRATION = importlib.import_module("management.migrations.0015_bim_storey_step_ids")


@pytest.fixture(autouse=True)
def temp_media(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path


@pytest.fixture
def admin(django_user_model):
    return django_user_model.objects.create_superuser(username="platform_admin", password="Str0ngPass!")


def storey_ids_in_file(content: bytes) -> list[int]:
    return [int(n) for n in re.findall(rb"#(\d+)=IFCBUILDINGSTOREY\(", content)]


def test_reader_gives_each_storey_its_step_id():
    (building,) = read_ifc(NAMUNA).buildings
    ids = [s.step_id for s in building.storeys]
    assert ids[0] == 101 and len(set(ids)) == 9 and sorted(ids) == sorted(storey_ids_in_file(NAMUNA))


def test_geometry_sample_is_read_like_any_model():
    model = read_ifc(GEOMETRY)
    (building,) = model.buildings
    assert (model.schema, building.name, len(building.storeys)) == ("IFC4", "Blok G", 5)
    assert [s.step_id for s in building.storeys] == storey_ids_in_file(GEOMETRY)      # lowest first
    assert building.storeys[0].elements == {"slab": 1, "wall": 5, "column": 12, "beam": 4}


def test_saved_model_keeps_the_step_ids_in_floor_order(admin):
    bim = save_bim(make_site(admin, floors=5), upload(GEOMETRY))
    assert [s["step_id"] for s in bim.storeys] == storey_ids_in_file(GEOMETRY)


def test_chosen_building_keeps_only_its_own_storey_ids(admin):
    bim = save_bim(make_site(admin, floors=3), upload(NAVROZ), building_key=SCHOOL_KEY)
    school = next(b for b in read_ifc(NAVROZ).buildings if b.key == SCHOOL_KEY)
    assert [s["step_id"] for s in bim.storeys] == [s.step_id for s in school.storeys]


# --- the data migration ---------------------------------------------------------------------------

def strip_ids(bim):
    BimModel.objects.filter(pk=bim.pk).update(
        storeys=[{k: v for k, v in s.items() if k != "step_id"} for s in bim.storeys])


def test_migration_fills_in_old_models_without_changing_anything_else(admin):
    bim = save_bim(make_site(admin), upload())
    expected = BimModel.objects.get(pk=bim.pk).storeys
    strip_ids(bim)
    MIGRATION.add_step_ids(apps, None)
    assert BimModel.objects.get(pk=bim.pk).storeys == expected


def test_migration_finds_the_chosen_building_of_a_multi_building_file(admin):
    bim = save_bim(make_site(admin, floors=3), upload(NAVROZ), building_key=SCHOOL_KEY)
    expected = BimModel.objects.get(pk=bim.pk).storeys
    strip_ids(bim)
    MIGRATION.add_step_ids(apps, None)
    assert BimModel.objects.get(pk=bim.pk).storeys == expected


def test_migration_leaves_a_model_whose_file_is_gone(admin, tmp_path):
    bim = save_bim(make_site(admin), upload())
    strip_ids(bim)
    (tmp_path / bim.file.name).unlink()
    MIGRATION.add_step_ids(apps, None)
    assert all("step_id" not in s for s in BimModel.objects.get(pk=bim.pk).storeys)


def test_migration_reverse_removes_the_key(admin):
    bim = save_bim(make_site(admin), upload())
    MIGRATION.remove_step_ids(apps, None)
    stored = BimModel.objects.get(pk=bim.pk).storeys
    assert all("step_id" not in s for s in stored) and stored[0]["name"] == "1-qavat: avtoturargoh"
