prev_close = float(df["Close"].iloc[-2])
    day_change_pct = ((close - prev_close) / prev_close) * 100
    dist_from_pivot_pct = ((close - pivot_high) / pivot_high) * 100
    dist_from_ema21_pct = ((close - ema21) / ema21) * 100

    # 1. Early / Fresh Breakout (NOT already extended)
    is_fresh_breakout = (
        risk_on
        and 0.0 <= dist_from_pivot_pct <= 2.5    # Within 2.5% above 15-day high
        and dist_from_ema21_pct <= 5.0           # Not stretched far from EMA21
        and day_change_pct <= 4.0                # Did not already spike >4% today
        and close > ema21
        and 52 <= rsi <= 66
        and vol_ratio >= 1.5
    )

    # 2. Pre-Breakout Setup (Alert BEFORE the big candle)
    is_pre_breakout = (
        risk_on
        and -2.0 <= dist_from_pivot_pct < 0.0    # Coiling just below resistance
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
