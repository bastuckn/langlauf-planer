# Langlauf-Planer

Lists Swiss cross-country ski areas with open trails (from bergfex.ch), sorted by travel time (car or public transport) from your address.

## Data sources and use

This is a personal, non-commercial project and is **not affiliated with bergfex**.

- **Trail reports** are read from [bergfex.ch](https://www.bergfex.ch/schweiz/langlaufen/loipenberichte/)
  each time you search (cached for 15 minutes). The data belongs to bergfex GmbH, and its
  [terms](https://www.bergfex.com/c/agb/) allow using it only after consulting bergfex. This
  repository contains none of their data, and every result links back to the area's bergfex page.
  You may run the app for yourself only. **Do not host it for others** or run it as a public service.
- **Addresses** are looked up with [Photon](https://photon.komoot.io) and
  [Nominatim](https://nominatim.org). Both use OpenStreetMap data © OpenStreetMap contributors (ODbL).
- **Driving times** come from the public [OSRM](https://project-osrm.org) demo server, which is
  meant for light use only.
- **Public transport times** come from [transport.opendata.ch](https://transport.opendata.ch),
  which has a daily request limit.
- **Start points** in `places.json` were collected for this project from tourism websites and
  OpenStreetMap.

All of these services are free, and this project would not exist without them. Many thanks to
the people who build and run them. The app is written to use them as lightly as possible:

- the bergfex trail reports are fetched at most once every 15 minutes, however often you search
- start points are looked up once and stored in `places.json`, not on every search
- public transport results are cached, and at most 4 lookups run at the same time
- changing the sort order or your daily km happens in the browser, without new requests
- every request identifies the app with its own User-Agent

If you change the code, please keep it that way.

## Setup (once)

    python3 -m venv .venv
    .venv/bin/pip install -r requirements.txt
    .venv/bin/python places.py      # finds a start point for every region -> places.json (a few minutes)

## Run

    .venv/bin/python app.py

Open http://localhost:8000. On your iPhone (same Wi-Fi): http://<computer-IP>:8000
(find the IP with `hostname -I`). In Safari: Share -> "Add to Home Screen".
The last address, technique and travel mode are remembered.

## Sorting

- **Reisezeit**: shortest travel time first
- **Offene km**: most open km first
- **Smart**: open km per hour of one-way travel time. The km are capped at what you ski in a day
  (set it in the field that appears), so huge areas don't win just because of their size.

## Files

- `bergfex.py`  - reads the trail report table (cached 15 min)
- `places.py`   - finds a start point per region, stored in `places.json`
- `routing.py`  - driving times via the free OSRM server (no live traffic)
- `transit.py`  - public transport times via transport.opendata.ch (leaving now, or at 08:00
  next morning when you search after 14:00)
- `app.py`, `templates/index.html` - the web page

## Fixing a start point

Open `places.json` and find the region. `lat`/`lon`/`label` is the main entry point (usually the
Nordic centre), used for public transport. An optional `parking` with its own `lat`/`lon`/`label`
is used for the car; without it the car goes to the main point too. Copy coordinates by
right-clicking the spot in Google Maps, and set `"source": "manual"` so it is never overwritten.

Example:

    "Melchsee-Frutt": {
      "lat": 46.77591, "lon": 8.26917, "label": "Melchsee-Frutt Bergstation",
      "parking": {"lat": 46.80226, "lon": 8.27936, "label": "Talstation Stöckalp", "lift": true},
      "source": "manual"
    }

`"lift": true` marks a parking lot at a valley station: the car time then shows "+ Bahn",
because you still take the mountain railway up to the main point.

`"source": "region"` means no trail was found and the village/valley centre is used.
To look a region up again, delete its entry and restart.
