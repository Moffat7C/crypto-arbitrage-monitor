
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
    exchanges = len(set
