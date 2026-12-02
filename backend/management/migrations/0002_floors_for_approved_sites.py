"""Sites approved before floors existed get their "plan" floors now (new approvals get them via a signal).

Uses the historical models on purpose: a migration must keep working even after the model code changes.
Safe to run twice: existing floor numbers are skipped.
"""
from django.db import migrations


def create_missing_floors(apps, schema_editor):
    ConstructionSite = apps.get_model("sites", "ConstructionSite")
    Floor = apps.get_model("management", "Floor")
    for site in ConstructionSite.objects.filter(status="approved"):
        existing = set(Floor.objects.filter(site=site).values_list("number", flat=True))
        Floor.objects.bulk_create(
            [Floor(site=site, number=n) for n in range(1, site.floors + 1) if n not in existing])


class Migration(migrations.Migration):

    dependencies = [
        ("management", "0001_initial"),
        ("sites", "0003_alter_constructionsite_options_and_more"),
    ]

    # Reverse is a no-op: undoing 0001 drops the whole table anyway.
    operations = [migrations.RunPython(create_missing_floors, migrations.RunPython.noop)]
