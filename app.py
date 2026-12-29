"""Cross-country ski planner: open trails in Switzerland, sorted by driving time.

Run:   .venv/bin/python app.py
Open:  http://localhost:8000  (or http://<this computer's IP>:8000 on your iPhone, same Wi-Fi)
"""

import time
from datetime import datetime
from urllib.parse import urlencode

from flask import Flask, make_response, render_template, request

import bergfex
import places
import routing
import transit

app = Flask(__name__)
ONE_YEAR = 365 * 24 * 3600


def maps_link(origin: dict, dest: dict, mode: str) -> str:
    """Google Maps directions link: shows the live time when tapped."""
    return "https://www.google.com/maps/dir/?" + urlencode(
        {
            "api": 1,
            "origin": f"{origin['lat']},{origin['lon']}",
            "destination": f"{dest['lat']},{dest['lon']}",
            "travelmode": "transit" if mode == "transit" else "driving",
        }
    )


def build_results(address: str, technique: str, mode: str, when: datetime) -> tuple[dict, list[dict], list[str]]:
    hits = places.geocode(address)
    if not hits:
        raise ValueError(f"Address not found: {address}")
    origin = hits[0]

    open_regions = [r for r in bergfex.fetch_regions() if r.open_km(technique) > 0]
    start_points = places.get_places([r.name for r in open_regions])

    located = [r for r in open_regions if start_points[r.name]]
    missing = [r.name for r in open_regions if not start_points[r.name]]

    # Public transport goes to the Nordic centre / trail start, the car to its parking if known.
    points = [start_points[r.name] for r in located]
    if mode != "transit":
        points = [p.get("parking", p) for p in points]
    if mode == "transit":
        trips = transit.transit_times(origin, points, when)
    else:
        trips = [{"minutes": m, "distance_km": km} for m, km in routing.drive_times(origin, points)]

    rows = []
    for region, point, trip in zip(located, points, trips):
        trip = trip or {}
        main = start_points[region.name]
        rows.append(
            {
                "name": region.name,
                "url": region.url,
                "report_date": region.report_date,
                "open_km": region.open_km(technique),
                "total_km": region.total_km(technique),
                "minutes": trip.get("minutes"),
                "distance_km": trip.get("distance_km"),
                "departure": trip.get("departure"),
                "transfers": trip.get("transfers"),
                "start_label": point["label"],
                "start_is_region": point.get("source") == "region",
                # car-free resort: after parking at the valley station you continue by mountain railway
                "lift_to": main["label"] if point.get("lift") else None,
                "maps": maps_link(origin, point, mode),
            }
        )
    rows.sort(key=lambda r: (r["minutes"] is None, r["minutes"] or 0))
    return origin, rows, missing


@app.route("/")
def index():
    address = request.args.get("address", request.cookies.get("address", "")).strip()
    technique = request.args.get("technique", request.cookies.get("technique", "skating"))
    technique = "classic" if technique == "classic" else "skating"
    mode = request.args.get("mode", request.cookies.get("mode", "driving"))
    mode = "transit" if mode == "transit" else "driving"
    run = "address" in request.args and address

    ctx = {"address": address, "technique": technique, "mode": mode, "rows": None, "error": None}
    if run:
        start = time.time()
        ctx["when"] = when = transit.departure_time()
        try:
            ctx["origin"], ctx["rows"], ctx["missing"] = build_results(
                address, technique, mode, when
            )
        except Exception as exc:  # show any failure on the page instead of a crash
            ctx["error"] = str(exc)
        ctx["seconds"] = time.time() - start

    resp = make_response(render_template("index.html", **ctx))
    if run:
        resp.set_cookie("address", address, max_age=ONE_YEAR)
        resp.set_cookie("technique", technique, max_age=ONE_YEAR)
        resp.set_cookie("mode", mode, max_age=ONE_YEAR)
    return resp


if __name__ == "__main__":
    # host 0.0.0.0 makes it reachable from your phone on the same Wi-Fi
    app.run(host="0.0.0.0", port=8000, debug=False)
