"""Only publish EchVent classifications. All provider quotes stay in runner memory."""
import json
import os
import re
from datetime import datetime
from pathlib import Path

from daily import refresh
from feed import NY
from screen import order, status
from sessions import calendar, eligible, session_window

TARGET = Path("site/scan.json")
SYMBOL = re.compile("[A-Z][A-Z0-9.-]{0,14}")
PUBLIC = ("asOf","validFor","universe","screened","validated","errors","completedAt","matches","reconciled")


def prepare(stock, summary, previous=None):
    if summary["seed"] or not summary["universe"]>=summary["screened"]>=500:
        raise ValueError("An export cannot become a public scan")
    if not summary["screened"]>=summary["validated"]>=summary["matches"]:
        raise ValueError("Inconsistent history coverage")
    if previous and summary["asOf"]<previous["asOf"]:
        raise ValueError("Refusing to replace a newer close")
    rows=[]
    stocks=sorted([s for t,s in stock.items() if t not in {"SPY","QQQ"}],key=order)
    for s in stocks:
        if not SYMBOL.fullmatch(s["t"]) or len(s["bars"])!=252:
            raise ValueError("Invalid stock data")
        def points(k):
            d=s["side"][k]
            if d["score"]!=sum(d["parts"]) or not 0<=d["score"]<=100:
                raise ValueError("Incorrect score breakdown")
            return d["parts"]
        rows.append(dict(t=s["t"],ex=s["ex"],status=status(s),pick=s["pick"],
                         L=points("L"),S=points("S"),d=s["d"],w=s["w"],
                         pattern=s["nameP"]))
    if len(rows)!=summary["matches"] or len(set(r["t"] for r in rows))!=len(rows):
        raise ValueError("Membership mismatch")
    result={k:summary[k] for k in PUBLIC}
    result["rows"]=rows
    if previous:
        if summary["asOf"]==previous["asOf"]:
            result["prior"]=previous.get("prior")
        else:
            result["prior"]=dict(asOf=previous["asOf"],symbols=[r["t"] for r in previous["rows"]])
    return result


def main():
    now=datetime.now(NY)
    cal=calendar()
    previous=json.loads(TARGET.read_text()) if TARGET.exists() else None
    ok,day=eligible(cal,now,previous and previous["asOf"])
    if os.getenv("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"],"a") as out:
            print("fresh="+str(ok).lower(),file=out)
    if not ok:
        print(day)
        return
    dates,following=session_window(cal,now.date())
    stocks,coverage,summary=refresh(dates,following)
    summary.update(asOf=day,validFor=following[0],matches=sum(c[1]=="match" for c in coverage))
    output=prepare(stocks,summary,previous)
    if {c[0] for c in coverage if c[1]=="match"}!={r["t"] for r in output["rows"]}:
        raise ValueError("Incomplete market scan")
    TARGET.write_text(json.dumps(output,separators=(",",":"),allow_nan=False)+"\n")
    print(day,summary["screened"],"candidates,",summary["matches"],"matches")


if __name__=="__main__":
    main()
