import json
from datetime import datetime, timezone, timedelta
import yfinance as yf
import pandas as pd

IST = timezone(timedelta(hours=5, minutes=30))

WATCHLIST = [
    {"symbol": "BEL.NS", "name": "BEL", "sector": "Defence Electronics", "horizon": "Short-Term (2-3 Weeks)",
     "funda": "Q2 PAT +24% YoY, Zero Debt", "flow": "DII/MF Delivery 61%"},
    {"symbol": "TRENT.NS", "name": "TRENT", "sector": "Retail & Apparel", "horizon": "Mid-Term (6-8 Months)",
     "funda": "ROE 28%, SSSG +18%", "flow": "Flexi-Cap MF +0.65% QoQ"},
    {"symbol": "ICICIBANK.NS", "name": "ICICIBANK", "sector": "Private Banking", "horizon": "Long-Term (1-3 Years)",
     "funda": "RoA 2.3%, PEG 1.12", "flow": "Core holding in 8 Flexi-Cap MFs"},
    {"symbol": "SUNPHARMA.NS", "name": "SUNPHARMA", "sector": "Specialty Pharma", "horizon": "Short-Term (2-3 Weeks)",
     "funda": "Specialty Margin Expansion", "flow": "FII Cash Accumulation"},
    {"symbol": "HAL.NS", "name": "HAL", "sector": "Aerospace & Defence", "horizon": "Mid-Term (6-8 Months)",
     "funda": "ROCE 31%, Strong Order Book", "flow": "DII Institutional Support"},
    {"symbol": "TCS.NS", "name": "TCS", "sector": "IT Services", "horizon": "Long-Term (1-3 Years)",
     "funda": "ROCE 64%, FCF Yield 3.6%", "flow": "Steady Flexi-Cap Core"},
    {"symbol": "TATAMOTORS.NS", "name": "TATAMOTORS", "sector": "Automobiles", "horizon": "Mid-Term (6-8 Months)",
     "funda": "JLR Margin Moderation", "flow": "Institutional Trimming"}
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

def evaluate_stock(item):
    df = yf.download(item["symbol"], period="1y", interval="1d", progress=False)
    if df.empty or len(df) < 60:
        return None
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)

    close = float(df["Close"].iloc[-1])
    ema21 = float(df["Close"].ewm(span=21).mean().iloc[-1])
    sma50 = float(df["Close"].rolling(50).mean().iloc[-1])
    sma200 = float(df["Close"].rolling(200).mean().iloc[-1]) if len(df) >= 200 else sma50
    atr = compute_atr(df, 14)
    rsi = compute_rsi(df["Close"], 14)
    swing_low = float(df["Low"].iloc[-10:].min())
    pivot_high = float(df["High"].iloc[-15:-1].max())
    vol_ratio = float(df["Volume"].iloc[-1] / df["Volume"].iloc[-20:].mean())

    # Signal classification rules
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

    tech_note = f"Tech: CMP vs 21-EMA ({round(ema21,1)}), RSI {round(rsi,1)}, Vol {round(vol_ratio,2)}x."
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
        "logic": f"{tech_note} Funda: {item['funda']}. Flow: {item['flow']}."
    }

def main():
    now_ist = datetime.now(IST)
    nifty_df = yf.download("^NSEI", period="1y", interval="1d", progress=False)
    if isinstance(nifty_df.columns, pd.MultiIndex):
        nifty_df.columns = nifty_df.columns.get_level_values(0)
    nifty_close = round(float(nifty_df["Close"].iloc[-1]), 2)
    nifty_200 = float(nifty_df["Close"].rolling(200).mean().iloc[-1])
    nifty_regime = "Above 200-DMA • Risk-On Regime" if nifty_close >= nifty_200 else "Below 200-DMA • Defensive Regime"

    # Load existing daily_data.json if present to preserve manual/scraped FII-DII history
    try:
        with open("daily_data.json", "r", encoding="utf-8") as f:
            existing = json.load(f)
    except Exception:
        existing = {}

    signals = []
    for item in WATCHLIST:
        res = evaluate_stock(item)
        if res:
            signals.append(res)

    payload = {
        "last_updated": now_ist.strftime("%d %b %Y, %I:%M %p IST"),
        "nifty": {
            "close": nifty_close,
            "regime": nifty_regime
        },
        "fii_dii_latest": existing.get("fii_dii_latest", {
            "date": now_ist.strftime("%d %b %Y"),
            "fii_net": 1068.20,
            "dii_net": -2475.95,
            "fii_5d": 10764.00,
            "dii_5d": 2899.00,
            "regime_label": "Selective Rotation",
            "sizing_note": "Deploy 75% Capital • 1.0% Max Risk/Trade"
        }),
        "fii_dii_history": existing.get("fii_dii_history", [
            {"date": "08 Dec", "fii": -10230.39, "dii": 4649.01},
            {"date": "09 Dec", "fii": 3412.23, "dii": -654.44},
            {"date": "10 Dec", "fii": 4985.56, "dii": 3944.39},
            {"date": "11 Dec", "fii": -444.45, "dii": 1272.32},
            {"date": "14 Dec", "fii": 1741.99, "dii": 812.33},
            {"date": "15 Dec", "fii": 1068.20, "dii": -2475.95}
        ]),
        "signals": signals,
        "institutional_activity": existing.get("institutional_activity", [
            {"date": "15 Dec 2026", "entity": "NSE Cash Provisional (FII)", "stock": "Broad Large-Cap Basket", "action": "Net Inflow", "value": "+₹1,068.20 Cr", "source": "NSE Daily Report"},
            {"date": "15 Dec 2026", "entity": "NSE Cash Provisional (DII)", "stock": "Index / PSU Profit Book", "action": "Net Outflow", "value": "-₹2,475.95 Cr", "source": "NSE Daily Report"},
            {"date": "Nov 2026 Disclosure", "entity": "Parag Parikh Flexi Cap", "stock": "HDFC Bank & Power Grid", "action": "Rising Stake", "value": "+0.42% AUM Weight", "source": "SEBI Monthly Portfolio"},
            {"date": "Nov 2026 Disclosure", "entity": "HDFC Flexi Cap Fund", "stock": "ICICI Bank & Axis Bank", "action": "Rising Stake", "value": "+0.55% AUM Weight", "source": "SEBI Monthly Portfolio"},
            {"date": "Nov 2026 Disclosure", "entity": "Kotak Flexicap Fund", "stock": "BEL & Bharat Forge", "action": "Fresh Entry", "value": "1.15% New Allocation", "source": "SEBI Monthly Portfolio"}
        ])
    }

    with open("daily_data.json", "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)
    print("Successfully updated daily_data.json at", payload["last_updated"])

if __name__ == "__main__":
    main()
