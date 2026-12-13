"""Cross-country ski planner: open trails in Switzerland, sorted by driving time.

Run:   .venv/bin/python app.py
Open:  http://localhost:8000  (or http://<this computer's IP>:8000 on your iPhone, same Wi-Fi)
"""

import time
from urllib.parse import urlencode

from flask import Flask, make_response, render_template, request

import bergfex
import places
import routing

app = Flask(__name__)
ONE_YEAR = 365 * 24 * 3600


def maps_link(origin: dict, dest: dict) -> str:
    """Google Maps directions link: shows the live-traffic time when tapped."""
    return "https://www.google.com/maps/dir/?" + urlencode(
        {
            "api": 1,
            "origin": f"{origin['lat']},{origin['lon']}",
            "destination": f"{dest['lat']},{dest['lon']}",
            "travelmode": "driving",
        }
    )


def build_results(address: str, technique: str) -> tuple[dict, list[dict], list[str]]:
    hits = places.geocode(address)
    if not hits:
        raise ValueError(f"Address not found: {address}")
    origin = hits[0]

    open_regions = [r for r in bergfex.fetch_regions() if r.open_km(technique) > 0]
    start_points = places.get_places([r.name for r in open_regions])

    located = [r for r in open_regions if start_points[r.name]]
    missing = [r.name for r in open_regions if not start_points[r.name]]

    times = routing.drive_times(origin, [start_points[r.name] for r in located])

    rows = []
    for region, (minutes, km) in zip(located, times):
        point = start_points[region.name]
        rows.append(
            {
                "name": region.name,
                "url": region.url,
                "report_date": region.report_date,
                "open_km": region.open_km(technique),
                "total_km": region.total_km(technique),
                "minutes": minutes,
                "distance_km": km,
                "start_label": point["label"],
                "start_is_region": point["source"] == "region",
                "maps": maps_link(origin, point),
            }
        )
    rows.sort(key=lambda r: (r["minutes"] is None, r["minutes"] or 0))
    return origin, rows, missing


@app.route("/")
def index():
    address = request.args.get("address", request.cookies.get("address", "")).strip()
    technique = request.args.get("technique", request.cookies.get("technique", "skating"))
    technique = "classic" if technique == "classic" else "skating"
    run = "address" in request.args and address

    ctx = {"address": address, "technique": technique, "rows": None, "error": None}
    if run:
        start = time.time()
        try:
            ctx["origin"], ctx["rows"], ctx["missing"] = build_results(address, technique)
        except Exception as exc:  # show any failure on the page instead of a crash
            ctx["error"] = str(exc)
        ctx["seconds"] = time.time() - start

    resp = make_response(render_template("index.html", **ctx))
    if run:
        resp.set_cookie("address", address, max_age=ONE_YEAR)
        resp.set_cookie("technique", technique, max_age=ONE_YEAR)
    return resp


if __name__ == "__main__":
    # host 0.0.0.0 makes it reachable from your phone on the same Wi-Fi
    app.run(host="0.0.0.0", port=8000, debug=False)
