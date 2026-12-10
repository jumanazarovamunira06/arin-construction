"""20.1–20.2: the model's elements as rows (GlobalId), kept across uploads; their status changes, history entries and
evidence files — the rules, without the API. Only the site's owner gives the final word (completed / rejected)."""
import importlib

import pytest
from django.apps import apps
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError, transaction

from management.ifc import read_ifc
from management.models import (BimElement, BimEvidence, BimInspection, BimStateError, record_inspection,
                               save_bim)
from test_bim_rules import SAMPLES, make_site, upload

pytestmark = pytest.mark.django_db
GEOMETRY = (SAMPLES / "geometriya_bino.ifc").read_bytes()
MIGRATION = importlib.import_module("management.migrations.0017_fill_bim_elements")
WALL = "3Geok00000000000000000"            # Devor D-1.1
PNG = b"\x89PNG\r\n\x1a\n"
PDF = b"%PDF-1.7\n"

STAIR_FILE = b"""ISO-10303-21;
HEADER;
FILE_SCHEMA(('IFC4'));
ENDSEC;
DATA;
#1=IFCBUILDING('B0000000000000000000001',$,'Bino',$,$,$,$,$,.ELEMENT.,$,$,$);
#2=IFCBUILDINGSTOREY('S0000000000000000000001',$,'1-qavat',$,$,$,$,$,.ELEMENT.,0.);
#3=IFCRELAGGREGATES('R0000000000000000000001',$,$,$,#1,(#2));
#4=IFCSTAIR('ST000000000000000000001',$,'Zina',$,$,$,$,$,$);
#5=IFCSTAIRFLIGHT('SF000000000000000000001',$,'Marsh 1',$,$,$,$,$,$,$,$,$,$);
#6=IFCSTAIRFLIGHT('SF000000000000000000002',$,'Marsh 2',$,$,$,$,$,$,$,$,$,$);
#7=IFCRELAGGREGATES('R0000000000000000000002',$,$,$,#4,(#5,#6));
#8=IFCWALL($,$,'GlobalId siz',$,$,$,$,$,$);
#9=IFCRELCONTAINEDINSPATIALSTRUCTURE('R0000000000000000000003',$,$,$,(#4,#8),#2);
ENDSEC;
END-ISO-10303-21;
"""


@pytest.fixture(autouse=True)
def temp_media(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path


@pytest.fixture
def admin(django_user_model):
    return django_user_model.objects.create_superuser(username="platform_admin", password="Str0ngPass!")


@pytest.fixture
def bim(admin):
    return save_bim(make_site(admin, floors=5), upload(GEOMETRY))


@pytest.fixture
def owner(bim):
    return bim.site.company.user


def element(bim, key=WALL) -> BimElement:
    return BimElement.objects.get(bim=bim, global_id=key)


def move(bim, owner, status, keys=(WALL,), **kwargs):
    return record_inspection(bim, list(keys), owner, status, **kwargs)


# --- 20.1 reader and rows ----------------------------------------------------------------------

def test_reader_lists_every_element_with_its_global_id_and_keeps_the_counts():
    (building,) = read_ifc(GEOMETRY).buildings
    items = building.storeys[0].items
    assert len(items) == 22 and len({i.key for i in items}) == 22
    assert (items[1].key, items[1].ifc_type, items[1].name) == (WALL, "IFCWALL", "Devor D-1.1")
    assert building.storeys[0].elements == {"slab": 1, "wall": 5, "column": 12, "beam": 4}


def test_reader_includes_the_parts_of_an_assembled_element_and_skips_one_without_global_id():
    (storey,) = read_ifc(STAIR_FILE).buildings[0].storeys
    assert [(i.ifc_type, i.name) for i in storey.items] == [
        ("IFCSTAIR", "Zina"), ("IFCSTAIRFLIGHT", "Marsh 1"), ("IFCSTAIRFLIGHT", "Marsh 2")]
    assert storey.elements == {"stair": 1, "wall": 1}           # counts as before: what the storey contains


def test_upload_creates_one_row_per_element_on_its_floor(bim):
    rows = BimElement.objects.filter(bim=bim)
    assert rows.count() == 110 and not rows.exclude(status="not_started").exists()
    assert [rows.filter(floor=n).count() for n in range(1, 6)] == [22] * 5
    assert (element(bim).name, element(bim).ifc_type, element(bim).floor) == ("Devor D-1.1", "IFCWALL", 1)


def test_new_upload_keeps_status_and_history_by_global_id(bim, owner):
    move(bim, owner, "in_progress")
    renamed = GEOMETRY.replace(b"'Devor D-1.1'", b"'Devor D-1.1 (yangi)'")
    save_bim(bim.site, upload(renamed))
    wall = element(bim)
    assert BimElement.objects.filter(bim=bim).count() == 110
    assert (wall.status, wall.name, wall.in_model, wall.inspections.count()) == ("in_progress", "Devor D-1.1 (yangi)", True, 1)


def test_element_missing_from_the_new_file_is_kept_but_marked_and_comes_back(bim, owner):
    move(bim, owner, "in_progress")
    other = GEOMETRY.replace(WALL.encode(), b"3GeoX99999999999999999")
    save_bim(bim.site, upload(other))
    assert element(bim).in_model is False and element(bim).inspections.count() == 1
    assert element(bim, "3GeoX99999999999999999").status == "not_started"
    assert BimElement.objects.filter(bim=bim, in_model=True).count() == 110
    save_bim(bim.site, upload(GEOMETRY))
    assert element(bim).in_model is True and element(bim).status == "in_progress"
    assert element(bim, "3GeoX99999999999999999").in_model is False


def test_refused_upload_leaves_the_rows_alone(bim, owner):
    move(bim, owner, "in_progress")
    with pytest.raises(ValidationError):
        save_bim(bim.site, upload(STAIR_FILE))                    # 1 storey for a 5-floor site
    assert BimElement.objects.filter(bim=bim, in_model=True).count() == 110 and element(bim).status == "in_progress"


def test_migration_fills_elements_of_old_models_and_reverse_removes_them(bim):
    BimElement.objects.all().delete()
    MIGRATION.fill(apps, None)
    assert BimElement.objects.filter(bim=bim).count() == 110 and element(bim).floor == 1
    MIGRATION.fill(apps, None)                                    # run again: nothing doubles
    assert BimElement.objects.filter(bim=bim).count() == 110
    MIGRATION.empty(apps, None)
    assert not BimElement.objects.exists()


def test_migration_leaves_a_model_whose_file_is_gone(bim, tmp_path):
    BimElement.objects.all().delete()
    (tmp_path / bim.file.name).unlink()
    MIGRATION.fill(apps, None)
    assert not BimElement.objects.exists()


def test_database_refuses_a_second_row_for_the_same_global_id(bim):
    with pytest.raises(IntegrityError), transaction.atomic():
        BimElement.objects.create(bim=bim, global_id=WALL, ifc_type="IFCWALL", floor=1)


# --- 20.2 status, history, evidence ---------------------------------------------------------------

def test_full_path_with_a_human_decision(bim, owner):
    for status in ("in_progress", "under_review", "completed"):
        move(bim, owner, status, may_decide=True)
    history = list(element(bim).inspections.values_list("previous_status", "status"))
    assert history == [("not_started", "in_progress"), ("in_progress", "under_review"), ("under_review", "completed")]
    assert element(bim).status == "completed"
    assert set(BimInspection.objects.values_list("author", flat=True)) == {owner.pk}


@pytest.mark.parametrize("start, target", [("not_started", "completed"), ("not_started", "under_review"),
                                           ("in_progress", "completed"), ("completed", "rejected")])
def test_skipping_a_step_is_refused(bim, owner, start, target):
    BimElement.objects.filter(pk=element(bim).pk).update(status=start)
    with pytest.raises(BimStateError):
        move(bim, owner, target, note="sabab", may_decide=True)
    assert element(bim).status == start and not BimInspection.objects.exists()


def test_only_the_owner_decides(bim, owner):
    move(bim, owner, "in_progress")
    move(bim, owner, "under_review")
    for target in ("completed", "rejected"):
        with pytest.raises(BimStateError, match="faqat ob'ekt egasi"):
            move(bim, owner, target, note="Armatura ko'rinmaydi", may_decide=False)
    assert element(bim).status == "under_review"


def test_rejection_and_reopening_need_a_reason(bim, owner):
    move(bim, owner, "in_progress")
    move(bim, owner, "under_review")
    with pytest.raises(ValidationError) as exc:
        move(bim, owner, "rejected", note="   ", may_decide=True)
    assert "note" in exc.value.message_dict
    move(bim, owner, "rejected", note="Beton sifati past", may_decide=True)
    move(bim, owner, "in_progress")                                # the foreman redoes it: no decision needed
    move(bim, owner, "under_review")
    move(bim, owner, "completed", may_decide=True)
    with pytest.raises(ValidationError):
        move(bim, owner, "in_progress", may_decide=True)          # reopening without a reason
    move(bim, owner, "in_progress", note="Yorilish topildi", may_decide=True)
    assert element(bim).status == "in_progress"


def test_note_only_entry_needs_a_note_or_a_file(bim, owner):
    with pytest.raises(ValidationError):
        move(bim, owner, "not_started")
    move(bim, owner, "not_started", note="Material keldi, ertaga boshlanadi")
    assert element(bim).status == "not_started" and element(bim).inspections.count() == 1


def test_group_change_is_all_or_nothing(bim, owner):
    columns = list(BimElement.objects.filter(bim=bim, floor=2, ifc_type="IFCCOLUMN").values_list("global_id", flat=True))
    move(bim, owner, "in_progress", keys=columns[:1])
    with pytest.raises(BimStateError):
        move(bim, owner, "in_progress", keys=columns)             # the first one is already in progress
    assert BimElement.objects.filter(global_id__in=columns, status="in_progress").count() == 1
    move(bim, owner, "in_progress", keys=columns[1:])
    assert BimElement.objects.filter(global_id__in=columns, status="in_progress").count() == 12
    assert BimInspection.objects.count() == 12


def test_unknown_or_foreign_element_is_refused(bim, owner, admin):
    other = save_bim(make_site(admin, floors=5, username="boshqa_firma", company_tin="305999999", site_permit_number="B-2"), upload(GEOMETRY))
    with pytest.raises(ValidationError):
        move(bim, owner, "in_progress", keys=["3GeoNOPE00000000000000"])
    with pytest.raises(ValidationError):
        move(bim, owner, "in_progress", keys=[])
    move(other, owner, "in_progress")                             # same GlobalId, another site: its own row
    assert element(bim).status == "not_started" and element(other).status == "in_progress"


def test_element_no_longer_in_the_model_cannot_change(bim, owner):
    BimElement.objects.filter(pk=element(bim).pk).update(in_model=False)
    with pytest.raises(BimStateError, match="hozirgi modelda yo'q"):
        move(bim, owner, "in_progress")


def test_bad_status_and_long_note_are_refused(bim, owner):
    with pytest.raises(ValidationError) as exc:
        move(bim, owner, "done")
    assert "status" in exc.value.message_dict
    with pytest.raises(ValidationError) as exc:
        move(bim, owner, "in_progress", note="x" * 2001)
    assert "note" in exc.value.message_dict


def test_evidence_is_stored_under_a_random_name(bim, owner, tmp_path):
    (entry,) = move(bim, owner, "in_progress", files=[SimpleUploadedFile("ustun foto.png", PNG + b"rasm"),
                                                      SimpleUploadedFile("akt.pdf", PDF + b"akt")])
    stored = list(entry.evidence.all())
    assert [(e.name, e.size) for e in stored] == [("ustun foto.png", 12), ("akt.pdf", 12)]
    assert all(e.file.name.startswith("documents/bim-evidence/") and "foto" not in e.file.name for e in stored)
    assert all((tmp_path / e.file.name).exists() for e in stored)


@pytest.mark.parametrize("files, field", [
    ([SimpleUploadedFile("virus.exe", b"MZ")], "files"),
    ([SimpleUploadedFile("rasm.png", PDF + b"x")], "files"),       # the name says PNG, the content is a PDF
    ([SimpleUploadedFile(f"r{i}.png", PNG) for i in range(6)], "files"),
])
def test_bad_evidence_is_refused_and_nothing_is_written(bim, owner, tmp_path, files, field):
    with pytest.raises(ValidationError) as exc:
        move(bim, owner, "in_progress", files=files)
    assert field in exc.value.message_dict
    assert not BimInspection.objects.exists() and not (tmp_path / "documents" / "bim-evidence").exists()


def test_evidence_goes_with_one_element_only(bim, owner):
    keys = list(BimElement.objects.filter(bim=bim, floor=1)[:2].values_list("global_id", flat=True))
    with pytest.raises(ValidationError) as exc:
        move(bim, owner, "in_progress", keys=keys, files=[SimpleUploadedFile("r.png", PNG)])
    assert "files" in exc.value.message_dict


def test_files_are_removed_when_the_entry_is_not_saved(bim, owner, tmp_path, monkeypatch):
    def broken(self, *args, **kwargs):
        raise RuntimeError("disk")
    monkeypatch.setattr(BimEvidence, "save", broken)
    with pytest.raises(RuntimeError):
        move(bim, owner, "in_progress", files=[SimpleUploadedFile("r.png", PNG + b"x")])
    folder = tmp_path / "documents" / "bim-evidence"
    assert not folder.exists() or not list(folder.iterdir())
    assert element(bim).status == "not_started"


def test_database_refuses_a_rejection_without_a_note(bim, owner):
    with pytest.raises(IntegrityError), transaction.atomic():
        BimInspection.objects.create(element=element(bim), previous_status="under_review", status="rejected",
                                     note="  ", author=owner)


def test_author_cannot_be_deleted_alone_while_on_record(bim, owner, django_user_model):
    from django.db.models import RestrictedError
    move(bim, owner, "in_progress")
    someone = django_user_model.objects.create_user(username="yozuvchi", password="Str0ngPass!")
    BimInspection.objects.update(author=someone)
    with pytest.raises(RestrictedError):
        someone.delete()


def test_deleting_the_whole_company_takes_the_history_along(bim, owner):
    move(bim, owner, "in_progress")                                # 22.0: was blocked by PROTECT before
    owner.delete()
    assert not BimInspection.objects.exists() and not BimElement.objects.exists()


@pytest.mark.django_db(transaction=True)   # migrations change the schema: they cannot run inside a test transaction
def test_migrations_go_back_and_forward():
    from django.db import connection
    from django.db.migrations.executor import MigrationExecutor
    tables = ("management_bimelement", "management_biminspection", "management_bimevidence")
    executor = MigrationExecutor(connection)
    try:
        executor.migrate([("management", "0015_bim_storey_step_ids")])
        assert not set(tables) & set(connection.introspection.table_names())
    finally:
        executor = MigrationExecutor(connection)
        executor.migrate(executor.loader.graph.leaf_nodes())
    assert set(tables) <= set(connection.introspection.table_names())
