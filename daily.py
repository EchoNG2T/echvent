"""Refresh the Main Stage universe. Only complete trading sessions are publishable."""
import math
from concurrent.futures import ThreadPoolExecutor
import re
import time
from datetime import date, datetime
from statistics import mean

import feed
from feed import NY, MIN_CAP
from analysis import inspect
from screen import US_EXCHANGES, assess, primary_us, validate, weekly_returns
from sessions import calendar, eligible, session_window


TICKER = re.compile(r"[A-Z][A-Z0-9.-]{0,14}")


def retry(fn, *args):
    for attempt in range(3):
        try:
            return fn(*args)
        except Exception as exc:
            if "RateLimit" in type(exc).__name__ or "Too Many Requests" in str(exc):
                raise RuntimeError("Feed rate limited the run. Keep the last good report.") from exc
            if attempt==2:
                raise
            time.sleep(1+attempt*2)


def discover():
    universe = {}
    offset, total = 0, 1
    while offset < total:
        chunk = retry(feed.page,offset,250)
        total = int(chunk["total"])
        if total<500 or total>40000:
            raise RuntimeError(f"Unexpected US market universe of {total} names")
        quotes = chunk["quotes"]
        size_before = len(universe)
        for q in quotes:
            key=q["symbol"]
            if TICKER.fullmatch(key):
                universe[key]=q
        if offset and size_before==len(universe) and len(quotes)>10:
            raise RuntimeError("Provider repeated a page of symbols")
        offset += len(quotes)
        time.sleep(.45)
    if len(universe)<total*.97:
        raise RuntimeError("Incomplete equity screen. Refusing to substitute a fixed list.")
    return universe


def quote_date(q):
    stamp=q.get("regularMarketTime")
    return datetime.fromtimestamp(stamp,NY).date().isoformat() if stamp else None


def earnings(q, day, to):
    stamps=[q.get(x) for x in ("earningsTimestamp","earningsTimestampStart","earningsTimestampEnd",
                               "earningsCallTimestampStart","earningsCallTimestampEnd")]
    seen=sorted({datetime.fromtimestamp(t,NY).date().isoformat() for t in stamps if t})
    future=[d for d in seen if d>=day]
    return bool(future and future[0]<=to), (future[0] if future else None)


def aligned(series, dates):
    return [series[d] for d in dates]


def fetch(ticker, dates):
    # Bound the number of in-flight requests and pace each worker.
    time.sleep(.28)
    return feed.raw_bars(ticker,date.fromisoformat(dates[0]),date.fromisoformat(dates[-1]))


def regular_bar(q):
    return [q[k] for k in ("regularMarketOpen","regularMarketDayHigh","regularMarketDayLow",
                           "regularMarketPrice","regularMarketVolume")]


def checked_history(rows, dates, q):
    """Cross-check today's close before using a complete regular-session quote as fallback."""
    target = dates[-1]
    if quote_date(q)!=target or q.get("marketState") in ("REGULAR","PRE","PREPRE"):
        raise ValueError("Quote and session disagree")
    close = q.get("regularMarketPrice") or 0
    prior = rows.get(target, [0,0,0,0,0])
    if (not math.isfinite(close) or not math.isfinite(prior[3]) or close<=0 or prior[3]<=0
            or abs(prior[3]-close)>max(.011,.0005*close)):
        raise ValueError("Quote close disagrees with candle")
    validate(rows, dates[:-1])
    try:
        validate(rows,[target])
        return rows, "history"
    except ValueError:
        bar = regular_bar(q)
        corrected = {**rows,target:bar}
        try:
            validate(corrected,[target])
            return corrected, "history + verified quote"
        except ValueError:
            # The feed can omit the opening auction from its high/low range.
            # Recover observed prices only, preserving the close and total volume.
            o, hi, lo, c, volume = bar
            if not (q.get("symbol") and all(math.isfinite(v) and v>0 for v in bar)
                    and hi>=lo and abs(o-prior[0])<=max(.011,o*.0005)):
                raise ValueError("Inconsistent opening data")
            time.sleep(.20)
            first, high, low, last = feed.session_prices(q["symbol"],target)
            if not (all(math.isfinite(v) and v>0 for v in (first,high,low,last))
                    and abs(o-first)<=max(.02,o*.005) and abs(c-last)<=max(.02,c*.005)
                    and abs(hi-high)<=max(.02,hi*.02) and abs(lo-low)<=max(.02,lo*.02)
                    and low <= min(first,last) <= max(first,last) <= high):
                raise ValueError("Intraday prices and daily data diverge")
            corrected[target] = [o, max(hi,high,o,c), min(lo,low,o,c), c, volume]
            validate(corrected,[target])
            return corrected, "history + regular 5m range"


def record(t, dates, bars, attrs, stock):
    if len(bars)<252:
        raise ValueError("Too few daily candles")
    result=dict(t=t,bars=bars[-252:],**attrs)
    inspect(t,result,dates[-252:],stock)
    stock[t]=result


def candidates(universe, dates):
    # Overlap two independent I/O calls. Do not enqueue a full-market batch.
    target=dates[-1]
    def needs_history(q):
        cap=q.get("marketCap") or 0
        first=q.get("firstTradeDateMilliseconds")
        return (primary_us(q) and math.isfinite(cap) and cap>=MIN_CAP
                and quote_date(q)==target and q.get("marketState") not in ("REGULAR","PRE","PREPRE")
                and (not first or datetime.fromtimestamp(first/1000,NY).date().isoformat()<=dates[-252]))
    with ThreadPoolExecutor(max_workers=2) as pool:
        pending=[]
        for t,q in universe.items():
            job=pool.submit(fetch,t,dates) if needs_history(q) else None
            pending.append((t,q,job))
            if len(pending)>=5:
                yield pending.pop(0)
        yield from pending


def refresh(dates, following):
    target=dates[-1]
    keep={}
    stock={}
    coverage=[]
    for t in ("^GSPC","SPY","QQQ"):
        series=retry(fetch,t,dates)
        validate(series,dates,index=t=="^GSPC")
        full=aligned(series,dates)
        if t=="^GSPC":
            index=weekly_returns(dates,[bar[3] for bar in full])
        else:
            record(t,dates,full,dict(sources={"yf":f"https://finance.yahoo.com/quote/{t}/history/"}),stock)
    universe=discover()
    print("Discovered",len(universe),"US equity quotes for",target,flush=True)
    considered,issues=0,0
    missing_cap=0
    for ticker,q,job in candidates(universe,dates):
        if not primary_us(q):
            coverage.append([ticker,"listing",None])
            continue
        cap=q.get("marketCap")
        if not cap or not math.isfinite(cap):
            missing_cap+=1
            coverage.append([ticker,"missing cap",None])
            continue
        if cap<MIN_CAP:
            coverage.append([ticker,"cap",None])
            continue
        considered+=1
        if considered%100==0:
            print(f"{considered} listings reviewed, {issues} data problems",flush=True)
        if quote_date(q)!=target or q.get("marketState") in ("REGULAR","PRE","PREPRE"):
            issues+=1
            coverage.append([ticker,"stale quote",cap])
            continue
        first=q.get("firstTradeDateMilliseconds")
        if first and datetime.fromtimestamp(first/1000,NY).date().isoformat()>dates[-252]:
            coverage.append([ticker,"short history",cap])
            continue
        try:
            series=job.result()
            # A recent IPO might have 252 bars but fewer than 266.
            first_date=min(series)
            usable=[d for d in dates if d>=first_date]
            if len(usable)<252 or len({date.fromisoformat(d).isocalendar()[:2] for d in usable})<53:
                coverage.append([ticker,"short history",cap])
                continue
            series,source=checked_history(series,usable,q)
            price=q["regularMarketPrice"]
            bars=aligned(series,usable)
            flags,metrics=assess(usable,bars,cap,index)
            failed=[k for k,passed in flags.items() if not passed]
            if not failed:
                event,earn_date=earnings(q,target,following[-1])
                attrs=dict(metrics,name=q.get("longName") or q.get("shortName") or ticker,
                           ex=US_EXCHANGES[q["exchange"]],sector=q.get("sector") or "US equity",
                           earn=event,earnDate=earn_date,quote=price,
                           sources={"yf":f"https://finance.yahoo.com/quote/{ticker}/history/"})
                record(ticker,usable,bars,attrs,stock)
            keep[ticker]={d:series[d] for d in usable}
            coverage.append([ticker,",".join(failed) or "match",cap,metrics["beta"],metrics["turnover"],
                             round(mean(b[3] for b in bars[-200:]),4),bars[-1][3],source])
        except Exception as exc:
            if "RateLimit" in type(exc).__name__ or "Too Many Requests" in str(exc):
                raise RuntimeError("Feed rate limited. Keeping the last good report.") from exc
            if not isinstance(exc,(ValueError,KeyError,TypeError,RuntimeError,TimeoutError)) and not type(exc).__module__.startswith(("yfinance","curl_cffi","requests")):
                raise
            issues+=1
            coverage.append([ticker,"unverified "+type(exc).__name__,cap])
            if issues<=8:
                print("Unusable history",type(exc).__name__,flush=True)
            if issues>=60 and issues>considered*.1:
                raise RuntimeError("Provider returned too many unusable histories")
    if considered<500 or missing_cap>len(universe)*.02 or issues>considered*.03 or len(keep)<considered*.75:
        raise RuntimeError(f"Coverage check failed. Reviewed {considered}, validated {len(keep)}, issues {issues}, unknown cap {missing_cap}")
    fixes = sum(str(row[-1]).startswith("history + ") for row in coverage)
    print(f"Checked {len(keep)} complete histories, reconciled {fixes} closing bars",flush=True)

    return stock,coverage,dict(screened=considered,validated=len(keep),errors=issues+missing_cap,
                               mode="Daily US listing scan",seed=False,
                               universe=len(universe),reconciled=fixes,eventEnd=following[-1],
                               completedAt=datetime.now(NY).isoformat(timespec="seconds"))
