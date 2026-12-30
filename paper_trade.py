import json
from datetime import datetime, timezone
from pathlib import Path
from decimal import Decimal as D, ROUND_HALF_UP
def money(x): return D(str(x)).quantize(D("0.01"), rounding=ROUND_HALF_UP)
def stamp(s): return datetime.fromisoformat(s.replace("Z","+00:00"))
def valid_trade(t):
    try:
        return stamp(t["bt"]) < stamp(t["st"])
    except (ValueError, KeyError, TypeError, AttributeError):
        return False
p=Path("paper-depot.json")
s=json.loads(p.read_text()) if p.exists() else {"capital":10000,"trades":[]}
c=json.loads(Path("paper-config.json").read_text())
now=datetime.now(timezone.utc)
seen={(t["isin"],t["buy"],t["sell"],t["bt"],t["st"]) for t in s["trades"]}
available=money(s["capital"])+sum((money(t["net"]) for t in s["trades"] if valid_trade(t)),D(0))
count=0
for r in json.loads(Path("results.json").read_text()):
    if not c["enabled"]: break
    try:
        bt,st=stamp(r["buy_time"]),stamp(r["sell_time"])
        if not bt < st <= now: continue
        age=(now-min(bt,st)).total_seconds()
        if not 0<=age<=c["age"]*60 or abs((bt-st).total_seconds())>c["gap"]: continue
        if c["continuous"] and (r["buy_phase"]!="COTR" or r["sell_phase"]!="COTR"): continue
        key=(r["isin"],r["buy"],r["sell"],r["buy_time"],r["sell_time"])
        if key in seen: continue
        ask,bid=D(str(r["ask"])),D(str(r["bid"]))
        if not 0<ask<bid: continue
        fee=money(c["fee"])
        cap=min(available,money(c["limit"]))
        qty=min(int(r["quantity"]),int((cap-fee)/ask))
        if qty<1: continue
        cost,revenue=money(qty*ask),money(qty*bid)
        net=revenue-cost-fee
        if cost+fee>cap or net<money(c["minimum"]): continue
        s["trades"].append(dict(isin=key[0],buy=key[1],sell=key[2],bt=key[3],st=key[4],qty=qty,cost=float(cost),revenue=float(revenue),fee=float(fee),net=float(net),at=now.isoformat(),mode="strict" if c["continuous"] else "test"))
        seen.add(key)
        available+=net
        count+=1
    except (ValueError,KeyError,TypeError,ArithmeticError): continue
s.update(last_scan=now.isoformat(),enabled=c["enabled"],new_trades=count,config=c,available=float(available))
p.write_text(json.dumps(s,indent=2))
