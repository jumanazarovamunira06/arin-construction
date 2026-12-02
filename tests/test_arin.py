"""
ARIN Construction — avtomatik testlar (pytest).

Ishga tushirish:  python -m pytest -v
Har bir test vaqtinchalik (bo'sh) ma'lumotlar bazasida ishlaydi — asosiy arin.db ga tegmaydi.
"""
import random
import sqlite3
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import main  # noqa: E402

DEMO = {"inn": "305123456", "password": "demo123"}


@pytest.fixture()
def client(tmp_path, monkeypatch):
    """Har bir test uchun toza baza va boshlang'ich sozlamalar."""
    monkeypatch.setattr(main, "DB_PATH", tmp_path / "test.db")
    saved_config = dict(main.CONFIG)
    with TestClient(main.app) as c:
        yield c
    main.CONFIG.clear()
    main.CONFIG.update(saved_config)
    if hasattr(main, "LOGIN_FAILS"):
        main.LOGIN_FAILS.clear()


def login(client, inn=DEMO["inn"], password=DEMO["password"]):
    r = client.post("/api/auth/login", json={"inn": inn, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": "Bearer " + r.json()["token"]}


def register(client, inn=None, password="secret1"):
    inn = inn or str(random.randint(100_000_000, 999_999_999))
    return client.post("/api/auth/register", json={
        "company_name": "Test Qurilish", "inn": inn, "director_name": "Test Rahbar",
        "phone": "+998 90 111 22 33", "code": "1234", "password": password})


# ---------------------------------------------------------------- Delay-Cost (Oltin uchburchak)
def test_delay_cost_two_absent_workers(client):
    """2 ta usta kelmasa: 3 soat kechikish, loyiha +1.5 kun, zarar $540."""
    client.post("/api/scenario/reset")
    m = client.post("/api/scenario/absence", json={"missing": 2}).json()["metrics"]
    assert m["delay_hours"] == 3.0
    assert m["project_delay_days"] == 1.5
    assert m["loss_usd"] == 540.0


def test_delay_cost_all_present_is_zero(client):
    m = client.post("/api/scenario/reset").json()["metrics"]
    assert m["productivity_pct"] == 100.0
    assert m["loss_usd"] == 0.0


def test_extreme_heat_reduces_productivity(client):
    """42°C da unumdorlik 80%: 3 soatlik ish 3.75 soatga cho'ziladi."""
    client.post("/api/scenario/reset")
    m = client.post("/api/scenario/weather", json={"temp_c": 42}).json()["metrics"]
    assert m["productivity_pct"] == 80.0
    assert m["delay_hours"] == 0.75


# ---------------------------------------------------------------- Chegaraviy qiymatlar
@pytest.mark.parametrize("hours, expected", [(4.49, "low"), (4.5, "medium"), (5.99, "medium"), (6.0, "high")])
def test_fatigue_boundaries(hours, expected):
    """Charchoq chegaralari: 4.5 soat (6 × 0.75) va 6 soat."""
    assert main.fatigue({"hours": hours}) == expected


@pytest.mark.parametrize("inn, ok", [("12345678", False), ("123456789", True), ("1234567890", False), ("12345678a", False)])
def test_inn_must_be_exactly_9_digits(client, inn, ok):
    r = register(client, inn=inn)
    assert (r.status_code == 200) is ok, r.text


@pytest.mark.parametrize("password, ok", [("12345", False), ("123456", True)])
def test_password_min_length(client, password, ok):
    assert (register(client, password=password).status_code == 200) is ok


@pytest.mark.parametrize("floors, ok", [(0, False), (1, True), (40, True), (41, False)])
def test_project_floors_boundaries(client, floors, ok):
    headers = {"Authorization": "Bearer " + register(client).json()["token"]}
    r = client.post("/api/projects", headers=headers, json={
        "name": "Test ob'ekt", "region": "Toshkent shahri", "deadline": "2030-01-01", "budget": 1000000, "floors": floors})
    assert (r.status_code == 200) is ok, r.text


def test_wrong_sms_code_rejected(client):
    r = client.post("/api/auth/register", json={
        "company_name": "Test", "inn": "111222333", "director_name": "Test Rahbar",
        "phone": "+998901112233", "code": "0000", "password": "secret1"})
    assert r.status_code == 400


# ---------------------------------------------------------------- Xavfsizlik
def test_password_is_not_stored_in_plain_text(client):
    register(client, inn="222333444", password="maxfiy123")
    with sqlite3.connect(main.DB_PATH) as con:
        stored = con.execute("SELECT password FROM companies WHERE inn='222333444'").fetchone()[0]
    assert "maxfiy123" not in stored
    assert main.check_pw("maxfiy123", stored)


def test_wrong_password_rejected(client):
    r = client.post("/api/auth/login", json={"inn": DEMO["inn"], "password": "notogri"})
    assert r.status_code == 401


def test_company_cannot_open_other_companys_project(client):
    """Boshqa kompaniya demo kompaniyaning loyihasini ocha olmaydi."""
    stranger = {"Authorization": "Bearer " + register(client).json()["token"]}
    demo_project_id = client.get("/api/me", headers=login(client)).json()["projects"][0]["id"]
    r = client.post(f"/api/projects/{demo_project_id}/activate", headers=stranger)
    assert r.status_code == 403


def test_config_change_requires_login(client):
    """Koeffitsientlarni faqat tizimga kirgan foydalanuvchi o'zgartira oladi."""
    r = client.post("/api/config", json={"config": {"labor_rate_usd_h": 999}})
    assert r.status_code == 401
    assert main.CONFIG["labor_rate_usd_h"] == 15.0


def test_config_rejects_zero_workday(client):
    """Chegaraviy holat: ish kuni 0 soat bo'lsa, hisobda 0 ga bo'lish yuz beradi."""
    r = client.post("/api/config", headers=login(client), json={"config": {"workday_hours": 0}})
    assert r.status_code == 400
    assert client.get("/api/state").status_code == 200


def test_login_blocked_after_5_failed_attempts(client):
    """Parolni taxmin qilishdan himoya: 5 ta xato urinishdan keyin vaqtincha bloklanadi."""
    for _ in range(5):
        assert client.post("/api/auth/login", json={"inn": DEMO["inn"], "password": "xato"}).status_code == 401
    r = client.post("/api/auth/login", json=DEMO)
    assert r.status_code == 429


# ---------------------------------------------------------------- Biznes qoidalar
def test_floor_cannot_be_accepted_while_in_danger(client):
    """Qizil zona (ustalar yetishmaydi) bartaraf etilmaguncha qavat qabul qilinmaydi."""
    s = client.post("/api/scenario/reset").json()
    floor = next(f for f in s["floors"] if f["status"] == "active")["n"]
    client.post("/api/scenario/absence", json={"missing": 2})
    assert client.post(f"/api/floors/{floor}/accept").status_code == 409
