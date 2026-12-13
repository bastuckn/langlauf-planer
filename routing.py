"""Driving times from one origin to many destinations.

Uses the free public OSRM server (OpenStreetMap data, no account needed).
Limitation: OSRM knows road speeds but NOT live traffic. Swap this function
for TomTom/Google later if you want traffic-aware times.
"""

import requests

OSRM_URL = "https://router.project-osrm.org/table/v1/driving/"
HEADERS = {"User-Agent": "langlauf-planner-personal/0.1"}


def drive_times(origin: dict, destinations: list[dict]) -> list[tuple[float | None, float | None]]:
    """Return [(minutes, km), ...] in the same order as destinations (None if unreachable)."""
    if not destinations:
        return []
    coords = ";".join(f"{p['lon']},{p['lat']}" for p in [origin, *destinations])
    resp = requests.get(
        OSRM_URL + coords,
        params={"sources": "0", "annotations": "duration,distance"},
        headers=HEADERS,
        timeout=30,
    )
    resp.raise_for_status()
    data = resp.json()
    if data.get("code") != "Ok":
        raise RuntimeError(f"Routing failed: {data.get('message', data.get('code'))}")
    durations = data["durations"][0][1:]
    distances = data["distances"][0][1:]
    return [
        (d / 60 if d is not None else None, m / 1000 if m is not None else None)
        for d, m in zip(durations, distances)
    ]
