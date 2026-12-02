"""Valid registration form data shared by the serializer and API tests."""
from datetime import timedelta

from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone

PDF = b"%PDF-1.7\n"
TODAY = timezone.localdate()   # same "today" as the model's permit-date check


def registration_data(**overrides) -> dict:
    data = {
        "company_name": "Golden House",
        "company_legal_form": "llc",
        "company_tin": "305123456",
        "company_legal_address": "Toshkent sh., Yunusobod t.",
        "company_director_full_name": "Murod Salimov",
        "company_phone": "+998901234567",
        "company_email": "info@goldenhouse.uz",
        "company_registration_certificate": SimpleUploadedFile("guvohnoma.pdf", PDF + b"c"),
        "site_name": "Yunusobod Siti — Blok A",
        "site_type": "residential",
        "site_region": "tashkent_city",
        "site_district": "Yunusobod",
        "site_address": "Amir Temur ko'chasi 108",
        "site_latitude": "41.364500",
        "site_longitude": "69.288700",
        "site_cadastral_number": "10:01:05:01:02:0345",
        "site_cadastral_document": SimpleUploadedFile("kadastr.pdf", PDF + b"k"),
        "site_permit_number": "RX-2026-000123",
        "site_permit_date": (TODAY - timedelta(days=30)).isoformat(),
        "site_permit_document": SimpleUploadedFile("ruxsatnoma.pdf", PDF + b"r"),
        "site_floors": 12,
        "site_total_area_m2": "14500.00",
        "site_start_date": TODAY.isoformat(),
        "site_deadline": (TODAY + timedelta(days=500)).isoformat(),
        "site_budget_usd": "4500000.00",
        "username": "goldenhouse",
        "password": "Qurilish#2026",
        "password_confirm": "Qurilish#2026",
    }
    data.update(overrides)
    return data
