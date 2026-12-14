# EchVent · Main Stage

[Open the scanner](https://echong2t.github.io/echvent/) · [Latest run](https://github.com/EchoNG2T/echvent/actions/workflows/pages.yml)

The end-of-day scanner selects U.S. equities from a new market query every trading day. There is no fixed watchlist. TradingView provides the interactive chart widget. Results use independent calculations and can differ from a saved TradingView screen.

## Screen

- U.S. primary equity listings, estimated from listing metadata
- Market capitalization at least $2 billion
- Regular close at or above the 200-session simple moving average
- One-year beta above 1, using 52 weekly returns against the S&P 500
- Current regular close multiplied by calendar-month volume above $900 million

The program paginates the size-filtered U.S. universe and requires 252 daily sessions and 53 weekly endpoints. It checks for stale data, missing bars and inconsistent prices. Incomplete market coverage prevents publication. An empty result from a verified session is valid. Coverage counts include candidates omitted for insufficient history, and data issues include missing market caps.

## Schedule and publication

Actions checks the NYSE calendar at 1:25, 4:25 and 5:49 pm New York time on weekdays. The first time covers early closes and the last time is a retry. The job requires a completed session and a delay of at least 20 minutes. Queue delays and data availability affect publication time. The dashboard checks for a new snapshot every three minutes while open.

Market data is processed in memory through yfinance. The public snapshot contains EchVent's derived scores, classifications, match identifiers and coverage totals. The website does not distribute price or volume histories. The chart loads directly from [TradingView](https://www.tradingview.com/widget-docs/widgets/charts/advanced-chart/). TradingView account settings do not sync to this app.

Long and short scores measure alignment with rules for trend, momentum, location, candle pattern, volume, target room and market direction. They are research indicators. There is no broker connection, investment recommendation or trade execution.

## Development

Use Python 3.12 and Node 22 or newer. Install the dependencies from requirements.txt. Run `python publish.py` to check for a missing close and `node test.cjs` to validate the results. Serve the site directory using an HTTP server to preview the dashboard. GitHub Pages only receives the five allowlisted site files.
