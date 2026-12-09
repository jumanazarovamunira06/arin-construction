"""Django admin: admins see companies and sites; companies are locked out; status is read-only."""
import pytest
from django.contrib.auth import get_user_model

from accounts.serializers import RegistrationSerializer
from registration_payload import registration_data
from sites.models import ConstructionSite
from django.conf import settings as django_settings

ADMIN = "/" + django_settings.ADMIN_URL   # DJANGO_ADMIN_URL (14.3)

User = get_user_model()

pytestmark = pytest.mark.django_db


@pytest.fixture
def site(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path
    serializer = RegistrationSerializer(data=registration_data())
    assert serializer.is_valid(), serializer.errors
    return serializer.save()


@pytest.fixture
def admin_client(client):
    client.force_login(User.objects.create_superuser(username="platform_admin", password="Str0ngPass!"))
    return client


def test_admin_sees_company_list(admin_client, site):
    response = admin_client.get(f"{ADMIN}companies/company/")
    assert response.status_code == 200
    assert b"305123456" in response.content


def test_admin_sees_site_list_with_status(admin_client, site):
    response = admin_client.get(f"{ADMIN}sites/constructionsite/")
    assert response.status_code == 200
    assert "Yunusobod Siti".encode() in response.content
    assert "Tekshiruvda".encode() in response.content


def test_status_filter_works(admin_client, site):
    pending = admin_client.get(f"{ADMIN}sites/constructionsite/?status__exact=pending")
    approved = admin_client.get(f"{ADMIN}sites/constructionsite/?status__exact=approved")
    assert "Yunusobod Siti".encode() in pending.content
    assert "Yunusobod Siti".encode() not in approved.content


def test_search_by_tin_finds_site(admin_client, site):
    response = admin_client.get(f"{ADMIN}sites/constructionsite/?q=305123456")
    assert "Yunusobod Siti".encode() in response.content


def test_change_page_shows_file_names_without_links(admin_client, site):
    response = admin_client.get(f"{ADMIN}sites/constructionsite/{site.id}/change/")
    assert response.status_code == 200
    assert site.permit_document.name.encode() in response.content
    assert f'href="{site.permit_document.name}'.encode() not in response.content


def test_status_cannot_be_changed_from_admin_panel(admin_client, site):
    url = f"{ADMIN}sites/constructionsite/{site.id}/change/"
    form = {f: getattr(site, f) for f in ("name", "site_type", "region", "district", "address", "latitude",
                                          "longitude", "cadastral_number", "permit_number", "permit_date",
                                          "floors", "total_area_m2", "start_date", "deadline", "budget_usd")}
    response = admin_client.post(url, {**form, "status": "approved", "rejection_reason": "x"})
    assert response.status_code == 302  # saved
    site.refresh_from_db()
    assert site.status == ConstructionSite.Status.PENDING


def test_company_user_cannot_open_admin(client, site):
    client.force_login(site.company.user)
    response = client.get(f"{ADMIN}sites/constructionsite/")
    assert response.status_code == 302
    assert f"{ADMIN}login/" in response["Location"]


# --- 7A.5: floors are visible in the admin panel but cannot be edited there ------------

def test_floors_are_listed_read_only_in_admin_panel(admin_client, site):
    from management.models import Floor
    Floor.create_plan(site)
    floor = Floor.objects.get(site=site, number=1)
    assert admin_client.get(f"{ADMIN}management/floor/").status_code == 200
    assert admin_client.get(f"{ADMIN}management/floor/add/").status_code == 403
    assert admin_client.post(f"{ADMIN}management/floor/{floor.id}/change/",
                             {"status": "done", "progress": 100}).status_code == 403
    assert admin_client.post(f"{ADMIN}management/floor/{floor.id}/delete/", {"post": "yes"}).status_code == 403
    floor.refresh_from_db()
    assert (floor.status, floor.progress) == ("plan", 0)


def test_workers_and_attendance_are_read_only_in_admin_panel(admin_client, site):
    from management.models import Worker
    worker = Worker.objects.create(company=site.company, full_name="Akmal Karimov", trade="concrete")
    assert admin_client.get(f"{ADMIN}management/worker/").status_code == 200
    assert admin_client.get(f"{ADMIN}management/attendance/").status_code == 200
    assert admin_client.get(f"{ADMIN}management/worker/add/").status_code == 403
    assert admin_client.get(f"{ADMIN}management/attendance/add/").status_code == 403
    assert admin_client.post(f"{ADMIN}management/worker/{worker.id}/delete/", {"post": "yes"}).status_code == 403
    assert Worker.objects.filter(pk=worker.pk).exists()
