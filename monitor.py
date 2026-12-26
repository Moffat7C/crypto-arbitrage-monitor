import os, json, sys, time, urllib.request, statistics
from datetime import datetime, timezone, timedelta

COINS = "BTC ETH SOL XRP DOGE ADA LINK LTC BCH NEAR UNI ATOM FIL INJ SUI PEPE WIF ARB OP APT SEI TIA RENDER FET JUP PYTH ONDO ENA AVAX DOT TRX TON IMX STX LDO MKR AAVE CRV SNX COMP GRT SAND MANA AXS THETA XTZ EOS NEO KAVA ROSE CELO ONE ZIL ENJ BAT CHZ HOT ICX ONT WAVES DASH ZEC XMR ETC BSV QTUM OMG ZRX KNC LRC ANKR BAND OCEAN ALPHA SKL STORJ AUDIO FLUX RVN GLMR KSM ACA ASTR REEF TWT SFP ACH ALICE FORTH PROM DODO CHR MBOX BAKE TLM POLS MDX FIO SYS DENT KEY LOOM".split()
TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
CHAT = os.getenv("TELEGRAM_CHAT_ID", "@CryptoArbitrageSmart")
FEE = 0.20
TARGET = 0.20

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
    add("Crypto.com", lambda: {norm(x["i"]): (float(x["b"]), float(x["k"])) for x in get("https://api.crypto.com/exchange/v1/public/get-tickers")["result"]["data"] if x.get("b") and x.get("k")})
    return sources

def best(sym, sources, max_dev):
    quotes = [(name, d[sym][0], d[sym][1]) for name, d in sources if sym in d and d[sym][0] > 0 and d[sym][1] > 0]
    if len(quotes) < 3:
        return None
    median = statistics.median([(bid + ask) / 2 for _, bid, ask in quotes])
    if max_dev:
        quotes = [q for q in quotes if abs(q[1] - median) / median < max_dev and abs(q[2] - median) / median < max_dev]
        if len(quotes) < 3:
            return None
    buy = min(quotes, key=lambda x: x[2])
    sell = max(quotes, key=lambda x: x[1])
    if buy[0] == sell[0]:
        return None
    gross = (sell[1] - buy[2]) / buy[2] * 100
    return buy, sell, gross

def scan():
    sources = fetch_all()
    print("Exchanges OK:", [n for n, _ in sources])
    results = []
    for coin in COINS:
        r = best(coin + "USDT", sources, 0.01)
        if r and r[2] <= 3:
            results.append((coin, r[0], r[1], r[2], r[2] - FEE))
    hunter = []
    symbols = set()
    for _, d in sources:
        symbols.update(s for s in d if s.endswith("USDT") and len(s) > 6)
    for sym in symbols:
        coin = sym[:-4]
        if coin in COINS or any(x in coin for x in ["3L", "3S", "5L", "5S", "UP", "DOWN", "BULL", "BEAR"]):
            continue
        r = best(sym, sources, None)
        if r and 2 <= r[2] <= 15 and r[0][2] > 0.00001:
            hunter.append((coin, r[0], r[1], r[2], r[2] - FEE))
    hunter = sorted(hunter, key=lambda x: x[4], reverse=True)[:3]
    return sorted(results, key=lambda x: x[4], reverse=True), len(sources), hunter

def send(text):
    print(text)
    if not TOKEN:
        return
    payload = json.dumps({"chat_id": CHAT, "text": text}).encode()
    req = urllib.request.Request(f"https://api.telegram.org/bot{TOKEN}/sendMessage", data=payload, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=15) as r:
        print("Telegram:", r.status)

def status(net, confirmed=False):
    if confirmed:
        return "🟢 PROFITABLE • CONFIRMED"
    if net >= TARGET:
        return "🟢 PROFITABLE"
    if net > 0:
        return "🟡 WATCH ONLY"
    return "🔴 NO TRADE"

def main():
    if "--test-telegram" in sys.argv:
        send("🚨 MOFFAT ARBITRAGE BOT TEST - connection working.")
        return
    results, exchange_count, hunter = scan()
    top = results[:5]
    if "--alert-only" in sys.argv and top[0][4] < TARGET and not hunter:
        print("No signal, not sent:", top[0][0], round(top[0][4], 3))
        return
    confirmed = set()
    if top and top[0][4] >= TARGET:
        time.sleep(5)
        again, _, _ = scan()
        confirmed = {r[0] for r in again if r[4] >= TARGET}
    now = (datetime.now(timezone.utc) + timedelta(hours=2)).strftime("%d %b • %H:%M CAT")
    coin, buy, sell, gross, net = top[0]
    lines = [
        "━━━━━━━━━━━━━━━━━━",
        "📊  CRYPTO ARBITRAGE",
        f"🕐 {now}",
        f"🏦 {exchange_count} Exchanges  •  {len(COINS)} Safe Pairs",
        "━━━━━━━━━━━━━━━━━━", "",
        "🏆 TOP SAFE OPPORTUNITY",
        f"{coin}/USDT   {status(net, coin in confirmed)}", "",
        f"🟢 BUY    {buy[0]}", f"     ${buy[2]:,.6g}",
        f"🔴 SELL   {sell[0]}", f"     ${sell[1]:,.6g}", "",
        f"Spread       {gross:+.3f}%",
        f"Trading fees  -{FEE:.3f}%",
        f"NET PROFIT   {net:+.3f}%",
        f"On $1,000    ${net * 10:+.2f}", "",
        "━━━━━━━━━━━━━━━━━━",
        "📈 OTHER SAFE OPPORTUNITIES", "",
    ]
    for i, (c, b, s, g, n) in enumerate(top[1:], 2):
        lines.append(f"{i}. {c}/USDT  {n:+.3f}%  {status(n, c in confirmed)}")
        lines.append(f"    {b[0]} → {s[0]}")
    if hunter:
        lines += ["", "━━━━━━━━━━━━━━━━━━", "🔥 HIGH SPREAD HUNTER", "⚠️ UNVERIFIED - check withdrawal", "and volume before any trade!", ""]
        for c, b, s, g, n in hunter:
            lines.append(f"🔥 {c}/USDT  {n:+.2f}% net")
            lines.append(f"    Buy {b[0]} ${b[2]:,.6g}")
            lines.append(f"    Sell {s[0]} ${s[1]:,.6g}")
    lines += [
        "", "━━━━━━━━━━━━━━━━━━",
        "🎯 Safe threshold: NET 0.20%+",
        "⚠️ Verify order book and withdrawal",
        "fee before trading. Not financial advice.",
        "🇿🇲 Moffat Arbitrage • Zambia",
    ]
    send("\n".join(lines))

if __name__ == "__main__":
    main()
