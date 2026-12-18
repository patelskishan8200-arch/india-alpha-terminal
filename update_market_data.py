import json
import time
from datetime import datetime, timezone, timedelta
import pandas as pd
import yfinance as yf

IST = timezone(timedelta(hours=5, minutes=30))
NSE_NIFTY500_CSV = "https://archives.nseindia.com/content/indices/ind_nifty500list.csv"

FALLBACK_SYMBOLS = [
    "RELIANCE", "TCS", "HDFCBANK", "ICICIBANK", "BHARTIARTL", "SBIN", "INFY",
    "LICI", "ITC", "HINDUNILVR", "LT", "BAJFINANCE", "HCLTECH", "MARUTI",
    "SUNPHARMA", "AXISBANK", "KOTAKBANK", "TITAN", "M&M", "ULTRACEMCO",
    "NTPC", "WIPRO", "POWERGRID", "ONGC", "ADANIENT", "ADANIPORTS", "COALINDIA",
    "TATASTEEL", "JSWSTEEL", "HINDALCO", "TRENT", "BEL", "HAL", "BPCL", "IOCL"
]


def get_nifty500_symbols():
    headers = {"User-Agent": "Mozilla/5.0"}
    try:
        import requests
        resp = requests.get(NSE_NIFTY500_CSV, headers=headers, timeout=15)
        resp.raise_for_status()
        from io import StringIO
        df = pd.read_csv(StringIO(resp.text))
        col = "Symbol" if "Symbol" in df.columns else df.columns[2]
        symbols = [str(s).strip().upper() for s in df[col].dropna().unique()]
        symbols = [s for s in symbols if s and s != "SYMBOL"]
        if len(symbols) >= 100:
            return symbols
    except Exception as exc:
        print(f"NSE CSV fallback triggered: {exc}")
    return FALLBACK_SYMBOLS


def chunked(seq, size=60):
    for i in range(0, len(seq), size):
        yield seq[i:i + size]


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


def extract_ticker_df(batch_df, ns_symbol, is_single):
    if batch_df is None or batch_df.empty:
        return pd.DataFrame()
    if is_single:
        return batch_df.dropna()
    if isinstance(batch_df.columns, pd.MultiIndex):
        lvl0 = batch_df.columns.get_level_values(0)
        if ns_symbol in lvl0:
            return batch_df[ns_symbol].dropna()
        lvl1 = batch_df.columns.get_level_values(1)
        if ns_symbol in lvl1:
            return batch_df.xs(ns_symbol, axis=1, level=1).dropna()
    return pd.DataFrame()


def evaluate_df(df, symbol):
    if df.empty or len(df) < 60:
        return None
    close = float(df["Close"].iloc[-1])
    ema21 = float(df["Close"].ewm(span=21, adjust=False).mean().iloc[-1])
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
        t1 = round(max(close - 1.5 * atr, 0.0), 2)
        t2 = round(max(close - 2.5 * atr, 0.0), 2)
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

    horizon = "Short-Term (2-3 Weeks)" if action == "BUY" else "Mid-Term (6-8 Months)"
    return {
        "symbol": symbol,
        "sector": "Nifty 500",
        "horizon": horizon,
        "action": action,
        "cmp": round(close, 2),
        "buy_zone": buy_zone,
        "stop_loss": stop_loss,
        "t1": t1,
        "t2": t2,
        "swing_low": round(swing_low, 2),
        "atr": round(atr, 2),
        "logic": f"EMA21 ₹{round(ema21,1)}, DMA50 ₹{round(sma50,1)}, RSI {round(rsi,1)}, Vol {round(vol_ratio,2)}x."
    }


def main():
    now_ist = datetime.now(IST)
    symbols = get_nifty500_symbols()

    # Index benchmark
    nifty_df = yf.download("^NSEI", period="1y", interval="1d", progress=False)
    if isinstance(nifty_df.columns, pd.MultiIndex):
        nifty_df.columns = nifty_df.columns.get_level_values(0)
    nifty_df = nifty_df.dropna()
    nifty_close = round(float(nifty_df["Close"].iloc[-1]), 2)
    nifty_200 = float(nifty_df["Close"].rolling(200).mean().iloc[-1])
    nifty_regime = (
        "Above 200-DMA • Risk-On Regime"
        if nifty_close >= nifty_200
        else "Below 200-DMA • Defensive Regime"
    )

    try:
        with open("daily_data.json", "r", encoding="utf-8") as f:
            existing = json.load(f)
    except Exception:
        existing = {}

    signals = []
    for batch in chunked(symbols, size=60):
        ns_batch = [f"{s}.NS" for s in batch]
        try:
            batch_df = yf.download(
                ns_batch,
                period="1y",
                interval="1d",
                group_by="ticker",
                threads=True,
                progress=False,
            )
        except Exception as exc:
            print(f"Batch download error ({batch[0]}..): {exc}")
            time.sleep(3)
            continue

        is_single = len(ns_batch) == 1
        for sym, ns_sym in zip(batch, ns_batch):
            sub_df = extract_ticker_df(batch_df, ns_sym, is_single)
            res = evaluate_df(sub_df, sym)
            if res:
                signals.append(res)

        time.sleep(2)

    order = {"BUY": 0, "EXIT": 1, "WATCH": 2}
    signals.sort(key=lambda x: (order.get(x["action"], 3), x["symbol"]))

    # Keep all BUY/EXIT signals and cap WATCH so JSON stays lightweight on mobile
    actionable = [s for s in signals if s["action"] in ("BUY", "EXIT")]
    watch_capped = [s for s in signals if s["action"] == "WATCH"][:80]
    compact_signals = actionable + watch_capped

    payload = {
        "last_updated": now_ist.strftime("%d %b %Y, %I:%M %p IST"),
        "universe_scanned": len(symbols),
        "signals_returned": len(compact_signals),
        "nifty": {"close": nifty_close, "regime": nifty_regime},
        "fii_dii_latest": existing.get("fii_dii_latest", {}),
        "fii_dii_history": existing.get("fii_dii_history", []),
        "signals": compact_signals,
        "institutional_activity": existing.get("institutional_activity", []),
    }

    with open("daily_data.json", "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)
    print(f"Scanned {len(symbols)} symbols; wrote {len(compact_signals)} signals.")


if __name__ == "__main__":
    main()
