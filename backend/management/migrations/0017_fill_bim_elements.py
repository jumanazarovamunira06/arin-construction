"""20.1: the elements of models uploaded before Phase 20, read again from the stored file (as 0015 did for the
storeys' step ids). Every element starts "not started"; nothing else changes. A model whose file is missing or no
longer matches its storeys is left without elements: they appear with the next upload. Reverse: removes the rows.
"""
from django.db import migrations


def fill(apps, schema_editor):
    from management.ifc import IfcError, read_ifc   # the pure reader; no models are imported from the app

    BimModel = apps.get_model("management", "BimModel")
    BimElement = apps.get_model("management", "BimElement")
    for bim in BimModel.objects.all():
        if BimElement.objects.filter(bim=bim).exists():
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
        seen = {}
        for number, storey in enumerate(building.storeys, start=1):
            for item in storey.items:
                if len(item.key) <= 64:
                    seen.setdefault(item.key, BimElement(bim=bim, global_id=item.key, ifc_type=item.ifc_type[:64],
                                                         name=item.name[:255], floor=number))
        BimElement.objects.bulk_create(seen.values(), batch_size=1000)


def empty(apps, schema_editor):
    apps.get_model("management", "BimElement").objects.all().delete()


class Migration(migrations.Migration):

    dependencies = [
        ('management', '0016_bim_elements'),
    ]

    operations = [
        migrations.RunPython(fill, empty),
    ]
