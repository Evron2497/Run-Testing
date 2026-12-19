"""Rule-based multi-timeframe XAUUSD technical and ICT/SMC analysis.
All calculations use completed candles only. This is decision support, not a signal guarantee.
"""
from __future__ import annotations
import numpy as np
import pandas as pd

TIMEFRAMES = ["D1", "H4", "H1", "M30", "M15", "M5"]


def _rsi(close, period=14):
    d = close.diff(); up = d.clip(lower=0); dn = -d.clip(upper=0)
    ag = up.ewm(alpha=1/period, adjust=False, min_periods=period).mean()
    al = dn.ewm(alpha=1/period, adjust=False, min_periods=period).mean()
    rs = ag / al.replace(0, np.nan)
    return 100 - 100 / (1 + rs)


def _atr(df, period=14):
    pc = df.Close.shift(1)
    tr = pd.concat([df.High-df.Low, (df.High-pc).abs(), (df.Low-pc).abs()], axis=1).max(axis=1)
    return tr.ewm(alpha=1/period, adjust=False, min_periods=period).mean()


def _adx(df, period=14):
    up = df.High.diff(); down = -df.Low.diff()
    plus_dm = up.where((up > down) & (up > 0), 0.0)
    minus_dm = down.where((down > up) & (down > 0), 0.0)
    atr = _atr(df, period).replace(0, np.nan)
    plus_di = 100 * plus_dm.ewm(alpha=1/period, adjust=False).mean() / atr
    minus_di = 100 * minus_dm.ewm(alpha=1/period, adjust=False).mean() / atr
    dx = 100 * (plus_di-minus_di).abs() / (plus_di+minus_di).replace(0, np.nan)
    return dx.ewm(alpha=1/period, adjust=False).mean()


def _structure(df, n=3):
    """Simple confirmed swing structure from local extrema; not discretionary ICT labeling."""
    h = df.High.to_numpy(); l = df.Low.to_numpy()
    swing_highs, swing_lows = [], []
    for i in range(n, len(df)-n):
        if h[i] == max(h[i-n:i+n+1]): swing_highs.append((i, float(h[i])))
        if l[i] == min(l[i-n:i+n+1]): swing_lows.append((i, float(l[i])))
    hh = len(swing_highs) >= 2 and swing_highs[-1][1] > swing_highs[-2][1]
    hl = len(swing_lows) >= 2 and swing_lows[-1][1] > swing_lows[-2][1]
    lh = len(swing_highs) >= 2 and swing_highs[-1][1] < swing_highs[-2][1]
    ll = len(swing_lows) >= 2 and swing_lows[-1][1] < swing_lows[-2][1]
    if hh and hl: bias = "BULLISH"
    elif lh and ll: bias = "BEARISH"
    else: bias = "NEUTRAL"
    return bias, swing_highs, swing_lows


def _analyze_one(frame):
    if frame is None or len(frame) < 220:
        raise ValueError("Each timeframe requires at least 220 candles for EMA200 and structure warm-up.")
    d = frame.iloc[:-1].copy()  # MT5 bar 0 is the forming candle.
    if len(d) < 210: raise ValueError("Not enough completed candles.")
    c = d.Close.astype(float); h = d.High.astype(float); l = d.Low.astype(float)
    ema20 = c.ewm(span=20, adjust=False).mean(); ema50 = c.ewm(span=50, adjust=False).mean(); ema200 = c.ewm(span=200, adjust=False).mean()
    rsi = _rsi(c); atr = _atr(d); adx = _adx(d)
    macd = c.ewm(span=12, adjust=False).mean() - c.ewm(span=26, adjust=False).mean()
    macd_signal = macd.ewm(span=9, adjust=False).mean(); macd_hist = macd-macd_signal
    vol = pd.to_numeric(d.get("Volume", pd.Series(0, index=d.index)), errors="coerce").fillna(0)
    volmean = vol.rolling(20).mean().iloc[-1]
    volume_ratio = float(vol.iloc[-1]/volmean) if volmean and np.isfinite(volmean) else 1.0
    price = float(c.iloc[-1]); a = float(atr.iloc[-1]); rr = float(rsi.iloc[-1]); ax = float(adx.iloc[-1]) if np.isfinite(adx.iloc[-1]) else 0.0
    score = 0
    score += 1 if price > ema20.iloc[-1] else -1
    score += 1 if ema20.iloc[-1] > ema50.iloc[-1] else -1
    score += 1 if ema50.iloc[-1] > ema200.iloc[-1] else -1
    score += 1 if macd_hist.iloc[-1] > 0 else -1
    score += 1 if 50 < rr < 70 else (-1 if 30 < rr < 50 else 0)
    structure, sh, sl = _structure(d.tail(180).reset_index(drop=True))
    score += 1 if structure == "BULLISH" else (-1 if structure == "BEARISH" else 0)
    direction = "BULLISH" if score >= 2 else "BEARISH" if score <= -2 else "NEUTRAL"
    look = d.tail(50)
    support = float(look.Low.min()); resistance = float(look.High.max())
    # Liquidity sweep: current completed bar pierces previous 20-bar extreme and closes back inside.
    prior_high = float(d.High.iloc[-21:-1].max()); prior_low = float(d.Low.iloc[-21:-1].min())
    sweep_high = float(d.High.iloc[-1]) > prior_high and price < prior_high
    sweep_low = float(d.Low.iloc[-1]) < prior_low and price > prior_low
    # Three-candle FVG using closed bars only.
    bull_fvg = float(d.Low.iloc[-1]) > float(d.High.iloc[-3])
    bear_fvg = float(d.High.iloc[-1]) < float(d.Low.iloc[-3])
    fvg_size = (float(d.Low.iloc[-1])-float(d.High.iloc[-3])) if bull_fvg else ((float(d.Low.iloc[-3])-float(d.High.iloc[-1])) if bear_fvg else 0.0)
    # Premium/discount measured against the recent 50-bar dealing range.
    mid = (support+resistance)/2
    zone = "DISCOUNT" if price < mid else "PREMIUM" if price > mid else "EQUILIBRIUM"
    return {
        "direction": direction, "score": int(score), "rsi": rr, "adx": ax,
        "atr": a, "macd_hist": float(macd_hist.iloc[-1]), "volume_ratio": volume_ratio,
        "support": support, "resistance": resistance, "price": price,
        "ema20": float(ema20.iloc[-1]), "ema50": float(ema50.iloc[-1]), "ema200": float(ema200.iloc[-1]),
        "structure": structure, "sweep_high": bool(sweep_high), "sweep_low": bool(sweep_low),
        "bull_fvg": bool(bull_fvg), "bear_fvg": bool(bear_fvg), "fvg_size": float(fvg_size),
        "zone": zone, "last_time": str(d.time.iloc[-1]) if "time" in d else "unknown",
    }


def analyse_all_timeframes(frames):
    rows = {tf: _analyze_one(frames[tf]) for tf in TIMEFRAMES}
    weights = {"D1": 3, "H4": 3, "H1": 2, "M30": 2, "M15": 2, "M5": 1}
    weighted = sum(rows[tf]["score"] * weights[tf] for tf in TIMEFRAMES)
    bias = "BULLISH" if weighted >= 10 else "BEARISH" if weighted <= -10 else "NEUTRAL"
    return {"rows": rows, "weighted_score": int(weighted), "bias": bias}


def decide_trade(technical_result, model_result=None, smc_direction="NEUTRAL"):
    rows = technical_result["rows"]
    weighted = int(technical_result.get("weighted_score", 0))
    reasons = []
    buy_points = 0; sell_points = 0
    for tf, weight in (("D1",3),("H4",3),("H1",2),("M30",2),("M15",2),("M5",1)):
        r = rows[tf]
        if r["direction"] == "BULLISH": buy_points += weight
        elif r["direction"] == "BEARISH": sell_points += weight
    m5 = rows["M5"]
    if m5["sweep_low"]: buy_points += 2; reasons.append("M5 sell-side liquidity sweep with close back above the swept level.")
    if m5["sweep_high"]: sell_points += 2; reasons.append("M5 buy-side liquidity sweep with close back below the swept level.")
    if m5["bull_fvg"]: buy_points += 1; reasons.append("Bullish three-candle imbalance detected on completed M5 candles.")
    if m5["bear_fvg"]: sell_points += 1; reasons.append("Bearish three-candle imbalance detected on completed M5 candles.")
    if m5["zone"] == "DISCOUNT": buy_points += 1; reasons.append("Price is in the lower half of the recent M5 dealing range.")
    if m5["zone"] == "PREMIUM": sell_points += 1; reasons.append("Price is in the upper half of the recent M5 dealing range.")
    if smc_direction == "BUY": buy_points += 1
    elif smc_direction == "SELL": sell_points += 1
    model_note = "No trained ML model was available; decision uses rules only."
    if model_result:
        up = float(model_result.get("up_score", 0))/100
        dn = float(model_result.get("down_score", 0))/100
        if up >= 60 and up > dn: buy_points += 1; model_note = f"ML classifier has an UP score of {up:.1%} (not a calibrated probability)."
        elif dn >= 60 and dn > up: sell_points += 1; model_note = f"ML classifier has a DOWN score of {dn:.1%} (not a calibrated probability)."
    reasons.append(model_note)
    direction = "BUY" if buy_points >= sell_points + 5 and buy_points >= 12 else "SELL" if sell_points >= buy_points + 5 and sell_points >= 12 else "WAIT"
    if technical_result.get("bias") == "NEUTRAL":
        reasons.append("Higher-timeframe weighted bias is neutral; confirmation is insufficient.")
        direction = "WAIT"
    entry = float(m5["price"]); atr = float(m5["atr"])
    if not np.isfinite(atr) or atr <= 0: direction = "WAIT"; atr = 0.0
    if direction == "BUY": sl = min(entry-1.5*atr, m5["support"]-0.15*atr); tp = entry+3*atr
    elif direction == "SELL": sl = max(entry+1.5*atr, m5["resistance"]+0.15*atr); tp = entry-3*atr
    else: sl = 0.0; tp = 0.0
    total = buy_points + sell_points
    confluence = 100*max(buy_points,sell_points)/max(total,1)
    reasons.insert(0, f"Rule tally: BUY {buy_points} points versus SELL {sell_points} points; multi-timeframe weighted score {weighted}.")
    return {"signal": direction, "confluence": float(confluence), "entry": entry, "sl": float(sl), "tp": float(tp), "reasons": reasons, "buy_points": buy_points, "sell_points": sell_points}
