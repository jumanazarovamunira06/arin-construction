"""22.2: materials and purchase orders leave journal entries — one per successful change, with who, the site and
readable words; a refused change leaves none, and if the entry cannot be saved the change is undone."""
from datetime import timedelta

import pytest
from django.utils import timezone
from rest_framework_simplejwt.tokens import AccessToken

from activity.models import ActivityEntry
from management.models import Material, add_supplier
from test_bim_elements_api import member
from test_bim_rules import make_site

pytestmark = pytest.mark.django_db
TODAY = timezone.localdate()


@pytest.fixture
def admin(django_user_model):
    return django_user_model.objects.create_superuser(username="platform_admin", password="Str0ngPass!")


@pytest.fixture
def site(admin):
    return make_site(admin, floors=5)


@pytest.fixture
def people(site):
    return {"owner": site.company.user, "foreman": member(site, "foreman", "prorab", [site]),
            "accountant": member(site, "accountant", "hisobchi")}


def call(client, user, method, path, data=None):
    auth = {"HTTP_AUTHORIZATION": f"Bearer {AccessToken.for_user(user)}"}
    return getattr(client, method)(f"/api/{path}", data or {}, content_type="application/json", **auth)


def entries():
    return list(ActivityEntry.objects.order_by("id").values_list("actor_name", "action", "summary"))


def last():
    return ActivityEntry.objects.order_by("-id").first()


@pytest.fixture
def cement(client, site, people):
    response = call(client, people["foreman"], "post", f"sites/{site.pk}/materials/",
                    {"name": "Sement M400", "unit": "t", "price_usd": "95"})
    assert response.status_code == 201
    return Material.objects.get(site=site, name="Sement M400")


def test_adding_a_material_is_recorded_with_the_foreman_and_the_site(cement, site):
    entry = last()
    assert (entry.actor_name, entry.actor_role, entry.site, entry.action) == ("Prorab Aka", "foreman", site,
                                                                              "material.added")
    assert entry.summary == "Material qo'shildi: Sement M400 (t), narxi 95 $"
    assert entry.details["material_id"] == cement.pk


def test_a_refused_change_leaves_no_entry(client, site, people, cement):
    before = entries()
    assert call(client, people["foreman"], "post", f"sites/{site.pk}/materials/", {"name": ""}).status_code == 400
    assert call(client, people["foreman"], "post", f"sites/{site.pk}/materials/{cement.pk}/movements/",
                {"kind": "usage", "quantity": 5}).status_code == 400            # nothing in stock to use
    assert call(client, people["accountant"], "post", f"sites/{site.pk}/materials/",
                {"name": "X", "unit": "t"}).status_code == 403                  # not the accountant's work
    assert entries() == before


def test_an_edit_records_only_what_changed_and_no_change_records_nothing(client, site, people, cement):
    path = f"sites/{site.pk}/materials/{cement.pk}/"
    assert call(client, people["owner"], "patch", path, {"price_usd": "97.5"}).status_code == 200
    entry = last()
    assert (entry.action, entry.summary) == ("material.edited", "Material tahrirlandi: Sement M400")
    assert entry.details["changes"] == {"price_usd": ["95", "97.5"]}
    count = ActivityEntry.objects.count()
    assert call(client, people["owner"], "patch", path, {"price_usd": "97.50"}).status_code == 200
    assert ActivityEntry.objects.count() == count


def test_movements_and_their_removal(client, site, people, cement):
    book = f"sites/{site.pk}/materials/{cement.pk}/movements/"
    assert call(client, people["foreman"], "post", book, {"kind": "receipt", "quantity": "12.5",
                                                          "date": TODAY.isoformat()}).status_code == 201
    assert last().summary == f"Sement M400: +12.5 t keldi ({TODAY:%d.%m.%Y})"
    assert call(client, people["foreman"], "post", book, {"kind": "usage", "quantity": 2}).status_code == 201
    usage = last()
    assert usage.summary == f"Sement M400: −2 t ishlatildi ({TODAY:%d.%m.%Y})" and usage.details["kind"] == "usage"
    movement_id = cement.movements.get(kind="usage").pk
    assert call(client, people["owner"], "delete", f"sites/{site.pk}/movements/{movement_id}/").status_code == 200
    entry = last()
    assert (entry.actor_role, entry.action) == ("owner", "material.movement_deleted")
    assert entry.summary == f"Yozuv o'chirildi — Sement M400: −2 t ishlatildi ({TODAY:%d.%m.%Y})"


def test_deleting_a_material_keeps_its_name_in_the_journal(client, site, people):
    call(client, people["foreman"], "post", f"sites/{site.pk}/materials/", {"name": "Qum", "unit": "m3"})
    sand = Material.objects.get(name="Qum")
    assert call(client, people["foreman"], "delete", f"sites/{site.pk}/materials/{sand.pk}/").status_code == 204
    assert (last().action, last().summary) == ("material.deleted", "Material o'chirildi: Qum")


def test_orders_placed_received_and_cancelled(client, site, people, cement):
    seller = add_supplier(site.company, {"name": "Sement Savdo"})
    order = {"supplier": seller.pk, "quantity": 20, "price_usd": "92.50",
             "expected_date": (TODAY + timedelta(days=3)).isoformat()}
    response = call(client, people["accountant"], "post", f"sites/{site.pk}/materials/{cement.pk}/orders/", order)
    assert response.status_code == 201
    placed = last()
    assert (placed.actor_role, placed.action) == ("accountant", "order.placed")
    assert placed.summary == (f"Buyurtma berildi: Sement M400 20 t, Sement Savdo, 92.5 $ dan, kutilmoqda "
                              f"{TODAY + timedelta(days=3):%d.%m.%Y}")
    first = response.json()["id"]
    assert call(client, people["foreman"], "post", f"sites/{site.pk}/orders/{first}/receive/").status_code == 200
    assert (last().actor_role, last().summary) == ("foreman", "Buyurtma keldi: Sement M400 20 t, Sement Savdo")
    count = ActivityEntry.objects.count()
    assert call(client, people["owner"], "post", f"sites/{site.pk}/orders/{first}/cancel/").status_code == 409
    assert ActivityEntry.objects.count() == count                       # refused: no entry
    second = call(client, people["owner"], "post", f"sites/{site.pk}/materials/{cement.pk}/orders/", order).json()["id"]
    assert call(client, people["owner"], "post", f"sites/{site.pk}/orders/{second}/cancel/").status_code == 200
    assert last().action == "order.cancelled"


def test_if_the_entry_cannot_be_saved_the_change_is_undone(client, site, people, monkeypatch):
    def broken(*args, **kwargs):
        raise RuntimeError("journal down")
    monkeypatch.setattr("activity.models.record", broken)
    client.raise_request_exception = False
    response = call(client, people["foreman"], "post", f"sites/{site.pk}/materials/", {"name": "Qum", "unit": "m3"})
    assert response.status_code == 500
    assert not Material.objects.filter(name="Qum").exists()
