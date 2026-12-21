# KMI-30 Shariah Stock Signals

Daily BUY / SELL / HOLD signals for the KMI-30 Shariah index stocks on the Pakistan Stock Exchange,
built from PSX end-of-day data and published as a dashboard.

- **Local:** double-click `Run Dashboard.bat` (after 5 PM PKT) - downloads fresh data and opens `dashboard.html`.
- **Online:** GitHub Actions (`.github/workflows/update.yml`) rebuilds the dashboard every weekday at
  5:30 PM and 7:30 PM PKT and publishes it to GitHub Pages. Use *Actions -> Update signals -> Run workflow*
  to update it manually.

| File | Purpose |
|---|---|
| `fetch.py` | Downloads KMI-30 members and daily price history from the PSX data portal |
| `strategy.py` | Indicators, buy/sell rules and the per-stock backtest |
| `dashboard.py` | Renders the HTML dashboard |
| `run.py` | Ties it together |
| `data/` | Saved price history (used as a fallback if PSX can't be reached) |

Research tool only - not financial advice.
