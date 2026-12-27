
import os, sys, json, time, statistics, urllib.request
from datetime import datetime, timezone, timedelta

TOKEN = os.getenv("TELEGRAM_TOKEN", "")
CHAT = os.getenv("TELEGRAM_CHAT_ID", "")
FEE = 0.20
TARGET = 0.20
COINS = ["BTC","ETH","SOL","XRP","DOGE","ADA","LINK","AVAX","DOT","LTC","NEAR","UNI","ATOM","FIL","ARB","OP","INJ","SUI","PEPE","WIF","TAO","FET","RENDER","ONDO","ENA","SEI","TIA","MANA","SAND","AXS","GALA","CHZ","ONE","DASH","ZEC","XLM","TRX","TON","KAS","ETC","BCH","APT","ICP","AAVE","GRT","IMX","FLOW","EOS","XTZ","THETA","ALGO","VET","HBAR","EGLD","KAVA","ROSE","CELO","IOTA","NEO","QTUM","ZIL","BAT","ENJ","LRC","ANKR","COMP","SNX","CRV","SUSHI","1INCH","STORJ","CTSI","OGN","RLC","HOT","BTT","HNT","KSM","WAVES","OMG","ICX","ONT","ZRX","ARK","SC","DGB","RVN","CKB","HIVE","IOST","ZEN","DCR"]
BAD = ["3L","3S","5L","5S","UP","DOWN","BULL","BEAR","USDT","USDC","DAI","FDUSD","TUSD","BUSD"]

def get(url):
    req = urllib.request.Request(url, headers={"User-Agent":"Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.loads(r.read().decode())

def add(data, ex, sym, bid, ask, vol):
    try:
        bid, ask, vol = float(bid), float(ask), float(vol)
    except:
        return
    if bid <= 0 or ask <= 0 or ask < bid or vol < 50000:
        return
    if (ask-bid)/bid*100 > 0.5:
        return
    if not sym.endswith("USDT") or len(sym) < 5:
        return
    coin = sym[:-4]
    if any(x in coin for x in BAD):
        return
    data.setdefault(sym, []).append((ex, bid, ask, vol))

def fetch_all():
    data = {}
    try:
        for x in get("https://api.binance.com/api/v3/ticker/24hr"):
            add(data,"Binance",x["symbol"],x["bidPrice"],x["askPrice"],x["quoteVolume"])
    except Exception as e: print("Binance",e)
    try:
        for x in get("https://api.kucoin.com/api/v1/market/allTickers")["data"]["ticker"]:
            add(data,"KuCoin",x["symbol"].replace("-",""),x["buy"],x["sell"],x["volValue"])
    except Exception as e: print("KuCoin",e)
    try:
        for x in get("https://api.bybit.com/v5/market/tickers?category=spot")["result"]["list"]:
            add(data,"Bybit",x["symbol"],x["bid1Price"],x["ask1Price"],x["turnover24h"])
    except Exception as e: print("Bybit",e)
    try:
        for x in get("https://www.okx.com/api/v5/market/tickers?instType=SPOT")["data"]:
            add(data,"OKX",x["instId"].replace("-",""),x["bidPx"],x["askPx"],float(x["volCcy24h"])*float(x["last"]))
    except Exception as e: print("OKX",e)
    try:
        for x in get("https://api.bitget.com/api/v2/spot/market/tickers")["data"]:
            add(data,"Bitget",x["symbol"],x["bidPr"],x["askPr"],x["usdtVolume"])
    except Exception as e: print("Bitget",e)
    try:
        for x in get("https://api.mexc.com/api/v3/ticker/24hr"):
            add(data,"MEXC",x["symbol"],x["bidPrice"],x["askPrice"],x["quoteVolume"])
    except Exception as e: print("MEXC",e)
    try:
        for x in get("https://api.gateio.ws/api/v4/spot/tickers"):
            add(data,"Gate",x["currency_pair"].replace("_",""),x["highest_bid"],x["lowest_ask"],x["quote_volume"])
    except Exception as e: print("Gate",e)
    try:
        for x in get("https://api.huobi.pro/market/tickers")["data"]:
            add(data,"HTX",x["symbol"].upper(),x["bid"],x["ask"],x["vol"])
    except Exception as e: print("HTX",e)
        exchanges = len(set(q[0] for v in data.values() for q in v))
    print("Exchanges",exchanges,"Symbols",len(data))
    return data, exchanges

def best(sym, data, max_dev):
    quotes = data.get(sym, [])
    if len(quotes) < 3:
        return None
    mids = [(q[1]+q[2])/2 for q in quotes]
    med = statistics.median(mids)
    clean = [q for q in quotes if abs((q[1]+q[2])/2-med)/med*100 <= max_dev]
    if len(clean) < 3:
        return None
    buy = min(clean, key=lambda q: q[2])
    sell = max(clean, key=lambda q: q[1])
    if buy[0] == sell[0]:
        return None
    gross = (sell[1]-buy[2])/buy[2]*100
    return buy, sell, gross, gross-FEE

def scan():
    data, ex_count = fetch_all()
    results = []
    for coin in COINS:
        r = best(coin+"USDT", data, 0.01)
        if r and r[2] >= 0:
            results.append((coin, r[0], r[1], r[2], r[3]))
    results.sort(key=lambda x: x[4], reverse=True)
    hunter = []
    for sym in data:
        coin = sym[:-4]
        if coin in COINS:
            continue
        r = best(sym, data, 0.08)
        if r and 2 <= r[3] <= 8 and r[0][3] >= 200000 and r[1][3] >= 200000:
            hunter.append((coin, r[0], r[1], r[2], r[3]))
    hunter.sort(key=lambda x: x[4], reverse=True)
    return results[:10], ex_count, hunter[:3]

def send(text):
    print(text)
    if not TOKEN or not CHAT:
        return
    payload = json.dumps({"chat_id":CHAT,"text":text}).encode()
    req = urllib.request.Request(f"https://api.telegram.org/bot{TOKEN}/sendMessage", data=payload, headers={"Content-Type":"application/json"})
    with urllib.request.urlopen(req, timeout=15) as r:
        print("Telegram", r.status)

def main():
    if "--test-telegram" in sys.argv:
        send("MOFFAT ARBITRAGE\nTest successful.")
        return
    results, ex_count, hunter = scan()
    if not results:
        send("MOFFAT ARBITRAGE\nNo real opportunities found.")
        return
    top = results[0]
    if "--alert-only" in sys.argv and top[4] < TARGET and not hunter:
        print("No signal, not sent", top[0], round(top[4],3))
        return
    confirmed = set()
    if top[4] >= TARGET:
        time.sleep(5)
        again, _, _ = scan()
        confirmed = {r[0] for r in again if r[4] >= TARGET}
    now = (datetime.now(timezone.utc)+timedelta(hours=2)).strftime("%d %b • %H:%M CAT")
    coin, buy, sell, gross, net = top
    state = "CONFIRMED" if coin in confirmed else "WATCH"
    lines = ["MOFFAT ARBITRAGE", f"{now} | {ex_count} Exchanges", "", f"TOP SIGNAL — {state}", f"{coin}/USDT   {net:+.3f}% net", f"Buy   {buy[0]:<9} ${buy[2]:,.6g}", f"Sell  {sell[0]:<9} ${sell[1]:,.6g}", f"$1,000 → ${10*net:+.2f}"]
    if len(results) > 1:
        lines += ["", "OTHER SIGNALS"]
        for c,b,s,g,n in results[1:5]:
            lines.append(f"{c}/USDT   {n:+.3f}%  {b[0]} → {s[0]}")
    if hunter:
        lines += ["", "HIGH SPREAD • VERIFY FIRST"]
        for c,b,s,g,n in hunter[:2]:
            lines.append(f"{c}/USDT   {n:+.2f}%  {b[0]} → {s[0]}")
    lines += ["", "Volume and spread filtered. Verify withdrawal before trading."]
    send("\n".join(lines))

if __name__ == "__main__":
    main()
