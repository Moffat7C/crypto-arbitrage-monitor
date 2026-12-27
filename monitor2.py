import os, sys, json, time, statistics, urllib.request
from datetime import datetime, timezone, timedelta
TOKEN = os.getenv("TELEGRAM_TOKEN", "")
CHAT = os.getenv("TELEGRAM_CHAT_ID", "")
FEE = 0.20
TARGET = 0.20
COINS = ["BTC","ETH","SOL","XRP","DOGE","ADA","LINK","AVAX","DOT","LTC","NEAR","UNI","ATOM","FIL","ARB","OP","INJ","SUI","PEPE","TAO","FET","ONDO","ENA","SEI","TIA","MANA","SAND","AXS","GALA","CHZ","ONE","DASH","ZEC","XLM","TRX","TON","KAS","ETC","BCH","APT","ICP","AAVE","GRT","IMX","FLOW","ALGO","VET","HBAR","KAVA","ROSE","CELO","IOTA","NEO","ZIL","BAT","ENJ","LRC","ANKR","COMP","SNX","CRV","SUSHI","STORJ","HOT","BTT","KSM","WAVES","ICX","ONT","ZRX","RVN","CKB","HIVE","ZEN"]
BAD = ["3L","3S","5L","5S","UP","DOWN","BULL","BEAR","USDC","DAI","FDUSD","TUSD"]

def get(u):
    req = urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.loads(r.read().decode())

def add(d, ex, sym, bid, ask, vol):
    try:
        bid, ask, vol = float(bid), float(ask), float(vol)
    except:
        return
    if bid <= 0 or ask < bid or vol < 50000:
        return
    if (ask - bid) / bid * 100 > 0.5:
        return
    if not sym.endswith("USDT") or len(sym) < 5:
        return
    if any(x in sym[:-4] for x in BAD):
        return
    d.setdefault(sym, []).append((ex, bid, ask, vol))

def fetch_all():
    d = {}
    try:
        for x in get("https://api.binance.com/api/v3/ticker/24hr"):
            add(d, "Binance", x["symbol"], x["bidPrice"], x["askPrice"], x["quoteVolume"])
    except Exception as e:
        print("Binance", e)
    try:
        for x in get("https://api.kucoin.com/api/v1/market/allTickers")["data"]["ticker"]:
            add(d, "KuCoin", x["symbol"].replace("-", ""), x["buy"], x["sell"], x["volValue"])
    except Exception as e:
        print("KuCoin", e)
    try:
        for x in get("https://api.bybit.com/v5/market/tickers?category=spot")["result"]["list"]:
            add(d, "Bybit", x["symbol"], x["bid1Price"], x["ask1Price"], x["turnover24h"])
    except Exception as e:
        print("Bybit", e)
    try:
        for x in get("https://www.okx.com/api/v5/market/tickers?instType=SPOT")["data"]:
            add(d, "OKX", x["instId"].replace("-", ""), x["bidPx"], x["askPx"], float(x["volCcy24h"]) * float(x["last"]))
    except Exception as e:
        print("OKX", e)
    try:
        for x in get("https://api.bitget.com/api/v2/spot/market/tickers")["data"]:
            add(d, "Bitget", x["symbol"], x["bidPr"], x["askPr"], x["usdtVolume"])
    except Exception as e:
        print("Bitget", e)
    try:
        for x in get("https://api.mexc.com/api/v3/ticker/24hr"):
            add(d, "MEXC", x["symbol"], x["bidPrice"], x["askPrice"], x["quoteVolume"])
    except Exception as e:
        print("MEXC", e)
    try:
        for x in get("https://api.gateio.ws/api/v4/spot/tickers"):
            add(d, "Gate", x["currency_pair"].replace("_", ""), x["highest_bid"], x["lowest_ask"], x["quote_volume"])
    except Exception as e:
        print("Gate", e)
    try:
        for x in get("https://api.huobi.pro/market/tickers")["data"]:
            add(d, "HTX", x["symbol"].upper(), x["bid"], x["ask"], x["vol"])
    except Exception as e:
        print("HTX", e)
    ex = len(set(q[0] for v in d.values() for q in v))
    print("Exchanges", ex, "Symbols", len(d))
    return d, ex
  def best(sym, d, max_dev):
    q = d.get(sym, [])
    if len(q) < 3:
        return None
    med = statistics.median([(x[1] + x[2]) / 2 for x in q])
    clean = [x for x in q if abs((x[1] + x[2]) / 2 - med) / med * 100 <= max_dev]
    if len(clean) < 3:
        return None
    buy = min(clean, key=lambda x: x[2])
    sell = max(clean, key=lambda x: x[1])
    if buy[0] == sell[0]:
        return None
    gross = (sell[1] - buy[2]) / buy[2] * 100
    return buy, sell, gross, gross - FEE

def scan():
    d, ex = fetch_all()
    res = []
    for c in COINS:
        r = best(c + "USDT", d, 0.01)
        if r and r[2] >= 0:
            res.append((c, r[0], r[1], r[2], r[3]))
    res.sort(key=lambda x: x[4], reverse=True)
    hunt = []
    for sym in d:
        c = sym[:-4]
        if c in COINS:
            continue
        r = best(sym, d, 0.08)
        if r and 2 <= r[3] <= 8 and r[0][3] >= 200000 and r[1][3] >= 200000:
            hunt.append((c, r[0], r[1], r[2], r[3]))
    hunt.sort(key=lambda x: x[4], reverse=True)
    return res[:10], ex, hunt[:3]

def send(t):
    print(t)
    if not TOKEN or not CHAT:
        return
    p = json.dumps({"chat_id": CHAT, "text": t}).encode()
    req = urllib.request.Request(f"https://api.telegram.org/bot{TOKEN}/sendMessage", data=p, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=15) as r:
        print("Telegram", r.status)

def main():
    if "--test-telegram" in sys.argv:
        send("MOFFAT ARBITRAGE\nTest successful.")
        return
    res, ex, hunt = scan()
    if not res:
        send("MOFFAT ARBITRAGE\nNo real opportunities found.")
        return
    top = res[0]
    if "--alert-only" in sys.argv and top[4] < TARGET and not hunt:
        print("No signal", top[0], round(top[4], 3))
        return
    conf = set()
    if top[4] >= TARGET:
        time.sleep(5)
        again, _, _ = scan()
        conf = {r[0] for r in again if r[4] >= TARGET}
    now = (datetime.now(timezone.utc) + timedelta(hours=2)).strftime("%d %b - %H:%M CAT")
    c, b, s, g, n = top
    state = "CONFIRMED" if c in conf else "WATCH"
    lines = ["MOFFAT ARBITRAGE", f"{now} | {ex} Exchanges", "", f"TOP SIGNAL - {state}", f"{c}/USDT   {n:+.3f}% net", f"Buy   {b[0]:<9} ${b[2]:,.6g}", f"Sell  {s[0]:<9} ${s[1]:,.6g}", f"$1,000 -> ${10*n:+.2f}"]
    if len(res) > 1:
        lines += ["", "OTHER SIGNALS"]
        for c2, b2, s2, g2, n2 in res[1:5]:
            lines.append(f"{c2}/USDT   {n2:+.3f}%  {b2[0]} -> {s2[0]}")
    if hunt:
        lines += ["", "HIGH SPREAD - VERIFY FIRST"]
        for c2, b2, s2, g2, n2 in hunt[:2]:
            lines.append(f"{c2}/USDT   {n2:+.2f}%  {b2[0]} -> {s2[0]}")
    lines += ["", "Volume and spread filtered. Verify withdrawal before trading."]
    send("\n".join(lines))

if __name__ == "__main__":
    main()
