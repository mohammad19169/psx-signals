"""Update KMI-30 data, compute signals and open the dashboard.

Usage:  python run.py            (download fresh data, then open the dashboard)
        python run.py --offline  (use saved data only)
        python run.py --no-open  (don't open the browser, e.g. for scheduled runs)
        python run.py --out site/index.html  (write the dashboard somewhere else)
"""
import json
import os
import sys
import webbrowser
from datetime import datetime

import dashboard
import fetch
import holdings
import notify
import strategy
import vault

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_OUT = os.path.join(HERE, "dashboard.html")


def main():
    offline = "--offline" in sys.argv
    out = os.path.abspath(sys.argv[sys.argv.index("--out") + 1]) if "--out" in sys.argv else DEFAULT_OUT
    os.makedirs(os.path.dirname(out), exist_ok=True)
    warnings = []

    print("Getting KMI-30 constituents...")
    members = None
    if not offline:
        try:
            members = fetch.PSXClient().constituents("KMI30")
            fetch.save_json("constituents.json", members)
        except Exception as e:
            warnings.append(f"Could not refresh the KMI-30 member list ({e}); using the saved list.")
    live_ok = members is not None
    if members is None:
        members = fetch.load_json("constituents.json")
        if not members:
            sys.exit("No KMI-30 member list available - connect to the internet and run again.")
    print(f"  {len(members)} stocks")

    print("Downloading daily price history...")
    data, w = fetch.update_all(["KMI30"] + [m["symbol"] for m in members], offline=offline)
    warnings += w
    if "KMI30" not in data:
        sys.exit("No KMI-30 index data available.")

    market_ok, market = strategy.market_regime(data["KMI30"])
    stocks, all_trades = [], []
    for m in members:
        bars = data.get(m["symbol"])
        if not bars or len(bars) < 210:
            warnings.append(f"{m['symbol']}: not enough history for signals ({len(bars or [])} days)")
            continue
        res = strategy.analyse(m["symbol"], bars, market_ok)
        all_trades += res.pop("_trades")
        res["name"] = m["name"]
        res["live"] = m if live_ok else None
        stocks.append(res)

    wins = [t for t in all_trades if t["ret"] > 0]
    portfolio = {"trades": len(all_trades),
                 "win_rate": len(wins) / len(all_trades) if all_trades else 0,
                 "avg_ret": sum(t["ret"] for t in all_trades) / len(all_trades) if all_trades else 0}

    asof = max(s["date"] for s in stocks)
    now = datetime.now(fetch.PKT)
    live_note = ""
    if live_ok and now.date().isoformat() > asof:
        live_note = (f"'Today' column = live prices at {now:%H:%M} PKT. "
                     f"Signals use the last official close ({asof}); today's close is picked up by the next update after 5 PM.")
    my_holdings = holdings.process(data, stocks, offline=offline)
    password = os.environ.get("HOLDINGS_PASSWORD", "").strip()
    cash = holdings.load_cash()
    holdings_box = (vault.encrypt(json.dumps({"holdings": my_holdings, "cash": cash}), password)
                    if (my_holdings or cash) and password else None)
    dashboard.render({
        "asof": asof, "generated": now.strftime("%d %b %Y, %H:%M PKT"), "live_note": live_note,
        "warnings": warnings, "market": market, "portfolio": portfolio, "stocks": stocks,
        "holdings": holdings_box,
    }, out)

    counts = {}
    for s in stocks:
        counts[s["status"]] = counts.get(s["status"], 0) + 1
    print(f"\nMarket: {market['label']}.  " + ", ".join(f"{k}: {v}" for k, v in sorted(counts.items())))
    for s in stocks:
        if s["status"] in ("BUY", "SELL"):
            print(f"  {s['status']:4} {s['symbol']:8} {s['close']:>10,.2f}  {s['reasons'][0]}")
    notify.send_holdings(my_holdings)
    net_worth, cash_left = cash + sum(h["value"] for h in my_holdings), [cash]

    def sizing(sym, price, stop):  # alerts are sized strongest-first, sharing the available cash
        size = holdings.suggest_size(sym, price, stop, my_holdings, cash_left[0], net_worth)
        if size:
            cash_left[0] -= size["amount"]
        return size

    notify.send_alerts(stocks, market, warnings, sizing if net_worth > 0 else None)
    print(f"\nDashboard saved to {out}")
    if "--no-open" not in sys.argv:
        webbrowser.open("file:///" + out.replace("\\", "/"))


if __name__ == "__main__":
    main()
