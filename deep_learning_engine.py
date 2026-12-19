"""Chronological RandomForest sequence-feature engine; legacy LSTM names retained.
This is not an LSTM and classifier scores are not calibrated probabilities.
"""
from __future__ import annotations
import os, tempfile
from datetime import datetime, timezone
import numpy as np
import pandas as pd
from joblib import dump, load
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, balanced_accuracy_score, brier_score_loss

TIMEFRAMES = ["D1", "H4", "H1", "M30", "M15", "M5"]
MODEL_FILENAME = "xauusd_sequence_model.joblib"
HORIZON = 3


def _utc(values):
    s = pd.Series(values).reset_index(drop=True)
    if pd.api.types.is_numeric_dtype(s):
        return pd.to_datetime(s, unit="s", utc=True, errors="coerce")
    return pd.to_datetime(s, utc=True, errors="coerce")


def _normalize(frame, tf):
    if frame is None or len(frame) < 60:
        raise ValueError(f"{tf}: at least 60 candles are required; got {0 if frame is None else len(frame)}")
    d = frame.copy()
    rename = {}
    for c in d.columns:
        k = str(c).lower()
        if k == "time": rename[c] = "time"
        elif k in ("open", "high", "low", "close"): rename[c] = k.capitalize()
        elif k in ("tick_volume", "volume"): rename[c] = "Volume"
    d = d.rename(columns=rename)
    required = ["Open", "High", "Low", "Close", "time"]
    if any(c not in d for c in required): raise ValueError(f"{tf}: missing columns {required}")
    for c in ["Open", "High", "Low", "Close"]: d[c] = pd.to_numeric(d[c], errors="coerce")
    if "Volume" not in d: d["Volume"] = 0.0
    d["Volume"] = pd.to_numeric(d["Volume"], errors="coerce").fillna(0)
    d["time"] = _utc(d["time"])
    d = d.dropna(subset=required)
    d = d[(d.Close > 0) & (d.High >= d.Low)].sort_values("time").drop_duplicates("time").reset_index(drop=True)
    if len(d) < 60: raise ValueError(f"{tf}: insufficient valid candles after cleaning")
    return d


def _features(frames):
    if not isinstance(frames, dict): raise ValueError("frames must be a timeframe dictionary")
    fdict = {tf: _normalize(frames[tf], tf) for tf in TIMEFRAMES}
    m5 = fdict["M5"].iloc[:-1].copy().reset_index(drop=True)
    if len(m5) < 250: raise ValueError("At least 250 completed M5 candles are required")
    c = m5.Close.astype(float); h = m5.High.astype(float); l = m5.Low.astype(float); v = m5.Volume.astype(float)
    f = pd.DataFrame(index=m5.index)
    for lag in (1, 2, 3, 6, 12, 24): f[f"ret_{lag}"] = c.pct_change(lag)
    for period in (8, 21, 50, 100, 200): f[f"ema{period}_gap"] = c / c.ewm(span=period, adjust=False, min_periods=period).mean() - 1
    delta = c.diff(); gain = delta.clip(lower=0).ewm(alpha=1/14, adjust=False, min_periods=14).mean(); loss = (-delta.clip(upper=0)).ewm(alpha=1/14, adjust=False, min_periods=14).mean()
    f["rsi14"] = 100 - 100/(1 + gain/loss.replace(0, np.nan))
    f["volatility20"] = c.pct_change().rolling(20).std()
    pc = c.shift(); tr = pd.concat([h-l, (h-pc).abs(), (l-pc).abs()], axis=1).max(axis=1)
    atr = tr.rolling(14).mean(); f["atr_pct"] = atr/c
    f["volume_ratio"] = v/v.rolling(20).mean().replace(0, np.nan)
    mid = c.rolling(20).mean(); sd = c.rolling(20).std(); f["bb_position"] = (c-(mid-2*sd))/(4*sd).replace(0,np.nan)
    f["range_position_20"] = (c-l.rolling(20).min())/(h.rolling(20).max()-l.rolling(20).min()).replace(0,np.nan)
    # Higher timeframe trends become available only after their source candle closes.
    durations = {"M15":15, "M30":30, "H1":60, "H4":240, "D1":1440}
    left = pd.DataFrame({"row": m5.index, "asof": m5.time + pd.Timedelta(minutes=5)}).sort_values("asof")
    for tf, minutes in durations.items():
        ht = fdict[tf].iloc[:-1].copy()
        hc = ht.Close.astype(float)
        ema = hc.ewm(span=50, adjust=False, min_periods=50).mean()
        right = pd.DataFrame({"available": ht.time + pd.Timedelta(minutes=minutes), f"{tf.lower()}_trend": (hc/ema-1).to_numpy()}).dropna().sort_values("available")
        if right.empty: raise ValueError(f"{tf}: no higher-timeframe trend history after warm-up")
        merged = pd.merge_asof(left, right, left_on="asof", right_on="available", direction="backward")
        f.loc[merged.row.to_numpy(), f"{tf.lower()}_trend"] = merged[f"{tf.lower()}_trend"].to_numpy()
    future = c.shift(-HORIZON)
    data = f.copy(); data["target"] = (future > c).astype(float).where(future.notna())
    data = data.replace([np.inf,-np.inf], np.nan).dropna().copy()
    data["target"] = data.target.astype(int)
    return data, f


def _path(model_dir):
    os.makedirs(model_dir, exist_ok=True)
    return os.path.join(model_dir, MODEL_FILENAME)


def train_lstm(frames, model_dir="models", epochs=10, progress=None):
    data, _ = _features(frames)
    if len(data) < 500: raise ValueError(f"Only {len(data)} clean labelled samples; at least 500 required")
    cut = int(len(data)*0.8); train = data.iloc[:cut-HORIZON]; test = data.iloc[cut:]
    if len(test) < 60 or train.target.nunique() < 2 or test.target.nunique() < 2:
        raise ValueError("Chronological holdout lacks sufficient class coverage; collect more broker history")
    cols = [c for c in data.columns if c != "target"]
    params = dict(n_estimators=350, max_depth=7, min_samples_leaf=8, min_samples_split=16, class_weight="balanced_subsample", random_state=42, n_jobs=-1)
    validation_model = RandomForestClassifier(**params).fit(train[cols], train.target)
    pred = validation_model.predict(test[cols]); probs = validation_model.predict_proba(test[cols]); classes = list(validation_model.classes_)
    if 1 not in classes: raise ValueError("Validation model lacks the upward class")
    up = probs[:, classes.index(1)]
    metrics = {"validation_accuracy":float(accuracy_score(test.target,pred)), "balanced_accuracy":float(balanced_accuracy_score(test.target,pred)), "brier_score":float(brier_score_loss(test.target,up)), "samples":int(len(data)), "training_samples":int(len(train)), "validation_samples":int(len(test)), "device":"CPU / scikit-learn", "trained_at_utc":datetime.now(timezone.utc).isoformat(), "model_type":"RandomForest sequence-feature classifier"}
    final_model = RandomForestClassifier(**params).fit(data[cols], data.target)
    artifact = {"model":final_model,"features":cols,"metrics":metrics,"model_version":"2.1","timeframes":TIMEFRAMES}
    path = _path(model_dir); temp = None
    try:
        with tempfile.NamedTemporaryFile(dir=model_dir, suffix=".joblib", delete=False) as fp: temp = fp.name
        dump(artifact,temp); os.replace(temp,path)
    finally:
        if temp and os.path.exists(temp): os.remove(temp)
    if progress: progress(int(epochs),int(epochs),0.0,0.0)
    return {**metrics,"model_path":path,"status":"TRAINED"}


def predict_lstm(frames, model_dir="models"):
    path = _path(model_dir)
    if not os.path.exists(path): raise FileNotFoundError("No trained local model exists. Train the model first.")
    saved = load(path); _, raw = _features(frames)
    latest = raw.iloc[[-1]].replace([np.inf,-np.inf],np.nan)
    cols = saved["features"]
    missing = [c for c in cols if c not in latest.columns or latest[c].isna().any()]
    if missing: raise ValueError(f"Latest completed candle has incomplete model features: {missing}")
    model = saved["model"]; p = model.predict_proba(latest[cols])[0]; classes = list(model.classes_)
    up = float(p[classes.index(1)]) if 1 in classes else 0.0; down = float(p[classes.index(0)]) if 0 in classes else 0.0
    return {"status":"OK","forecast":"UP BIAS" if up>down else "DOWN BIAS","up_score":up*100,"down_score":down*100,"confidence":max(up,down)*100,"model_path":path,**saved.get("metrics",{}),"note":"Classifier scores are not calibrated real-world probabilities and do not guarantee future performance."}


def get_model_status(model_dir="models"):
    path = _path(model_dir)
    if not os.path.exists(path): return {"trained":False,"status":"NOT TRAINED","model_path":path}
    try:
        x = load(path)
        return {"trained":True,"status":"READY","model_path":path,"metrics":x.get("metrics",{})}
    except Exception as exc: return {"trained":False,"status":"INVALID","error":str(exc),"model_path":path}
