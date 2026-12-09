"""13.3: a company edits its own approved site — work fields only, at once, every save on record."""
import threading
from datetime import timedelta
from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.db import connection
from django.http import Http404
from rest_framework.exceptions import ValidationError

from accounts.serializers import RegistrationSerializer
from registration_payload import TODAY, registration_data
from sites.editing import NOT_EDITABLE, NOTHING_CHANGED, edit_site
from sites.models import ConstructionSite, SiteChange, SiteNotApproved

pytestmark = pytest.mark.django_db
REASON = "Investor qo'shimcha mablag' ajratdi"
RIVAL = {"username": "rival", "company_name": "Rival Build", "company_tin": "111222333",
         "site_permit_number": "RX-RIVAL-1"}
D = Decimal


@pytest.fixture(autouse=True)
def temp_media(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path


def admin():
    return get_user_model().objects.filter(is_superuser=True).first() or \
        get_user_model().objects.create_superuser(username="boss", password="Str0ngPass!")


def register(approve=True, **overrides) -> ConstructionSite:
    serializer = RegistrationSerializer(data=registration_data(**overrides))
    assert serializer.is_valid(), serializer.errors
    site = serializer.save()
    return ConstructionSite.review(site.id, admin(), approve=True) if approve else site


@pytest.fixture
def site():
    return register()


def edit(site, data, user=None, company=None):
    return edit_site(company or site.company, site.id, data, user or site.company.user)


def test_sent_fields_change_at_once_and_the_change_is_recorded(site):
    deadline = (TODAY + timedelta(days=600)).isoformat()
    saved, change = edit(site, {"budget_usd": "5000000", "deadline": deadline, "reason": f"  {REASON}  "})
    site.refresh_from_db()
    assert (site.budget_usd, site.deadline.isoformat()) == (D("5000000.00"), deadline)
    assert change.changes == {"budget_usd": ["4500000.00", "5000000.00"],
                              "deadline": [(TODAY + timedelta(days=500)).isoformat(), deadline]}
    assert (change.reason, change.changed_by, change.site) == (REASON, site.company.user, site)
    assert saved.pk == site.pk and SiteChange.objects.count() == 1


def test_fields_not_sent_stay_and_only_what_differs_is_recorded(site):
    _, change = edit(site, {"name": "Yunusobod Siti — Blok A", "total_area_m2": "15000", "reason": REASON})
    assert change.changes == {"total_area_m2": ["14500.00", "15000.00"]}       # same name: not a change
    site.refresh_from_db()
    assert (site.name, site.budget_usd, site.floors) == ("Yunusobod Siti — Blok A", D("4500000.00"), 12)


def test_the_same_value_written_differently_is_not_a_change(site):
    with pytest.raises(ValidationError) as caught:
        edit(site, {"budget_usd": "4500000", "reason": REASON})
    assert caught.value.detail == {"non_field_errors": [NOTHING_CHANGED]}
    assert not SiteChange.objects.exists()


@pytest.mark.parametrize("field, value", [
    ("permit_number", "RX-NEW-1"), ("cadastral_number", "10:00"), ("address", "Boshqa ko'cha"),
    ("latitude", "41.0"), ("site_type", "commercial"), ("status", "pending"), ("company", 99),
])
def test_other_fields_are_refused_by_name_not_silently_ignored(site, field, value):
    with pytest.raises(ValidationError) as caught:
        edit(site, {"budget_usd": "5000000", field: value, "reason": REASON})
    assert caught.value.detail == {field: [NOT_EDITABLE]}
    site.refresh_from_db()
    assert site.budget_usd == D("4500000.00") and not SiteChange.objects.exists()


@pytest.mark.parametrize("reason", [None, "", "    ", "abcd"])
def test_a_reason_of_at_least_5_characters_is_required(site, reason):
    data = {"budget_usd": "5000000"}
    if reason is not None:
        data["reason"] = reason
    with pytest.raises(ValidationError) as caught:
        edit(site, data)
    assert "reason" in caught.value.detail
    assert not SiteChange.objects.exists()


@pytest.mark.parametrize("data, field", [
    ({"budget_usd": "0"}, "budget_usd"),
    ({"budget_usd": "-5"}, "budget_usd"),
    ({"budget_usd": "abc"}, "budget_usd"),
    ({"total_area_m2": "0"}, "total_area_m2"),
    ({"deadline": TODAY.isoformat()}, "deadline"),          # not after the start (start = today)
    ({"deadline": "2026-02-30"}, "deadline"),
    ({"name": ""}, "name"),
    ({"name": "x" * 256}, "name"),
])
def test_bad_values_are_field_errors_and_nothing_changes(site, data, field):
    with pytest.raises(ValidationError) as caught:
        edit(site, {**data, "reason": REASON})
    assert field in caught.value.detail
    site.refresh_from_db()
    assert (site.budget_usd, site.total_area_m2, site.name) == (D("4500000.00"), D("14500.00"), "Yunusobod Siti — Blok A")
    assert not SiteChange.objects.exists()


@pytest.mark.parametrize("approve", [None, False])
def test_only_an_approved_site_is_edited(approve):
    site = register(approve=False)
    if approve is False:
        ConstructionSite.review(site.id, admin(), approve=False, reason="Ruxsatnoma o'qilmaydi")
    with pytest.raises(SiteNotApproved) as caught:
        edit(site, {"budget_usd": "5000000", "reason": REASON})
    assert caught.value.status == ("pending" if approve is None else "rejected")
    assert not SiteChange.objects.exists()


def test_another_companys_or_a_missing_site_is_not_found(site):
    rival = register(**RIVAL)
    with pytest.raises(Http404):
        edit(site, {"budget_usd": "1", "reason": REASON}, company=rival.company, user=rival.company.user)
    with pytest.raises(Http404):
        edit_site(site.company, site.id + 1000, {"budget_usd": "1", "reason": REASON}, site.company.user)
    site.refresh_from_db()
    assert site.budget_usd == D("4500000.00")


def test_a_failed_history_write_leaves_the_site_as_it_was(site, monkeypatch):
    def broken(self, *args, **kwargs):
        raise RuntimeError("disk full")
    monkeypatch.setattr(SiteChange, "save", broken)
    with pytest.raises(RuntimeError):
        edit(site, {"budget_usd": "5000000", "reason": REASON})
    site.refresh_from_db()
    assert site.budget_usd == D("4500000.00")


def test_edits_build_a_chain(site):
    edit(site, {"budget_usd": "5000000", "reason": REASON})
    edit(site, {"budget_usd": "5500000", "reason": "Narxlar oshdi"})
    assert [c.changes["budget_usd"] for c in SiteChange.objects.all()] == [
        ["4500000.00", "5000000.00"], ["5000000.00", "5500000.00"]]


@pytest.mark.django_db(transaction=True)   # real commits, so two connections can see each other
def test_two_edits_at_once_are_applied_one_after_the_other(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path
    site = register()
    start = threading.Barrier(2)
    errors = []

    def send(amount):
        try:
            start.wait()
            edit(site, {"budget_usd": amount, "reason": REASON})
        except Exception as e:   # noqa: BLE001 - reported below
            errors.append(e)
        finally:
            connection.close()

    threads = [threading.Thread(target=send, args=(a,)) for a in ("5000000", "6000000")]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=10)
    assert errors == []
    first, second = (c.changes["budget_usd"] for c in SiteChange.objects.all())
    assert first[0] == "4500000.00" and second[0] == first[1]      # the second saw the first: no lost update
    site.refresh_from_db()
    assert f"{site.budget_usd:.2f}" == second[1]
