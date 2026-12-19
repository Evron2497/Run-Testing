"""Screenshot ingestion and conservative chart/MT5 decision fusion.

Optional local vision backend: Ollama with a vision model (e.g. qwen2.5vl:7b).
Without a vision model the module performs image validation/OCR and relies on
MT5 candle analysis; it does not pretend OCR is full chart understanding.
"""
from __future__ import annotations
import base64, io, json, os, re
from typing import Any
import requests
from PIL import Image, ImageOps


def _ollama_vision(image_bytes: bytes, source: str, symbol: str, timeframe: str) -> dict | None:
    host = os.getenv("OLLAMA_HOST", "http://127.0.0.1:11434").rstrip("/")
    model = os.getenv("OLLAMA_VISION_MODEL", "qwen2.5vl:7b")
    prompt = f"""You are a cautious chart-reading assistant. Inspect this {source} screenshot.
Requested instrument: {symbol}. Requested timeframe: {timeframe}.
Return ONLY JSON with keys: detected_symbol, detected_timeframe, visible_price_labels (array of strings),
visual_bias (BULLISH|BEARISH|NEUTRAL|UNKNOWN), visible_structure (short string),
possible_liquidity_sweep (BUY_SIDE|SELL_SIDE|NONE|UNCLEAR), possible_fvg (BULLISH|BEARISH|NONE|UNCLEAR),
visible_support (number or null), visible_resistance (number or null), limitations (array of strings).
Do not invent exact candle OHLC values, indicators, levels or trade instructions. If unclear use UNKNOWN/UNCLEAR/null."""
    payload = {"model": model, "prompt": prompt, "images": [base64.b64encode(image_bytes).decode("ascii")], "stream": False, "format": "json", "options": {"temperature": 0}}
    try:
        response = requests.post(f"{host}/api/generate", json=payload, timeout=90)
        response.raise_for_status()
        body = response.json()
        raw = body.get("response", "")
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, dict) else None
    except Exception:
        return None


def _ocr_text(image: Image.Image) -> tuple[str, str]:
    try:
        import pytesseract
        text = pytesseract.image_to_string(ImageOps.grayscale(image), config="--psm 11")
        return text.strip(), "Tesseract OCR"
    except Exception:
        return "", "OCR unavailable (install pytesseract and the Tesseract application)"


def inspect_chart_image(image_bytes: bytes, source: str, requested_symbol: str, requested_timeframe: str) -> dict:
    if not image_bytes:
        raise ValueError("No screenshot data was supplied.")
    try:
        image = Image.open(io.BytesIO(image_bytes)).convert("RGB")
        image.verify()
        image = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    except Exception as exc:
        raise ValueError(f"The uploaded file is not a readable chart image: {exc}") from exc
    if image.width < 500 or image.height < 300:
        raise ValueError("Screenshot is too small. Upload a chart at least 500 × 300 pixels.")
    if image.width * image.height > 25_000_000:
        raise ValueError("Screenshot is too large. Resize it to 25 megapixels or less.")
    ocr, ocr_engine = _ocr_text(image)
    vision = _ollama_vision(image_bytes, source, requested_symbol, requested_timeframe)
    # A lightweight OCR heuristic; do not silently override user-selected values.
    found_tf = None
    candidates = re.findall(r"(?<![A-Z0-9])(M1|M5|M15|M30|H1|H4|D1|W1)(?![A-Z0-9])", ocr.upper())
    if candidates:
        found_tf = candidates[0]
    found_symbol = None
    symbol_match = re.search(r"\b(XAUUSD\w*|GOLD)\b", ocr.upper())
    if symbol_match:
        found_symbol = symbol_match.group(1)
    return {
        "source": source,
        "requested_symbol": requested_symbol,
        "requested_timeframe": requested_timeframe,
        "image_width": image.width,
        "image_height": image.height,
        "ocr_text": ocr[:5000],
        "ocr_engine": ocr_engine,
        "ocr_detected_symbol": found_symbol,
        "ocr_detected_timeframe": found_tf,
        "vision": vision,
        "vision_available": vision is not None,
        "limitations": [
            "A screenshot is a raster image, not the underlying OHLC market feed.",
            "OCR can misread price labels and timeframe text.",
            "A static screenshot cannot reveal current spread, execution price or subsequent price movement.",
        ],
    }


def combine_chart_and_market_analysis(image_result: dict, market_result: dict | None, model_result: dict | None = None) -> dict:
    if market_result is None:
        return {
            "signal": "WAIT", "entry": None, "sl": None, "tp": None,
            "confluence": 0, "reasons": ["No MT5 candle verification was supplied. A screenshot alone is insufficient for executable trade levels."],
            "buy_points": 0, "sell_points": 0, "market_bias": "UNVERIFIED",
        }
    from market_analysis import decide_trade
    vision = image_result.get("vision") or {}
    visual_bias = str(vision.get("visual_bias", "UNKNOWN")).upper()
    smc_direction = "BUY" if visual_bias == "BULLISH" else "SELL" if visual_bias == "BEARISH" else "NEUTRAL"
    decision = decide_trade(market_result, model_result, smc_direction=smc_direction)
    reasons = list(decision.get("reasons", []))
    mtf_bias = market_result.get("bias", "NEUTRAL")
    # If a local vision model and MT5 disagree, force WAIT rather than averaging conflict away.
    if visual_bias in ("BULLISH", "BEARISH"):
        if (visual_bias == "BULLISH" and mtf_bias == "BEARISH") or (visual_bias == "BEARISH" and mtf_bias == "BULLISH"):
            decision["signal"] = "WAIT"
            decision["sl"] = 0.0; decision["tp"] = 0.0
            reasons.append("Screenshot visual bias conflicts with the MT5 multi-timeframe bias; final decision downgraded to WAIT.")
        else:
            reasons.append(f"Local vision model visual bias: {visual_bias}. Treat as secondary evidence, not price-feed data.")
    else:
        reasons.append("No dependable directional reading was extracted from the screenshot; decision relies on verified MT5 candles.")
    if image_result.get("ocr_detected_symbol") and image_result["ocr_detected_symbol"] not in (image_result["requested_symbol"].upper(), "GOLD"):
        decision["signal"] = "WAIT"; decision["sl"] = 0.0; decision["tp"] = 0.0
        reasons.append("OCR symbol differs from the requested MT5 symbol; verify the instrument before acting.")
    if image_result.get("requested_timeframe") != "Auto-detect" and image_result.get("ocr_detected_timeframe"):
        if image_result["ocr_detected_timeframe"] != image_result["requested_timeframe"]:
            decision["signal"] = "WAIT"; decision["sl"] = 0.0; decision["tp"] = 0.0
            reasons.append("Screenshot timeframe label conflicts with the selected timeframe; verify the chart settings.")
    decision["reasons"] = reasons
    decision["market_bias"] = mtf_bias
    decision["visual_bias"] = visual_bias
    decision["mt5_verified"] = True
    return decision


def render_screenshot_analysis(payload: dict) -> None:
    import streamlit as st
    image = payload["image"]; result = payload["combined"]
    signal = result.get("signal", "WAIT")
    color = "#10B981" if signal == "BUY" else "#EF4444" if signal == "SELL" else "#D4AF37"
    st.markdown(f"<div class='matrix-card' style='border-left:5px solid {color};'><div style='color:#94A3B8;font-size:.75rem;'>SCREENSHOT ANALYSIS · {payload['symbol']} · {payload['source']}</div><div style='font-size:2rem;font-weight:800;color:{color};'>{signal}</div><div style='color:#E2E8F0;'>Confluence: {result.get('confluence',0):.1f}/100 · MT5 bias: {result.get('market_bias','UNVERIFIED')}</div></div>", unsafe_allow_html=True)
    c1,c2,c3 = st.columns(3)
    c1.metric("Entry reference", f"{result['entry']:.2f}" if result.get("entry") is not None and signal != "WAIT" else "Not issued")
    c2.metric("Stop loss", f"{result['sl']:.2f}" if result.get("sl") and signal != "WAIT" else "Not issued")
    c3.metric("Target", f"{result['tp']:.2f}" if result.get("tp") and signal != "WAIT" else "Not issued")
    st.markdown("#### Screenshot recognition")
    st.write(f"Image size: {image['image_width']} × {image['image_height']} · OCR: {image['ocr_engine']} · Local vision model: {'available' if image['vision_available'] else 'not available'}")
    st.write(f"OCR symbol: {image.get('ocr_detected_symbol') or 'not confidently detected'} · OCR timeframe: {image.get('ocr_detected_timeframe') or 'not confidently detected'}")
    if image.get("vision"):
        v = image["vision"]
        st.write(f"Visual bias: {v.get('visual_bias','UNKNOWN')} · Structure: {v.get('visible_structure','not identified')}")
        st.write(f"Liquidity sweep: {v.get('possible_liquidity_sweep','UNCLEAR')} · FVG: {v.get('possible_fvg','UNCLEAR')}")
        if v.get("limitations"): st.caption("Vision limitations: " + "; ".join(map(str, v["limitations"])))
    if image.get("ocr_text"):
        with st.expander("View extracted screenshot text"):
            st.text(image["ocr_text"])
    st.markdown("#### Why this result was produced")
    for reason in result.get("reasons", []): st.write("• " + str(reason))
    st.caption("All levels are analytical references, not instructions or guarantees. Confirm current MT5 quote, spread, contract size, stop distance and risk before manually deciding whether to trade.")
