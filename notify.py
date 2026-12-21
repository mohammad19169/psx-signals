"""Push phone notifications for new BUY/SELL signals via ntfy.sh (free app, no account needed).

Enabled only when the NTFY_TOPIC environment variable is set (a GitHub secret in the scheduled workflow).
Each signal is sent once - already-sent alerts are remembered in data/alerts_sent.json.
"""
import hashlib
import os
import time
import urllib.request

import fetch

DASHBOARD_URL = "https://mohammad19169.github.io/psx-signals/"
SENT_FILE = "alerts_sent.json"


def _push(topic, title, body, tags, priority="default"):
    if priority != "default":
        time.sleep(5)  # arriving seconds after a quiet message keeps phones from grouping away the popup
    req = urllib.request.Request(f"https://ntfy.sh/{topic}", data=body.encode("utf-8"), method="POST", headers={
        "Title": title, "Tags": tags, "Priority": priority, "Click": DASHBOARD_URL,
    })
    with urllib.request.urlopen(req, timeout=30) as resp:
        resp.read()


def send_alerts(stocks, market, warnings, sizing=None, log=print):
    topic = os.environ.get("NTFY_TOPIC", "").strip()
    if not topic:
        return
    sent = fetch.load_json(SENT_FILE) or []
    new = [s for s in stocks if s["status"] in ("BUY", "SELL")
           and f"{s['symbol']}:{s['status']}:{s['signal_date']}" not in sent]

    if new:
        new.sort(key=lambda s: (s["status"] != "SELL", -s["score"]))  # sells first - they need action
        lines = []
        for s in new:
            line = f"{s['status']} {s['symbol']} @ {s['close']:,.2f}"
            if s["status"] == "BUY":
                line += f" | stop {s['stop']:,.2f} | {s['confidence']} confidence"
                size = sizing(s["symbol"], s["close"], s["stop"]) if sizing else None
                if size and size["shares"]:
                    line += (f"\n  Suggested: buy {size['shares']:,} shares (~Rs {size['amount']:,.0f})."
                             f" If the stop is hit you lose ~Rs {size['risk']:,.0f}")
                elif size:
                    line += f"\n  Suggested: skip - {size['note']}"
            lines.append(line + f"\n  {s['reasons'][0]}")
        n_buy = sum(s["status"] == "BUY" for s in new)
        n_sell = len(new) - n_buy
        title = "PSX signals: " + ", ".join(p for p in (f"{n_buy} BUY" if n_buy else "",
                                                       f"{n_sell} SELL" if n_sell else "") if p)
        body = "\n".join(lines) + f"\n\nMarket: {market['label']}. Tap to open the dashboard."
        try:
            _push(topic, title, body, "chart_with_upwards_trend", "high")
            sent += [f"{s['symbol']}:{s['status']}:{s['signal_date']}" for s in new]
            log(f"Sent phone alert: {title}")
        except Exception as e:
            log(f"Could not send phone alert: {e}")

    failed = sum("download failed" in w for w in warnings)
    key = f"datafail:{market['date']}"
    if failed >= 5 and key not in sent:
        try:
            _push(topic, "PSX signals: data update problem",
                  f"{failed} of 31 downloads from PSX failed - the dashboard is using saved data. "
                  "If this keeps happening, the PSX website may have changed.", "warning")
            sent.append(key)
        except Exception as e:
            log(f"Could not send phone alert: {e}")

    fetch.save_json(SENT_FILE, sent[-300:])


def _private_key(topic, key):
    """alerts_sent.json is in the public repo, so holding-related keys are stored only as hashes."""
    return "h:" + hashlib.sha256(f"{topic}|{key}".encode()).hexdigest()[:20]


def send_holdings(holdings, log=print):
    topic = os.environ.get("NTFY_TOPIC", "").strip()
    if not topic or not holdings:
        return
    sent = fetch.load_json(SENT_FILE) or []
    date = max(h["date"] for h in holdings)
    order = {"EXIT": 0, "WEAK": 1, "HOLD": 2}
    fmt = lambda h: (f"{h['symbol']} {h['close']:,.2f} ({h['pl_pct']:+.1%})"
                     + (f" exit<{h['stop']:,.2f}" if h["stop"] and h["status"] != "EXIT" else "") + f" - {h['reasons'][0]}")

    # 1) one quiet portfolio summary per trading day (sent first so the popup below arrives last)
    key = _private_key(topic, f"summary:{date}")
    if key not in sent:
        value, cost = sum(h["value"] for h in holdings), sum(h["cost_val"] for h in holdings)
        counts = {s: sum(h["status"] == s for h in holdings) for s in order}
        title = (f"My portfolio {(value / cost - 1) if cost else 0:+.1%} | "
                 + ", ".join(f"{n} {s}" for s, n in counts.items() if n))
        lines = [f"Value Rs {value:,.0f} | P/L Rs {value - cost:+,.0f} (close {date})", ""]
        for s in order:
            group = sorted((h for h in holdings if h["status"] == s), key=lambda h: h["pl_pct"])
            if group:
                lines.append(f"{s}:")
                lines += [f"  {fmt(h)}" for h in group]
        try:
            _push(topic, title, "\n".join(lines), "briefcase")
            sent.append(key)
            log("Sent portfolio summary")
        except Exception as e:
            log(f"Could not send portfolio summary: {e}")

    # 2) popup when a holding turns WEAK or EXIT today
    changed = [h for h in holdings if h["status"] != h["prev_status"] and h["status"] in ("EXIT", "WEAK")
               and _private_key(topic, f"{h['symbol']}:{h['status']}:{h['date']}") not in sent]
    if changed:
        changed.sort(key=lambda h: order[h["status"]])
        n_exit = sum(h["status"] == "EXIT" for h in changed)
        title = "Your holdings: " + (f"{n_exit} EXIT signal" + ("s" if n_exit > 1 else "") if n_exit
                                     else f"{len(changed)} turned weak")
        body = "\n".join(f"{h['status']}: {fmt(h)}" for h in changed)
        try:
            _push(topic, title, body + "\n\nBased on the close of " + date + ".", "warning", "high")
            sent += [_private_key(topic, f"{h['symbol']}:{h['status']}:{h['date']}") for h in changed]
            log("Sent holdings alert")
        except Exception as e:
            log(f"Could not send holdings alert: {e}")

    fetch.save_json(SENT_FILE, sent[-300:])


def send_test(topic):
    _push(topic, "PSX signals connected",
          "Phone alerts are working. You'll get a notification when a new BUY or SELL signal "
          "appears for a KMI-30 stock (checked every weekday after market close).", "white_check_mark")
