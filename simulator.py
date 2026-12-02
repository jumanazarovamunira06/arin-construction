"""
ARIN Construction — Qurilish maydoni simulyatori.

Haqiqiy tizimda bu ma'lumotlarni AI kamera (CCTV) va BLE mayoqchalar yuboradi.
Demo uchun ular shu skript orqali /api/telemetry endpointiga yuboriladi.

Ishlatish (server ishlab turgan holda, alohida terminalda):
    python simulator.py                 # normal holat: 4/4 usta
    python simulator.py --absent 2      # 2 ta usta kelmagan
    python simulator.py --violation     # kaskasiz ishchi aniqlandi
    python simulator.py --zone YUN-A-04-BETON --interval 3
"""
import argparse
import json
import random
import time
import urllib.request
from datetime import datetime

parser = argparse.ArgumentParser(description="ARIN maydon simulyatori")
parser.add_argument("--url", default="http://127.0.0.1:8000")
parser.add_argument("--zone", default=None, help="Zona tegi (bo'sh bo'lsa aktiv qavat olinadi)")
parser.add_argument("--absent", type=int, default=0, help="Kelmagan ishchilar soni")
parser.add_argument("--violation", action="store_true", help="Kaskasiz ishchi")
parser.add_argument("--interval", type=float, default=2.0, help="Yuborish oralig'i (soniya)")
parser.add_argument("--once", action="store_true", help="Faqat bitta paket yuborish")
args = parser.parse_args()


def get_json(path):
    with urllib.request.urlopen(args.url + path, timeout=5) as r:
        return json.load(r)


def post_json(path, data):
    req = urllib.request.Request(
        args.url + path, data=json.dumps(data).encode(), headers={"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(req, timeout=5) as r:
        return json.load(r)


def active_floor(state):
    return next(f for f in state["floors"] if f["status"] in ("active", "danger"))


while True:
    state = get_json("/api/state")
    floor = active_floor(state)
    zone = args.zone or floor["zone_tag"]
    required = state["task"]["required_workers"]
    present = max(0, required - args.absent)

    payload = {
        "project_id": "YUN-SITI-A",
        "zone_tag": zone,
        "timestamp": datetime.now().isoformat(),
        "camera_payload": {
            "node_id": floor["camera_tag"],
            "workers_detected": present,
            "safety_violations": 1 if args.violation else 0,
            "current_volumetric_progress": floor["progress"],
        },
        "active_tag_ids": [f"BLE-{random.randint(100, 999):04d}" for _ in range(present)],
        "registered_absentee_count": args.absent,
    }
    res = post_json("/api/telemetry", payload)
    m = res["metrics"]
    print(f"[{datetime.now():%H:%M:%S}] {zone}: ishchilar={m['workers_on_site']}, "
          f"buzilish={m['safety_violations_found']}, kechikish={m['predicted_delay_hours']} soat, "
          f"zarar=${m['calculated_capital_burn_usd']}")
    if args.once:
        break
    time.sleep(args.interval)
