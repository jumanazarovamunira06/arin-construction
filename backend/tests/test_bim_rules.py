"""9.5: save_bim — upload / replace the site's IFC model; storeys must match the site's floors."""
from pathlib import Path
from unittest.mock import patch

import pytest
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile

from accounts.models import User
from accounts.serializers import RegistrationSerializer
from management.models import BimBuildingChoice, BimModel, save_bim
from registration_payload import registration_data
from sites.models import ConstructionSite

pytestmark = pytest.mark.django_db
SAMPLES = Path(__file__).resolve().parents[2] / "samples"
NAMUNA = (SAMPLES / "namuna_bino.ifc").read_bytes()      # 1 building, 9 storeys
NAVROZ = (SAMPLES / "navroz_majmuasi.ifc").read_bytes()   # 4 buildings: 8, 3, 2, 1 storeys
SCHOOL_KEY = "3A0016eSchool000000000"


@pytest.fixture(autouse=True)
def temp_media(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path


@pytest.fixture
def admin():
    return User.objects.create_superuser(username="platform_admin", password="Str0ngPass!")


def make_site(admin, floors=9, approve=True, **overrides) -> ConstructionSite:
    serializer = RegistrationSerializer(data=registration_data(site_floors=floors, **overrides))
    assert serializer.is_valid(), serializer.errors
    site = serializer.save()
    if approve:
        site = ConstructionSite.review(site.pk, admin, approve=True)
    return site


def upload(content=NAMUNA, name="model.ifc"):
    return SimpleUploadedFile(name, content)


def errors(site, *args, **kwargs) -> dict:
    with pytest.raises(ValidationError) as exc:
        save_bim(site, *args, **kwargs)
    return exc.value.message_dict


def bim_files(tmp_path) -> list[str]:
    folder = tmp_path / "documents" / "bim"
    return sorted(p.name for p in folder.iterdir()) if folder.exists() else []


# --- a successful upload --------------------------------------------------------------------------

def test_model_is_saved_with_the_storeys_in_floor_order(admin, tmp_path):
    site = make_site(admin)
    bim = save_bim(site, upload())
    stored = BimModel.objects.get(site=site)
    assert stored.pk == bim.pk
    assert (stored.schema, stored.building_key, stored.building_name) == ("IFC2X3", "3Arin0Building00000001", "Blok A")
    assert len(stored.storeys) == 9
    assert stored.storeys[0] == {"name": "1-qavat: avtoturargoh", "elevation": 0.0, "step_id": 101,
                                 "elements": {"column": 24, "slab": 1, "wall": 4, "beam": 20}}
    assert stored.storeys[8]["name"] == "9-qavat: penthaus"
    assert (tmp_path / stored.file.name).read_bytes() == NAMUNA
    assert bim_files(tmp_path) == [Path(stored.file.name).name]


def test_schema_edition_is_stored_as_its_base_schema(admin):
    site = make_site(admin)
    assert save_bim(site, upload(NAMUNA.replace(b"'IFC2X3'", b"'IFC4_ADD2'"))).schema == "IFC4"


# --- refused uploads --------------------------------------------------------------------------------

@pytest.mark.parametrize("status", ["pending", "rejected"])
def test_only_an_approved_site_gets_a_model(admin, tmp_path, status):
    site = make_site(admin, approve=False)
    if status == "rejected":
        site = ConstructionSite.review(site.pk, admin, approve=False, reason="Ruxsatnoma reyestrda topilmadi.")
    assert errors(site, upload()) == {"site": ["BIM model faqat tasdiqlangan ob'ekt uchun yuklanadi."]}
    assert not BimModel.objects.exists() and bim_files(tmp_path) == []


@pytest.mark.parametrize("missing", [None, ""])
def test_a_file_is_required(admin, missing):
    assert errors(make_site(admin), missing) == {"file": ["IFC faylni tanlang."]}


@pytest.mark.parametrize("content, name, message", [
    (b"%PDF-1.7\nbody", "chizma.pdf", "Faqat IFC fayl yuklash mumkin."),
    (b"%PDF-1.7\nbody", "model.ifc", "Fayl mazmuni uning turiga mos emas."),
    (NAMUNA.replace(b"'IFC2X3'", b"'IFC4X3'"), "model.ifc", "IFC sxemasi IFC4X3 qo'llab-quvvatlanmaydi: faqat IFC2X3 yoki IFC4."),
    (NAMUNA.replace(b"#101=IFCBUILDINGSTOREY(", b"#101 IFCBUILDINGSTOREY("), "model.ifc",
     "IFC fayl buzilgan: 11-qator atrofida tushunarsiz yozuv."),
    (NAMUNA.replace(b"IFCBUILDINGSTOREY(", b"IFCSPACE("), "model.ifc",
     "Faylda birorta ham qavat (IfcBuildingStorey) topilmadi."),
])
def test_files_that_are_not_a_readable_model_are_refused(admin, tmp_path, content, name, message):
    assert errors(make_site(admin), upload(content, name)) == {"file": [message]}
    assert not BimModel.objects.exists() and bim_files(tmp_path) == []


def test_storey_count_must_match_the_site_floors(admin, tmp_path):
    site = make_site(admin, floors=12)
    assert errors(site, upload()) == {"file": [
        "\"Blok A\" modelida 9 ta qavat, ob'ektda esa 12 ta. Qavatlar soni bir xil bo'lishi kerak."]}
    assert bim_files(tmp_path) == []


# --- a file with several buildings ---------------------------------------------------------------

def test_several_buildings_and_no_choice_asks_which_one(admin, tmp_path):
    site = make_site(admin, floors=3)
    with pytest.raises(BimBuildingChoice) as exc:
        save_bim(site, upload(NAVROZ))
    assert [(b.name, len(b.storeys)) for b in exc.value.buildings] == [
        ("Navroz turar-joy binosi", 8), ("Maktab", 3), ("Bog'cha", 2), ("Do'konlar", 1)]
    assert not BimModel.objects.exists() and bim_files(tmp_path) == []


def test_chosen_building_is_saved(admin):
    site = make_site(admin, floors=3)
    bim = save_bim(site, upload(NAVROZ), building_key=SCHOOL_KEY)
    assert (bim.building_key, bim.building_name) == (SCHOOL_KEY, "Maktab")
    assert [s["name"] for s in bim.storeys] == ["Maktab 1-qavat", "Maktab 2-qavat", "Maktab 3-qavat"]


def test_chosen_building_must_exist_in_the_file(admin):
    assert errors(make_site(admin, floors=3), upload(NAVROZ), building_key="nope") == {
        "building": ["Faylda bunday bino yo'q. Ro'yxatdan qayta tanlang."]}


def test_chosen_building_still_needs_the_right_storey_count(admin):
    assert errors(make_site(admin, floors=3), upload(NAVROZ), building_key="3A00002Main00000000000") == {"file": [
        "\"Navroz turar-joy binosi\" modelida 8 ta qavat, ob'ektda esa 3 ta. Qavatlar soni bir xil bo'lishi kerak."]}


def test_single_building_file_needs_no_choice_but_accepts_its_own_key(admin):
    site = make_site(admin)
    assert save_bim(site, upload(), building_key="3Arin0Building00000001").building_name == "Blok A"


# --- replacing a model ---------------------------------------------------------------------------

def test_replacing_keeps_one_row_and_removes_the_old_file_after_commit(admin, tmp_path,
                                                                       django_capture_on_commit_callbacks):
    site = make_site(admin)
    first = save_bim(site, upload())
    old_name = first.file.name
    renamed = NAMUNA.replace(b"'Blok A'", b"'Blok A (2-versiya)'")
    with django_capture_on_commit_callbacks(execute=False) as callbacks:
        second = save_bim(site, upload(renamed))
        assert (tmp_path / old_name).exists()          # not before the new model is committed
    for callback in callbacks:
        callback()
    assert BimModel.objects.count() == 1 and second.pk == first.pk
    assert BimModel.objects.get().building_name == "Blok A (2-versiya)"
    assert not (tmp_path / old_name).exists()
    assert bim_files(tmp_path) == [Path(second.file.name).name]


def test_refused_replacement_keeps_the_old_model_and_file(admin, tmp_path):
    site = make_site(admin)
    first = save_bim(site, upload())
    assert errors(site, upload(NAVROZ), building_key=SCHOOL_KEY)["file"][0].startswith("\"Maktab\" modelida 3 ta")
    stored = BimModel.objects.get()
    assert (stored.file.name, stored.building_name) == (first.file.name, "Blok A")
    assert bim_files(tmp_path) == [Path(first.file.name).name]


def test_database_failure_after_the_file_is_written_removes_the_new_file(admin, tmp_path):
    site = make_site(admin)
    first = save_bim(site, upload())
    real_save = BimModel.save

    def save_then_fail(self, *args, **kwargs):
        real_save(self, *args, **kwargs)
        raise RuntimeError("database went away")

    with patch.object(BimModel, "save", save_then_fail), pytest.raises(RuntimeError):
        save_bim(site, upload(NAMUNA.replace(b"'Blok A'", b"'Blok B'")))
    assert BimModel.objects.get().building_name == "Blok A"
    assert bim_files(tmp_path) == [Path(first.file.name).name]
