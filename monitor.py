import os, json, sys, time, urllib.request, statistics
from datetime import datetime, timezone, timedelta

COINS = "BTC ETH SOL XRP DOGE ADA LINK LTC BCH NEAR UNI ATOM FIL INJ SUI PEPE WIF ARB OP APT SEI TIA RENDER FET JUP PYTH ONDO ENA AVAX DOT TRX TON".split()
TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
CHAT = os.getenv("TELEGRAM_CHAT_ID", "@CryptoArbitrageSmart")
FEE = 0.20

def get(url):
    last = None
    for _ in range(2):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=15) as r:
                return json.loads(r.read())
        except Exception as e:
            last = e
            time.sleep(1)
    raise last

def norm(s):
    return s.replace("-", "").replace("/", "").replace("_", "").upper()

def fetch_all():
    sources = []
    def add(name, fn):
        try:
            sources.append((name, fn()))
        except Exception as e:
            print(name, "fail", e)
    add("Binance", lambda: {x["symbol"]: (float(x["bidPrice"]), float(x["askPrice"])) for x in get("https://data-api.binance.vision/api/v3/ticker/bookTicker")})
    add("Bitget", lambda: {x["symbol"]: (float(x["bidPr"]), float(x["askPr"])) for x in get("https://api.bitget.com/api/v2/spot/market/tickers")["data"]})
    add("Bybit", lambda: {x["symbol"]: (float(x["bid1Price"]), float(x["ask1Price"])) for x in get("https://api.bytick.com/v5/market/tickers?category=spot")["result"]["list"]})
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
    return sorted(results, key=lambda x: x[4], reverse=True), len(sources)

def send(text):
    print(text)
    if not TOKEN:
        print("No TELEGRAM_BOT_TOKEN set, not sent")
        return
    payload = json.dumps({"chat_id": CHAT, "text": text}).encode()
    req = urllib.request.Request(f"https://api.telegram.org/bot{TOKEN}/sendMessage", data=payload, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=15) as r:
        print("Telegram:", r.status)

def status(net, confirmed=False):
    if confirmed:
        return "🟢 PROFITABLE • CONFIRMED"
    if net >= 0.30:
        return "🟢 PROFITABLE"
    if net > 0:
        return "🟡 WATCH ONLY"
    return "🔴 NO TRADE"

def main():
    if "--test-telegram" in sys.argv:
        send("🚨 MOFFAT ARBITRAGE BOT TEST - connection working.")
        return
    results, exchange_count = scan()
    top = results[:5]
    if "--alert-only" in sys.argv and top[0][4] < 0.30:
        print("No profitable signal, not sent:", top[0][0], top[0][4])
        return
    confirmed = set()
    if top and top[0][4] >= 0.30:
        time.sleep(5)
        again, _ = scan()
        confirmed = {r[0] for r in again if r[4] >= 0.30}
    now = (datetime.now(timezone.utc) + timedelta(hours=2)).strftime("%d %b • %H:%M CAT")
    coin, buy, sell, gross, net = top[0]
    lines = [
        "━━━━━━━━━━━━━━━━━━",
        "📊  CRYPTO ARBITRAGE",
        f"🕐 {now}",
        f"🏦 {exchange_count} Exchanges  •  {len(COINS)} Pairs",
        "━━━━━━━━━━━━━━━━━━", "",
        "🏆 TOP OPPORTUNITY",
        f"{coin}/USDT   {status(net, coin in confirmed)}", "",
        f"🟢 BUY    {buy[0]}", f"     ${buy[2]:,.6g}",
        f"🔴 SELL   {sell[0]}", f"     ${sell[1]:,.6g}", "",
        f"Spread       {gross:+.3f}%",
        f"Trading fees  -{FEE:.3f}%",
        f"NET PROFIT   {net:+.3f}%",
        f"On $1,000    ${net * 10:+.2f}", "",
        "━━━━━━━━━━━━━━━━━━",
        "📈 OTHER OPPORTUNITIES", "",
    ]
    for i, (c, b, s, g, n) in enumerate(top[1:], 2):
        lines.append(f"{i}. {c}/USDT  {n:+.3f}%  {status(n, c in confirmed)}")
        lines.append(f"    {b[0]} → {s[0]}")
    lines += [
        "", "━━━━━━━━━━━━━━━━━━",
        "🎯 Trade threshold: NET 0.30%+",
        "⚠️ Verify order book and withdrawal",
        "fee before trading. Not financial advice.",
        "🇿🇲 Moffat Arbitrage • Zambia",
    ]
    send("\n".join(lines))

if __name__ == "__main__":
    main()
