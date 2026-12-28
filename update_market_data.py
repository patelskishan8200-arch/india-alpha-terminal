import json
import os
import time
from datetime import datetime, timezone, timedelta
from io import StringIO
import pandas as pd
import requests
import yfinance as yf

IST = timezone(timedelta(hours=5, minutes=30))
NSE_NIFTY500_CSV = "https://archives.nseindia.com/content/indices/ind_nifty500list.csv"
SYMBOLS_FILE = "nifty500_symbols.txt"
DAILY_FILE = "daily_data.json"
ALL_FILE = "nifty500_all.json"
HISTORY_FILE = "trade_history.json"


def load_local_symbols():
    if not os.path.exists(SYMBOLS_FILE):
        return []
    with open(SYMBOLS_FILE, "r", encoding="utf-8") as f:
        out = []
        for line in f:
            sym = line.strip().upper().replace(".NS", "")
            if sym and not sym.startswith("#") and sym != "SYMBOL":
                out.append(sym)
        return list(dict.fromkeys(out))


def fetch_nse_symbols():
    try:
        headers = {
            "User-Agent": "Mozilla/5.0",
            "Accept": "text/csv,application/json,*/*",
        }
        resp = requests.get(NSE_NIFTY500_CSV, headers=headers, timeout=20)
        resp.raise_for_status()
        df = pd.read_csv(StringIO(resp.text))
        col = "Symbol" if "Symbol" in df.columns else df.columns[2]
        syms = [str(s).strip().upper() for s in df[col].dropna().unique()]
        return [s for s in syms if s and s != "SYMBOL"]
    except Exception as exc:
        print(f"NSE CSV fetch failed (using local list if available): {exc}")
        return []


def get_nifty500_symbols():
    local_syms = load_local_symbols()
    nse_syms = fetch_nse_symbols()
    merged = list(dict.fromkeys(nse_syms + local_syms))
    print(f"Symbols loaded -> NSE: {len(nse_syms)}, Local: {len(local_syms)}, Merged: {len(merged)}")
    if len(merged) < 450:
        raise RuntimeError(
            f"Only {len(merged)} symbols available. Add a full ~500-line nifty500_symbols.txt to the repo root."
        )
    return merged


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


def patch_intraday_bar(df, ticker_sym):
    if df.empty:
        return df
    try:
        live = yf.download(ticker_sym, period="1d", interval="5m", progress=False)
        if isinstance(live.columns, pd.MultiIndex):
            live.columns = live.columns.get_level_values(0)
        live = live.dropna()
        if not live.empty:
            df = df.copy()
            last_idx = df.index[-1]
            df.loc[last_idx, "Close"] = float(live["Close"].iloc[-1])
            df.loc[last_idx, "High"] = max(float(df.loc[last_idx, "High"]), float(live["High"].max()))
            df.loc[last_idx, "Low"] = min(float(df.loc[last_idx, "Low"]), float(live["Low"].min()))
    except Exception:
        pass
    return df


def evaluate_df(df, symbol, risk_on):
    if df.empty or len(df) < 60:
        return None

    close = float(df["Close"].iloc[-1])
    prev_close = float(df["Close"].iloc[-2])
    high_today = float(df["High"].iloc[-1])
    low_today = float(df["Low"].iloc[-1])
    ema21 = float(df["Close"].ewm(span=21, adjust=False).mean().iloc[-1])
    sma50 = float(df["Close"].rolling(50).mean().iloc[-1])
    atr = compute_atr(df, 14)
    rsi = compute_rsi(df["Close"], 14)
    swing_low = float(df["Low"].iloc[-10:].min())
    pivot_high = float(df["High"].iloc[-15:-1].max())
    vol_mean = float(df["Volume"].iloc[-20:].mean())
    vol_ratio = float(df["Volume"].iloc[-1] / vol_mean) if vol_mean > 0 else 1.0

    if prev_close <= 0 or pivot_high <= 0 or pd.isna(atr) or pd.isna(rsi):
        return None

    day_change_pct = ((close - prev_close) / prev_close) * 100
    dist_from_pivot_pct = ((close - pivot_high) / pivot_high) * 100
    dist_from_ema21_pct = ((close - ema21) / ema21) * 100 if ema21 > 0 else 999.0

    is_fresh_breakout = (
        risk_on
        and 0.0 <= dist_from_pivot_pct <= 2.5
        and dist_from_ema21_pct <= 5.0
        and day_change_pct <= 4.0
        and close > ema21
        and 52 <= rsi <= 66
        and vol_ratio >= 1.5
    )

    is_pre_breakout = (
        risk_on
        and -2.0 <= dist_from_pivot_pct < 0.0
        and day_change_pct > -2.5
        and ema21 > sma50
        and 50 <= rsi <= 64
        and vol_ratio >= 1.2
    )

    if close < sma50 and rsi < 45:
        action = "EXIT"
        stop_loss = round(sma50, 2)
        t1 = round(max(close - 1.5 * atr, 0.0), 2)
        t2 = round(max(close - 2.5 * atr, 0.0), 2)
        buy_zone = "Avoid / Exit"
    elif is_fresh_breakout:
        action = "BUY"
        stop_loss = round(min(swing_low, close - 2.0 * atr), 2)
        risk = max(close - stop_loss, close * 0.02)
        t1 = round(close + 2 * risk, 2)
        t2 = round(close + 3 * risk, 2)
        buy_zone = f"₹{round(pivot_high, 1)} - ₹{round(pivot_high * 1.025, 1)}"
    elif is_pre_breakout:
        action = "PRE-BREAKOUT"
        stop_loss = round(min(swing_low, close - 2.0 * atr), 2)
        risk = max(pivot_high - stop_loss, pivot_high * 0.02)
        t1 = round(pivot_high + 2 * risk, 2)
        t2 = round(pivot_high + 3 * risk, 2)
        buy_zone = f"Trigger > ₹{round(pivot_high, 1)}"
    else:
        action = "WATCH"
        stop_loss = round(min(swing_low, close - 2.0 * atr), 2)
        risk = max(pivot_high - stop_loss, pivot_high * 0.02)
        t1 = round(pivot_high + 2 * risk, 2)
        t2 = round(pivot_high + 3 * risk, 2)
        buy_zone = f"Extended / Wait > ₹{round(pivot_high, 1)}"

    horizon = "Short-Term (2-3 Weeks)" if action in ("BUY", "PRE-BREAKOUT") else "Mid-Term (6-8 Months)"
    return {
        "symbol": symbol,
        "sector": "Nifty 500",
        "horizon": horizon,
        "action": action,
        "cmp": round(close, 2),
        "high_today": round(high_today, 2),
        "low_today": round(low_today, 2),
        "day_change_pct": round(day_change_pct, 2),
        "buy_zone": buy_zone,
        "stop_loss": stop_loss,
        "t1": t1,
        "t2": t2,
        "swing_low": round(swing_low, 2),
        "atr": round(atr, 2),
        "logic": f"EMA21 ₹{round(ema21,1)}, DMA50 ₹{round(sma50,1)}, RSI {round(rsi,1)}, Vol {round(vol_ratio,2)}x.",
    }


def load_history():
    if os.path.exists(HISTORY_FILE):
        try:
            with open(HISTORY_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {"summary": {}, "trades": []}


def update_trade_history(history, latest_map, new_signals, now_ist, cooldown_days=5):
    today_str = now_ist.strftime("%Y-%m-%d")
    today_dt = now_ist.date()
    raw_trades = history.get("trades", [])

    # 1. Deduplicate existing rows so JBMA (or any symbol) doesn't pile up identical copies
    seen_keys = set()
    trades = []
    for t in raw_trades:
        key = (
            t.get("symbol"),
            t.get("entry_date"),
            t.get("entry_price"),
            t.get("stop_loss"),
            t.get("status"),
        )
        if key not in seen_keys:
            seen_keys.add(key)
            trades.append(t)

    # 2. Settle existing OPEN trades (skip same-day settlement to avoid instant whipsaw logs)
    for t in trades:
        if t.get("status") == "OPEN" and t.get("entry_date") != today_str and t["symbol"] in latest_map:
            row = latest_map[t["symbol"]]
            if row["low_today"] <= t["stop_loss"]:
                t["status"] = "SL_HIT"
                t["exit_date"] = today_str
                t["exit_price"] = t["stop_loss"]
            elif row["high_today"] >= t["t2"]:
                t["status"] = "T2_HIT"
                t["exit_date"] = today_str
                t["exit_price"] = t["t2"]
            elif row["high_today"] >= t["t1"]:
                t["status"] = "T1_HIT"
                t["exit_date"] = today_str
                t["exit_price"] = t["t1"]

    # 3. Block re-entry if symbol is OPEN or was logged/stopped within cooldown_days
    blocked_symbols = set()
    for t in trades:
        sym = t.get("symbol")
        if not sym:
            continue
        if t.get("status") == "OPEN":
            blocked_symbols.add(sym)
            continue
        try:
            entry_dt = datetime.strptime(t.get("entry_date", ""), "%Y-%m-%d").date()
            if (today_dt - entry_dt).days <= cooldown_days:
                blocked_symbols.add(sym)
        except Exception:
            pass

    for sig in new_signals:
        sym = sig["symbol"]
        if sig["action"] == "BUY" and sym not in blocked_symbols:
            trades.append({
                "symbol": sym,
                "entry_date": today_str,
                "entry_price": sig["cmp"],
                "stop_loss": sig["stop_loss"],
                "t1": sig["t1"],
                "t2": sig["t2"],
                "status": "OPEN",
                "exit_date": None,
                "exit_price": None,
            })
            blocked_symbols.add(sym)

    total = len(trades)
    t1_hits = sum(1 for t in trades if t.get("status") == "T1_HIT")
    t2_hits = sum(1 for t in trades if t.get("status") == "T2_HIT")
    sl_hits = sum(1 for t in trades if t.get("status") == "SL_HIT")
    open_cnt = sum(1 for t in trades if t.get("status") == "OPEN")
    closed = t1_hits + t2_hits + sl_hits
    win_rate = round(((t1_hits + t2_hits) / closed) * 100, 1) if closed > 0 else 0.0

    updated = {
        "last_updated": now_ist.strftime("%d %b %Y, %I:%M %p IST"),
        "summary": {
            "total_signals": total,
            "open_count": open_cnt,
            "t1_hits": t1_hits,
            "t2_hits": t2_hits,
            "sl_hits": sl_hits,
            "win_rate_pct": win_rate,
        },
        "trades": trades,
    }
    with open(HISTORY_FILE, "w", encoding="utf-8") as f:
        json.dump(updated, f, indent=2)
    return updated["summary"]


def main():
    now_ist = datetime.now(IST)
    symbols = get_nifty500_symbols()

    nifty_df = yf.download("^NSEI", period="1y", interval="1d", progress=False)
    if isinstance(nifty_df.columns, pd.MultiIndex):
        nifty_df.columns = nifty_df.columns.get_level_values(0)
    nifty_df = patch_intraday_bar(nifty_df.dropna(), "^NSEI")
    nifty_close = round(float(nifty_df["Close"].iloc[-1]), 2)
    nifty_200 = float(nifty_df["Close"].rolling(200).mean().iloc[-1])
    risk_on = nifty_close >= nifty_200
    nifty_regime = "Above 200-DMA • Risk-On Regime" if risk_on else "Below 200-DMA • Defensive Regime"

    try:
        with open(DAILY_FILE, "r", encoding="utf-8") as f:
            existing = json.load(f)
    except Exception:
        existing = {}

    history = load_history()
    open_tracked = {t["symbol"] for t in history.get("trades", []) if t.get("status") == "OPEN"}

    all_rows = []
    latest_map = {}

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
            print(f"Batch error ({batch[0]}..): {exc}")
            time.sleep(3)
            continue

        is_single = len(ns_batch) == 1
        for sym, ns_sym in zip(batch, ns_batch):
            sub_df = extract_ticker_df(batch_df, ns_sym, is_single)
            if sym in open_tracked:
                sub_df = patch_intraday_bar(sub_df, ns_sym)
            res = evaluate_df(sub_df, sym, risk_on)
            if res:
                latest_map[sym] = {"high_today": res["high_today"], "low_today": res["low_today"]}
                clean = {k: v for k, v in res.items() if k not in ("high_today", "low_today")}
                all_rows.append(clean)

        time.sleep(2)

    history_summary = update_trade_history(history, latest_map, all_rows, now_ist)

    order = {"BUY": 0, "PRE-BREAKOUT": 1, "EXIT": 2, "WATCH": 3}
    all_rows.sort(key=lambda x: (order.get(x["action"], 3), x["symbol"]))

    with open(ALL_FILE, "w", encoding="utf-8") as f:
        json.dump(
            {
                "last_updated": now_ist.strftime("%d %b %Y, %I:%M %p IST"),
                "universe_loaded": len(symbols),
                "evaluated_count": len(all_rows),
                "rows": all_rows,
            },
            f,
            indent=2,
        )

    actionable = [s for s in all_rows if s["action"] in ("BUY", "PRE-BREAKOUT", "EXIT")]
    watch_capped = [s for s in all_rows if s["action"] == "WATCH"][:80]
    compact_signals = actionable + watch_capped

    payload = {
        "last_updated": now_ist.strftime("%d %b %Y, %I:%M %p IST"),
        "universe_loaded": len(symbols),
        "evaluated_count": len(all_rows),
        "signals_returned": len(compact_signals),
        "trade_history_summary": history_summary,
        "nifty": {"close": nifty_close, "regime": nifty_regime},
        "fii_dii_latest": existing.get("fii_dii_latest", {}),
        "fii_dii_history": existing.get("fii_dii_history", []),
        "signals": compact_signals,
        "institutional_activity": existing.get("institutional_activity", []),
    }

    with open(DAILY_FILE, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)
    print(f"Done. Evaluated {len(all_rows)}/{len(symbols)} symbols; trade summary: {history_summary}")


if __name__ == "__main__":
    main()
