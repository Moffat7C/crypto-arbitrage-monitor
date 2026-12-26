import os, json, sys, time, urllib.request, statistics
from datetime import datetime, timezone, timedelta

COINS = "BTC ETH SOL XRP DOGE ADA LINK LTC BCH NEAR UNI ATOM FIL INJ SUI PEPE WIF ARB OP APT SEI TIA RENDER FET JUP PYTH ONDO ENA AVAX DOT TRX TON".split()
TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
CHAT = os.getenv("TELEGRAM_CHAT_ID", "@CryptoArbitrageSmart")
FEE = 0.20

def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.loads(r.read())

def norm(s):
    return s.replace("-", "").replace("/", "").replace("_", "").upper()

def fetch_all():
    sources = []
    def add(name, fn):
        try:
            sources.append((name, fn()))
        except Exception as e:
            print(name, "fail", e)
    add("Binance", lambda: {x["symbol"]: (float(x["bidPrice"]), float(x["askPrice"])) for x in get("https://api.binance.com/api/v3/ticker/bookTicker")})
    add("Bitget", lambda: {x["symbol"]: (float(x["bidPr"]), float(x["askPr"])) for x in get("https://api.bitget.com/api/v2/spot/market/tickers")["data"]})
    add("Bybit", lambda: {x["symbol"]: (float(x["bid1Price"]), float(x["ask1Price"])) for x in get("https://api.bybit.com/v5/market/tickers?category=spot")["result"]["list"]})
    add("OKX", lambda: {norm(x["instId"]): (float(x["bidPx"]), float(x["askPx"])) for x in get("https://www.okx.com/api/v5/market/tickers?instType=SPOT")["data"]})
    add("KuCoin", lambda: {norm(x["symbol"]): (float(x["buy"]), float(x["sell"])) for x in get("https://api.kucoin.com/api/v1/market/allTickers")["data"]["ticker"]})
    add("MEXC", lambda: {x["symbol"]: (float(x["bidPrice"]), float(x["askPrice"])) for x in get("https://api.mexc.com/api/v3/ticker/bookTicker")})
    add("Gate", lambda: {norm(x["currency_pair"]): (float(x["highest_bid"]), float(x["lowest_ask"])) for x in get("https://api.gateio.ws/api/v4/spot/tickers")})
    add("HTX", lambda: {x["symbol"].upper(): (float(x["bid"]), float(x["ask"])) for x in get("https://api.huobi.pro/market/tickers")["data"]})
    add("BitMart", lambda: {norm(x["symbol"]): (float(x["bid_px"]), float(x["ask_px"])) for x in get("https://api-cloud.bitmart.com/spot/quotation/v3/tickers")["data"]})
    return sources

def scan():
    sources = fetch_all()
    print("Exchanges OK:", [n for n, _ in sources])
    results = []
    for coin in COINS:
        sym = coin + "USDT"
        quotes = [(name, d[sym][0], d[sym][1]) for name, d in sources if sym in d and d[sym][0] > 0 and d[sym][1] > 0]
        if len(quotes) < 3:
            continue
        median = statistics.median([(bid + ask) / 2 for _, bid, ask in quotes])
        quotes = [q for q in quotes if abs(q[1] - median) / median < 0.01 and abs(q[2] - median) / median < 0.01]
        if len(quotes) < 3:
            continue
        buy = min(quotes, key=lambda x: x[2])
        sell = max(quotes, key=lambda x: x[1])
        if buy[0] == sell[0]:
            continue
        gross = (sell[1] - buy[2]) / buy[2] * 100
        if gross > 5:
            continue
        results.append((coin, buy, sell, gross, gross - FEE))
    return sorted(results, key=lambda x: x[4], reverse=True)

def send(text):
    print(text)
    if not TOKEN:
        print("No TELEGRAM_BOT_TOKEN set, not sent")
        return
    payload = json.dumps({"chat_id": CHAT, "text": text}).encode()
    req = urllib.request.Request(f"https://api.telegram.org/bot{TOKEN}/sendMessage", data=payload, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=15) as r:
        print("Telegram:", r.status)

def main():
    if "--test-telegram" in sys.argv:
        send("🚨 MOFFAT ARBITRAGE BOT TEST - connection working.")
        return
    top = scan()[:5]
    confirmed = set()
    if top and top[0][4] >= 0.30:
        time.sleep(5)
        again = {r[0]: r[4] for r in scan()}
        confirmed = {c for c, net in again.items() if net >= 0.30}
    now = (datetime.now(timezone.utc) + timedelta(hours=2)).strftime("%H:%M Zambia")
    lines = [f"🔍 CRYPTO ARBITRAGE SCAN - {now}", "9 exchanges • 35 coins • fees 0.20% deducted", ""]
    for i, (coin, buy, sell, gross, net) in enumerate(top, 1):
        status = "✅ PROFITABLE + CONFIRMED" if coin in confirmed else "✅ PROFITABLE" if net >= 0.30 else "👀 Watch only"
        lines += [f"{i}. {coin}/USDT {status}",
                  f"Buy {buy[0]} @ {buy[2]:.6g} → Sell {sell[0]} @ {sell[1]:.6g}",
                  f"Gross {gross:.3f}% | Net {net:.3f}% | On $1,000 = ${net * 10:.2f}", ""]
    lines.append("⚠️ Transfer fees/time not included. Verify order book before trading. Not financial advice.")
    send("\n".join(lines))

if __name__ == "__main__":
    main()
