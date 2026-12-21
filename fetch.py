"""Download KMI-30 constituents and daily price history from the PSX data portal (dps.psx.com.pk)."""
import csv
import html.parser
import http.cookiejar
import json
import os
import re
import time
import urllib.request
from datetime import datetime, timedelta, timezone

BASE = "https://dps.psx.com.pk"
PKT = timezone(timedelta(hours=5))
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0 Safari/537.36")
REQUEST_DELAY = 1.0  # seconds between requests, to keep load on PSX light
DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")


class _TableParser(html.parser.HTMLParser):
    """Collects <td> cells of every table row; uses the data-order attribute (raw value) when present."""

    def __init__(self):
        super().__init__()
        self.rows, self._row, self._cell, self._order = [], None, None, None

    def handle_starttag(self, tag, attrs):
        if tag == "tr":
            self._row = []
        elif tag == "td" and self._row is not None:
            self._cell, self._order = "", dict(attrs).get("data-order")

    def handle_data(self, data):
        if self._cell is not None:
            self._cell += data

    def handle_endtag(self, tag):
        if tag == "td" and self._cell is not None:
            self._row.append(self._order if self._order is not None else self._cell.strip())
            self._cell = None
        elif tag == "tr" and self._row is not None:
            if self._row:
                self.rows.append(self._row)
            self._row = None


def _num(s):
    try:
        return float(str(s).replace(",", "").replace("%", "").strip())
    except ValueError:
        return None


class PSXClient:
    def __init__(self):
        jar = http.cookiejar.CookieJar()
        self.opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
        self.token = None

    def _get(self, path, headers=None):
        req = urllib.request.Request(BASE + path, headers={"User-Agent": UA, **(headers or {})})
        with self.opener.open(req, timeout=30) as resp:
            return resp.read().decode("utf-8", "replace")

    def _new_session(self):
        page = self._get("/company/MEBL")
        m = re.search(r'"_k":"([^"]+)"', page)
        if not m:
            raise RuntimeError("Could not find the PSX session token - the PSX website may have changed.")
        self.token = m.group(1)

    def constituents(self, index="KMI30"):
        """Current index members with live price info: [{symbol, name, ldcp, current, change_pct, volume, weight}]."""
        parser = _TableParser()
        parser.feed(self._get(f"/indices/{index}"))
        out, seen = [], set()
        for cells in parser.rows:
            if len(cells) < 9 or not re.fullmatch(r"[A-Z0-9]+", cells[0] or ""):
                continue
            sym = cells[0]
            if sym in seen:
                continue
            seen.add(sym)
            out.append({
                "symbol": sym, "name": cells[1],
                "ldcp": _num(cells[2]), "current": _num(cells[3]),
                "change_pct": _num(cells[5]), "weight": _num(cells[6]),
                "volume": _num(cells[8]),
            })
        if len(out) < 10:
            raise RuntimeError(f"Only found {len(out)} constituents on the {index} page - the page layout may have changed.")
        return out

    def eod(self, symbol, _retry=True):
        """Daily bars, oldest first: [{date, open, close, volume}]."""
        if not self.token:
            self._new_session()
        body = self._get(f"/timeseries/eod/{symbol}", {
            "Accept": "application/json, text/javascript, */*; q=0.01",
            "X-Requested-With": "XMLHttpRequest",
            "X-Req-Id": self.token,
            "Referer": f"{BASE}/company/{symbol}",
        })
        try:
            payload = json.loads(body)
        except ValueError:
            if _retry:  # session token probably expired - get a fresh one and try once more
                self.token = None
                return self.eod(symbol, _retry=False)
            raise RuntimeError(f"PSX did not return price data for {symbol}")
        if payload.get("status") != 1 or not payload.get("data"):
            raise RuntimeError(f"PSX returned no price data for {symbol}: {payload.get('message')}")
        bars = {}
        for row in payload["data"]:
            if len(row) < 3 or not row[1]:
                continue
            date = datetime.fromtimestamp(row[0], PKT).date().isoformat()
            bars[date] = {"date": date, "close": float(row[1]), "volume": float(row[2] or 0),
                          "open": float(row[3]) if len(row) > 3 and row[3] else float(row[1])}
        return [bars[d] for d in sorted(bars)]


def save_bars(symbol, bars):
    os.makedirs(DATA_DIR, exist_ok=True)
    with open(os.path.join(DATA_DIR, f"{symbol}.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["date", "open", "close", "volume"])
        w.writeheader()
        w.writerows(bars)


def load_bars(symbol):
    path = os.path.join(DATA_DIR, f"{symbol}.csv")
    if not os.path.exists(path):
        return None
    with open(path, newline="") as f:
        return [{"date": r["date"], "open": float(r["open"]), "close": float(r["close"]),
                 "volume": float(r["volume"])} for r in csv.DictReader(f)]


def save_json(name, obj):
    os.makedirs(DATA_DIR, exist_ok=True)
    with open(os.path.join(DATA_DIR, name), "w") as f:
        json.dump(obj, f, indent=1)


def load_json(name):
    path = os.path.join(DATA_DIR, name)
    if not os.path.exists(path):
        return None
    with open(path) as f:
        return json.load(f)


def update_all(symbols, offline=False, log=print):
    """Refresh history for each symbol (falls back to the local cache on failure). Returns (data, warnings)."""
    client, data, warnings = PSXClient(), {}, []
    for i, sym in enumerate(symbols, 1):
        bars = None
        if not offline:
            try:
                bars = client.eod(sym)
                save_bars(sym, bars)
                log(f"  [{i}/{len(symbols)}] {sym}: {len(bars)} days, last {bars[-1]['date']}")
            except Exception as e:  # network/site problem: use cached data if we have it
                warnings.append(f"{sym}: download failed ({e}); using saved data")
                log(f"  [{i}/{len(symbols)}] {sym}: download failed - {e}")
            time.sleep(REQUEST_DELAY)
        if bars is None:
            bars = load_bars(sym)
            if bars is None:
                warnings.append(f"{sym}: no data available")
                continue
        data[sym] = bars
    return data, warnings
