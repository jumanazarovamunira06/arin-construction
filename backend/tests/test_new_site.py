"""12.4: a registered company sends the application for its next site."""
import threading

import pytest
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connection
from django.db.models.signals import post_save
from rest_framework.exceptions import ValidationError

from accounts.serializers import RegistrationSerializer
from registration_payload import PDF, registration_data
from sites.application import PERMIT_TAKEN, NewSiteSerializer
from sites.models import ConstructionSite, SiteReview

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def temp_media(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path


def stored_files(root):
    return sorted(p for p in root.rglob("*") if p.is_file())


def register(**overrides) -> ConstructionSite:
    serializer = RegistrationSerializer(data=registration_data(**overrides))
    assert serializer.is_valid(), serializer.errors
    return serializer.save()


def new_site_data(**overrides):
    data = {
        "site_name": "Chilonzor Park — Blok B",
        "site_type": "residential",
        "site_region": "tashkent_city",
        "site_district": "Chilonzor",
        "site_address": "Bunyodkor shoh ko'chasi 12",
        "site_latitude": "41.285000",
        "site_longitude": "69.204000",
        "site_cadastral_number": "10:02:07:03:01:0101",
        "site_cadastral_document": SimpleUploadedFile("kadastr.pdf", PDF + b"k2"),
        "site_permit_number": "RX-2026-000777",
        "site_permit_date": registration_data()["site_permit_date"],
        "site_permit_document": SimpleUploadedFile("ruxsatnoma.pdf", PDF + b"r2"),
        "site_floors": 9,
        "site_total_area_m2": "8200.00",
        "site_start_date": registration_data()["site_start_date"],
        "site_deadline": registration_data()["site_deadline"],
        "site_budget_usd": "2100000.00",
    }
    data.update(overrides)
    return data


def valid(data) -> NewSiteSerializer:
    serializer = NewSiteSerializer(data=data)
    assert serializer.is_valid(), serializer.errors
    return serializer


@pytest.fixture
def company():
    return register().company


def test_a_new_site_is_saved_as_pending_for_the_company(company):
    site = valid(new_site_data()).save(company=company)
    site.refresh_from_db()
    assert site.company == company and site.status == "pending"
    assert (site.reviewed_by, site.reviewed_at, site.rejection_reason) == (None, None, "")
    assert (site.name, site.permit_number, site.floors) == ("Chilonzor Park — Blok B", "RX-2026-000777", 9)
    assert site.cadastral_document.name.startswith("documents/") and site.permit_document.name
    assert company.sites.count() == 2


def test_the_site_goes_to_the_company_that_sent_it_not_another_one(company):
    rival = register(username="rival", company_name="Rival Build", company_tin="111222333",
                     site_permit_number="RX-RIVAL-1").company
    site = valid(new_site_data()).save(company=company)
    assert site.company_id == company.id
    assert rival.sites.count() == 1


def test_the_response_has_the_same_shape_as_a_site_in_me(company):
    serializer = valid(new_site_data())
    site = serializer.save(company=company)
    assert serializer.data == {"id": site.id, "name": "Chilonzor Park — Blok B", "status": "pending",
                               "rejection_reason": ""}


def test_an_approved_company_can_add_more_and_the_new_one_is_reviewed_on_its_own(company):
    admin = get_user_model().objects.create_superuser(username="boss", password="Str0ngPass!")
    first = ConstructionSite.review(company.sites.get().id, admin, approve=True)
    second = valid(new_site_data()).save(company=company)
    third = valid(new_site_data(site_permit_number="RX-2026-000778", site_name="Blok C")).save(company=company)
    assert [s.status for s in (first, second, third)] == ["approved", "pending", "pending"]
    ConstructionSite.review(second.id, admin, approve=False, reason="Ruxsatnoma muddati o'tgan")
    second.refresh_from_db()
    third.refresh_from_db()
    assert (second.status, third.status) == ("rejected", "pending")
    assert list(SiteReview.objects.filter(site=second).values_list("decision", flat=True)) == ["rejected"]


@pytest.mark.parametrize("overrides, field", [
    ({"site_permit_number": "RX-2026-000123"}, "site_permit_number"),      # the registration's site has it
    ({"site_floors": 0}, "site_floors"),
    ({"site_type": "castle"}, "site_type"),
    ({"site_latitude": "50.0"}, "site_latitude"),
])
def test_rule_errors_use_the_request_field_names(company, overrides, field):
    serializer = NewSiteSerializer(data=new_site_data(**overrides))
    assert not serializer.is_valid()
    assert field in serializer.errors


def test_missing_required_fields_are_reported_and_the_drawings_are_optional(company):
    data = new_site_data()
    del data["site_permit_document"]
    serializer = NewSiteSerializer(data=data)
    assert not serializer.is_valid()
    assert list(serializer.errors) == ["site_permit_document"]
    assert valid(new_site_data()).save(company=company).project_document.name in ("", None)


def test_a_rejected_request_leaves_no_site_and_no_files(company, tmp_path):
    before = stored_files(tmp_path)
    serializer = NewSiteSerializer(data=new_site_data(site_floors=0))
    assert not serializer.is_valid()
    assert company.sites.count() == 1 and stored_files(tmp_path) == before


def test_a_permit_number_taken_after_validation_is_a_field_error_and_its_files_are_removed(company, tmp_path):
    winner = valid(new_site_data())
    loser = valid(new_site_data(site_cadastral_document=SimpleUploadedFile("k.pdf", PDF + b"x"),
                                site_permit_document=SimpleUploadedFile("r.pdf", PDF + b"y")))
    winner.save(company=company)
    before = stored_files(tmp_path)
    with pytest.raises(ValidationError) as caught:
        loser.save(company=company)
    assert caught.value.detail == {"site_permit_number": [PERMIT_TAKEN]}
    assert stored_files(tmp_path) == before
    assert company.sites.count() == 2


def test_any_other_save_failure_also_removes_the_files_and_is_not_hidden(company, tmp_path):
    before = stored_files(tmp_path)
    serializer = valid(new_site_data())

    def broken(sender, instance, created, **kwargs):
        raise RuntimeError("disk full")

    post_save.connect(broken, sender=ConstructionSite, dispatch_uid="test_broken")
    try:
        with pytest.raises(RuntimeError, match="disk full"):
            serializer.save(company=company)
    finally:
        post_save.disconnect(dispatch_uid="test_broken", sender=ConstructionSite)
    assert stored_files(tmp_path) == before
    assert company.sites.count() == 1


@pytest.mark.django_db(transaction=True)   # real commits, so two connections can see each other
def test_two_requests_with_the_same_permit_at_once_save_exactly_one(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path
    company = register().company
    before = len(stored_files(tmp_path))
    serializers_ = [valid(new_site_data(site_cadastral_document=SimpleUploadedFile(f"k{i}.pdf", PDF + b"k%d" % i),
                                        site_permit_document=SimpleUploadedFile(f"r{i}.pdf", PDF + b"r%d" % i)))
                    for i in range(2)]                     # both passed validation: the number was free
    start = threading.Barrier(2)
    results = []

    def send(serializer):
        try:
            start.wait()
            serializer.save(company=company)
            results.append("saved")
        except ValidationError as e:
            results.append(e.detail)
        finally:
            connection.close()

    threads = [threading.Thread(target=send, args=(s,)) for s in serializers_]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=10)
    assert sorted(results, key=str) == sorted(["saved", {"site_permit_number": [PERMIT_TAKEN]}], key=str)
    assert ConstructionSite.objects.filter(permit_number="RX-2026-000777").count() == 1
    assert len(stored_files(tmp_path)) == before + 2       # only the winner's two documents
