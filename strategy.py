"""Indicators, the trading rules, and a per-stock backtest.

The strategy is a long-only swing/trend system (no short selling - suits Shariah-compliant investing):

  Momentum (aggressive) settings. BUY when the stock is in an uptrend (price > 50-day avg > 200-day avg),
  RSI is not extremely overheated (< 80), and one trigger fires (signals are taken even in a weak market):
     - Breakout: close above the previous 20-day high on at least 1.5x normal volume, or
     - Momentum turn: MACD line crosses above its signal line.
  SELL when the close falls below a trailing stop (highest close since entry minus 4x the average daily
  move) or below the 50-day average.

Signals are computed on the daily close; the backtest fills orders at the next day's open.
"""

COST_PER_SIDE = 0.0025   # brokerage + CVT + exchange/CDC fees, approx. (capital gains tax not included)
STOP_MULT = 4.0          # trailing stop distance in multiples of the average daily move
RSI_MAX = 80
BREAKOUT_VOL = 1.5
SIGNAL_FRESH_DAYS = 3    # a BUY/SELL stays on the alert list for this many sessions
BUY_CHASE_LIMIT = 0.03   # stop showing a BUY once price is >3% above the signal fill
EXIT_SMA = 50            # trend-break exit: close below this moving average
BREAKOUT_DAYS = 20       # breakout = close above the highest close of this many days
MARKET_FILTER = False    # True: only buy while KMI-30 is above its 200-day average
STRICT_TREND = True      # require price > 50-day > 200-day (False: price > 50-day only)
PROFIT_TARGET = None     # e.g. 0.10 = sell once a close is 10% above entry (None: let winners run)


# ---------- indicators ----------

def sma(xs, n):
    out, s = [None] * len(xs), 0.0
    for i, x in enumerate(xs):
        s += x
        if i >= n:
            s -= xs[i - n]
        if i >= n - 1:
            out[i] = s / n
    return out


def ema_raw(xs, n):
    out, k, e = [], 2 / (n + 1), None
    for x in xs:
        e = x if e is None else x * k + e * (1 - k)
        out.append(e)
    return out


def rsi(xs, n=14):
    out, ag, al = [None] * len(xs), 0.0, 0.0
    for i in range(1, len(xs)):
        d = xs[i] - xs[i - 1]
        g, l = max(d, 0), max(-d, 0)
        if i <= n:
            ag, al = ag + g / n, al + l / n
        else:
            ag, al = (ag * (n - 1) + g) / n, (al * (n - 1) + l) / n
        if i >= n:
            out[i] = 100.0 if al == 0 else 100 - 100 / (1 + ag / al)
    return out


def macd(xs):
    line = [a - b for a, b in zip(ema_raw(xs, 12), ema_raw(xs, 26))]
    signal = ema_raw(line, 9)
    warm = 35
    return ([v if i >= warm else None for i, v in enumerate(line)],
            [v if i >= warm else None for i, v in enumerate(signal)])


def avg_move(xs, n=14):
    """Average absolute daily close-to-close move (an ATR substitute - PSX feed has no high/low)."""
    moves = [0.0] + [abs(xs[i] - xs[i - 1]) for i in range(1, len(xs))]
    return sma(moves, n)


# ---------- data cleaning ----------

def adjust_corporate_actions(bars):
    """Back-adjust prices for bonus shares / splits / rights.

    PSX circuit breakers cap daily moves (~10%), so a bigger overnight jump is a corporate action,
    not a real price move. Earlier prices are scaled so the chart and indicators stay continuous.
    """
    bars = [dict(b) for b in bars]
    adjustments = []
    for i in range(len(bars) - 1, 0, -1):
        prev, cur = bars[i - 1]["close"], bars[i]["close"]
        if prev <= 0:
            continue
        if abs(cur - prev) > max(0.15 * prev, 1.5):
            f = cur / prev
            adjustments.append({"date": bars[i]["date"], "factor": round(f, 4)})
            for b in bars[:i]:
                b["close"] *= f
                b["open"] *= f
                b["volume"] /= f
    return bars, adjustments


# ---------- market regime ----------

def market_regime(index_bars):
    closes = [b["close"] for b in index_bars]
    s50, s200 = sma(closes, 50), sma(closes, 200)
    ok = {b["date"]: (s200[i] is None or closes[i] > s200[i]) for i, b in enumerate(index_bars)}
    c, a50, a200 = closes[-1], s50[-1], s200[-1]
    if a200 and c > 1.01 * a50 and a50 > a200:
        label, note = "Bullish", "KMI-30 is above its 50- and 200-day averages - buy signals are allowed."
    elif a200 and c < a200:
        label, note = "Bearish", "KMI-30 is below its 200-day average - signals still fire, but failures are more likely; size carefully."
    else:
        label, note = "Mixed", "KMI-30 is above its 200-day average but not in a clean uptrend - be selective."
    ret = lambda d: (c / closes[-1 - d] - 1) if len(closes) > d else None
    return ok, {
        "label": label, "note": note, "close": c, "sma50": a50, "sma200": a200,
        "date": index_bars[-1]["date"], "ret_1m": ret(21), "ret_3m": ret(63), "ret_1y": ret(250),
        "chart": {"dates": [b["date"] for b in index_bars[-250:]], "close": closes[-250:],
                  "sma50": s50[-250:], "sma200": s200[-250:]},
    }


# ---------- strategy + backtest ----------

def _entry_reasons(i, c, s50, s200, r, m, ms, vols, vavg, market_ok, dates):
    if i < 200 or None in (s50[i], s200[i], r[i], m[i], ms[i], m[i - 1], ms[i - 1], vavg[i - 1]):
        return None
    if not (c[i] > s50[i] > s200[i] if STRICT_TREND else c[i] > s50[i]):
        return None
    if (MARKET_FILTER and not market_ok.get(dates[i], True)) or r[i] > RSI_MAX:
        return None
    reasons = []
    hi = max(c[i - BREAKOUT_DAYS:i])
    if c[i] > hi and vavg[i - 1] > 0 and vols[i] >= BREAKOUT_VOL * vavg[i - 1]:
        reasons.append(f"Breakout above {BREAKOUT_DAYS}-day high ({hi:,.2f}) on {vols[i] / vavg[i - 1]:.1f}x normal volume")
    if m[i] > ms[i] and m[i - 1] <= ms[i - 1]:
        reasons.append("MACD crossed above its signal line (momentum turning up)")
    if reasons:
        reasons.append(f"Uptrend: price > 50-day avg ({s50[i]:,.2f}) > 200-day avg ({s200[i]:,.2f}); RSI {r[i]:.0f}")
    return reasons or None


def analyse(symbol, raw_bars, market_ok):
    bars, adjustments = adjust_corporate_actions(raw_bars)
    n = len(bars)
    dates = [b["date"] for b in bars]
    c = [b["close"] for b in bars]
    o = [b["open"] if b["open"] > 0 else b["close"] for b in bars]
    vols = [b["volume"] for b in bars]
    s50, s200 = sma(c, 50), sma(c, 200)
    sx = sma(c, EXIT_SMA)
    r = rsi(c)
    m, ms = macd(c)
    mv = avg_move(c)
    vavg = sma(vols, 20)

    trades, events = [], []
    pos, pending, pending_reasons = None, None, None
    for i in range(n):
        # 1) fill yesterday's signal at today's open
        if pending == "BUY":
            px = o[i]
            pos = {"entry_i": i, "entry_px": px, "peak": px, "reasons": pending_reasons,
                   "stop": px - STOP_MULT * (mv[i - 1] or 0)}
        elif pending == "SELL":
            px = o[i]
            ret = px * (1 - COST_PER_SIDE) / (pos["entry_px"] * (1 + COST_PER_SIDE)) - 1
            trades.append({"entry_date": dates[pos["entry_i"]], "entry_px": pos["entry_px"],
                           "exit_date": dates[i], "exit_px": px, "ret": ret,
                           "days": i - pos["entry_i"], "exit_reason": pos["exit_reason"]})
            pos = None
        pending = None

        # 2) evaluate today's close
        if pos:
            reason = None
            if PROFIT_TARGET and c[i] >= pos["entry_px"] * (1 + PROFIT_TARGET):
                reason = f"Profit target reached (+{PROFIT_TARGET:.0%} from entry {pos['entry_px']:,.2f})"
            elif c[i] < pos["stop"]:
                reason = f"Closed below trailing stop ({pos['stop']:,.2f})"
            elif sx[i] and c[i] < sx[i]:
                reason = f"Closed below {EXIT_SMA}-day average ({sx[i]:,.2f}) - trend break"
            if reason:
                pending, pos["exit_reason"] = "SELL", reason
                events.append({"i": i, "type": "SELL", "reasons": [reason]})
            else:
                pos["peak"] = max(pos["peak"], c[i])
                pos["stop"] = max(pos["stop"], pos["peak"] - STOP_MULT * (mv[i] or 0))
        else:
            reasons = _entry_reasons(i, c, s50, s200, r, m, ms, vols, vavg, market_ok, dates)
            if reasons:
                pending, pending_reasons = "BUY", reasons
                events.append({"i": i, "type": "BUY", "reasons": reasons})

    L = n - 1
    last_event = events[-1] if events else None
    days_since = (L - last_event["i"]) if last_event else None
    trend_up = None not in (s50[L], s200[L]) and c[L] > s50[L] > s200[L]
    hi20 = max(c[max(0, L - 20):L]) if L > 0 else c[L]
    reasons, stop, entry = [], None, None

    if pending == "BUY":
        status, reasons = "BUY", pending_reasons + ["Signal on today's close - buy at next session's open"]
    elif pending == "SELL":
        status, reasons = "SELL", [pos["exit_reason"], "Signal on today's close - sell at next session's open"]
    elif pos and L - pos["entry_i"] <= SIGNAL_FRESH_DAYS - 2 and c[L] <= pos["entry_px"] * (1 + BUY_CHASE_LIMIT):
        status = "BUY"
        reasons = pos["reasons"] + [f"Signal {days_since} session(s) ago; price still within 3% of entry"]
        stop, entry = pos["stop"], pos["entry_px"]
    elif pos:
        status, stop, entry = "HOLD", pos["stop"], pos["entry_px"]
        reasons = [f"In an active uptrend trade since {dates[pos['entry_i']]} (entry ~{pos['entry_px']:,.2f})",
                   f"Exit if it closes below {pos['stop']:,.2f} (trailing stop) or the {EXIT_SMA}-day avg ({sx[L]:,.2f})"]
    elif last_event and last_event["type"] == "SELL" and days_since < SIGNAL_FRESH_DAYS:
        status = "SELL"
        reasons = last_event["reasons"] + [f"Sell signal {days_since} session(s) ago - exit if still holding"]
    elif trend_up and c[L] >= 0.97 * hi20:
        status = "WATCH"
        reasons = [f"Uptrend and within {100 * (1 - c[L] / hi20):.1f}% of its 20-day high ({hi20:,.2f})",
                   f"A close above {hi20:,.2f} on strong volume would trigger a BUY"]
        if MARKET_FILTER and not market_ok.get(dates[L], True):
            reasons.append("Note: BUYs are paused while the overall market is bearish")
    elif trend_up:
        status, reasons = "WAIT", ["Uptrend, but no fresh entry trigger - wait for a breakout or MACD turn"]
    elif s200[L] and c[L] > s200[L]:
        status = "WAIT"
        reasons = [f"Above its 200-day average ({s200[L]:,.2f}) but not in a clean uptrend "
                   f"(50-day avg {s50[L]:,.2f}) - pullback/consolidation, wait for the trend to resume"]
    else:
        status = "AVOID"
        reasons = [f"Downtrend: price below its 200-day average ({s200[L]:,.2f})"]

    if status == "BUY" and stop is None:
        stop = c[L] - STOP_MULT * (mv[L] or 0)

    # backtest stats
    wins = [t for t in trades if t["ret"] > 0]
    losses = [t for t in trades if t["ret"] <= 0]
    gross_win, gross_loss = sum(t["ret"] for t in wins), -sum(t["ret"] for t in losses)
    total = 1.0
    for t in trades:
        total *= 1 + t["ret"]
    start = 200 if n > 200 else 0
    bt = {
        "trades": len(trades), "win_rate": len(wins) / len(trades) if trades else None,
        "avg_ret": sum(t["ret"] for t in trades) / len(trades) if trades else None,
        "avg_days": sum(t["days"] for t in trades) / len(trades) if trades else None,
        "profit_factor": (gross_win / gross_loss) if gross_loss > 0 else (None if not wins else 99.0),
        "total_ret": total - 1, "buy_hold": c[L] / c[start] - 1, "since": dates[start],
        "best": max((t["ret"] for t in trades), default=None),
        "worst": min((t["ret"] for t in trades), default=None),
    }
    pf, wr = bt["profit_factor"], bt["win_rate"]
    if not trades or len(trades) < 3 or (pf is not None and pf < 1):
        confidence = "Low"
    elif len(trades) >= 5 and pf >= 1.5 and wr >= 0.45:
        confidence = "High"
    else:
        confidence = "Medium"

    ret = lambda d: (c[L] / c[L - d] - 1) if L >= d else None
    score = 0
    score += 15 if s50[L] and c[L] > s50[L] else 0
    score += 15 if s200[L] and s50[L] and s50[L] > s200[L] else 0
    score += 10 if s200[L] and c[L] > s200[L] else 0
    score += 15 if r[L] and 50 <= r[L] <= 70 else (7 if r[L] and 40 <= r[L] < 50 else 0)
    score += 15 if m[L] is not None and m[L] > ms[L] else 0
    score += 10 if vavg[L - 1] and vols[L] > 1.2 * vavg[L - 1] else 0
    score += 10 if (ret(63) or 0) > 0 else 0
    score += 10 if pf and pf >= 1.2 else 0

    W = 250
    chart_events = [{"date": dates[e["i"]], "type": e["type"], "price": c[e["i"]]} for e in events if e["i"] >= n - W]
    return {
        "symbol": symbol, "status": status, "reasons": reasons, "confidence": confidence, "score": score,
        "signal_date": dates[last_event["i"]] if status in ("BUY", "SELL") else None,
        "date": dates[L], "close": c[L], "stop": stop, "entry": entry,
        "stop_pct": (stop / c[L] - 1) if stop else None,
        "rsi": r[L], "sma50": s50[L], "sma200": s200[L], "macd_up": m[L] is not None and m[L] > ms[L],
        "vol_ratio": vols[L] / vavg[L - 1] if vavg[L - 1] else None,
        "ret_1w": ret(5), "ret_1m": ret(21), "ret_3m": ret(63), "ret_1y": ret(250),
        "backtest": bt, "recent_trades": trades[-6:][::-1], "adjustments": adjustments[:5],
        "chart": {"dates": dates[-W:], "close": c[-W:], "sma50": s50[-W:], "sma200": s200[-W:],
                  "events": chart_events},
        "_trades": trades,
    }
