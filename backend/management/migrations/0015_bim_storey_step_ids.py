"""17.4: give the storeys of models uploaded before Phase 17 their IFC step id (#n), read again from the stored file.

Only adds the missing "step_id" key; names, elevations and element counts stay as they were. A model whose file is
missing or no longer matches (another number of storeys) is left without it: the 3D view then falls back to the
schematic drawing. Reverse: removes the key again.
"""
from django.db import migrations


def add_step_ids(apps, schema_editor):
    from management.ifc import IfcError, read_ifc   # the pure reader; no models are imported from the app

    BimModel = apps.get_model("management", "BimModel")
    for bim in BimModel.objects.all():
        if not bim.storeys or all("step_id" in s for s in bim.storeys):
            continue
        try:
            with bim.file.open("rb") as handle:
                buildings = read_ifc(handle.read()).buildings
        except (OSError, IfcError, ValueError):
            continue
        building = next((b for b in buildings if b.key[:64] == bim.building_key), None)
        if building is None and len(buildings) == 1:
            building = buildings[0]
        if building is None or len(building.storeys) != len(bim.storeys):
            continue
        bim.storeys = [{**stored, "step_id": read.step_id} for stored, read in zip(bim.storeys, building.storeys)]
        bim.save(update_fields=["storeys"])


def remove_step_ids(apps, schema_editor):
    BimModel = apps.get_model("management", "BimModel")
    for bim in BimModel.objects.all():
        if any("step_id" in s for s in bim.storeys):
            bim.storeys = [{k: v for k, v in s.items() if k != "step_id"} for s in bim.storeys]
            bim.save(update_fields=["storeys"])


class Migration(migrations.Migration):

    dependencies = [
        ('management', '0014_purchase_order'),
    ]

    operations = [
        migrations.RunPython(add_step_ids, remove_step_ids),
    ]
