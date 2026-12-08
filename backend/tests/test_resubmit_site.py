"""12.5: a company fixes its own rejected application and sends it again."""
import threading

import pytest
from django.contrib.auth import get_user_model
from django.core.files.storage import FileSystemStorage
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connection
from django.db.models.signals import post_save
from django.http import Http404
from rest_framework.exceptions import ValidationError

from accounts.serializers import RegistrationSerializer
from registration_payload import PDF, registration_data
from sites.application import PERMIT_TAKEN, resubmit_site
from sites.models import ConstructionSite, SiteNotRejected, SiteReview

pytestmark = pytest.mark.django_db
REASON = "Kadastr hujjati o'qilmaydi"


@pytest.fixture(autouse=True)
def temp_media(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path


def stored_files(root):
    return sorted(p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file())


def admin():
    return get_user_model().objects.filter(is_superuser=True).first() or \
        get_user_model().objects.create_superuser(username="boss", password="Str0ngPass!")


def register(**overrides) -> ConstructionSite:
    serializer = RegistrationSerializer(data=registration_data(**overrides))
    assert serializer.is_valid(), serializer.errors
    return serializer.save()


def rejected(**overrides) -> ConstructionSite:
    return ConstructionSite.review(register(**overrides).id, admin(), approve=False, reason=REASON)


def fixed_data(**overrides):
    """The application as the company sends it again: no documents unless replaced."""
    data = {k: v for k, v in registration_data().items()
            if k.startswith("site_") and not k.endswith("_document")}
    data["site_name"] = "Yunusobod Siti — Blok A (tuzatilgan)"
    data.update(overrides)
    return data


@pytest.fixture
def site():
    return rejected()


def test_the_fixed_application_goes_back_to_pending_and_the_decision_is_cleared(site):
    result = resubmit_site(site.company, site.id, fixed_data(site_floors=14))
    site.refresh_from_db()
    assert result.pk == site.pk
    assert (site.status, site.rejection_reason, site.reviewed_by, site.reviewed_at) == ("pending", "", None, None)
    assert (site.name, site.floors) == ("Yunusobod Siti — Blok A (tuzatilgan)", 14)
    assert ConstructionSite.objects.count() == 1


def test_the_rejection_stays_in_the_history_and_the_next_decision_is_added(site):
    resubmit_site(site.company, site.id, fixed_data())
    ConstructionSite.review(site.id, admin(), approve=True)
    history = list(SiteReview.objects.filter(site=site).values_list("decision", "reason"))
    assert history == [("rejected", REASON), ("approved", "")]


def test_documents_not_sent_stay_as_they_were(site, tmp_path, django_capture_on_commit_callbacks):
    before = stored_files(tmp_path)
    names = (site.cadastral_document.name, site.permit_document.name)
    with django_capture_on_commit_callbacks(execute=True):
        resubmit_site(site.company, site.id, fixed_data())
    site.refresh_from_db()
    assert (site.cadastral_document.name, site.permit_document.name) == names
    assert stored_files(tmp_path) == before


def test_stored_documents_not_sent_are_not_opened_again(site, monkeypatch):
    """Checking a stored file opens it; on Windows an open file cannot be deleted later (R3 deletes replaced ones)."""
    opened = []
    original_open = FileSystemStorage._open
    monkeypatch.setattr(FileSystemStorage, "_open",
                        lambda self, name, mode="rb": opened.append(name) or original_open(self, name, mode))
    resubmit_site(site.company, site.id, fixed_data())
    assert opened == []


def test_a_replaced_document_is_saved_and_the_old_one_is_deleted_after_commit(
        site, tmp_path, django_capture_on_commit_callbacks):
    old_name = site.cadastral_document.name
    with django_capture_on_commit_callbacks(execute=False) as callbacks:
        resubmit_site(site.company, site.id, fixed_data(
            site_cadastral_document=SimpleUploadedFile("yangi_kadastr.pdf", PDF + b"new")))
        assert (tmp_path / old_name).exists()                 # not before the commit
    for callback in callbacks:
        callback()
    site.refresh_from_db()
    assert site.cadastral_document.name != old_name
    assert site.cadastral_document.read() == PDF + b"new"
    site.cadastral_document.close()
    assert not (tmp_path / old_name).exists()
    assert (tmp_path / site.permit_document.name).exists()   # not replaced: untouched


def test_drawings_can_be_added_on_resubmission(site, django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=True):
        resubmit_site(site.company, site.id, fixed_data(
            site_project_document=SimpleUploadedFile("chizma.pdf", PDF + b"p")))
    site.refresh_from_db()
    assert site.project_document.name.startswith("documents/projects/")


@pytest.mark.parametrize("status", ["pending", "approved"])
def test_only_a_rejected_application_can_be_resubmitted(status):
    site = register()
    if status == "approved":
        ConstructionSite.review(site.id, admin(), approve=True)
    with pytest.raises(SiteNotRejected) as caught:
        resubmit_site(site.company, site.id, fixed_data())
    assert caught.value.status == status
    site.refresh_from_db()
    assert site.status == status and site.name == "Yunusobod Siti — Blok A"


def test_another_companys_or_a_missing_application_is_not_found(site):
    rival = register(username="rival", company_name="Rival Build", company_tin="111222333",
                     site_permit_number="RX-RIVAL-1").company
    with pytest.raises(Http404):
        resubmit_site(rival, site.id, fixed_data())
    with pytest.raises(Http404):
        resubmit_site(site.company, site.id + 1000, fixed_data())
    site.refresh_from_db()
    assert site.status == "rejected"


@pytest.mark.parametrize("overrides, field", [
    ({"site_floors": 0}, "site_floors"),
    ({"site_deadline": "2020-01-01"}, "site_deadline"),
    ({"site_permit_number": "RX-RIVAL-1"}, "site_permit_number"),    # another application has it
])
def test_bad_data_changes_nothing_and_leaves_no_new_files(site, tmp_path, overrides, field):
    register(username="rival", company_name="Rival Build", company_tin="111222333", site_permit_number="RX-RIVAL-1")
    before = stored_files(tmp_path)
    data = fixed_data(site_permit_document=SimpleUploadedFile("r.pdf", PDF + b"x"), **overrides)
    with pytest.raises(ValidationError) as caught:
        resubmit_site(site.company, site.id, data)
    assert field in caught.value.detail
    site.refresh_from_db()
    assert (site.status, site.rejection_reason, site.name) == ("rejected", REASON, "Yunusobod Siti — Blok A")
    assert stored_files(tmp_path) == before


def test_its_own_permit_number_is_not_a_clash(site):
    assert resubmit_site(site.company, site.id, fixed_data()).permit_number == "RX-2026-000123"


def test_a_failed_save_deletes_only_the_new_files_and_is_not_hidden(site, tmp_path):
    before = stored_files(tmp_path)

    def broken(sender, instance, created, **kwargs):
        raise RuntimeError("disk full")

    post_save.connect(broken, sender=ConstructionSite, dispatch_uid="test_broken")
    try:
        with pytest.raises(RuntimeError, match="disk full"):
            resubmit_site(site.company, site.id, fixed_data(
                site_cadastral_document=SimpleUploadedFile("k.pdf", PDF + b"x")))
    finally:
        post_save.disconnect(dispatch_uid="test_broken", sender=ConstructionSite)
    assert stored_files(tmp_path) == before                   # old ones kept, new one gone
    site.refresh_from_db()
    assert site.status == "rejected"


def test_a_permit_number_taken_while_saving_is_a_field_error(site, tmp_path, monkeypatch):
    """Another application takes the number after the check, before the save (the unique index is the last word)."""
    register(username="rival", company_name="Rival Build", company_tin="111222333", site_permit_number="RX-RIVAL-1")
    before = stored_files(tmp_path)
    monkeypatch.setattr(ConstructionSite, "validate_unique", lambda self, exclude=None: None)
    with pytest.raises(ValidationError) as caught:
        resubmit_site(site.company, site.id, fixed_data(
            site_permit_number="RX-RIVAL-1", site_permit_document=SimpleUploadedFile("r.pdf", PDF + b"y")))
    assert caught.value.detail == {"site_permit_number": [PERMIT_TAKEN]}
    assert stored_files(tmp_path) == before
    site.refresh_from_db()
    assert site.status == "rejected"


@pytest.mark.django_db(transaction=True)   # real commits, so two connections can see each other
def test_two_resubmissions_at_once_one_wins_the_other_sees_it_pending(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path
    site = rejected()
    start = threading.Barrier(2)
    results = []

    def send(name):
        try:
            start.wait()
            resubmit_site(site.company, site.id, fixed_data(site_name=name))
            results.append("saved")
        except SiteNotRejected as e:
            results.append(e.status)
        finally:
            connection.close()

    threads = [threading.Thread(target=send, args=(f"Variant {i}",)) for i in range(2)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=10)
    assert sorted(results) == ["pending", "saved"]
    site.refresh_from_db()
    assert site.status == "pending" and site.name in ("Variant 0", "Variant 1")
