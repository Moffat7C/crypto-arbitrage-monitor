exec(r'''
import os, sys, json, time, re, urllib.request, concurrent.futures
from statistics import median
from datetime import datetime, timezone, timedelta
FEE=0.20; TARGET=0.20; MINV=50000; HIGHV=200000
TOKEN=os.getenv("TELEGRAM_TOKEN","")
CHAT=os.getenv("TELEGRAM_CHAT_ID","")
MAJOR={"BTC","ETH","SOL","XRP","DOGE","ADA","LINK","AVAX","DOT","LTC","NEAR","UNI","ATOM","FIL","ARB","OP","INJ","SUI","PEPE","TAO","FET","ONDO","ENA","SEI","TIA","TRX","TON","BCH","APT","AAVE"}
BAD=re.compile(r"(3L|3S|5L|5S|UP|DOWN|BULL|BEAR|LONG|SHORT)$")
STABLE={"USDC","DAI","FDUSD","TUSD","USDE","BUSD","EUR","GBP","USD","PYUSD","FRAX"}
def get(u):
    req=urllib.request.Request(u,headers={"User-Agent":"Mozilla/5.0"})
    with urllib.request.urlopen(req,timeout=12) as r:
        return json.loads(r.read().decode())
def rec(sym,bid,ask,vol):
    try:
        sym=sym.upper(); bid=float(bid); ask=float(ask); vol=float(vol)
    except:
        return None
    if not sym.endswith("USDT"): return None
    base=sym[:-4]
    if base in STABLE or BAD.search(base): return None
    if bid<=0 or ask<bid or vol<MINV: return None
    if (ask-bid)/bid*100>0.5: return None
    return sym,bid,ask,vol
def pack(rows):
    d={}
    for r in rows:
        if r: d[r[0]]=r[1:]
    return d
def f_binance():
    return pack([rec(x["symbol"],x["bidPrice"],x["askPrice"],x["quoteVolume"]) for x in get("https://api.binance.com/api/v3/ticker/24hr")])
def f_kucoin():
    return pack([rec(x["symbol"].replace("-",""),x["buy"],x["sell"],x["volValue"]) for x in get("https://api.kucoin.com/api/v1/market/allTickers")["data"]["ticker"]])
def f_bybit():
    return pack([rec(x["symbol"],x["bid1Price"],x["ask1Price"],x["turnover24h"]) for x in get("https://api.bybit.com/v5/market/tickers?category=spot")["result"]["list"]])
def f_okx():
    return pack([rec(x["instId"].replace("-",""),x["bidPx"],x["askPx"],x["volCcy24h"]) for x in get("https://www.okx.com/api/v5/market/tickers?instType=SPOT")["data"]])
def f_bitget():
    return pack([rec(x["symbol"],x["bidPr"],x["askPr"],x["usdtVolume"]) for x in get("https://api.bitget.com/api/v2/spot/market/tickers")["data"]])
def f_mexc():
    return pack([rec(x["symbol"],x["bidPrice"],x["askPrice"],x["quoteVolume"]) for x in get("https://api.mexc.com/api/v3/ticker/24hr")])
def f_gate():
    return pack([rec(x["currency_pair"].replace("_",""),x["highest_bid"],x["lowest_ask"],x["quote_volume"]) for x in get("https://api.gateio.ws/api/v4/spot/tickers")])
def f_htx():
    return pack([rec(x["symbol"],x["bid"],x["ask"],x["vol"]) for x in get("https://api.huobi.pro/market/tickers")["data"]])
EX={"Binance":f_binance,"KuCoin":f_kucoin,"Bybit":f_bybit,"OKX":f_okx,"Bitget":f_bitget,"MEXC":f_mexc,"Gate.io":f_gate,"HTX":f_htx}
def scan():
    markets={}
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as p:
        jobs={p.submit(f):n for n,f in EX.items()}
        for j in concurrent.futures.as_completed(jobs):
            n=jobs[j]
            try:
                markets[n]=j.result(); print(n,len(markets[n]))
            except Exception as e:
                print(n,"error",e)
    symbols=set()
    for m in markets.values(): symbols.update(m)
    signals=[]
    for sym in symbols:
        q=[(n,m[sym][0],m[sym][1],m[sym][2]) for n,m in markets.items() if sym in m]
        if len(q)<3: continue
        med=median([(x[1]+x[2])/2 for x in q])
        limit=0.01 if sym[:-4] in MAJOR else 0.08
        q=[x for x in q if abs((x[1]+x[2])/2-med)/med*100<=limit]
        if len(q)<3: continue
        buy=min(q,key=lambda x:x[2]); sell=max(q,key=lambda x:x[1])
        if buy[0]==sell[0]: continue
        gross=(sell[1]-buy[2])/buy[2]*100; net=gross-FEE
        signals.append((sym,buy,sell,gross,net))
    signals.sort(key=lambda x:x[4],reverse=True)
    return signals,len(markets)
def send(t):
    print(t)
    if not TOKEN or not CHAT: return
    p=json.dumps({"chat_id":CHAT,"text":t}).encode()
    req=urllib.request.Request("https://api.telegram.org/bot"+TOKEN+"/sendMessage",data=p,headers={"Content-Type":"application/json"})
    with urllib.request.urlopen(req,timeout=12) as r: print("Telegram",r.status)
def main():
    alert="--alert-only" in sys.argv
    sig,ex=scan()
    major=[s for s in sig if s[0][:-4] in MAJOR]
    high=[s for s in sig if s[0][:-4] not in MAJOR and 2<=s[4]<=8 and s[1][3]>=HIGHV and s[2][3]>=HIGHV]
    if not major:
        if not alert: send("MOFFAT ARBITRAGE\nNo real opportunities found.")
        return
    top=major[0]
    if alert and top[4]<TARGET and not high:
        print("No signal",top[0],round(top[4],3)); return
    conf=set()
    if top[4]>=TARGET or high:
        time.sleep(5); sig2,_=scan()
        conf={(s[0],s[1][0],s[2][0]) for s in sig2 if s[4]>=TARGET}
        high=[s for s in high if (s[0],s[1][0],s[2][0]) in conf]
    now=(datetime.now(timezone.utc)+timedelta(hours=2)).strftime("%d %b - %H:%M CAT")
    sym,b,s,g,n=top
    if (sym,b[0],s[0]) in conf: status="CONFIRMED SIGNAL"
    elif n>=TARGET: status="WATCH SIGNAL"
    else: status="NO TRADE"
    coin=sym[:-4]+"/USDT"
    lines=["🇿🇲 MOFFAT ARBITRAGE","━━━━━━━━━━━━━━","📅 "+now,"🌐 Exchanges: "+str(ex)+"/8 online","📊 Status: "+status,"","🔍 BEST MARKET SPREAD",coin,"Buy:  "+b[0]+"  $"+format(b[2],",.6g"),"Sell: "+s[0]+"  $"+format(s[1],",.6g"),"Gross: "+format(g,"+.3f")+"%","Net:   "+format(n,"+.3f")+"% after fees"]
    if status=="NO TRADE":
        lines.append("Result: Below 0.20% target")
    else:
        lines.append("$1,000 -> $"+format(10*n,"+.2f"))
    if len(major)>1:
        lines+=["","📌 WATCHLIST"]
        for sym2,b2,s2,g2,n2 in major[1:5]:
            lines.append("- "+sym2[:-4]+"/USDT   "+format(n2,"+.3f")+"%")
    if high:
        lines+=["","🚨 HIGH SPREAD - VERIFY FIRST"]
        for sym2,b2,s2,g2,n2 in high[:2]:
            lines.append(sym2[:-4]+"/USDT   "+format(n2,"+.2f")+"%  "+b2[0]+" -> "+s2[0])
    lines+=["","🎯 Target: NET 0.20%+","⚠️ Verify withdrawal before trading."]
    send("\n".join(lines))
[(main(),time.sleep(900)) for i in range(22)]
''')
