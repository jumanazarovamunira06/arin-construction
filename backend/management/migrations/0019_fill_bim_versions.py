"""21.2: a model uploaded before Phase 21 becomes its own version 1 — the same stored file, nothing copied or moved.
Its elements are read again from the file to get their fingerprints; if the file is missing or no longer matches,
the element rows are used without fingerprints (such a version can be compared by name, type and floor only).
The uploader was never recorded, so it stays empty. Reverse: removes the versions; the files stay.
"""
from django.db import migrations


def _snapshot(bim, BimElement):
    from management.ifc import IfcError, read_ifc   # the pure reader; no models are imported from the app

    try:
        with bim.file.open("rb") as handle:
            buildings = read_ifc(handle.read()).buildings
    except (OSError, IfcError, ValueError):
        buildings = []
    building = next((b for b in buildings if b.key[:64] == bim.building_key), None)
    if building is None and len(buildings) == 1:
        building = buildings[0]
    if building is not None and len(building.storeys) == len(bim.storeys):
        seen = {}
        for number, storey in enumerate(building.storeys, start=1):
            for item in storey.items:
                if len(item.key) <= 64:
                    seen.setdefault(item.key, [item.ifc_type[:64], item.name[:255], number, item.fingerprint])
        return seen
    return {e.global_id: [e.ifc_type, e.name, e.floor, ""]
            for e in BimElement.objects.filter(bim=bim, in_model=True)}


def fill(apps, schema_editor):
    BimModel = apps.get_model("management", "BimModel")
    BimElement = apps.get_model("management", "BimElement")
    BimVersion = apps.get_model("management", "BimVersion")
    for bim in BimModel.objects.all():
        if BimVersion.objects.filter(bim=bim).exists():
            continue
        BimVersion.objects.create(
            bim=bim, number=1, file=bim.file.name, schema=bim.schema, building_key=bim.building_key,
            building_name=bim.building_name, storeys=bim.storeys, elements=_snapshot(bim, BimElement),
            uploaded_at=bim.uploaded_at)


def empty(apps, schema_editor):
    apps.get_model("management", "BimVersion").objects.all().delete()


class Migration(migrations.Migration):

    dependencies = [
        ('management', '0018_bim_versions'),
    ]

    operations = [
        migrations.RunPython(fill, empty),
    ]
