"""21.1: each element's fingerprint — the same however the file numbers its entities, different when the element's
geometry or placement changes. 21.2: every accepted upload is kept as a numbered version; an old one can be made
current again (as a new version)."""
import importlib
import re
from pathlib import Path

import pytest
from django.apps import apps
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction

from management.ifc import read_ifc
from management.models import (BimElement, BimModel, BimStateError, BimVersion, compare_versions, record_inspection,
                               restore_bim_version, save_bim)
from test_bim_rules import SAMPLES, bim_files, make_site, upload

pytestmark = pytest.mark.django_db
MIGRATION = importlib.import_module("management.migrations.0019_fill_bim_versions")

GEOMETRY = (SAMPLES / "geometriya_bino.ifc").read_bytes().replace(b"\r\n", b"\n")   # line regexes below
COLUMN = "3Geog10000000000000000"          # Ustun K-1.1
WALL = "3Geok00000000000000000"            # Devor D-1.1
ENTITY = re.compile(rb"^#(\d+)=(\w+)\((.*)\);$", re.M)


def prints(data: bytes) -> dict[str, tuple[str, str]]:
    """GlobalId -> (name, fingerprint) for every element of the file."""
    return {item.key: (item.name, item.fingerprint)
            for building in read_ifc(data).buildings for storey in building.storeys for item in storey.items}


def entity(data: bytes, entity_id: int) -> bytes:
    return re.search(rb"^#%d=.*;$" % entity_id, data, re.M).group(0)


def replace(data: bytes, entity_id: int, old: bytes, new: bytes) -> bytes:
    line = entity(data, entity_id)
    assert line.count(old) == 1
    return data.replace(line, line.replace(old, new))


def refs(data: bytes, entity_id: int) -> list[int]:
    return [int(n) for n in re.findall(rb"#(\d+)", ENTITY.match(entity(data, entity_id)).group(3))]


def element_id(data: bytes, key: str) -> int:
    return int(re.search(rb"^#(\d+)=\w+\('%s'" % key.encode(), data, re.M).group(1))


def point_of(data: bytes, key: str) -> int:
    """The element's IfcLocalPlacement -> IfcAxis2Placement3D -> IfcCartesianPoint."""
    placement = refs(data, element_id(data, key))[0]       # ObjectPlacement is the first reference
    axis = refs(data, placement)[-1]                        # RelativePlacement
    return refs(data, axis)[0]                              # Location


def changed(before: dict, after: dict) -> set[str]:
    return {key for key in before if before[key][1] != after[key][1]}


def test_every_element_of_the_sample_has_its_own_fingerprint():
    found = prints(GEOMETRY)
    assert len(found) == 110 and len({fp for _, fp in found.values()}) == 110
    assert all(re.fullmatch(r"[0-9a-f]{16}", fp) for _, fp in found.values())


def test_renumbered_and_reordered_file_gives_the_same_fingerprints():
    head, data = GEOMETRY.split(b"DATA;\n", 1)
    body, tail = data.split(b"ENDSEC;", 1)
    assert b"#" not in b"".join(re.findall(rb"'[^']*'", body))     # no "#" inside strings: safe to renumber
    shifted = re.sub(rb"#(\d+)", lambda m: b"#%d" % (int(m.group(1)) + 5000), body)
    reordered = b"\n".join(reversed(shifted.strip().split(b"\n"))) + b"\n"
    assert prints(head + b"DATA;\n" + reordered + b"ENDSEC;" + tail) == prints(GEOMETRY)


def test_moving_one_column_changes_only_its_fingerprint():
    point = point_of(GEOMETRY, COLUMN)
    coords = ENTITY.match(entity(GEOMETRY, point)).group(3)             # (x,y,z)
    shifted = re.sub(rb"^\((-?[\d.]+)", lambda m: b"(%r" % (float(m.group(1)) + 0.1), coords)
    assert shifted != coords
    moved = replace(GEOMETRY, point, coords, shifted)                     # 10 cm along x
    assert changed(prints(GEOMETRY), prints(moved)) == {COLUMN}


def test_thicker_wall_changes_its_fingerprint():
    shape = refs(GEOMETRY, element_id(GEOMETRY, WALL))[1]          # Representation
    representation = refs(GEOMETRY, shape)[0]
    solid = refs(GEOMETRY, representation)[-1]
    profile = refs(GEOMETRY, solid)[0]
    thicker = replace(GEOMETRY, profile, b",0.3)", b",0.4)")
    assert changed(prints(GEOMETRY), prints(thicker)) == {WALL}


def test_a_new_name_is_not_a_new_shape():
    renamed = replace(GEOMETRY, element_id(GEOMETRY, WALL), b"'Devor D-1.1'", b"'Devor D-1.1 (yangi)'")
    before, after = prints(GEOMETRY), prints(renamed)
    assert after[WALL] == ("Devor D-1.1 (yangi)", before[WALL][1])


def test_rounding_noise_and_number_spelling_are_ignored():
    point = point_of(GEOMETRY, COLUMN)
    line = entity(GEOMETRY, point)
    numbers = ENTITY.match(line).group(3)
    noisy = re.sub(rb"(-?\d+\.\d*)", lambda m: repr(float(m.group(1)) + 1e-9).encode(), numbers)
    assert noisy != numbers
    assert prints(replace(GEOMETRY, point, numbers, noisy)) == prints(GEOMETRY)


SMALL = b"""ISO-10303-21;
HEADER;
FILE_SCHEMA(('IFC4'));
ENDSEC;
DATA;
#1=IFCBUILDING('B0000000000000000000001',$,'Bino',$,$,$,$,$,.ELEMENT.,$,$,$);
#2=IFCBUILDINGSTOREY('S0000000000000000000001',$,'1-qavat',$,$,$,$,$,.ELEMENT.,0.);
#3=IFCRELAGGREGATES('R0000000000000000000001',$,$,$,#1,(#2));
#4=IFCOWNERHISTORY(#5,$,$,.ADDED.,$,$,$,1700000000);
#5=IFCPERSON($,'Eksportchi',$,$,$,$,$,$);
#6=IFCWALL('W0000000000000000000001',#4,'Devor',$,$,#7,#99,$,$);
#7=IFCLOCALPLACEMENT(#8,$);
#8=IFCLOCALPLACEMENT(#7,$);
#9=IFCRELCONTAINEDINSPATIALSTRUCTURE('R0000000000000000000002',$,$,$,(#6),#2);
ENDSEC;
END-ISO-10303-21;
"""


def test_owner_history_is_export_noise():
    later = SMALL.replace(b"1700000000", b"1800000000").replace(b"'Eksportchi'", b"'Boshqa odam'")
    assert prints(later) == prints(SMALL)


def test_a_loop_or_a_missing_entity_does_not_hang_or_fail():
    (name, fingerprint), = prints(SMALL).values()     # #7 <-> #8 loop, #99 missing
    assert name == "Devor" and fingerprint


def test_a_very_deep_chain_does_not_hit_the_recursion_limit():
    chain = b"".join(b"#%d=IFCLOCALPLACEMENT(#%d,$);\n" % (n, n + 1) for n in range(100, 5100))
    deep = SMALL.replace(b"#7=IFCLOCALPLACEMENT(#8,$);", b"#7=IFCLOCALPLACEMENT(#100,$);").replace(
        b"#9=IFCREL", chain + b"#5100=IFCLOCALPLACEMENT($,$);\n#9=IFCREL")
    assert prints(deep)


# --- 21.2 versions -----------------------------------------------------------------------------

@pytest.fixture(autouse=True)
def temp_media(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path


@pytest.fixture
def admin(django_user_model):
    return django_user_model.objects.create_superuser(username="platform_admin", password="Str0ngPass!")


@pytest.fixture
def site(admin):
    return make_site(admin, floors=5)


@pytest.fixture
def owner(site):
    return site.company.user


@pytest.fixture
def bim(site, owner):
    return save_bim(site, upload(GEOMETRY), author=owner, note="  Birinchi loyiha  ")


def renamed_wall() -> bytes:
    return replace(GEOMETRY, element_id(GEOMETRY, WALL), b"'Devor D-1.1'", b"'Devor D-1.1 (yangi)'")


def test_first_upload_is_version_one_with_its_elements(bim, owner):
    (version,) = bim.versions.all()
    assert (version.number, version.uploaded_by, version.note, version.restored_from) == (1, owner, "Birinchi loyiha",
                                                                                          None)
    assert version.file.name == bim.file.name and version.building_name == bim.building_name
    assert version.storeys == bim.storeys and len(version.elements) == 110
    assert version.elements[WALL] == ["IFCWALL", "Devor D-1.1", 1, prints(GEOMETRY)[WALL][1]]


def test_next_upload_is_the_next_version_and_the_old_file_stays(bim, owner, tmp_path):
    first_file = bim.file.name
    bim = save_bim(bim.site, upload(renamed_wall()), author=owner)
    assert list(bim.versions.values_list("number", flat=True)) == [1, 2]
    latest = bim.versions.get(number=2)
    assert latest.file.name == bim.file.name != first_file and (tmp_path / first_file).exists()
    assert latest.elements[WALL][1] == "Devor D-1.1 (yangi)" and latest.note == ""
    assert bim.versions.get(number=1).elements[WALL][1] == "Devor D-1.1"


def test_refused_upload_makes_no_version_and_leaves_no_file(bim, owner, tmp_path):
    with pytest.raises(ValidationError):
        save_bim(bim.site, upload(SAMPLES.joinpath("namuna_bino.ifc").read_bytes()), author=owner)  # 9 storeys
    assert bim.versions.count() == 1 and bim_files(tmp_path) == [Path(bim.file.name).name]


def test_failure_after_the_file_is_written_removes_it_and_keeps_everything(bim, owner, tmp_path, monkeypatch):
    def broken(building):
        raise RuntimeError("disk full")
    monkeypatch.setattr("management.models.element_snapshot", broken)
    with pytest.raises(RuntimeError):
        save_bim(bim.site, upload(renamed_wall()), author=owner)
    bim.refresh_from_db()
    assert bim.versions.count() == 1 and bim_files(tmp_path) == [Path(bim.file.name).name]
    assert BimElement.objects.get(bim=bim, global_id=WALL).name == "Devor D-1.1"


def test_too_long_note_is_refused_before_anything_is_written(bim, owner, tmp_path):
    with pytest.raises(ValidationError) as exc:
        save_bim(bim.site, upload(renamed_wall()), author=owner, note="x" * 501)
    assert "note" in exc.value.message_dict and bim.versions.count() == 1 and len(bim_files(tmp_path)) == 1


def test_restoring_uploads_the_old_file_again_as_a_new_version(bim, owner, tmp_path):
    save_bim(bim.site, upload(renamed_wall()), author=owner)
    restored = restore_bim_version(bim.versions.get(number=1), owner)
    latest = restored.versions.get(number=3)
    assert (latest.restored_from, latest.note, latest.uploaded_by) == (1, "1-versiya tiklandi", owner)
    assert latest.elements == restored.versions.get(number=1).elements
    assert restored.file.name == latest.file.name and (tmp_path / latest.file.name).read_bytes() == GEOMETRY
    assert BimElement.objects.get(bim=bim, global_id=WALL).name == "Devor D-1.1"
    assert len(bim_files(tmp_path)) == 3                          # a copy: each version keeps its own file


def test_the_current_version_cannot_be_restored(bim, owner):
    with pytest.raises(BimStateError):
        restore_bim_version(bim.versions.get(), owner)


def test_restoring_a_version_whose_file_is_gone_is_refused(bim, owner, tmp_path):
    save_bim(bim.site, upload(renamed_wall()), author=owner)
    first = bim.versions.get(number=1)
    (tmp_path / first.file.name).unlink()
    with pytest.raises(ValidationError) as exc:
        restore_bim_version(first, owner)
    assert exc.value.message_dict["file"] == ["1-versiya fayli topilmadi."] and bim.versions.count() == 2


def test_database_keeps_numbers_unique_and_restores_pointing_back(bim):
    version = bim.versions.get()
    for number, restored_from in ((1, None), (2, 2)):
        with pytest.raises(IntegrityError), transaction.atomic():
            BimVersion.objects.create(bim=bim, number=number, file=version.file.name, schema="IFC4",
                                      building_name="B", restored_from=restored_from)


def test_uploader_cannot_be_deleted_alone_while_on_record(bim, django_user_model):
    from django.db.models import RestrictedError
    someone = django_user_model.objects.create_user(username="yuklovchi", password="Str0ngPass!")
    BimVersion.objects.filter(bim=bim).update(uploaded_by=someone)
    with pytest.raises(RestrictedError):
        someone.delete()


def test_deleting_the_whole_company_takes_its_versions_along(bim, owner):
    owner.delete()                                       # user -> company -> site -> model -> versions
    assert not BimVersion.objects.exists() and not BimModel.objects.exists()


def test_migration_makes_version_one_of_an_older_model(bim):
    BimVersion.objects.all().delete()
    MIGRATION.fill(apps, None)
    version = BimVersion.objects.get()
    assert (version.number, version.uploaded_by, version.file.name) == (1, None, bim.file.name)
    assert version.uploaded_at == BimModel.objects.get().uploaded_at
    assert version.elements[WALL] == ["IFCWALL", "Devor D-1.1", 1, prints(GEOMETRY)[WALL][1]]
    MIGRATION.fill(apps, None)                                    # run again: nothing doubles
    assert BimVersion.objects.count() == 1
    MIGRATION.empty(apps, None)
    assert not BimVersion.objects.exists() and BimModel.objects.exists()


def test_migration_uses_the_rows_when_the_file_is_gone(bim, tmp_path):
    BimVersion.objects.all().delete()
    (tmp_path / bim.file.name).unlink()
    MIGRATION.fill(apps, None)
    elements = BimVersion.objects.get().elements
    assert len(elements) == 110 and elements[WALL] == ["IFCWALL", "Devor D-1.1", 1, ""]


@pytest.mark.django_db(transaction=True)   # migrations change the schema: they cannot run inside a test transaction
def test_migrations_go_back_and_forward():
    from django.db import connection
    from django.db.migrations.executor import MigrationExecutor
    executor = MigrationExecutor(connection)
    try:
        executor.migrate([("management", "0017_fill_bim_elements")])
        assert "management_bimversion" not in connection.introspection.table_names()
    finally:
        executor = MigrationExecutor(connection)
        executor.migrate(executor.loader.graph.leaf_nodes())
    assert "management_bimversion" in connection.introspection.table_names()


# --- 21.3 comparing two versions ---------------------------------------------------------------

COLUMN_2 = "3Geos10000000000000000"        # Ustun K-1.2
NEW_ID = "3GeoNEW000000000000000"


def second_version() -> bytes:
    """K-1.1 moved 10 cm, D-1.1 renamed, K-1.2 replaced by a new element (another GlobalId) — nothing else."""
    point = point_of(GEOMETRY, COLUMN)
    coords = ENTITY.match(entity(GEOMETRY, point)).group(3)
    data = replace(GEOMETRY, point, coords, re.sub(rb"^\((-?[\d.]+)", lambda m: b"(%r" % (float(m.group(1)) + 0.1),
                                                     coords))
    data = replace(data, element_id(data, WALL), b"'Devor D-1.1'", b"'Devor D-1.1 (yangi)'")
    return replace(data, element_id(data, COLUMN_2), COLUMN_2.encode(), NEW_ID.encode())


def accept(bim, owner, keys, until="completed"):
    for status in ("in_progress", "under_review", "completed"):
        record_inspection(bim, list(keys), owner, status, may_decide=True)
        if status == until:
            return


@pytest.fixture
def versions(bim, owner):
    save_bim(bim.site, upload(second_version()), author=owner)
    return bim.versions.get(number=1), bim.versions.get(number=2)


def test_comparison_lists_what_was_added_removed_and_changed(versions):
    result = compare_versions(*versions)
    assert (result["from"], result["to"], result["unchanged"]) == (1, 2, 107)
    assert [(r["global_id"], r["name"]) for r in result["added"]] == [(NEW_ID, "Ustun K-1.2")]
    assert [(r["global_id"], r["floor"]) for r in result["removed"]] == [(COLUMN_2, 1)]
    changed = {r["global_id"]: r for r in result["changed"]}
    assert set(changed) == {COLUMN, WALL}
    assert changed[COLUMN]["changes"] == ["shape"] and changed[WALL]["changes"] == ["name"]
    assert changed[WALL]["before"] == {"ifc_type": "IFCWALL", "name": "Devor D-1.1", "floor": 1}
    assert not any(r["attention"] for part in ("added", "removed", "changed") for r in result[part])


def test_accepted_work_that_changed_or_disappeared_needs_attention_and_keeps_its_status(bim, owner):
    accept(bim, owner, [COLUMN, WALL])                               # WALL: only its name will change
    accept(bim, owner, [COLUMN_2], until="under_review")             # COLUMN_2: will be removed
    save_bim(bim.site, upload(second_version()), author=owner)
    old, new = bim.versions.get(number=1), bim.versions.get(number=2)
    result = compare_versions(old, new)
    flagged = {r["global_id"]: r["status"] for part in ("removed", "changed") for r in result[part] if r["attention"]}
    assert flagged == {COLUMN: "completed", COLUMN_2: "under_review"}
    assert BimElement.objects.get(bim=old.bim, global_id=COLUMN).status == "completed"   # nothing decided for them


def test_a_version_compared_with_itself_or_backwards(versions):
    old, new = versions
    same = compare_versions(new, new)
    assert (same["added"], same["removed"], same["changed"], same["unchanged"]) == ([], [], [], 110)
    back = compare_versions(new, old)
    assert [r["global_id"] for r in back["added"]] == [COLUMN_2]
    assert [r["global_id"] for r in back["removed"]] == [NEW_ID]


def test_without_fingerprints_shapes_are_not_compared(versions):
    old, new = versions
    old.elements = {key: [*data[:3], ""] for key, data in old.elements.items()}
    old.save()
    changed = {r["global_id"]: r["changes"] for r in compare_versions(old, new)["changed"]}
    assert changed == {WALL: ["name"]}
