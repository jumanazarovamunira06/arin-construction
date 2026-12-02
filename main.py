"""
ARIN Construction — Smart Construction & BIM Platform (MVP)

Ishga tushirish:
    pip install -r requirements.txt
    uvicorn main:app --reload
Keyin brauzerda: http://127.0.0.1:8000

Demo akkaunt:  STIR 305123456,  parol demo123
"""
import asyncio
import copy
import hashlib
import json
import re
import secrets
import socket
import sqlite3
import time
from contextlib import asynccontextmanager
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import List, Optional

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, field_validator

BASE_DIR = Path(__file__).parent
DB_PATH = BASE_DIR / "arin.db"
DEMO_SMS_CODE = "1234"   # demo: haqiqiy SMS-provayder o'rniga

# Jonli kameralar (telefon): kamera id -> oxirgi kadr va AI natijasi (faqat xotirada)
FRAMES: dict = {}
CAMERA_ATTENDANCE = {"on": False, "pending": None, "streak": 0}

# ---------------------------------------------------------------------------
# CONFIG — barcha narx va koeffitsientlar shu yerda (Sozlamalar sahifasidan ham o'zgartiriladi).
# Hozircha taxminiy qiymatlar; keyin real bozor ma'lumotlari bilan yangilanadi.
# ---------------------------------------------------------------------------
CONFIG = {
    "labor_rate_usd_h": 15.0,        # C_labor: ishchi kuchi yo'qotishi, $/soat
    "workday_hours": 8.0,            # bir ish kuni, soat
    "chain_factor": 4.0,             # kritik yo'l koeffitsienti (beton qotishi + keyingi ishlar ketma-ketligi)
    "penalty_usd_day": 500.0,        # P_penalty: muddat o'tgan har bir kun uchun jarima, $
    "heat_threshold_c": 40.0,        # ekstremal issiqlik chegarasi
    "cold_threshold_c": -10.0,       # ekstremal sovuq chegarasi
    "extreme_weather_factor": 0.8,   # ekstremal ob-havoda unumdorlik (-20%)
    "base_floors_per_month": 1.2,    # normal sharoitda qurilish tezligi (qavat/oy)
    "fatigue_hours": 6.0,            # shundan ko'p ishlasa — charchoq "yuqori"
    "material_low_days": 3.0,        # zaxira shundan kam kunga yetsa — ogohlantirish
    "tick_seconds": 1.0,             # simulyatsiya qadami (soniya)
    "progress_per_tick": 1.0,        # aktiv qavat progressi (%/qadam, 100% unumdorlikda)
    "hours_per_tick": 0.0,           # demo: ishchi soati avtomatik oshmaydi (aks holda har daqiqada charchoq xabari chiqadi)
    "reserve_site": "Chilonzor",     # zaxira ishchilar olinadigan ob'ekt
}

MACHINERY = [
    {"id": "KRAN-01", "name": "crane", "rate_usd_h": 120.0},   # minorali kran ijarasi
    {"id": "MIX-01", "name": "mixer", "rate_usd_h": 45.0},     # beton mikser
]

# Hududlar: seysmiklik (ball) va logistika koeffitsienti — taxminiy, keyin QMQ/ShNQ bo'yicha aniqlashtiriladi
REGIONS = {
    "Toshkent shahri": {"seismic": 9, "logistics": 1.00},
    "Toshkent viloyati": {"seismic": 8, "logistics": 1.05},
    "Andijon": {"seismic": 9, "logistics": 1.15},
    "Namangan": {"seismic": 9, "logistics": 1.15},
    "Farg'ona": {"seismic": 8, "logistics": 1.15},
    "Samarqand": {"seismic": 8, "logistics": 1.10},
    "Jizzax": {"seismic": 7, "logistics": 1.10},
    "Sirdaryo": {"seismic": 7, "logistics": 1.08},
    "Buxoro": {"seismic": 7, "logistics": 1.20},
    "Navoiy": {"seismic": 7, "logistics": 1.20},
    "Qashqadaryo": {"seismic": 7, "logistics": 1.20},
    "Surxondaryo": {"seismic": 8, "logistics": 1.30},
    "Xorazm": {"seismic": 6, "logistics": 1.30},
    "Qoraqalpog'iston": {"seismic": 6, "logistics": 1.35},
}

WORKER_ROSTER = [
    ("Akmal Karimov", "concrete"), ("Jasur Toshmatov", "concrete"),
    ("Bekzod Rahimov", "concrete"), ("Sardor Aliyev", "concrete"),
    ("Dilshod Nazarov", "rebar"), ("Otabek Yusupov", "rebar"), ("Rustam Qodirov", "rebar"),
    ("Shoxrux Ergashev", "welder"), ("Anvar Saidov", "welder"),
    ("Ulug'bek Mirzayev", "crane_op"), ("Farrux Xolmatov", "electric"),
    ("Javohir Umarov", "helper"), ("Sherzod Ismoilov", "helper"), ("Islom Normatov", "helper"),
]
# faqat bitta ishchi (Dilshod) charchoq chegarasidan o'tgan — demo uchun bitta tavsiya yetarli
WORKER_HOURS = [3.2, 3.6, 2.4, 3.9, 6.3, 4.1, 1.8, 3.3, 2.7, 3.4, 2.2, 3.5, 2.8, 1.6]
RESERVE_NAMES = ["Mansur Qobilov", "Nodir Hamidov", "Eldor Sobirov", "Ravshan Tursunov"]

MATERIALS = [
    {"id": "cement", "name": "Sement M400", "unit": "t", "stock": 42.0, "daily": 6.0, "price": 95.0},
    {"id": "rebar", "name": "Armatura A500C", "unit": "t", "stock": 7.0, "daily": 3.5, "price": 780.0},
    {"id": "brick", "name": "G'isht", "unit": "ming dona", "stock": 38.0, "daily": 4.0, "price": 120.0},
    {"id": "sand", "name": "Qum", "unit": "m³", "stock": 120.0, "daily": 15.0, "price": 12.0},
]


# ---------------------------------------------------------------------------
# Yordamchi funksiyalar
# ---------------------------------------------------------------------------
def region_analysis(region: str) -> dict:
    r = REGIONS.get(region, {"seismic": 7, "logistics": 1.1})
    notes = []
    if r["seismic"] >= 8:
        notes.append({"code": "seismic_high", "params": {"ball": r["seismic"], "concrete": "B25", "rebar": "A500C"}})
    else:
        notes.append({"code": "seismic_normal", "params": {"ball": r["seismic"]}})
    if r["logistics"] > 1.0:
        notes.append({"code": "logistics_far", "params": {"pct": round((r["logistics"] - 1) * 100)}})
    else:
        notes.append({"code": "logistics_ok", "params": {}})
    return {"seismic": r["seismic"], "logistics": r["logistics"], "notes": notes}


def make_prefix(name: str) -> str:
    letters = re.sub(r"[^A-Za-z]", "", name).upper()
    return (letters[:3] or "OBJ").ljust(3, "X")


def months_to_days(m: float) -> float:
    return m * 30.4


# ---------------------------------------------------------------------------
# Loyiha holati (xotirada; bitta aktiv loyiha)
# ---------------------------------------------------------------------------
def initial_state(p: dict) -> dict:
    floors_total = int(p["floors"])
    done = min(int(p.get("done_floors") or 0), floors_total - 1)
    active_n = done + 1
    prefix = make_prefix(p["name"])
    floors = []
    for n in range(1, floors_total + 1):
        status = "done" if n <= done else ("active" if n == active_n else "plan")
        progress = 100.0 if n <= done else ((62.0 if done else 15.0) if n == active_n else 0.0)
        floors.append({"n": n, "zone_tag": f"{prefix}-A-{n:02d}-BETON", "status": status, "progress": progress})

    workers = []
    for i, (name, role) in enumerate(WORKER_ROSTER):
        zone = "KRAN" if role == "crane_op" else floors[active_n - 1]["zone_tag"]
        workers.append({
            "id": i + 1, "name": name, "role": role, "tag": f"BLE-{471 + i:04d}",
            "zone": zone, "status": "present", "hours": WORKER_HOURS[i], "source": None,
            "rate": 15.0 if role != "crane_op" else 18.0, "fatigue_alerted": False,
        })

    cameras = [
        {"id": 1, "tag": f"{prefix}-A-{active_n:02d}-CV-01", "floor": active_n, "online": True},
        {"id": 2, "tag": f"{prefix}-A-{max(1, active_n - 1):02d}-CV-02", "floor": max(1, active_n - 1), "online": True},
        {"id": 3, "tag": f"{prefix}-A-00-CV-KRAN", "floor": 0, "online": True},
    ]

    analysis = region_analysis(p["region"])
    start = p.get("start_date") or date.today().isoformat()
    return {
        "project": {
            "id": p["id"],
            "company": p.get("company_name", ""),
            "name": p["name"],
            "region": p["region"],
            "prefix": prefix,
            "seismic_zone": analysis["seismic"],
            "logistics_factor": analysis["logistics"],
            "analysis": analysis,
            "start_date": start,
            "deadline": p["deadline"],
            "budget_usd": float(p["budget"]),
            "floors_total": floors_total,
            "bim": json.loads(p["bim"]) if p.get("bim") else None,
        },
        "floors": floors,
        "task": {"name": "concrete_pour", "floor": active_n, "required_workers": 4,
                 "present_workers": 4, "planned_hours": 3.0},
        "workers": workers,
        "cameras": cameras,
        "materials": copy.deepcopy(MATERIALS),
        "deliveries": [],
        "machinery": [dict(m, status="working") for m in MACHINERY],
        "weather": {"temp_c": 27.0},
        "violations": 0,
        "sos": None,
        "schedule_delay_days": 0.0,
        "total_loss_usd": 0.0,
        "incidents": [],
        "alerts": [],
        "alert_seq": 0,
    }


STATE: dict = {}


# ---------------------------------------------------------------------------
# SQLite
# ---------------------------------------------------------------------------
def db():
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    return con


def hash_pw(pw: str, salt: Optional[str] = None) -> str:
    salt = salt or secrets.token_hex(8)
    h = hashlib.pbkdf2_hmac("sha256", pw.encode(), salt.encode(), 100_000).hex()
    return f"{salt}${h}"


def check_pw(pw: str, stored: str) -> bool:
    salt = stored.split("$")[0]
    return secrets.compare_digest(hash_pw(pw, salt), stored)


def db_init():
    with db() as con:
        con.executescript("""
        CREATE TABLE IF NOT EXISTS companies (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            inn TEXT UNIQUE NOT NULL,
            director_name TEXT,
            phone TEXT,
            password TEXT NOT NULL,
            created TEXT
        );
        CREATE TABLE IF NOT EXISTS sessions (
            token TEXT PRIMARY KEY,
            company_id INTEGER REFERENCES companies(id),
            created TEXT
        );
        CREATE TABLE IF NOT EXISTS projects (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            company_id INTEGER REFERENCES companies(id) ON DELETE CASCADE,
            name TEXT NOT NULL,
            region TEXT,
            start_date TEXT,
            deadline TEXT NOT NULL,
            budget REAL,
            floors INTEGER,
            done_floors INTEGER DEFAULT 0,
            bim TEXT,
            created TEXT
        );
        CREATE TABLE IF NOT EXISTS telemetry_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            zone_tag TEXT, timestamp TEXT, workers_count INTEGER,
            violations_count INTEGER, progress_rate REAL, calculated_loss_usd REAL
        );
        CREATE TABLE IF NOT EXISTS alerts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT, level TEXT, code TEXT, params TEXT
        );
        """)
        # Demo kompaniya va loyiha (hakamlarga tez ko'rsatish uchun)
        if not con.execute("SELECT 1 FROM companies WHERE inn='305123456'").fetchone():
            cur = con.execute(
                "INSERT INTO companies (name, inn, director_name, phone, password, created) VALUES (?,?,?,?,?,?)",
                ("Golden House", "305123456", "Murod Salimov", "+998901234567", hash_pw("demo123"), datetime.now().isoformat()))
            start = (date.today() - timedelta(days=round(months_to_days(3.0)))).isoformat()
            bim = {"source": "sample", "filename": "yunusobod_siti_blok_a.ifc", "storeys": 12,
                   "columns": 144, "slabs": 12, "walls": 96, "beams": 168}
            con.execute(
                "INSERT INTO projects (company_id, name, region, start_date, deadline, budget, floors, done_floors, bim, created)"
                " VALUES (?,?,?,?,?,?,?,?,?,?)",
                (cur.lastrowid, "Yunusobod Siti — Blok A", "Toshkent shahri", start, "2027-09-30",
                 4_500_000, 12, 3, json.dumps(bim), datetime.now().isoformat()))


def db_exec(sql: str, args: tuple):
    try:
        with db() as con:
            con.execute(sql, args)
    except sqlite3.Error:
        pass  # demo vaqtida log xatosi dasturni to'xtatmasin


def load_project(pid: int) -> dict:
    with db() as con:
        row = con.execute(
            "SELECT p.*, c.name AS company_name FROM projects p JOIN companies c ON c.id=p.company_id WHERE p.id=?",
            (pid,)).fetchone()
    if not row:
        raise HTTPException(404, "Loyiha topilmadi")
    return dict(row)


def activate_project(pid: int):
    global STATE
    STATE = initial_state(load_project(pid))
    add_alert("info", "project_opened", name=STATE["project"]["name"])


def company_from_token(authorization: Optional[str]) -> dict:
    token = (authorization or "").replace("Bearer ", "").strip()
    with db() as con:
        row = con.execute(
            "SELECT c.* FROM sessions s JOIN companies c ON c.id=s.company_id WHERE s.token=?", (token,)).fetchone()
    if not row:
        raise HTTPException(401, "Avval tizimga kiring")
    return dict(row)


def add_alert(level: str, code: str, **params):
    STATE["alert_seq"] += 1
    STATE["alerts"].insert(0, {
        "id": STATE["alert_seq"], "ts": datetime.now().strftime("%H:%M:%S"),
        "level": level, "code": code, "params": params,
    })
    del STATE["alerts"][40:]
    db_exec("INSERT INTO alerts (timestamp, level, code, params) VALUES (?,?,?,?)",
            (datetime.now().isoformat(), level, code, json.dumps(params, ensure_ascii=False)))


# ---------------------------------------------------------------------------
# OLTIN UCHBURCHAK: Delay-Cost Calculator
#   Δ$ = (Δt_active × C_labor) + (T_idle × R_machinery) + P_penalty
# ---------------------------------------------------------------------------
def weather_factor() -> float:
    t = STATE["weather"]["temp_c"]
    if t >= CONFIG["heat_threshold_c"] or t <= CONFIG["cold_threshold_c"]:
        return CONFIG["extreme_weather_factor"]
    return 1.0


def sync_task():
    """Aktiv vazifadagi ustalar sonini ishchilar ro'yxatidan hisoblaydi."""
    task = STATE["task"]
    present = sum(1 for w in STATE["workers"] if w["role"] == "concrete" and w["status"] == "present")
    task["present_workers"] = min(task["required_workers"], present)


def productivity() -> float:
    task = STATE["task"]
    return task["present_workers"] / task["required_workers"] * weather_factor()


def calc_delay_cost() -> dict:
    task = STATE["task"]
    planned = task["planned_hours"]
    prod = productivity()
    actual = planned + CONFIG["workday_hours"] if prod <= 0 else planned / prod
    dt_active = max(0.0, actual - planned)            # Δt_active
    t_idle = dt_active                                # texnika shu vaqt bekor turadi
    r_machinery = sum(m["rate_usd_h"] for m in STATE["machinery"])

    labor_loss = dt_active * CONFIG["labor_rate_usd_h"]
    machinery_loss = t_idle * r_machinery
    incident_delay_days = dt_active * CONFIG["chain_factor"] / CONFIG["workday_hours"]
    fc = forecast(extra_delay_days=incident_delay_days)
    penalty = fc["overdue_days"] * CONFIG["penalty_usd_day"]

    return {
        "productivity_pct": round(prod * 100, 1),
        "weather_factor": weather_factor(),
        "planned_hours": planned,
        "actual_hours": round(actual, 2),
        "delay_hours": round(dt_active, 2),
        "idle_hours": round(t_idle, 2),
        "labor_loss_usd": round(labor_loss, 2),
        "machinery_loss_usd": round(machinery_loss, 2),
        "machinery_rate_usd_h": r_machinery,
        "penalty_usd": round(penalty, 2),
        "loss_usd": round(labor_loss + machinery_loss + penalty, 2),
        "project_delay_days": round(incident_delay_days, 2),
    }


def built_floors() -> float:
    return sum(f["progress"] / 100.0 for f in STATE["floors"])


def forecast(extra_delay_days: float = 0.0) -> dict:
    # Uzoq muddatli tezlikka faqat ob-havo ta'sir qiladi; ishchi yetishmovchiligi
    # vaqtinchalik hodisa — u schedule_delay_days orqali kun sifatida qo'shiladi.
    speed = CONFIG["base_floors_per_month"] * weather_factor()
    remaining = STATE["project"]["floors_total"] - built_floors()
    delay_days = STATE["schedule_delay_days"] + extra_delay_days
    finish = date.today() + timedelta(days=months_to_days(remaining / speed) + delay_days)
    deadline = date.fromisoformat(STATE["project"]["deadline"])
    overdue = max(0, (finish - deadline).days)
    return {
        "floors_per_month": round(speed, 3),
        "built_floors": round(built_floors(), 2),
        "finish_date": finish.isoformat(),
        "deadline": deadline.isoformat(),
        "overdue_days": overdue,
        "on_time": overdue == 0,
    }


def schedule() -> List[dict]:
    """Har bir qavat uchun reja va prognoz sanalari."""
    per_floor = months_to_days(1 / CONFIG["base_floors_per_month"])
    per_floor_now = months_to_days(1 / (CONFIG["base_floors_per_month"] * weather_factor()))
    start = date.fromisoformat(STATE["project"]["start_date"])
    cursor = date.today() + timedelta(days=STATE["schedule_delay_days"])
    rows = []
    for f in STATE["floors"]:
        i = f["n"] - 1
        plan_start = start + timedelta(days=i * per_floor)
        plan_end = start + timedelta(days=(i + 1) * per_floor)
        if f["status"] == "done":
            fc_end = None
        else:
            cursor = cursor + timedelta(days=(1 - f["progress"] / 100) * per_floor_now)
            fc_end = cursor
        rows.append({
            "n": f["n"], "zone_tag": f["zone_tag"],
            "plan_start": plan_start.isoformat(), "plan_end": plan_end.isoformat(),
            "forecast_end": fc_end.isoformat() if fc_end else None,
            "deviation_days": (fc_end - plan_end).days if fc_end else 0,
        })
    return rows


def active_floor() -> Optional[dict]:
    return next((f for f in STATE["floors"] if f["status"] == "active"), None)


def danger_reasons() -> List[str]:
    reasons = []
    task = STATE["task"]
    if task["present_workers"] < task["required_workers"]:
        reasons.append("absence")
    if STATE["violations"] > 0:
        reasons.append("violation")
    if STATE["sos"]:
        reasons.append("sos")
    return reasons


def fatigue(w: dict) -> str:
    if w["hours"] >= CONFIG["fatigue_hours"]:
        return "high"
    if w["hours"] >= CONFIG["fatigue_hours"] * 0.75:
        return "medium"
    return "low"


def recommendations() -> List[dict]:
    """AI tavsiyalar: rahbar/prorab bugun nima qilishi kerak (har biri amal tugmasi bilan)."""
    recs = []
    task = STATE["task"]
    m = calc_delay_cost()
    if STATE["sos"]:
        recs.append({"level": "danger", "code": "rec_sos", "params": {"worker": STATE["sos"]["worker"], "floor": STATE["sos"]["floor"]},
                     "action": "sos_resolve"})
    if STATE["violations"]:
        recs.append({"level": "danger", "code": "rec_violation", "params": {"floor": task["floor"]}, "action": "violation_fix"})
    missing = task["required_workers"] - task["present_workers"]
    if missing > 0:
        recs.append({"level": "danger", "code": "rec_reserve",
                     "params": {"missing": missing, "source": CONFIG["reserve_site"], "loss": m["loss_usd"],
                                "delay_days": m["project_delay_days"]},
                     "action": "reserve"})
    for w in STATE["workers"]:
        if w["status"] == "present" and fatigue(w) == "high":
            recs.append({"level": "warn", "code": "rec_rest", "params": {"name": w["name"], "hours": round(w["hours"], 1)},
                         "action": "rest", "arg": w["id"]})
    if weather_factor() < 1:
        recs.append({"level": "warn", "code": "rec_heat", "params": {"temp": STATE["weather"]["temp_c"]}})
    ordered = {d["material"] for d in STATE["deliveries"]}
    for mt in STATE["materials"]:
        days = mt["stock"] / mt["daily"] if mt["daily"] else 99
        if days < CONFIG["material_low_days"] and mt["id"] not in ordered:
            recs.append({"level": "warn", "code": "rec_order",
                         "params": {"name": mt["name"], "days": round(days, 1), "qty": mt["daily"] * 10, "unit": mt["unit"]},
                         "action": "order", "arg": mt["id"]})
    af = active_floor()
    if af and af["progress"] >= 100 and not danger_reasons():
        recs.append({"level": "success", "code": "rec_accept", "params": {"floor": af["n"]}, "action": "accept", "arg": af["n"]})
    fc = forecast()
    if not fc["on_time"]:
        recs.append({"level": "danger", "code": "rec_overdue", "params": {"days": fc["overdue_days"]}})
    if not recs:
        recs.append({"level": "success", "code": "rec_ok", "params": {}})
    return recs


def public_state() -> dict:
    if not STATE:
        raise HTTPException(503, "Aktiv loyiha yo'q")
    s = copy.deepcopy(STATE)
    reasons = danger_reasons()
    cams = {c["floor"]: c["tag"] for c in s["cameras"]}
    now = time.time()
    for c in s["cameras"]:
        fr = FRAMES.get(c["id"])
        c["live"] = bool(fr and now - fr["ts"] < 5)
        c["frame_ts"] = fr["ts"] if fr else 0
        c["persons"] = fr["persons"] if fr else None
        c["boxes"] = fr["boxes"] if fr else []
    s["camera_attendance"] = CAMERA_ATTENDANCE["on"]
    for f in s["floors"]:
        if f["status"] == "active" and reasons:
            f["status"] = "danger"
        f["camera_tag"] = cams.get(f["n"], "")
    for w in s["workers"]:
        w["fatigue"] = fatigue(w)
        w["hours"] = round(w["hours"], 2)
    for mt in s["materials"]:
        mt["days_left"] = round(mt["stock"] / mt["daily"], 1) if mt["daily"] else None
    s["danger_reasons"] = reasons
    s["metrics"] = calc_delay_cost()
    s["forecast"] = forecast()
    s["schedule"] = schedule()
    s["recommendations"] = recommendations()
    s["finance"] = {
        "budget_usd": s["project"]["budget_usd"],
        "spent_usd": round(s["project"]["budget_usd"] * built_floors() / s["project"]["floors_total"] * 0.97 + s["total_loss_usd"], 2),
        "loss_usd": round(s["total_loss_usd"], 2),
        "penalty_risk_usd": s["metrics"]["penalty_usd"],
    }
    s["config"] = CONFIG
    s["server_time"] = datetime.now().strftime("%H:%M:%S")
    return s


# ---------------------------------------------------------------------------
# Fon simulyatsiyasi
# ---------------------------------------------------------------------------
async def simulation_loop():
    while True:
        await asyncio.sleep(CONFIG["tick_seconds"])
        if not STATE:
            continue
        try:
            f = active_floor()
            machines_ok = all(m["status"] == "working" for m in STATE["machinery"])
            if f and f["progress"] < 100 and machines_ok and not STATE["sos"] and STATE["violations"] == 0:
                f["progress"] = min(100.0, f["progress"] + CONFIG["progress_per_tick"] * productivity())
                if f["progress"] >= 100:
                    add_alert("info", "floor_ready", floor=f["n"])
            for w in STATE["workers"]:
                if w["status"] == "present" and not STATE["sos"]:
                    w["hours"] += CONFIG["hours_per_tick"]
                    if fatigue(w) == "high" and not w["fatigue_alerted"]:
                        w["fatigue_alerted"] = True
                        add_alert("warn", "fatigue", name=w["name"], hours=round(w["hours"], 1))
        except Exception:
            pass


@asynccontextmanager
async def lifespan(_app: FastAPI):
    db_init()
    with db() as con:
        row = con.execute("SELECT id FROM projects ORDER BY id LIMIT 1").fetchone()
    if row:
        activate_project(row["id"])
    task = asyncio.create_task(simulation_loop())
    yield
    task.cancel()


app = FastAPI(title="ARIN Construction — Smart Construction & BIM Platform API", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")


# ---------------------------------------------------------------------------
# Pydantic modellar
# ---------------------------------------------------------------------------
class RegisterInput(BaseModel):
    company_name: str
    inn: str
    director_name: str
    phone: str
    code: str
    password: str

    @field_validator("company_name", "director_name")
    @classmethod
    def not_empty(cls, v):
        if len(v.strip()) < 2:
            raise ValueError("Maydon to'ldirilmagan")
        return v.strip()

    @field_validator("inn")
    @classmethod
    def inn_9_digits(cls, v):
        if not re.fullmatch(r"\d{9}", v.strip()):
            raise ValueError("STIR 9 ta raqamdan iborat bo'lishi kerak")
        return v.strip()

    @field_validator("phone")
    @classmethod
    def phone_uz(cls, v):
        digits = re.sub(r"\D", "", v)
        if not re.fullmatch(r"998\d{9}", digits):
            raise ValueError("Telefon +998 XX XXX XX XX formatida bo'lishi kerak")
        return "+" + digits

    @field_validator("password")
    @classmethod
    def pw_len(cls, v):
        if len(v) < 6:
            raise ValueError("Parol kamida 6 belgi bo'lishi kerak")
        return v


class LoginInput(BaseModel):
    inn: str
    password: str


class PhoneInput(BaseModel):
    phone: str


class ProjectInput(BaseModel):
    name: str
    region: str
    deadline: date
    budget: float
    floors: int

    @field_validator("name")
    @classmethod
    def name_ok(cls, v):
        if len(v.strip()) < 2:
            raise ValueError("Loyiha nomini kiriting")
        return v.strip()

    @field_validator("region")
    @classmethod
    def region_ok(cls, v):
        if v not in REGIONS:
            raise ValueError("Hudud ro'yxatdan tanlanishi kerak")
        return v

    @field_validator("deadline")
    @classmethod
    def deadline_future(cls, v):
        if v <= date.today():
            raise ValueError("Yakuniy muddat kelajakdagi sana bo'lishi kerak")
        return v

    @field_validator("budget")
    @classmethod
    def budget_pos(cls, v):
        if v <= 0:
            raise ValueError("Budjet musbat bo'lishi kerak")
        return v

    @field_validator("floors")
    @classmethod
    def floors_ok(cls, v):
        if not 1 <= v <= 40:
            raise ValueError("Qavatlar soni 1–40 oralig'ida")
        return v


class BimInput(BaseModel):
    source: str                 # "file" | "sample"
    filename: str = ""
    size: int = 0
    storeys: int = 0
    columns: int = 0
    slabs: int = 0
    walls: int = 0
    beams: int = 0
    project_name: str = ""
    floors_detail: List[dict] = []   # har qavat: {name, columns, slabs, walls, beams, balconies}
    site_objects: List[dict] = []    # uchastkadagi ob'ektlar: {kind, name, x, y, w, d, storeys, slots}
    main_name: str = ""


class CameraPayload(BaseModel):
    node_id: str
    workers_detected: int
    safety_violations: int
    current_volumetric_progress: float


class TelemetryInput(BaseModel):
    project_id: str
    zone_tag: str
    timestamp: datetime
    camera_payload: CameraPayload
    active_tag_ids: List[str]
    registered_absentee_count: int


class AbsenceInput(BaseModel):
    missing: int = 2


class WeatherInput(BaseModel):
    temp_c: float


class MoveCameraInput(BaseModel):
    floor: int


class ConfigInput(BaseModel):
    config: dict = {}
    machinery: dict = {}


# ---------------------------------------------------------------------------
# Sahifa
# ---------------------------------------------------------------------------
@app.get("/")
async def index():
    return FileResponse(BASE_DIR / "static" / "app.html")


@app.get("/api/health")
async def health():
    return {"status": "ARIN Construction API is running successfully"}


@app.get("/api/regions")
async def regions():
    return {name: region_analysis(name) for name in REGIONS}


# ---------------------------------------------------------------------------
# Ro'yxatdan o'tish / Kirish
# ---------------------------------------------------------------------------
@app.post("/api/auth/send-code")
async def send_code(body: PhoneInput):
    digits = re.sub(r"\D", "", body.phone)
    if not re.fullmatch(r"998\d{9}", digits):
        raise HTTPException(400, "Telefon +998 XX XXX XX XX formatida bo'lishi kerak")
    # Haqiqiy tizimda bu yerda SMS-provayder (Eskiz, Play Mobile) chaqiriladi
    return {"sent": True, "demo_code": DEMO_SMS_CODE}


def new_session(company_id: int) -> str:
    token = secrets.token_hex(24)
    db_exec("INSERT INTO sessions (token, company_id, created) VALUES (?,?,?)",
            (token, company_id, datetime.now().isoformat()))
    return token


@app.post("/api/auth/register")
async def register(body: RegisterInput):
    if body.code.strip() != DEMO_SMS_CODE:
        raise HTTPException(400, "SMS-kod noto'g'ri")
    try:
        with db() as con:
            cur = con.execute(
                "INSERT INTO companies (name, inn, director_name, phone, password, created) VALUES (?,?,?,?,?,?)",
                (body.company_name, body.inn, body.director_name, body.phone, hash_pw(body.password),
                 datetime.now().isoformat()))
            cid = cur.lastrowid
    except sqlite3.IntegrityError:
        raise HTTPException(409, "Bu STIR bilan kompaniya allaqachon ro'yxatdan o'tgan")
    return {"token": new_session(cid)}


# Parolni taxmin qilishdan (brute-force) himoya: 5 daqiqada 5 ta xato urinish -> vaqtincha blok
LOGIN_FAILS: dict = {}      # STIR -> xato urinishlar vaqtlari
LOGIN_MAX_FAILS, LOGIN_WINDOW_S = 5, 300


@app.post("/api/auth/login")
async def login(body: LoginInput):
    inn = body.inn.strip()
    now = time.time()
    fails = [t for t in LOGIN_FAILS.get(inn, []) if now - t < LOGIN_WINDOW_S]
    if len(fails) >= LOGIN_MAX_FAILS:
        raise HTTPException(429, "Juda ko'p xato urinish. 5 daqiqadan keyin qayta urinib ko'ring")
    with db() as con:
        row = con.execute("SELECT * FROM companies WHERE inn=?", (inn,)).fetchone()
    if not row or not check_pw(body.password, row["password"]):
        LOGIN_FAILS[inn] = fails + [now]
        raise HTTPException(401, "STIR yoki parol noto'g'ri")
    LOGIN_FAILS.pop(inn, None)
    with db() as con:
        p = con.execute("SELECT id FROM projects WHERE company_id=? ORDER BY id DESC LIMIT 1", (row["id"],)).fetchone()
    if p:
        activate_project(p["id"])
    return {"token": new_session(row["id"])}


@app.get("/api/me")
async def me(authorization: Optional[str] = Header(None)):
    c = company_from_token(authorization)
    with db() as con:
        projects = [dict(r) for r in con.execute(
            "SELECT id, name, region, deadline, budget, floors, bim IS NOT NULL AS has_bim FROM projects"
            " WHERE company_id=? ORDER BY id DESC", (c["id"],))]
    active_id = STATE["project"]["id"] if STATE else None
    return {
        "company": {k: c[k] for k in ("id", "name", "inn", "director_name", "phone")},
        "projects": projects,
        "active_project_id": active_id if any(p["id"] == active_id for p in projects) else None,
    }


# ---------------------------------------------------------------------------
# Loyihalar
# ---------------------------------------------------------------------------
@app.post("/api/projects")
async def create_project(body: ProjectInput, authorization: Optional[str] = Header(None)):
    c = company_from_token(authorization)
    with db() as con:
        cur = con.execute(
            "INSERT INTO projects (company_id, name, region, start_date, deadline, budget, floors, done_floors, created)"
            " VALUES (?,?,?,?,?,?,?,?,?)",
            (c["id"], body.name, body.region, date.today().isoformat(), body.deadline.isoformat(),
             body.budget, body.floors, 0, datetime.now().isoformat()))
        pid = cur.lastrowid
    activate_project(pid)
    return {"project_id": pid, "analysis": region_analysis(body.region)}


def owned_project(pid: int, authorization: Optional[str]) -> dict:
    c = company_from_token(authorization)
    p = load_project(pid)
    if p["company_id"] != c["id"]:
        raise HTTPException(403, "Bu loyiha sizga tegishli emas")
    return p


@app.post("/api/projects/{pid}/bim")
async def upload_bim(pid: int, body: BimInput, authorization: Optional[str] = Header(None)):
    p = owned_project(pid, authorization)
    floors = p["floors"]
    if body.source == "sample" or body.storeys <= 0:
        # Namuna model: qavatlar soniga qarab elementlar generatsiya qilinadi
        bim = {"source": body.source, "filename": body.filename or "namuna_model.ifc", "storeys": floors,
               "columns": floors * 12, "slabs": floors, "walls": floors * 8, "beams": floors * 14}
    else:
        floors = max(1, min(40, body.storeys))
        bim = body.model_dump()
    with db() as con:
        con.execute("UPDATE projects SET bim=?, floors=? WHERE id=?", (json.dumps(bim), floors, pid))
    activate_project(pid)
    add_alert("success", "bim_loaded", elements=bim["columns"] + bim["slabs"] + bim["walls"] + bim["beams"],
              storeys=bim["storeys"])
    return {"bim": bim}


@app.post("/api/projects/{pid}/activate")
async def project_activate(pid: int, authorization: Optional[str] = Header(None)):
    owned_project(pid, authorization)
    activate_project(pid)
    return public_state()


# ---------------------------------------------------------------------------
# Holat va boshqaruv
# ---------------------------------------------------------------------------
@app.get("/api/state")
async def get_state():
    return public_state()


@app.get("/api/config")
async def get_config():
    return {"config": CONFIG, "machinery": MACHINERY}


# Bo'luvchi sifatida ishlatiladigan koeffitsientlar 0 bo'lmasligi kerak (aks holda ZeroDivisionError)
CONFIG_POSITIVE = {"workday_hours", "base_floors_per_month", "extreme_weather_factor", "chain_factor", "tick_seconds", "fatigue_hours"}
CONFIG_TEMPERATURE = {"heat_threshold_c", "cold_threshold_c"}   # manfiy bo'lishi mumkin


def validate_config_value(key: str, value) -> float:
    try:
        v = float(value)
    except (TypeError, ValueError):
        raise HTTPException(400, f"Noto'g'ri qiymat: {key}")
    if key in CONFIG_POSITIVE and v <= 0:
        raise HTTPException(400, f"{key} 0 dan katta bo'lishi kerak")
    if key == "extreme_weather_factor" and v > 1:
        raise HTTPException(400, "extreme_weather_factor 0 va 1 oralig'ida bo'lishi kerak")
    if key not in CONFIG_TEMPERATURE and v < 0:
        raise HTTPException(400, f"{key} manfiy bo'lishi mumkin emas")
    return v


@app.post("/api/config")
async def set_config(body: ConfigInput, authorization: Optional[str] = Header(None)):
    company_from_token(authorization)   # himoya: faqat tizimga kirgan foydalanuvchi
    # Avval hammasini tekshiramiz, keyin saqlaymiz (yarim-yarti saqlanib qolmasligi uchun)
    new_values = {k: validate_config_value(k, v) for k, v in body.config.items()
                  if k in CONFIG and isinstance(CONFIG[k], float)}
    new_rates = {mid: validate_config_value(mid, rate) for mid, rate in body.machinery.items()}
    CONFIG.update(new_values)
    for mid, rate in new_rates.items():
        for m in MACHINERY + (STATE.get("machinery", []) if STATE else []):
            if m["id"] == mid:
                m["rate_usd_h"] = rate
    if STATE:
        add_alert("info", "config_saved")
    return {"config": CONFIG, "machinery": MACHINERY}


@app.post("/api/workers/{wid}/rest")
async def worker_rest(wid: int):
    w = next((x for x in STATE["workers"] if x["id"] == wid), None)
    if not w:
        raise HTTPException(404, "Ishchi topilmadi")
    if w["status"] != "present":
        raise HTTPException(400, "Ishchi hozir maydonda emas")
    w["status"] = "rest"
    add_alert("success", "rested", name=w["name"])
    sync_task()
    return public_state()


@app.post("/api/workers/{wid}/return")
async def worker_return(wid: int):
    w = next((x for x in STATE["workers"] if x["id"] == wid), None)
    if not w:
        raise HTTPException(404, "Ishchi topilmadi")
    w["status"] = "present"
    w["hours"] = min(w["hours"], CONFIG["fatigue_hours"] - 1.5)
    w["fatigue_alerted"] = False
    sync_task()
    return public_state()


@app.post("/api/materials/{mid}/order")
async def order_material(mid: str):
    mt = next((x for x in STATE["materials"] if x["id"] == mid), None)
    if not mt:
        raise HTTPException(404, "Material topilmadi")
    qty = mt["daily"] * 10
    eta_days = round(1.0 * STATE["project"]["logistics_factor"], 2)
    cost = qty * mt["price"] * STATE["project"]["logistics_factor"]
    STATE["deliveries"].insert(0, {
        "material": mid, "name": mt["name"], "qty": qty, "unit": mt["unit"],
        "eta": (datetime.now() + timedelta(days=eta_days)).strftime("%Y-%m-%d %H:%M"),
        "cost": round(cost, 2), "status": "on_way",
    })
    add_alert("success", "ordered", name=mt["name"], qty=qty, unit=mt["unit"], cost=round(cost, 2))
    return public_state()


@app.post("/api/cameras/{cid}/move")
async def move_camera(cid: int, body: MoveCameraInput):
    cam = next((c for c in STATE["cameras"] if c["id"] == cid), None)
    if not cam:
        raise HTTPException(404, "Kamera topilmadi")
    if not 1 <= body.floor <= STATE["project"]["floors_total"]:
        raise HTTPException(400, "Bunday qavat yo'q")
    old = cam["tag"]
    cam["floor"] = body.floor
    cam["tag"] = f"{STATE['project']['prefix']}-A-{body.floor:02d}-CV-{cid:02d}"
    add_alert("info", "camera_moved", old=old, new=cam["tag"], floor=body.floor)
    return public_state()


@app.post("/api/telemetry")
async def receive_telemetry(payload: TelemetryInput):
    """Kamera / BLE datchiklardan keladigan real-time ma'lumot."""
    floor = next((f for f in STATE["floors"] if f["zone_tag"] == payload.zone_tag), None)
    if floor is None:
        raise HTTPException(404, f"Zona topilmadi: {payload.zone_tag}")

    if floor["status"] == "active":
        before = STATE["task"]["present_workers"]
        set_absent(payload.registered_absentee_count)
        if STATE["task"]["present_workers"] < before:
            register_absence_alert()
        if payload.camera_payload.safety_violations > 0 and STATE["violations"] == 0:
            add_alert("danger", "violation", floor=floor["n"], camera=payload.camera_payload.node_id)
        STATE["violations"] = payload.camera_payload.safety_violations
        floor["progress"] = max(floor["progress"], min(100.0, payload.camera_payload.current_volumetric_progress))

    m = calc_delay_cost()
    db_exec(
        "INSERT INTO telemetry_logs (zone_tag, timestamp, workers_count, violations_count, progress_rate, calculated_loss_usd)"
        " VALUES (?,?,?,?,?,?)",
        (payload.zone_tag, payload.timestamp.isoformat(), payload.camera_payload.workers_detected,
         payload.camera_payload.safety_violations, floor["progress"], m["loss_usd"]),
    )
    return {
        "message": "Telemetry received and compiled by ARIN AI Engine",
        "zone": payload.zone_tag,
        "metrics": {
            "workers_on_site": payload.camera_payload.workers_detected,
            "safety_violations_found": payload.camera_payload.safety_violations,
            "predicted_delay_hours": m["delay_hours"],
            "calculated_capital_burn_usd": m["loss_usd"],
        },
    }


def set_absent(count: int):
    """Betonchi ustalardan `count` tasini kelmagan deb belgilaydi (birinchisi — Akmal — qoladi)."""
    concrete = [w for w in STATE["workers"] if w["role"] == "concrete" and w["source"] is None]
    for i, w in enumerate(concrete):
        if 1 <= i <= count:
            w["status"] = "absent"
        elif w["status"] == "absent":
            w["status"] = "present"
    sync_task()


def register_absence_alert():
    m = calc_delay_cost()
    task = STATE["task"]
    STATE["total_loss_usd"] += m["loss_usd"]
    STATE["schedule_delay_days"] += m["project_delay_days"]
    missing = task["required_workers"] - task["present_workers"]
    STATE["incidents"].insert(0, {
        "time": datetime.now().strftime("%Y-%m-%d %H:%M"), "type": "absence", "floor": task["floor"],
        "detail": {"missing": missing}, **{k: m[k] for k in (
            "delay_hours", "project_delay_days", "labor_loss_usd", "machinery_loss_usd", "penalty_usd", "loss_usd")},
    })
    add_alert("danger", "absence", floor=task["floor"], missing=missing, delay_h=m["delay_hours"],
              delay_days=m["project_delay_days"], loss=m["loss_usd"], reserve_from=CONFIG["reserve_site"])


# ---- Jonli kamera (telefon) -------------------------------------------------
class DetectInput(BaseModel):
    persons: int
    boxes: List[List[float]] = []   # [x, y, w, h] — kadrga nisbatan (0..1)


class AttendanceInput(BaseModel):
    on: bool


def camera_by_id(cid: int) -> dict:
    cam = next((c for c in STATE["cameras"] if c["id"] == cid), None)
    if not cam:
        raise HTTPException(404, "Kamera topilmadi")
    return cam


@app.get("/camera")
async def camera_page():
    return FileResponse(BASE_DIR / "static" / "camera.html")


@app.get("/api/network")
async def network(request: Request):
    """Telefon ulanishi uchun kompyuterning lokal tarmoq manzillari."""
    ips = []
    try:  # asosiy tarmoq (internetga chiqadigan) manzili — paket yuborilmaydi
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ips.append(s.getsockname()[0])
        s.close()
    except OSError:
        pass
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ip = info[4][0]
            if ip not in ips and not ip.startswith("127."):
                ips.append(ip)
    except OSError:
        pass
    return {"ips": ips, "port": request.url.port, "scheme": request.url.scheme}


@app.post("/api/cameras/{cid}/frame")
async def camera_frame(cid: int, request: Request):
    camera_by_id(cid)
    data = await request.body()
    if not data or len(data) > 3_000_000:
        raise HTTPException(400, "Kadr noto'g'ri")
    prev = FRAMES.get(cid)
    if not prev or time.time() - prev["ts"] > 10:
        add_alert("info", "camera_live", camera=camera_by_id(cid)["tag"])
    FRAMES[cid] = {"jpg": data, "ts": time.time(),
                   "persons": prev["persons"] if prev else None, "boxes": prev["boxes"] if prev else []}
    return {"ok": True}


@app.get("/api/cameras/{cid}/frame.jpg")
async def camera_frame_get(cid: int):
    fr = FRAMES.get(cid)
    if not fr:
        raise HTTPException(404, "Kadr yo'q")
    return Response(fr["jpg"], media_type="image/jpeg", headers={"Cache-Control": "no-store"})


@app.post("/api/cameras/{cid}/detect")
async def camera_detect(cid: int, body: DetectInput):
    """Telefondagi AI (COCO-SSD) natijasi: kadrdagi odamlar soni."""
    cam = camera_by_id(cid)
    fr = FRAMES.setdefault(cid, {"jpg": b"", "ts": time.time(), "persons": None, "boxes": []})
    fr["persons"], fr["boxes"] = max(0, body.persons), body.boxes[:30]
    # AI davomat: aktiv qavat kamerasi ko'rgan odamlar soni = maydondagi ustalar soni
    af = active_floor()
    if CAMERA_ATTENDANCE["on"] and af and cam["floor"] == af["n"]:
        task = STATE["task"]
        seen = min(task["required_workers"], fr["persons"])
        # tebranishga qarshi: bir xil son 3 marta ketma-ket kelsa qo'llaniladi
        if CAMERA_ATTENDANCE["pending"] == seen:
            CAMERA_ATTENDANCE["streak"] += 1
        else:
            CAMERA_ATTENDANCE["pending"], CAMERA_ATTENDANCE["streak"] = seen, 1
        if CAMERA_ATTENDANCE["streak"] == 3 and seen != task["present_workers"]:
            before = task["present_workers"]
            set_absent(task["required_workers"] - seen)
            if task["present_workers"] < before:
                register_absence_alert()
            else:
                add_alert("success", "camera_workers_back", count=task["present_workers"], floor=af["n"])
    return {"ok": True}


@app.post("/api/cameras/attendance")
async def camera_attendance(body: AttendanceInput):
    CAMERA_ATTENDANCE.update(on=body.on, pending=None, streak=0)
    add_alert("info", "camera_attendance_on" if body.on else "camera_attendance_off")
    return public_state()


# ---- Demo ssenariylari ----------------------------------------------------
@app.post("/api/scenario/absence")
async def scenario_absence(body: AbsenceInput):
    set_absent(body.missing)
    register_absence_alert()
    return public_state()


@app.post("/api/scenario/reserve")
async def scenario_reserve():
    task = STATE["task"]
    moved = task["required_workers"] - task["present_workers"]
    if moved <= 0:
        raise HTTPException(400, "Ishchilar yetarli")
    af = active_floor()
    for i in range(moved):
        STATE["workers"].append({
            "id": max(w["id"] for w in STATE["workers"]) + 1, "name": RESERVE_NAMES[i % len(RESERVE_NAMES)],
            "role": "concrete", "tag": f"BLE-{900 + len(STATE['workers']):04d}", "zone": af["zone_tag"] if af else "",
            "status": "present", "hours": 0.0, "source": CONFIG["reserve_site"], "rate": 15.0, "fatigue_alerted": False,
        })
    sync_task()
    add_alert("success", "reserve_moved", count=moved, source=CONFIG["reserve_site"], floor=task["floor"])
    return public_state()


@app.post("/api/scenario/violation")
async def scenario_violation():
    f = active_floor()
    cam = next((c["tag"] for c in STATE["cameras"] if f and c["floor"] == f["n"]), "CV-01")
    STATE["violations"] = 1
    add_alert("danger", "violation", floor=f["n"] if f else None, camera=cam)
    return public_state()


@app.post("/api/scenario/violation/resolve")
async def scenario_violation_resolve():
    STATE["violations"] = 0
    add_alert("success", "violation_resolved")
    return public_state()


@app.post("/api/scenario/weather")
async def scenario_weather(body: WeatherInput):
    STATE["weather"]["temp_c"] = body.temp_c
    if weather_factor() < 1:
        m = calc_delay_cost()
        add_alert("warn", "extreme_weather", temp=body.temp_c, delay_h=m["delay_hours"])
    else:
        add_alert("info", "weather_normal", temp=body.temp_c)
    return public_state()


@app.post("/api/scenario/sos")
async def scenario_sos():
    f = active_floor()
    floor_n = f["n"] if f else 1
    w = STATE["workers"][0]
    w["status"] = "sos"
    STATE["sos"] = {"worker": w["name"], "tag": w["tag"], "block": "A", "floor": floor_n,
                    "sector": "west", "time": datetime.now().strftime("%H:%M:%S")}
    for m in STATE["machinery"]:
        m["status"] = "paused"
    sync_task()
    add_alert("danger", "sos", worker=w["name"], floor=floor_n)
    return public_state()


@app.post("/api/scenario/sos/resolve")
async def scenario_sos_resolve():
    if STATE["sos"]:
        w = STATE["workers"][0]
        w["status"] = "rest"   # jarohatlangan ishchi tibbiyot nazoratida
    STATE["sos"] = None
    for m in STATE["machinery"]:
        m["status"] = "working"
    sync_task()
    add_alert("success", "sos_resolved")
    return public_state()


@app.post("/api/scenario/boost")
async def scenario_boost():
    f = active_floor()
    if f and not danger_reasons():
        f["progress"] = 100.0
        add_alert("info", "floor_ready", floor=f["n"])
    return public_state()


@app.post("/api/floors/{n}/accept")
async def accept_floor(n: int):
    f = next((x for x in STATE["floors"] if x["n"] == n), None)
    if f is None or f["status"] != "active":
        raise HTTPException(400, "Bu qavat aktiv emas")
    if danger_reasons():
        add_alert("danger", "floor_blocked", floor=n)
        raise HTTPException(409, "Qizil zona: xavf bartaraf etilmaguncha qabul qilinmaydi")
    if f["progress"] < 100:
        raise HTTPException(400, "Qavat hali tugallanmagan")
    f["status"] = "done"
    add_alert("success", "floor_accepted", floor=n)
    nxt = next((x for x in STATE["floors"] if x["n"] == n + 1), None)
    if nxt:
        nxt["status"] = "active"
        STATE["task"]["floor"] = nxt["n"]
        for w in STATE["workers"]:
            if w["role"] != "crane_op":
                w["zone"] = nxt["zone_tag"]
        cam = STATE["cameras"][0]
        cam["floor"], cam["tag"] = nxt["n"], f"{STATE['project']['prefix']}-A-{nxt['n']:02d}-CV-01"
    return public_state()


@app.post("/api/scenario/reset")
async def scenario_reset():
    activate_project(STATE["project"]["id"])
    return public_state()


# ---------------------------------------------------------------------------
# Ishga tushirish:  python main.py
# HTTPS (telefon kamerasi uchun shart) + lokal tarmoqqa ochiq (0.0.0.0), port 8443.
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    import uvicorn

    cert, key = BASE_DIR / "certs" / "cert.pem", BASE_DIR / "certs" / "key.pem"
    if cert.exists() and key.exists():
        print("\n  ARIN Construction:  https://localhost:8443")
        print("  Telefon uchun manzil saytdagi 'Kameralar' sahifasida.\n")
        uvicorn.run("main:app", host="0.0.0.0", port=8443, ssl_certfile=str(cert), ssl_keyfile=str(key), reload=True)
    else:
        print("\n  certs/ topilmadi — HTTPS'siz ishga tushdi (telefon kamerasi ishlamaydi): http://localhost:8000\n")
        uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
