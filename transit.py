"""Public transport times from one origin to many destinations.

Uses the free Swiss timetable API transport.opendata.ch (no account needed). It answers one
trip per request and has a daily limit, so results are cached.
"""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import requests

API_URL = "https://transport.opendata.ch/v1/connections"
HEADERS = {"User-Agent": "langlauf-planner-personal/0.1"}
SWISS_TIME = ZoneInfo("Europe/Zurich")  # the computer's own clock may be set to another zone
MORNING = 8  # searches in the afternoon or at night plan for 08:00 instead
LAST_START = 14
MAX_WAIT = timedelta(hours=3)  # ignore later trips: the API skips to the evening or next day
WORKERS = 4  # parallel requests: be gentle with the free server

_cache: dict[tuple, dict | None] = {}


def departure_time(now: datetime | None = None) -> datetime:
    """When to leave: the next half hour during the day, otherwise the next morning at 08:00."""
    now = now or datetime.now(SWISS_TIME)
    morning = now.replace(hour=MORNING, minute=0, second=0, microsecond=0)
    if now <= morning:
        return morning
    if now.hour >= LAST_START:
        return morning + timedelta(days=1)
    half_hour = now.replace(minute=now.minute // 30 * 30, second=0, microsecond=0)
    return half_hour if half_hour == now else half_hour + timedelta(minutes=30)


def _minutes(duration: str) -> int:
    """'00d01:23:00' -> 83"""
    days, clock = duration.split("d")
    hours, minutes, _ = clock.split(":")
    return int(days) * 1440 + int(hours) * 60 + int(minutes)


def _fastest_trip(origin: dict, dest: dict, when: datetime) -> dict | None:
    key = (origin["lat"], origin["lon"], dest["lat"], dest["lon"], when)
    if key in _cache:
        return _cache[key]
    resp = requests.get(
        API_URL,
        params={
            "from": f"{origin['lat']},{origin['lon']}",
            "to": f"{dest['lat']},{dest['lon']}",
            "date": when.strftime("%Y-%m-%d"),
            "time": when.strftime("%H:%M"),
            "limit": 4,
        },
        headers=HEADERS,
        timeout=20,
    )
    resp.raise_for_status()
    trips = []
    for c in resp.json().get("connections", []):
        departure = datetime.strptime(c["from"]["departure"], "%Y-%m-%dT%H:%M:%S%z")
        if c.get("duration") and departure <= when + MAX_WAIT:
            trips.append(
                {
                    "minutes": _minutes(c["duration"]),
                    "departure": departure.strftime("%H:%M"),
                    "transfers": c["transfers"],
                }
            )
    _cache[key] = min(trips, key=lambda t: t["minutes"], default=None)
    return _cache[key]


def transit_times(origin: dict, destinations: list[dict], when: datetime) -> list[dict | None]:
    """Return the fastest of the next trips, [{minutes, departure, transfers}, ...], in the same
    order as destinations (None if there is no connection or its lookup failed)."""
    for key in [k for k in _cache if k[-1] < when]:  # drop outdated departure times
        _cache.pop(key, None)

    errors = []

    def lookup(dest: dict) -> dict | None:
        try:
            return _fastest_trip(origin, dest, when)
        except requests.RequestException as exc:
            errors.append(exc)
            return None

    with ThreadPoolExecutor(WORKERS) as pool:
        trips = list(pool.map(lookup, destinations))
    if errors and not any(trips):
        raise RuntimeError(f"Public transport lookup failed: {errors[0]}")
    return trips
