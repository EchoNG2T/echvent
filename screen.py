"""Pure calculations used by the end-of-day job and regression tests."""
import math
import re
from datetime import date
from statistics import mean
from feed import MIN_CAP, MIN_TURN

VERSION = "1.1.0"
MAX_DAYS = 252
US_EXCHANGES = {"NMS": "NASDAQ", "NGM": "NASDAQ", "NCM": "NASDAQ",
                "NYQ": "NYSE", "ASE": "AMEX", "PCX": "NYSEARCA", "BTS":"CBOE"}


def primary_us(q):
    # Region is selected upstream. Reject known non-primary listings, OTC, funds and derivatives.
    if q.get("quoteType", "EQUITY") != "EQUITY" or q.get("exchange") not in US_EXCHANGES:
        return False
    if q.get("currency", "USD") != "USD" or q.get("isPrimaryListing") is False:
        return False
    if q.get("primarySymbol") and q["primarySymbol"] != q["symbol"]:
        return False
    # Yahoo lists preferred series as BASE-P<series>. Equity classes such as BRK-B are valid.
    if re.search(r"-P[A-Z0-9]+$", q.get("symbol", "")):
        return False
    label = (" "+(q.get("shortName") or "")+" "+(q.get("longName") or "")+" ").lower()
    return not any(x in label for x in (" preferred ", " warrants ", " warrant ", " depositary shares ",
                                        " adr ", " ads ", " etf ", " units ", " fractional "))


def validate(rows, dates, *, index=False):
    for d in dates:
        if d not in rows:
            raise ValueError(f"Missing session {d}")
        o, h, lo, c, v = rows[d]
        if not (all(math.isfinite(x) for x in (o,h,lo,c,v))
                and 0 < lo <= min(o,c) <= max(o,c) <= h and (index or v>0)):
            raise ValueError(f"Invalid candle {d}")


def weekly_returns(dates, closes):
    weekly = {}
    for d, price in zip(dates, closes):
        weekly[date.fromisoformat(d).isocalendar()[:2]] = price
    series = list(weekly.values())[-53:]
    if len(series) < 53:
        raise ValueError("Need 53 aligned weekly endpoints for one-year beta")
    return [b/a-1 for a,b in zip(series, series[1:])]


def regression_beta(stock, index):
    if len(stock)!=len(index) or len(index)<2:
        raise ValueError("Unaligned beta samples")
    a,b = mean(stock),mean(index)
    ss = sum((y-b)**2 for y in index)
    if ss<=0:
        raise ValueError("Benchmark has no variance")
    return sum((x-a)*(y-b) for x,y in zip(stock,index))/ss


def filters(cap,price,sma,beta,monthly):
    return {"cap":cap>=MIN_CAP, "sma":price>=sma, "beta":beta>1.0, "turnover":monthly>MIN_TURN}


def assess(dates, bars, cap, index_weekly):
    closes=[b[3] for b in bars]
    price=closes[-1]
    monthly=price*sum(b[4] for d,b in zip(dates,bars) if d[:7]==dates[-1][:7])
    sma=mean(closes[-200:])
    beta=regression_beta(weekly_returns(dates,closes),index_weekly)
    fields=filters(cap,price,sma,beta,monthly)
    return fields,dict(beta=round(beta,6),cap=cap,turnover=round(monthly,2),
                       rv=round(bars[-1][4]/mean(b[4] for b in bars[-11:-1]),4),
                       chg=round(100*(price/closes[-2]-1),2),vol=bars[-1][4])


def status(s):
    m=s["side"][s["pick"]]
    if s["shock"] or s["earn"]:
        return "Event risk"
    if m["plan"]:
        return "Conditional"
    return "Watch" if m["score"]>=65 else "Pass"


def order(s):
    return (["Conditional","Watch","Pass","Event risk"].index(status(s)), -s["pickscore"], s["t"])
