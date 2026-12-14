"""End-of-day price and universe adapter. No TradingView login or cookies."""
import time
from datetime import date, timedelta, datetime
from zoneinfo import ZoneInfo

NY = ZoneInfo("America/New_York")
MIN_CAP = 2_000_000_000
MIN_TURN = 900_000_000


def page(offset=0, size=250):
    import yfinance as yf
    Q = yf.EquityQuery
    query = Q("and", [Q("eq", ["region", "us"]),
                      Q("gte", ["intradaymarketcap", MIN_CAP])])
    p = yf.screen(query, offset=offset, size=size,
                  sortField="intradaymarketcap", sortAsc=False)
    if not p or not p.get("quotes") or not p.get("total"):
        raise RuntimeError("US stock discovery returned no usable market data")
    return p


def raw_bars(ticker, start, end):
    import yfinance as yf
    frame = yf.Ticker(ticker).history(start=start, end=end + timedelta(days=1),
                                       interval="1d", auto_adjust=False, actions=False,
                                       prepost=False, timeout=15, raise_errors=True)
    if frame.empty:
        raise RuntimeError(f"Empty history for {ticker}")
    return {d.date().isoformat(): [float(o),float(h),float(l),float(c),int(v)]
            for d,o,h,l,c,v in frame[["Open","High","Low","Close","Volume"]].itertuples()}


def probe():
    import exchange_calendars as xcals
    import yfinance as yf
    print("yfinance", yf.__version__, "calendar", xcals.__version__, flush=True)
    today = datetime.now(NY).date()
    cal = xcals.get_calendar("XNYS")
    print("Most recent session", cal.date_to_session(today.isoformat(), direction="previous"))
    p = page(0, 10)
    print("Market cap universe", p["total"], "quote fields", sorted(p["quotes"][0]),flush=True)
    assert p["total"] >= 500
    for ticker in ("^GSPC","SPY","QQQ"):
        bars = raw_bars(ticker, today-timedelta(days=425), today)
        print(ticker, len(bars), max(bars), flush=True)
        assert len(bars) >= 252
        time.sleep(.5)


if __name__ == "__main__":
    probe()


def session_prices(ticker, day):
    """Return the observed regular-session open/high/low, excluding extended hours."""
    import yfinance as yf
    trading_day = date.fromisoformat(day)
    frame = yf.Ticker(ticker).history(start=trading_day,end=trading_day+timedelta(days=1),
            interval="5m", auto_adjust=False, actions=False, prepost=False,
            timeout=15, raise_errors=True)
    if frame.empty:
        raise ValueError("Intraday series unavailable")
    stamps = [ts.to_pydatetime().astimezone(NY) for ts in frame.index]
    first, last=stamps[0],stamps[-1]
    if (first.date()!=trading_day or last.date()!=trading_day or (first.hour,first.minute)!=(9,30)
            or (last.hour,last.minute) not in ((12,55),(15,55))):
        raise ValueError("Incomplete intraday window")
    # An interval with no reported trade can be absent. Use actual prints to
    # supplement the provider's daily range, never interpolate missing prices.
    expected=int((last-first).total_seconds()/300)+1
    if (len(frame)<expected*.80 or not frame.index.is_unique or not frame.index.is_monotonic_increasing
            or any(stamp.date()!=trading_day or stamp.minute%5 for stamp in stamps)):
        raise ValueError("Insufficient intraday evidence")
    prices = frame[["Open","High","Low","Close"]]
    if prices.isnull().values.any():
        raise ValueError("Missing intraday prices")
    return (float(prices.iloc[0].Open),float(prices.High.max()),
            float(prices.Low.min()),float(prices.iloc[-1].Close))
