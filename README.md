# Langlauf-Planer (MVP)

Lists Swiss cross-country ski areas with open trails (from bergfex.ch), sorted by driving time from your address.

## Setup (once)

    python3 -m venv .venv
    .venv/bin/pip install -r requirements.txt
    .venv/bin/python places.py      # finds a start point for every region -> places.json (a few minutes)

## Run

    .venv/bin/python app.py

Open http://localhost:8000. On your iPhone (same Wi-Fi): http://<computer-IP>:8000
(find the IP with `hostname -I`). In Safari: Share -> "Add to Home Screen".
The last address and technique are remembered.

## Files

- `bergfex.py`  - reads the trail report table (cached 15 min)
- `places.py`   - finds a start point per region, stored in `places.json`
- `routing.py`  - driving times via the free OSRM server (no live traffic)
- `app.py`, `templates/index.html` - the web page

## Fixing a start point

Open `places.json`, find the region, put in the lat/lon of your preferred parking lot
(right-click on the spot in Google Maps to copy the coordinates) and set `"source": "manual"`.
`"source": "region"` means no trail was found and the village/valley centre is used.
To look a region up again, delete its entry and restart.
