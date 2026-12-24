"""Bridge traffic: TomTom if TOMTOM_API_KEY is set, else fixed demo data."""
import json
import os
import time
import urllib.request
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter

router = APIRouter()
_cache = {"at": 0.0, "data": None}
# name, latitude, longitude (approximate), demo base speed km/h (not a legal limit)
BRIDGES = [
    ("Vidyasagar Setu", 22.5571, 88.3279, 60),
    ("Howrah Bridge (Rabindra Setu)", 22.5851, 88.3468, 40),
    ("Nivedita Setu", 22.6534, 88.3529, 60),
    ("Vivekananda Setu (Bally)", 22.6525, 88.3548, 40),
]


def live_ratio(lat, lng, key):
    url = ("https://api.tomtom.com/traffic/services/4/flowSegmentData/absolute/10/json"
           f"?point={lat},{lng}&unit=KMPH&key={key}")
    with urllib.request.urlopen(url, timeout=6) as r:
        d = json.load(r)["flowSegmentData"]
    return d["currentSpeed"] / d["freeFlowSpeed"], d["currentSpeed"]


def demo_ratio(hour):
    if 8 <= hour < 11 or 17 <= hour < 21:
        return 0.45
    return 0.95 if hour >= 22 or hour < 6 else 0.7


@router.get("/api/v1/traffic")
def traffic():
    if _cache["data"] and time.time() - _cache["at"] < 120:
        return _cache["data"]
    key = os.getenv("TOMTOM_API_KEY", "")
    hour = datetime.now(timezone(timedelta(hours=5, minutes=30))).hour
    rows = []
    for name, lat, lng, base in BRIDGES:
        ratio, speed, source = demo_ratio(hour), None, "static demo"
        if key:
            try:
                ratio, speed = live_ratio(lat, lng, key)
                source = "TomTom live"
            except Exception:
                source = "static demo (TomTom failed)"
        level = "free" if ratio >= 0.75 else "slow" if ratio >= 0.5 else "congested"
        advised = base if level == "free" else min(base, 40) if level == "slow" else 20
        rows.append({"name": name, "lat": lat, "lng": lng, "speed": speed, "level": level,
                     "advised": advised, "source": source,
                     "next_hour": "congested" if demo_ratio((hour + 1) % 24) < 0.5 else "lighter"})
    _cache.update(at=time.time(), data=rows)
    return rows
