"""Track the user's own holdings and judge each one with the same trend/stop rules as the signals.

Holdings are private: they come from the HOLDINGS environment variable (a GitHub secret) or a local,
git-ignored holdings.txt - one holding per line:   SYMBOL  QUANTITY  AVERAGE_COST
Nothing about holdings is written to the repo, the public dashboard or the (public) workflow logs.
"""
import os
import time

import fetch
import strategy

LOCAL_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "holdings.txt")


def load():
    text = os.environ.get("HOLDINGS", "")
    if not text.strip() and os.path.exists(LOCAL_FILE):
        with open(LOCAL_FILE) as f:
            text = f.read()
    out = []
    for line in text.replace(",", " ").splitlines():
        parts = line.split("#")[0].split()
        if len(parts) < 3:
            continue
        try:
            out.append({"symbol": parts[0].upper(), "qty": float(parts[1]), "cost": float(parts[2])})
        except ValueError:
            continue
    return out


def _status(c, s50, s100, s200, i):
    """EXIT / WEAK / HOLD for a position on bar i. The purchase date is unknown, so this uses the
    trend (moving averages) rather than a trailing stop. `stop` is the close that would mean EXIT."""
    if None in (s50[i], s100[i], s200[i]):
        return "HOLD", None, ["Not enough price history to judge the trend"]
    stop = min(s100[i], s200[i])
    if c[i] < stop:
        return "EXIT", stop, [f"Downtrend: below its 100-day ({s100[i]:,.2f}) and 200-day ({s200[i]:,.2f}) averages"]
    if c[i] < s100[i] or c[i] < s200[i]:
        return "WEAK", stop, [f"Trend weakening: below its {100 if c[i] < s100[i] else 200}-day average"]
    if c[i] < s50[i]:
        return "WEAK", stop, [f"Pulled back below its 50-day average ({s50[i]:,.2f}), longer trend still up"]
    return "HOLD", stop, ["Uptrend intact"]


def analyse(holding, bars, signal):
    adj, _ = strategy.adjust_corporate_actions(bars)
    c = [b["close"] for b in adj]
    s50, s100, s200 = strategy.sma(c, 50), strategy.sma(c, 100), strategy.sma(c, 200)
    L = len(c) - 1
    status, stop, reasons = _status(c, s50, s100, s200, L)
    prev_status = _status(c, s50, s100, s200, L - 1)[0] if L > 0 else status
    if signal and signal["status"] == "BUY":
        reasons.append("System BUY signal is active - adding more fits the rules")
    elif signal and signal["status"] == "SELL":
        reasons.append("System SELL signal on this stock")
    if signal is None:
        reasons.append("Not a KMI-30 stock")
    close = c[L]
    value = close * holding["qty"]
    cost_val = holding["cost"] * holding["qty"]
    return {**holding, "date": adj[L]["date"], "close": close, "value": value, "cost_val": cost_val,
            "pl": value - cost_val, "pl_pct": close / holding["cost"] - 1 if holding["cost"] else 0,
            "status": status, "prev_status": prev_status, "stop": stop, "reasons": reasons}


def process(data, stocks, offline=False):
    """Returns analysed holdings (empty list if none configured). Logs nothing identifying."""
    holdings = load()
    if not holdings:
        return []
    signals = {s["symbol"]: s for s in stocks}
    client, out, missing = None, [], 0
    for h in holdings:
        bars = data.get(h["symbol"])
        if bars is None and not offline:  # non-KMI-30 holding: fetch it, but never save it to the repo
            try:
                client = client or fetch.PSXClient()
                bars = client.eod(h["symbol"])
                time.sleep(fetch.REQUEST_DELAY)
            except Exception:
                bars = None
        if not bars or len(bars) < 2:
            missing += 1
            continue
        out.append(analyse(h, bars, signals.get(h["symbol"])))
    print(f"Holdings: {len(out)} analysed" + (f", {missing} without data" if missing else ""))
    return out
