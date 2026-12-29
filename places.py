"""Find a starting point (lat/lon) for each region and remember it in places.json.

Search order, mirroring how you'd search by hand on a map:
  1. "<name> Langlaufzentrum", "<name> Loipe", "<name> Langlauf"
     (accepted only if the result's name really mentions Loipe/Langlauf/Nordic
      and lies within MAX_DISTANCE_KM of the region itself)
  2. the region name itself (village / valley centre)

Results are stored in places.json, which you can edit by hand: change lat/lon
to the Nordic centre / trail start and set "source" to "manual" so it is never overwritten.
An optional "parking": {"lat", "lon", "label"} is used for the car instead (public transport
always goes to lat/lon).
"""

import json
import math
import re
import time
from pathlib import Path

import requests

PLACES_FILE = Path(__file__).with_name("places.json")
PHOTON_URL = "https://photon.komoot.io/api/"
HEADERS = {"User-Agent": "langlauf-planner-personal/0.1"}
SWISS_BBOX = "5.9,45.8,10.6,47.9"  # also covers Liechtenstein
MAX_DISTANCE_KM = 15
TRAIL_WORDS = re.compile(r"loipe|langlauf|nordic|ski de fond|sci di fondo", re.I)


GENERIC_WORDS = re.compile(
    r"\b(ferienregion|region|nordic|langlauf|langlaufloipen|loipen?|panoramaloipe)\b", re.I
)
COUNTRIES = {"CH", "LI"}


def geocode(query: str) -> list[dict]:
    """Search OpenStreetMap. Returns Swiss/Liechtenstein hits:
    [{name, lat, lon, is_place}, ...], best first.

    Tries Photon first; if it is busy or unreachable, falls back to Nominatim."""
    try:
        return _geocode_photon(query)
    except requests.RequestException:
        return _geocode_nominatim(query)


def _geocode_photon(query: str) -> list[dict]:
    resp = requests.get(
        PHOTON_URL,
        params={"q": query, "limit": 8, "bbox": SWISS_BBOX},
        headers=HEADERS,
        timeout=10,
    )
    resp.raise_for_status()
    out = []
    for f in resp.json().get("features", []):
        props = f["properties"]
        if props.get("countrycode", "").upper() not in COUNTRIES:
            continue
        lon, lat = f["geometry"]["coordinates"]
        out.append(
            {
                "name": props.get("name") or "",
                "lat": lat,
                "lon": lon,
                # village / town / locality, as opposed to a peak, street or restaurant
                "is_place": props.get("osm_key") == "place" or props.get("type") in ("city", "district"),
            }
        )
    return out


NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
PLACE_TYPES = {"city", "town", "village", "hamlet", "suburb", "locality", "municipality", "isolated_dwelling"}


def _geocode_nominatim(query: str) -> list[dict]:
    """Fallback geocoder. Usage policy: max. 1 request per second, which places.py respects."""
    resp = requests.get(
        NOMINATIM_URL,
        params={
            "q": query,
            "format": "jsonv2",
            "limit": 8,
            "countrycodes": "ch,li",
        },
        headers=HEADERS,
        timeout=15,
    )
    resp.raise_for_status()
    return [
        {
            "name": hit.get("name") or "",
            "lat": float(hit["lat"]),
            "lon": float(hit["lon"]),
            "is_place": hit.get("addresstype") in PLACE_TYPES,
        }
        for hit in resp.json()
    ]


def _distance_km(a: dict, b: dict) -> float:
    dlat = math.radians(b["lat"] - a["lat"])
    dlon = math.radians(b["lon"] - a["lon"]) * math.cos(math.radians(a["lat"]))
    return 6371 * math.hypot(dlat, dlon)


def _tokens(text: str) -> set[str]:
    return {t for t in re.findall(r"\w+", text.lower()) if len(t) >= 3}


def _same_name(query: str, hit: dict) -> bool:
    """True if the hit's name shares a whole word with the query ('Ricken' != 'Rickenbach')."""
    return bool(_tokens(query) & _tokens(hit["name"]))


def _name_variants(name: str) -> list[str]:
    """'Alt St Johann-Wildhaus/Toggenburg' -> [full name, 'Alt St Johann', 'Wildhaus', ...]."""
    cleaned = re.sub(r"\s+", " ", GENERIC_WORDS.sub(" ", name)).strip(" -/+")
    variants = [cleaned]
    for part in re.split(r"\s*[/+(),]\s*|\s+-\s+|-", cleaned):
        part = part.strip()
        if len(part) > 2 and part not in variants:
            variants.append(part)
    for word in cleaned.split():  # last resort: single words, e.g. 'Töditritt'
        if len(word) >= 4 and word not in variants:
            variants.append(word)
    return variants


def find_start_point(name: str) -> dict | None:
    variants = _name_variants(name)

    # Where is the region? Prefer a village/locality with a matching name.
    center = fallback = None
    for variant in variants:
        hits = [h for h in geocode(variant) if _same_name(variant, h)]
        time.sleep(1)
        places_ = [h for h in hits if h["is_place"]]
        if places_:
            center = places_[0]
            break
        if hits and fallback is None:
            fallback = hits[0]
    center = center or fallback
    if center is None:
        return None

    # Is there a named trail / cross-country centre near it?
    for variant in variants[:2]:
        for suffix in ("Langlaufzentrum", "Loipe", "Langlauf"):
            for hit in geocode(f"{variant} {suffix}"):
                if TRAIL_WORDS.search(hit["name"]) and _distance_km(center, hit) <= MAX_DISTANCE_KM:
                    return {"lat": hit["lat"], "lon": hit["lon"], "label": hit["name"], "source": "trail"}
            time.sleep(1)

    return {"lat": center["lat"], "lon": center["lon"], "label": center["name"], "source": "region"}


def load_places() -> dict:
    if PLACES_FILE.exists():
        return json.loads(PLACES_FILE.read_text(encoding="utf-8"))
    return {}


def save_places(places: dict) -> None:
    PLACES_FILE.write_text(
        json.dumps(places, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8"
    )


def get_places(names: list[str]) -> dict:
    """Return {name: place or None}, looking up (and saving) any names not seen before."""
    places = load_places()
    for name in names:
        if name not in places:
            places[name] = find_start_point(name)
            save_places(places)  # save after each region, so progress is never lost
    return {n: places.get(n) for n in names}


if __name__ == "__main__":
    # Pre-fill places.json for every region bergfex lists:  python places.py [--redo]
    from bergfex import fetch_regions

    import sys

    names = [r.name for r in fetch_regions()]
    if "--redo" in sys.argv:  # look everything up again, except entries you fixed by hand
        save_places({k: v for k, v in load_places().items() if v and v.get("source") == "manual"})
    start = time.time()
    result = get_places(names)
    for n in names:
        p = result[n]
        print(f"{n:45} {p['source'] + ': ' + p['label'] if p else 'NOT FOUND'}")
    print(f"\n{len(names)} regions in {time.time() - start:.0f} s")
