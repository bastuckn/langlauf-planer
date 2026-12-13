"""Read the Swiss cross-country trail reports from bergfex.ch."""

import re
import time
from dataclasses import dataclass
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

URL = "https://www.bergfex.ch/schweiz/langlaufen/loipenberichte/"
HEADERS = {"User-Agent": "Mozilla/5.0 (personal cross-country trip planner)"}
CACHE_SECONDS = 15 * 60  # don't hit bergfex more than every 15 minutes

_cache: tuple[float, list] | None = None


@dataclass
class Region:
    name: str
    url: str
    report_date: str  # as shown by bergfex, e.g. "Heute, 08:01" or "Mi, 09.12."
    classic_open: float
    classic_total: float
    skating_open: float
    skating_total: float

    def open_km(self, technique: str) -> float:
        return self.skating_open if technique == "skating" else self.classic_open

    def total_km(self, technique: str) -> float:
        return self.skating_total if technique == "skating" else self.classic_total


def _parse_cell(td) -> tuple[float, float]:
    """Return (open km, total km) from one table cell, e.g. '3,5 km von 19 km'.

    Uses the visible text: bergfex shows '-' for areas without a current report,
    even when the hidden sort value still holds an older number.
    """
    text = td.get_text(" ", strip=True)
    numbers = [float(n.replace(".", "").replace(",", ".")) for n in re.findall(r"\d[\d.,]*", text)]
    if text.startswith("-") or not numbers:
        return 0.0, 0.0
    return numbers[0], numbers[1] if len(numbers) > 1 else 0.0


def fetch_regions() -> list[Region]:
    """Return all regions listed by bergfex (cached for CACHE_SECONDS)."""
    global _cache
    if _cache and time.time() - _cache[0] < CACHE_SECONDS:
        return _cache[1]

    resp = requests.get(URL, headers=HEADERS, timeout=20)
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "html.parser")

    regions = []
    for tr in soup.select("table tr"):
        tds = tr.find_all("td")
        if len(tds) < 4:
            continue  # header row
        link = tds[1].find("a")
        if not link:
            continue
        status = tds[0].find(attrs={"title": True})
        classic_open, classic_total = _parse_cell(tds[2])
        skating_open, skating_total = _parse_cell(tds[3])
        regions.append(
            Region(
                name=link.get_text(strip=True),
                url=urljoin(URL, link["href"]),
                report_date=status["title"] if status else "",
                classic_open=classic_open,
                classic_total=classic_total,
                skating_open=skating_open,
                skating_total=skating_total,
            )
        )

    if not regions:
        raise RuntimeError("No regions found: bergfex may have changed its page layout.")
    _cache = (time.time(), regions)
    return regions
