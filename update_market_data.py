import json
from datetime import datetime, timezone, timedelta
import yfinance as yf
import pandas as pd

IST = timezone(timedelta(hours=5, minutes=30))

# Full Nifty 50 Universe (NSE tickers with .NS suffix)
WATCHLIST = [
    {"symbol": "ADANIENT.NS", "name": "ADANIENT", "sector": "Metals & Energy", "horizon": "Mid-Term (6-8 Months)"},
    {"symbol": "ADANIPORTS.NS", "name": "ADANIPORTS", "sector": "Ports & Logistics", "horizon": "Long-Term (1-3 Years)"},
    {"symbol": "APOLLOHOSP.NS", "name": "APOLLOHOSP", "sector": "Healthcare", "horizon": "Mid-Term (6-8 Months)"},
    {"symbol": "ASIANPAINT.NS", "name": "ASIANPAINT", "sector": "Consumer Durables", "horizon": "Long-Term (1-3 Years)"},
    {"symbol": "AXISBANK.NS", "name": "AXISBANK", "sector": "Private Banking", "horizon": "Long-Term (1-3 Years)"},
    {"symbol": "BAJAJ-AUTO.NS", "name": "BAJAJ-AUTO", "sector": "Automobiles", "horizon": "Mid-Term (6-8 Months)"},
    {"symbol": "BAJFINANCE.NS", "name": "BAJFINANCE", "sector": "NBFC / Financials", "horizon": "Long-Term (1-3 Years)"},
    {"symbol": "BAJAJFINSV.NS", "name": "BAJAJFINSV", "sector": "Financial Services", "horizon": "Long-Term (1-3 Years)"},
    {"symbol": "BEL.NS", "name": "BEL", "sector": "Defence Electronics", "horizon": "Short-Term (2-3 Weeks)"},
    {"symbol": "BHARTIARTL.NS", "name": "BHARTIARTL", "sector": "Telecom", "horizon": "Long-Term (1-3 Years)"},
    {"symbol": "BPCL.NS", "name": "BPCL", "sector": "Oil & Gas", "horizon": "Short-Term (2-3 Weeks)"},
    {"symbol": "BRITANNIA.NS", "name": "BRITANNIA", "sector": "FMCG", "horizon": "Long-Term (1-3 Years)"},
    {"symbol": "CIPLA.NS", "name": "CIPLA", "sector": "Pharma", "horizon": "Mid-Term (6-8 Months)"},
    {"symbol": "COALINDIA.NS", "name": "COALINDIA", "sector": "Energy / Mining", "horizon": "Long-Term (1-3 Years)"},
    {"symbol": "DRREDDY.NS", "name": "DRREDDY", "sector": "Pharma", "horizon": "Mid-Term (6-8 Months)"},
    {"symbol": "EICHERMOT.NS", "name": "EICHERMOT", "sector": "Automobiles", "horizon": "Mid-Term (6-8 Months)"},
    {"symbol": "GRASIM.NS", "name": "GRASIM", "sector": "Cement & Materials", "horizon": "Long-Term (1-3 Years)"},
    {"symbol": "HCLTECH.NS", "name": "HCLTECH", "sector": "IT Services", "horizon": "Mid-Term (6-8 Months)"},
    {"symbol": "HDFCBANK.NS", "name": "HDFCBANK", "sector": "Private Banking", "horizon": "Long-Term (1-3 Years)"},
    {"symbol": "HDFCLIFE.NS", "name": "HDFCLIFE", "sector": "Insurance", "horizon": "Mid-Term (6-8 Months)"},
    {"symbol": "HEROMOTOCO.NS", "name": "HEROMOTOCO", "sector": "Automobiles", "horizon": "Short-Term (2-3 Weeks)"},
    {"symbol": "HINDALCO.NS", "name": "HINDALCO", "sector": "Metals", "horizon": "Short-Term (2-3 Weeks)"},
    {"symbol": "HINDUNILVR.NS", "name": "HINDUNILVR", "sector": "FMCG", "horizon": "Long-Term (1-3 Years)"},
    {"symbol": "ICICIBANK.NS", "name": "ICICIBANK", "sector": "Private Banking", "horizon": "Long-Term (1-3 Years)"},
    {"symbol": "INDUSINDBK.NS", "name": "INDUSINDBK", "sector": "Private Banking", "horizon": "Short-Term (2-3 Weeks)"},
    {"symbol": "INFY.NS", "name": "INFY", "sector": "IT Services", "horizon": "Long-Term (1-3 Years)"},
    {"symbol": "ITC.NS", "name": "ITC", "sector": "FMCG / Diversified", "horizon": "Long-Term (1-3 Years)"},
    {"symbol": "JSWSTEEL.NS", "name": "JSWSTEEL", "sector": "Metals & Steel", "horizon": "Mid-Term (6-8 Months)"},
    {"symbol": "KOTAKBANK.NS", "name": "KOTAKBANK", "sector": "Private Banking", "horizon": "Long-Term (1-3 Years)"},
    {"symbol": "LT.NS", "name": "LT", "sector": "Infrastructure & EPC", "horizon": "Long-Term (1-3 Years)"},
    {"symbol": "M&M.NS", "name": "M&M", "sector": "Automobiles", "horizon": "Mid-Term (6-8 Months)"},
    {"symbol": "MARUTI.NS", "name": "MARUTI", "sector": "Automobiles", "horizon": "Long-Term (1-3 Years)"},
    {"symbol": "NESTLEIND.NS", "name": "NESTLEIND", "sector": "FMCG", "horizon": "Long-Term (1-3 Years)"},
    {"symbol": "NTPC.NS", "name": "NTPC", "sector": "Power / Utilities", "horizon": "Long-Term (1-3 Years)"},
    {"symbol": "ONGC.NS", "name": "ONGC", "sector": "Oil & Gas", "horizon": "Short-Term (2-3 Weeks)"},
    {"symbol": "POWERGRID.NS", "name": "POWERGRID", "sector": "Power / Utilities", "horizon": "Long-Term (1-3 Years)"},
    {"symbol": "RELIANCE.NS", "name": "RELIANCE", "sector": "Conglomerate / Energy", "horizon": "Long-Term (1-3 Years)"},
    {"symbol": "SBILIFE.NS", "name": "SBILIFE", "sector": "Insurance", "horizon": "Mid-Term (6-8 Months)"},
    {"symbol": "SBIN.NS", "name": "SBIN", "sector": "PSU Banking", "horizon": "Long-Term (1-3 Years)"},
    {"symbol": "SHRIRAMFIN.NS", "name": "SHRIRAMFIN", "sector": "NBFC / Financials", "horizon": "Mid-Term (6-8 Months)"},
    {"symbol": "SUNPHARMA.NS", "name": "SUNPHARMA", "sector": "Specialty Pharma", "horizon": "Short-Term (2-3 Weeks)"},
    {"symbol": "TATACONSUM.NS", "name": "TATACONSUM", "sector": "FMCG", "horizon": "Mid-Term (6-8 Months)"},
    {"symbol": "TATAMOTORS.NS", "name": "TATAMOTORS", "sector": "Automobiles", "horizon": "Mid-Term (6-8 Months)"},
    {"symbol": "TATASTEEL.NS", "name": "TATASTEEL", "sector": "Metals & Steel", "horizon": "Short-Term (2-3 Weeks)"},
    {"symbol": "TCS.NS", "name": "TCS", "sector": "IT Services", "horizon": "Long-Term (1-3 Years)"},
    {"symbol": "TECHM.NS", "name": "TECHM", "sector": "IT Services", "horizon": "Mid-Term (6-8 Months)"},
    {"symbol": "TITAN.NS", "name": "TITAN", "sector": "Consumer / Jewellery", "horizon": "Long-Term (1-3 Years)"},
    {"symbol": "TRENT.NS", "name": "TRENT", "sector": "Retail & Apparel", "horizon": "Mid-Term (6-8 Months)"},
    {"symbol": "ULTRACEMCO.NS", "name": "ULTRACEMCO", "sector": "Cement", "horizon": "Long-Term (1-3 Years)"},
    {"symbol": "WIPRO.NS", "name": "WIPRO", "sector": "IT Services", "horizon": "Short-Term (2-3 Weeks)"}
]

def compute_atr(df, period=14):
    high_low = df["High"] - df["Low"]
    high_close = (df["High"] - df["Close"].shift()).abs()
    low_close = (df["Low"] - df["Close"].shift()).abs()
    tr = pd.concat([high_low, high_close, low_close], axis=1).max(axis=1)
    return float(tr.rolling(period).mean().iloc[-1])

def compute_rsi(series, period=14):
    delta = series.diff()
    gain = delta.clip(lower=0).rolling(period).mean()
    loss = (-delta.clip(upper=0)).rolling(period).mean()
    rs = gain / loss.replace(0, 1e-9)
    return float(100 - (100 / (1 + rs.iloc[-1])))

def evaluate_df(df, item):
    df = df.dropna()
    if df.empty or len(df) < 60:
        return None
    close = float(df["Close"].iloc[-1])
    ema21 = float(df["Close"].ewm(span=21).mean().iloc[-1])
    sma50 = float(df["Close"].rolling(50).mean().iloc[-1])
    atr = compute_atr(df, 14)
    rsi = compute_rsi(df["Close"], 14)
    swing_low = float(df["Low"].iloc[-10:].min())
    pivot_high = float(df["High"].iloc[-15:-1].max())
    vol_mean = float(df["Volume"].iloc[-20:].mean())
    vol_ratio = float(df["Volume"].iloc[-1] / vol_mean) if vol_mean > 0 else 1.0

    if close < sma50 and rsi < 45:
        action = "EXIT"
        stop_loss = round(sma50, 2)
        t1 = round(close - 1.5 * atr, 2)
        t2 = round(close - 2.5 * atr, 2)
        buy_zone = "Avoid / Exit"
    elif close >= pivot_high * 0.995 and close > ema21 and 55 <= rsi <= 75:
        action = "BUY"
        stop_loss = round(max(swing_low, close - 1.5 * atr, close * 0.94), 2)
        risk = max(close - stop_loss, close * 0.015)
        t1 = round(close + 2 * risk, 2)
        t2 = round(close + 3 * risk, 2)
        buy_zone = f"{round(close * 0.99, 1)} - {round(close * 1.01, 1)}"
    else:
        action = "WATCH"
        stop_loss = round(max(swing_low, close - 1.5 * atr, close * 0.94), 2)
        risk = max(pivot_high - stop_loss, pivot_high * 0.015)
        t1 = round(pivot_high + 2 * risk, 2)
        t2 = round(pivot_high + 3 * risk, 2)
        buy_zone = f"Trigger > ₹{round(pivot_high, 1)}"

    return {
        "symbol": item["name"],
        "sector": item["sector"],
        "horizon": item["horizon"],
        "action": action,
        "cmp": round(close, 2),
        "buy_zone": buy_zone,
        "stop_loss": stop_loss,
        "t1": t1,
        "t2": t2,
        "swing_low": round(swing_low, 2),
        "atr": round(atr, 2),
        "logic": f"Tech: 21-EMA ₹{round(ema21,1)}, 50-DMA ₹{round(sma50,1)}, RSI {round(rsi,1)}, Vol {round(vol_ratio,2)}x."
    }

def main():
    now_ist = datetime.now(IST)
    symbols = [w["symbol"] for w in WATCHLIST]

    # Single batch download for Nifty 50 + Index (fast, avoids rate-limiting)
    all_data = yf.download(symbols + ["^NSEI"], period="1y", interval="1d", group_by="ticker", progress=False)

    nifty_df = all_data["^NSEI"].dropna()
    nifty_close = round(float(nifty_df["Close"].iloc[-1]), 2)
    nifty_200 = float(nifty_df["Close"].rolling(200).mean().iloc[-1])
    nifty_regime = "Above 200-DMA • Risk-On Regime" if nifty_close >= nifty_200 else "Below 200-DMA • Defensive Regime"

    try:
        with open("daily_data.json", "r", encoding="utf-8") as f:
            existing = json.load(f)
    except Exception:
        existing = {}

    signals = []
    for item in WATCHLIST:
        try:
            sub_df = all_data[item["symbol"]]
            res = evaluate_df(sub_df, item)
            if res:
                signals.append(res)
        except Exception:
            continue

    # Sort so BUY signals appear first, then WATCH, then EXIT
    order = {"BUY": 0, "WATCH": 1, "EXIT": 2}
    signals.sort(key=lambda x: (order.get(x["action"], 3), x["symbol"]))

    payload = {
        "last_updated": now_ist.strftime("%d %b %Y, %I:%M %p IST"),
        "nifty": {"close": nifty_close, "regime": nifty_regime},
        "fii_dii_latest": existing.get("fii_dii_latest", {}),
        "fii_dii_history": existing.get("fii_dii_history", []),
        "signals": signals,
        "institutional_activity": existing.get("institutional_activity", [])
    }

    with open("daily_data.json", "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)
    print(f"Updated {len(signals)} Nifty 50 stocks at {payload['last_updated']}")

if __name__ == "__main__":
    main()
