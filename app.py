import os
from datetime import datetime, timezone, timedelta
import numpy as np
import pandas as pd
import requests
import streamlit as st
import streamlit.components.v1 as components
import plotly.graph_objects as go
import MetaTrader5 as mt5

# =====================================================
# .\.venv\Scripts\python.exe -m streamlit run app.py
# 1. PREMIUM VISUAL COCKPIT LAYOUT DEFINITION
# =====================================================
st.set_page_config(page_title="ALGOSPHERE GOLD SYSTEM TERMINAL", page_icon="👑", layout="wide")

def read_app_secret(key, default=""):
    """Read Streamlit secrets when configured, otherwise fall back to environment variables."""
    try:
        return st.secrets.get(key, default)
    except Exception:
        return os.getenv(key, default)

st.markdown("""
     <style>
         @import url('https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght=300;400;500;600;700&family=Space+Grotesk:wght=300;400;500;600;700&display=swap');
        
         html, body, [data-testid="stAppViewContainer"] {
             background-color: #06080E !important;
             font-family: 'Space Grotesk', sans-serif !important;
             color: #E2E8F0 !important;
         }
        
         .main-title {
             font-family: 'Space Grotesk', sans-serif;
             font-weight: 700;
             font-size: 2.2rem;
             background: linear-gradient(135deg, #D4AF37 0%, #FFDF00 50%, #FF3E3E 100%);
             -webkit-background-clip: text;
             -webkit-text-fill-color: transparent;
             letter-spacing: -0.03em;
             margin-bottom: 5px;
         }
        
         .sub-title-bar {
             font-family: 'JetBrains Mono', monospace;
             font-size: 0.85rem;
             color: #8A9AAB;
             text-transform: uppercase;
             letter-spacing: 0.1em;
             margin-bottom: 25px;
         }

         [data-testid="stSidebar"] {
             background-color: #090D16 !important;
             border-right: 1px solid #1E293B !important;
         }
        
         .matrix-card {
             background: rgba(15, 23, 42, 0.65) !important;
             border: 1px solid rgba(212, 175, 55, 0.15) !important;
             border-radius: 12px !important;
             padding: 20px !important;
             box-shadow: 0 8px 32px 0 rgba(0, 0, 0, 0.5) !important;
             backdrop-filter: blur(8px) !important;
             margin-bottom: 15px;
         }
        
         .matrix-card.gold-bullish {
             border-left: 4px solid #10B981 !important;
             background: linear-gradient(135deg, rgba(15, 23, 42, 0.85) 0%, rgba(16, 185, 129, 0.1) 100%) !important;
             box-shadow: 0px 0px 25px rgba(16, 185, 129, 0.15) !important;
         }
         .matrix-card.gold-bearish {
             border-left: 4px solid #EF4444 !important;
             background: linear-gradient(135deg, rgba(15, 23, 42, 0.85) 0%, rgba(239, 68, 68, 0.1) 100%) !important;
             box-shadow: 0px 0px 25px rgba(239, 68, 68, 0.15) !important;
         }
         .matrix-card.gold-neutral {
             border-left: 4px solid #D4AF37 !important;
             background: linear-gradient(135deg, rgba(15, 23, 42, 0.85) 0%, rgba(212, 175, 55, 0.08) 100%) !important;
         }

         .metric-glow-box {
             background: rgba(13, 19, 33, 0.7);
             border: 1px solid rgba(212, 175, 55, 0.08);
             border-radius: 10px;
             padding: 15px;
             text-align: center;
         }
         .metric-glow-label {
             font-size: 0.75rem;
             text-transform: uppercase;
             color: #94A3B8;
             letter-spacing: 0.07em;
             margin-bottom: 5px;
         }
         .metric-glow-val {
             font-family: 'JetBrains Mono', monospace;
             font-size: 1.25rem;
             font-weight: 600;
             color: #FFFFFF;
         }

         .stButton>button {
             background: linear-gradient(135deg, #0F172A 0%, #1E1B4B 100%) !important;
             color: #D4AF37 !important;
             border: 1px solid rgba(212, 175, 55, 0.4) !important;
             border-radius: 8px !important;
             padding: 10px 24px !important;
             font-family: 'Space Grotesk', sans-serif !important;
             font-weight: 600 !important;
             transition: all 0.3s ease !important;
             width: 100% !important;
         }
         .stButton>button:hover {
             border-color: #FFDF00 !important;
             box-shadow: 0px 0px 20px rgba(212, 175, 55, 0.3) !important;
             color: #FFFFFF !important;
         }
     </style>
 """, unsafe_allow_html=True)

# =====================================================
# 2. REFRESH GUARDIAN & SECURITY AUTHENTICATION
# =====================================================
USERNAME = read_app_secret("USERNAME", "")
PASSWORD = read_app_secret("PASSWORD", "")

# Never allow blank/default credentials to authenticate an operator.
if not USERNAME or not PASSWORD:
    st.error("ALGOSPHERE login is not configured. Add non-empty USERNAME and PASSWORD values to .streamlit/secrets.toml or your environment, then restart the app.")
    st.stop()

if "logged_in" not in st.session_state:
    st.session_state.logged_in = False

if "shared_prediction" not in st.session_state:
     st.session_state.shared_prediction = {
         "signal": "NEUTRAL", "confidence": 0.0, "entry": 0.0, "tp": 0.0, "sl": 0.0,
         "structure": "INITIALIZING CORE SLOTS", "session": "UNKNOWN", "timestamp": "",
         "direction": "NEUTRAL", "checks": [], "calculated_lot": 0.1,
         "candle_time_remaining": "00:00", "liquidity_target": "NONE", "fvg_status": "NO ACTIVE FVG",
         "market_bias": "NEUTRAL", "smc_zone": "EQUILIBRIUM", "eq_liquidity": "NONE",
         "safescalp_status": "MONITORING", "reversion_state": "STABLE RANGE", "suleiman_sup": 0.0, "suleiman_res": 0.0,
         "fvg_top": 0.0, "fvg_bottom": 0.0, "fvg_type": "NONE"
     }

def render_login_form():
     st.markdown('<div style="max-width:450px; margin: 80px auto 0 auto;">', unsafe_allow_html=True)
     st.markdown('<h2 class="main-title" style="text-align:center;">ALGOSPHERE AUTH TERMINAL</h2>', unsafe_allow_html=True)
     st.markdown('<p class="sub-title-bar" style="text-align:center; margin-bottom:30px;">Quant Ecosystem Identity Validation</p>', unsafe_allow_html=True)
     with st.form("auth_form"):
         u = st.text_input("Access Identifier")
         p = st.text_input("Secure Passkey", type="password")
         if st.form_submit_button("Initialize Security Session"):
             if u == USERNAME and p == PASSWORD:
                 st.session_state.logged_in = True
                 st.rerun()
             else:
                 st.error("Invalid node verification parameter sequence.")
     st.markdown('</div>', unsafe_allow_html=True)

if not st.session_state.logged_in:
     render_login_form()
     st.stop()

if st.sidebar.button("🔒 Disconnect Terminal"):
     st.session_state.logged_in = False
     st.query_params.clear()
     st.rerun()

st.sidebar.markdown('<div style="padding: 2px 10px; background: rgba(212,175,55,0.1); border: 1px solid #D4AF37; border-radius:6px; color:#D4AF37; font-size:0.8rem; font-family:\'JetBrains Mono\'; text-align:center;">● QUAD-CORE QUANT INSTANTIATED</div>', unsafe_allow_html=True)
st.sidebar.markdown("---")

# =====================================================
# 3. TELEGRAM DATA BROADCAST DISPATCHER
# =====================================================
BOT_TOKEN = read_app_secret("BOT_TOKEN", "")
CHAT_IDS  = read_app_secret("CHAT_IDS", [])
if isinstance(CHAT_IDS, str):
    CHAT_IDS = [x.strip() for x in CHAT_IDS.split(",") if x.strip()]

def send_telegram(message: str):
     if not BOT_TOKEN or not CHAT_IDS: return False, "Telegram vectors unconfigured."
     url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
     errors = []
     for chat_id in CHAT_IDS:
         try:
             r = requests.post(url, data={"chat_id": chat_id, "text": message, "parse_mode": "HTML"}, timeout=10)
             if r.status_code != 200: errors.append(f"Chat {chat_id}: {r.text}")
         except Exception as e: errors.append(str(e))
     return (len(errors) == 0), "; ".join(errors)

# =====================================================
# 4. SIDEBAR ANALYTICS CONFIGURATIONS
# =====================================================
GOLD_SYMBOL = "XAUUSD"

st.sidebar.markdown("**⚡ Timeframe Engine Lockdown**")
selected_tf = st.sidebar.selectbox("Signal Timeframe Window", ["M15", "M5", "H1"], index=0)

st.sidebar.markdown("**📊 SMC Analytics Core (v3.33)**")
ict_lookback = st.sidebar.slider("Swing Structure Search Window", 10, 50, 25)
fvg_min_threshold = st.sidebar.slider("Auto FVG Noise Filter Gap Size ($)", 0.1, 2.0, 0.5, step=0.1)
eq_sensitivity = st.sidebar.slider("EQH / EQL Balance Sensitivity ($)", 0.05, 1.00, 0.25, step=0.05)
confluence_filter = st.sidebar.toggle("Filter Noise / False Internal Breaks", value=True)

st.sidebar.markdown("**⚡ SafeScalperPro Engine (v3.41)**")
n_bar_breakout = st.sidebar.slider("N-Bar Breakout Window Lookback", 5, 30, 14)
atr_buffer_val = st.sidebar.slider("ATR Breakout Validation Buffer", 0.1, 3.0, 0.5, step=0.1)
max_drawdown_limit = st.sidebar.slider("Max Drawdown Auto-Pause Protection (%)", 1.0, 20.0, 5.0, step=0.5)
daily_trade_cap = st.sidebar.slider("Daily Max Order Trade Counter Cap", 1, 20, 5)

st.sidebar.markdown("**⏰ Time Candle Suleiman & Levels (v4.0)**")
suleiman_levels_depth = st.sidebar.slider("Suleiman Bank Levels Depth Lookback", 50, 300, 150)
bank_flow_sensitivity = st.sidebar.slider("Bank Money Flow Volume Surge Threshold", 1.2, 3.0, 1.8, step=0.1)
timer_color = st.sidebar.color_picker("HUD Font Color Specifier", value="#FFDF00")
timer_font_size = st.sidebar.slider("HUD Font Point Scale", 12, 26, 16)

st.sidebar.markdown("**🎯 Mean Reversion Module (v7.2)**")
reversion_lookback = st.sidebar.slider("Mean Reversion Bollinger/Keltner Period", 10, 40, 20)
reversion_deviation = st.sidebar.slider("Volatility Band Reversion Multiplier", 1.5, 3.5, 2.0, step=0.1)
exit_logic_early = st.sidebar.toggle("Enable Early Exhaustion Exit (No Static TP)", value=True)

# Helper Mathematical Functions
def compute_rsi(series, periods=14):
    delta = series.diff()
    gain = (delta.where(delta > 0, 0)).rolling(window=periods).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(window=periods).mean()
    rs = gain / loss
    return 100 - (100 / (1 + rs))

def compute_atr(df, periods=14):
    high_low = df['High'] - df['Low']
    high_cp = np.abs(df['High'] - df['Close'].shift())
    low_cp = np.abs(df['Low'] - df['Close'].shift())
    df_tr = pd.concat([high_low, high_cp, low_cp], axis=1)
    true_range = df_tr.max(axis=1)
    return true_range.rolling(window=periods).mean()

# =====================================================
# 5. METATRADER 5 EXECUTION & FEEDS PIPELINES
# =====================================================
@st.cache_data(ttl=2)
def fetch_live_gold_dataframe(tf_str):
     if not mt5.initialize():
          st.error(f"MT5 Core Connection Failure: {mt5.last_error()}")
          return pd.DataFrame()
          
     tf_mapping = {"M5": mt5.TIMEFRAME_M5, "M15": mt5.TIMEFRAME_M15, "H1": mt5.TIMEFRAME_H1}
     runtime_tf = tf_mapping.get(tf_str, mt5.TIMEFRAME_M15)
          
     rates = mt5.copy_rates_from_pos(GOLD_SYMBOL, runtime_tf, 0, 600)
     if rates is None or len(rates) == 0:
          return pd.DataFrame()
          
     df = pd.DataFrame(rates)
     df['time'] = pd.to_datetime(df['time'], unit='s')
     df.rename(columns={"open": "Open", "high": "High", "low": "Low", "close": "Close", "real_volume": "Volume"}, inplace=True)
     return df

def fetch_real_mt5_deal_entries(history_days=3):
     if not mt5.initialize(): return []
     from_date = datetime.now() - timedelta(days=history_days)
     to_date = datetime.now()
     deals = mt5.history_deals_get(from_date, to_date, group=f"*{GOLD_SYMBOL}*")
     entry_records = []
     if deals is not None and len(deals) > 0:
          for deal in deals:
               if deal.entry == 0:
                    entry_records.append({
                        "time": pd.to_datetime(deal.time, unit='s'), "price": deal.price,
                        "type": "BUY" if deal.type == 0 else "SELL", "volume": deal.volume
                    })
     return entry_records

def get_live_terminal_metrics():
    if not mt5.initialize():
        return {"balance": 0.0, "equity": 0.0, "margin": 0.0, "drawdown": 0.0, "daily_trades": 0}
    info = mt5.account_info()
    if info is None:
        return {"balance": 0.0, "equity": 0.0, "margin": 0.0, "drawdown": 0.0, "daily_trades": 0}
    
    drawdown_pct = ((info.balance - info.equity) / info.balance) * 100.0 if info.balance > 0 else 0.0
    from_date = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    deals = mt5.history_deals_get(from_date, datetime.now(), group=f"*{GOLD_SYMBOL}*")
    daily_count = len([d for d in deals if d.entry == 0]) if deals else 0
    
    return {"balance": info.balance, "equity": info.equity, "margin": info.margin_free, "drawdown": drawdown_pct, "daily_trades": daily_count}

def execute_market_order(order_type, lot_size, sl_price=0.0):
    if not mt5.initialize():
        return False, "Failed to initialize MT5 execution subsystem."
    
    price = mt5.symbol_info_tick(GOLD_SYMBOL).ask if order_type == "BUY" else mt5.symbol_info_tick(GOLD_SYMBOL).bid
    type_dict = {"BUY": mt5.ORDER_TYPE_BUY, "SELL": mt5.ORDER_TYPE_SELL}
    
    request = {
        "action": mt5.TRADE_ACTION_DEAL,
        "symbol": GOLD_SYMBOL,
        "volume": float(lot_size),
        "type": type_dict[order_type],
        "price": price,
        "sl": float(sl_price) if sl_price > 0.0 else 0.0,
        "tp": 0.0,
        "deviation": 20,
        "magic": 20260617,
        "comment": "Algosphere Direct Entry",
        "type_time": mt5.ORDER_TIME_GTC,
        "type_filling": mt5.ORDER_FILLING_FOK,
    }
    
    result = mt5.order_send(request)
    if result.retcode != mt5.TRADE_RETCODE_DONE:
        return False, f"Execution Refused: {result.comment} (Code: {result.retcode})"
    return True, f"Successfully executed {order_type} market position ({lot_size} Lots)."

def close_active_position(ticket):
    if not mt5.initialize(): return False, "Subsystem Down"
    positions = mt5.positions_get(ticket=ticket)
    if not positions: return False, "Position not found."
    pos = positions[0]
    
    order_type = mt5.ORDER_TYPE_SELL if pos.type == mt5.ORDER_TYPE_BUY else mt5.ORDER_TYPE_BUY
    price = mt5.symbol_info_tick(GOLD_SYMBOL).bid if pos.type == mt5.ORDER_TYPE_BUY else mt5.symbol_info_tick(GOLD_SYMBOL).ask
    
    request = {
        "action": mt5.TRADE_ACTION_DEAL,
        "symbol": GOLD_SYMBOL,
        "volume": pos.volume,
        "type": order_type,
        "position": pos.ticket,
        "price": price,
        "deviation": 20,
        "magic": 20260617,
        "comment": "Algosphere Manual Close",
        "type_time": mt5.ORDER_TIME_GTC,
        "type_filling": mt5.ORDER_FILLING_FOK,
    }
    result = mt5.order_send(request)
    if result.retcode != mt5.TRADE_RETCODE_DONE:
        return False, f"Closure Failed: {result.comment}"
    return True, "Position liquidated."

# =====================================================
# 6. SULEIMAN TIMEFRAME COUNTDOWN ENGINE
# =====================================================
def get_suleiman_candle_countdown(tf_str):
    now = datetime.now(timezone.utc)
    interval_minutes = {"M5": 5, "M15": 15, "H1": 60}.get(tf_str, 15)
    elapsed_seconds = ((now.minute % interval_minutes) * 60) + now.second
    remaining_seconds = (interval_minutes * 60) - elapsed_seconds
    mins, secs = divmod(remaining_seconds, 60)
    return f"{int(mins):02d}:{int(secs):02d}"

# =====================================================
# 7. METRIC MATHEMATICS AND CONFLUENCE SYSTEM
# =====================================================
def process_quad_stack_matrix(df, lookback):
    account_metrics = get_live_terminal_metrics()
    
    if account_metrics["drawdown"] >= max_drawdown_limit:
        return {"bias": "NEUTRAL", "liquidity": "PAUSED", "fvg": "DD FAULT", "gate_score": 0, "checks": [], "data": {}, "zone": "PAUSED", "eq_liq": "DD ACTIVE", "safescalp": "PAUSED", "reversion": "HALTED"}
    if account_metrics["daily_trades"] >= daily_trade_cap:
        return {"bias": "NEUTRAL", "liquidity": "PAUSED", "fvg": "DAILY CAP", "gate_score": 0, "checks": [], "data": {}, "zone": "CAP MET", "eq_liq": "MAX TRADES", "safescalp": "PAUSED", "reversion": "HALTED"}

    if len(df) < 520:
        return {"bias": "NEUTRAL", "liquidity": "STABLE", "fvg": "SYNCHRONIZING", "gate_score": 0, "checks": [], "data": {}, "zone": "WARMING", "eq_liq": "NONE", "safescalp": "STABLE", "reversion": "WARMING"}
    
    close_series = df["Close"].astype(float)
    current_price = close_series.iloc[-1]
    
    fast_ema = close_series.ewm(span=150, adjust=False).mean()
    slow_ema = close_series.ewm(span=510, adjust=False).mean()
    atr_series = compute_atr(df, periods=14)
    rsi_series = compute_rsi(close_series, periods=14)
    
    curr_fast_ema = fast_ema.iloc[-1]
    curr_slow_ema = slow_ema.iloc[-1]
    curr_atr = atr_series.iloc[-1]
    curr_rsi = rsi_series.iloc[-1]
    
    ema_separation = abs(curr_fast_ema - curr_slow_ema)
    min_separation_requirement = curr_atr * 0.4
    
    n_bar_breakout = 14
    n_bar_slice = df.iloc[-(n_bar_breakout + 1):-1]
    n_bar_high = n_bar_slice["High"].max()
    n_bar_low = n_bar_slice["Low"].min()
    
    cond_ema_dir_buy = curr_fast_ema > curr_slow_ema
    cond_break_buy = current_price > (n_bar_high + (curr_atr * atr_buffer_val))
    cond_break_sell = current_price < (n_bar_low - (curr_atr * atr_buffer_val))
    cond_rsi_buy = 40 <= curr_rsi <= 65
    cond_rsi_sell = 35 <= curr_rsi <= 60

    rolling_mean = close_series.rolling(window=reversion_lookback).mean()
    rolling_std = close_series.rolling(window=reversion_lookback).std()
    upper_band = rolling_mean + (rolling_std * reversion_deviation)
    lower_band = rolling_mean - (rolling_std * reversion_deviation)
    
    curr_upper = upper_band.iloc[-1]
    curr_lower = lower_band.iloc[-1]
    
    reversion_buy_trigger = current_price <= curr_lower
    reversion_sell_trigger = current_price >= curr_upper
    
    reversion_state_str = "INSIDE RANGE (WAITING)"
    if reversion_buy_trigger: reversion_state_str = "🚨 EXTREME DEVIATION: OVERSOLD"
    if reversion_sell_trigger: reversion_state_str = "🚨 EXTREME DEVIATION: OVERBOUGHT"
    
    suleiman_slice = df.iloc[-int(suleiman_levels_depth):]
    avg_volume = suleiman_slice["Volume"].mean()
    current_volume = df["Volume"].iloc[-1]
    bank_money_flow_active = current_volume > (avg_volume * bank_flow_sensitivity)
    suleiman_resistance = float(suleiman_slice["High"].max())
    suleiman_support = float(suleiman_slice["Low"].min())
    
    suleiman_flow_status = "RETAIL LIQUIDITY"
    if bank_money_flow_active: suleiman_flow_status = "🚨 BANK ORDER FLOW SURGE"

    structural_slice = df.iloc[-(lookback + 3): -3]
    swing_high = float(structural_slice["High"].max())
    swing_low = float(structural_slice["Low"].min())
    trading_range = swing_high - swing_low
    equilibrium = swing_low + (trading_range * 0.5)
    
    is_discount = current_price < equilibrium
    is_premium = current_price > equilibrium
    market_zone = "DISCOUNT ZONE" if is_discount else "PREMIUM ZONE"

    fvg_status_str = "NO ACTIVE FVG"
    fvg_top, fvg_bottom, fvg_type = 0.0, 0.0, "NONE"
    
    for i in range(len(df) - 2, len(df) - 20, -1):
        c1_high = float(df["High"].iloc[i-2])
        c1_low = float(df["Low"].iloc[i-2])
        c3_high = float(df["High"].iloc[i])
        c3_low = float(df["Low"].iloc[i])
        
        if c3_low > c1_high and (c3_low - c1_high) >= fvg_min_threshold:
            if df["Low"].iloc[i+1:].min() > c1_high:  
                fvg_status_str = f"🟢 UNMITIGATED BULLISH FVG (${round(c3_low - c1_high, 2)})"
                fvg_top, fvg_bottom, fvg_type = c3_low, c1_high, "BULLISH"
                break
        elif c1_low > c3_high and (c1_low - c3_high) >= fvg_min_threshold:
            if df["High"].iloc[i+1:].max() < c1_low:  
                fvg_status_str = f"🔴 UNMITIGATED BEARISH FVG (${round(c1_low - c3_high, 2)})"
                fvg_top, fvg_bottom, fvg_type = c1_low, c3_high, "BEARISH"
                break

    # Resolved Ternary Assignment Syntax Bug
    if cond_ema_dir_buy:
         cond_fvg_alignment = (fvg_type == "BULLISH" and current_price > fvg_bottom)
    else:
         cond_fvg_alignment = (fvg_type == "BEARISH" and current_price < fvg_top)

    checks_matrix = [
        {"label": "1. SafeScalper Trend Filter Alignment", "passed": cond_ema_dir_buy if cond_ema_dir_buy else (not cond_ema_dir_buy)},
        {"label": "2. Volatility Channel Breakout Safe Line", "passed": cond_break_buy if cond_ema_dir_buy else cond_break_sell},
        {"label": "3. RSI Momentum Core Invariance", "passed": cond_rsi_buy if cond_ema_dir_buy else cond_rsi_sell},
        {"label": "4. SMC Spatial Discount/Premium Boundary", "passed": is_discount if cond_ema_dir_buy else is_premium},
        {"label": "5. Bridzik Boundary Mean Reversion Trigger", "passed": reversion_buy_trigger if cond_ema_dir_buy else reversion_sell_trigger},
        {"label": "6. ICT Imbalance Invariance Vector (FVG)", "passed": cond_fvg_alignment}
    ]
    
    score = sum(1 for c in checks_matrix if c["passed"])
    bias = "BULLISH" if (score >= 4 and cond_ema_dir_buy) else ("BEARISH" if (score >= 4 and not cond_ema_dir_buy) else "NEUTRAL")
        
    return {
        "bias": bias, "liquidity": "QUAD FLOW PROCESSING", "fvg": fvg_status_str, "gate_score": score, 
        "checks": checks_matrix, "zone": market_zone, "eq_liq": suleiman_flow_status, "safescalp": "RUNNING CONSERVATIVE",
        "reversion": reversion_state_str,
        "data": {
            "swing_high": swing_high, "swing_low": swing_low, "equilibrium": equilibrium, 
            "suleiman_sup": suleiman_support, "suleiman_res": suleiman_resistance, 
            "upper_band": curr_upper, "lower_band": curr_lower, "fvg_top": fvg_top, "fvg_bottom": fvg_bottom, "fvg_type": fvg_type
        }
    }

# =====================================================
# 8. CENTRAL QUANT DATA ROUTER
# =====================================================
def run_gold_ict_pipeline(df):
     if df is None or df.empty or len(df) < 520: return st.session_state.shared_prediction

     price = float(df["Close"].iloc[-1])
     quad_matrix = process_quad_stack_matrix(df, ict_lookback)
     countdown_timer = get_suleiman_candle_countdown(selected_tf)
     
     swing_high = quad_matrix["data"].get("swing_high", price + 5.0)
     swing_low = quad_matrix["data"].get("swing_low", price - 5.0)
     suleiman_sup = quad_matrix["data"].get("suleiman_sup", price - 10.0)
     suleiman_res = quad_matrix["data"].get("suleiman_res", price + 10.0)
     
     if quad_matrix["bias"] == "BULLISH":
          sl = price - (compute_atr(df).iloc[-1] * 3.0)
          tp = 0.0 
          signal_str = "BUY"
     elif quad_matrix["bias"] == "BEARISH":
          sl = price + (compute_atr(df).iloc[-1] * 3.0)
          tp = 0.0
          signal_str = "SELL"
     else:
          sl, tp, signal_str = price - 2.0, price + 4.0, "NEUTRAL"

     return {
          "signal": signal_str, "confidence": round((quad_matrix["gate_score"] / 6) * 100, 1),
          "entry": round(price, 2), "tp": round(tp, 2), "sl": round(sl, 2),
          "structure": "BRIDZIK VERIFIED" if quad_matrix["bias"] != "NEUTRAL" else "ACCUMULATION SCAN",
          "session": quad_matrix["liquidity"], "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
          "direction": quad_matrix["bias"], "checks": quad_matrix["checks"], "calculated_lot": 0.10,
          "candle_time_remaining": countdown_timer, "liquidity_target": f"HIGH: ${swing_high} | LOW: ${swing_low}",
          "fvg_status": quad_matrix["fvg"], "market_bias": quad_matrix["bias"], "smc_zone": quad_matrix["zone"],
          "eq_liquidity": quad_matrix["eq_liq"], "safescalp_status": quad_matrix["safescalp"], "reversion_state": quad_matrix["reversion"],
          "suleiman_sup": suleiman_sup, "suleiman_res": suleiman_res,
          "upper_band": quad_matrix["data"].get("upper_band", price), "lower_band": quad_matrix["data"].get("lower_band", price),
          "fvg_top": quad_matrix["data"].get("fvg_top", 0.0), "fvg_bottom": quad_matrix["data"].get("fvg_bottom", 0.0), "fvg_type": quad_matrix["data"].get("fvg_type", "NONE")
     }

# =====================================================
# 9. REFRESH CONTROL GRAPHICS FRAGMENTS
# =====================================================
@st.fragment(run_every=1)
def render_gold_dashboard_layer(tf):
     market_df = fetch_live_gold_dataframe(tf)
     if market_df.empty or len(market_df) < 520:
          st.warning("Compiling streaming order flow feeds...")
          return

     res = run_gold_ict_pipeline(market_df)
     st.session_state.shared_prediction = res

     card_class = "gold-bullish" if res["signal"] == "BUY" else ("gold-bearish" if res["signal"] == "SELL" else "gold-neutral")

     st.markdown(f"""
     <div class="matrix-card {card_class}">
         <span style="font-family:'JetBrains Mono'; font-size:0.75rem; color:#8A9AAB;">[SMC × SAFESCALPER PRO × SULEIMAN COCKPIT × BRIDZIK REVERSION V7.2 × ICT FVG Core]</span>
         <h2 style="margin:4px 0 0 0; font-weight:600; color:#FFFFFF;">QUAD CORE MATRIX LAYER ({tf}) — <span style="font-size: 2.1rem; letter-spacing: 2px;">{res['signal']}</span></h2>
     </div>
     """, unsafe_allow_html=True)

     m1, m2, m3, m4 = st.columns(4)
     with m1: st.markdown(f'<div class="metric-glow-box"><div class="metric-glow-label">Suleiman Time HUD</div><div class="metric-glow-val" style="color:{str(timer_color)}; font-size:{int(timer_font_size)}px;">⏳ {res["candle_time_remaining"]}</div></div>', unsafe_allow_html=True)
     with m2: st.markdown(f'<div class="metric-glow-box"><div class="metric-glow-label">SMC Location Quadrant</div><div class="metric-glow-val" style="font-size:0.95rem; color:#FFDF00;">{res["smc_zone"]}</div></div>', unsafe_allow_html=True)
     with m3: st.markdown(f'<div class="metric-glow-box"><div class="metric-glow-label">Bridzik Volatility Vector</div><div class="metric-glow-val" style="font-size:0.7rem; color:#38BDF8; padding:4px 0;">{res["reversion_state"]}</div></div>', unsafe_allow_html=True)
     with m4: st.markdown(f'<div class="metric-glow-box"><div class="metric-glow-label">ICT Fair Value Gap Status</div><div class="metric-glow-val" style="font-size:0.75rem; color:#E2E8F0; padding:2px 0;">{res["fvg_status"]}</div></div>', unsafe_allow_html=True)

     st.markdown("<br>", unsafe_allow_html=True)
     st.markdown("### 🧬 Quad-Stack Cross-System Multi-Layer Invariance Check")
     
     chk_cols = st.columns(len(res["checks"]) if res["checks"] else 1)
     for index, check in enumerate(res["checks"]):
          with chk_cols[index]:
               pill_box = "🟢 VALIDATED" if check["passed"] else "🔍 EVALUATING"
               st.markdown(f"**Layer Matrix {index+1}**\n\n<code>{pill_box}</code>\n\n<p style='font-size:0.72rem; color:#94A3B8; margin-top:4px;'>{check['label']}</p>", unsafe_allow_html=True)

     fig = go.Figure()
     fig.add_trace(go.Candlestick(x=market_df["time"].iloc[-120:], open=market_df["Open"].iloc[-120:], high=market_df["High"].iloc[-120:], low=market_df["Low"].iloc[-120:], close=market_df["Close"].iloc[-120:], name="XAUUSD Base"))
     
     fast_ema_plot = market_df["Close"].ewm(span=150, adjust=False).mean()
     slow_ema_plot = market_df["Close"].ewm(span=510, adjust=False).mean()
     fig.add_trace(go.Scatter(x=market_df["time"].iloc[-120:], y=fast_ema_plot.iloc[-120:], line=dict(color="#FF3E3E", width=1.5), name="Fast EMA (150)"))
     fig.add_trace(go.Scatter(x=market_df["time"].iloc[-120:], y=slow_ema_plot.iloc[-120:], line=dict(color="#1E1B4B", width=1.5), name="Slow EMA (510)"))

     fig.add_shape(type="line", x0=market_df["time"].iloc[-suleiman_levels_depth], y0=res["suleiman_res"], x1=market_df["time"].iloc[-1], y1=res["suleiman_res"], line=dict(color="#D4AF37", width=2, dash="dashdot"))
     fig.add_shape(type="line", x0=market_df["time"].iloc[-suleiman_levels_depth], y0=res["suleiman_sup"], x1=market_df["time"].iloc[-1], y1=res["suleiman_sup"], line=dict(color="#EF4444", width=2, dash="dashdot"))

     if res["fvg_type"] != "NONE" and res["fvg_top"] > 0 and res["fvg_bottom"] > 0:
         fig.add_shape(type="rect", x0=market_df["time"].iloc[-30], x1=market_df["time"].iloc[-1], y0=res["fvg_bottom"], y1=res["fvg_top"], fillcolor="rgba(16, 185, 129, 0.15)" if res["fvg_type"] == "BULLISH" else "rgba(239, 68, 68, 0.15)", line=dict(width=0))

     fig.update_layout(template="plotly_dark", height=380, xaxis_rangeslider_visible=False, uirevision="keep", paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)', margin=dict(l=10, r=10, t=10, b=10))
     st.plotly_chart(fig, use_container_width=True)

# =====================================================
# 10. GRID MATRIX COMPOSER LAYER
# =====================================================
st.markdown('<h1 class="main-title">ALGOSPHERE INTEGRATED CORE MATRIX TERMINAL</h1>', unsafe_allow_html=True)
st.markdown('<p class="sub-title-bar">SMC LIQUIDITY × BREAKOUT SCALPERS × BANK FLOW ARCHITECTURE × MEAN REVERSION MODULES × ICT PARADIGMS</p>', unsafe_allow_html=True)

layout_col_left, layout_col_right = st.columns([1.8, 1.2])

with layout_col_left:
     render_gold_dashboard_layer(selected_tf)
     st.markdown("---")
     st.markdown("### 📊 Live Order Flow Vector Stream via TradingView")
     
     html_widget = f"""
     <div id="tv_chart_container" style="border: 1px solid rgba(212,175,55,0.1); border-radius: 8px; overflow: hidden; width: 100%; height: 520px;"></div>
     <script type="text/javascript" src="https://s3.tradingview.com/tv.js"></script>
     <script type="text/javascript">
     new TradingView.widget({{
        "autosize": true,
        "symbol": "OANDA:XAUUSD",
        "interval": "15",
        "timezone": "Etc/UTC",
        "theme": "dark",
        "style": "1",
        "locale": "en",
        "toolbar_bg": "#0A0E17",
        "enable_publishing": false,
        "hide_side_toolbar": false,
        "allow_symbol_change": true,
        "details": true,
        "hotlist": true,
        "calendar": true,
        "studies": ["RSI@tv-basicstudies", "MASimple@tv-basicstudies"],
        "container_id": "tv_chart_container"
     }});
     </script>
     """
     components.html(html_widget, height=540, scrolling=False)

with layout_col_right:
     shared_res = st.session_state.shared_prediction
     current_direction = shared_res.get("direction", "NEUTRAL")
     confidence_score = shared_res.get("confidence", 0.0)
     
     # MT5 Account Balance HUD
     st.markdown("### 💳 Real-Time Balance")
     account_data = get_live_terminal_metrics()
     live_balance = account_data["balance"]
     live_equity = account_data["equity"]
     live_margin = account_data["margin"]
     live_dd = account_data["drawdown"]
     
     bal_c1, bal_c2, bal_c3 = st.columns(3)
     with bal_c1:
          st.markdown(f'<div class="metric-glow-box"><div class="metric-glow-label">Real Balance</div><div class="metric-glow-val" style="color:#10B981;">${live_balance:,.2f}</div></div>', unsafe_allow_html=True)
     with bal_c2:
          st.markdown(f'<div class="metric-glow-box"><div class="metric-glow-label">Net Equity</div><div class="metric-glow-val" style="color:#38BDF8;">${live_equity:,.2f}</div></div>', unsafe_allow_html=True)
     with bal_c3:
          dd_color = "#EF4444" if live_dd > 2.0 else "#94A3B8"
          st.markdown(f'<div class="metric-glow-box"><div class="metric-glow-label">Float Drawdown</div><div class="metric-glow-val" style="color:{dd_color};">{live_dd:.2f}%</div></div>', unsafe_allow_html=True)
     st.markdown("<div style='margin-bottom:15px;'></div>", unsafe_allow_html=True)

     final_ai_signal = st.session_state.get("algosphere_latest_decision", {}).get("signal", "")
     if final_ai_signal == "BUY":
          status_color, status_bg, action_title = "#10B981", "rgba(16, 185, 129, 0.15)", "🔥 AI CONSENSUS: BUY SETUP"
          action_desc = "The trained MT5 model and multi-timeframe technical analysis agree on a bullish setup. Review the AI Decision Desk before manual execution."
     elif final_ai_signal == "SELL":
          status_color, status_bg, action_title = "#EF4444", "rgba(239, 68, 68, 0.15)", "💥 AI CONSENSUS: SELL SETUP"
          action_desc = "The trained MT5 model and multi-timeframe technical analysis agree on a bearish setup. Review the AI Decision Desk before manual execution."
     elif final_ai_signal == "WAIT":
          status_color, status_bg, action_title = "#D4AF37", "rgba(212, 175, 55, 0.10)", "🛑 AI CONSENSUS: WAIT"
          action_desc = "The full AI decision engine has not found enough aligned evidence for a BUY or SELL setup."
     elif current_direction == "BULLISH" and confidence_score >= 65:
          status_color, status_bg, action_title = "#10B981", "rgba(16, 185, 129, 0.15)", "🔥 SCALP SIGNAL: BUY INSTANT"
          action_desc = "Existing confluence threshold exceeded. Check the AI Decision Desk for full multi-timeframe confirmation."
     elif current_direction == "BEARISH" and confidence_score >= 65:
          status_color, status_bg, action_title = "#EF4444", "rgba(239, 68, 68, 0.15)", "💥 SCALP SIGNAL: SELL INSTANT"
          action_desc = "Existing confluence threshold exceeded. Check the AI Decision Desk for full multi-timeframe confirmation."
     else:
          status_color, status_bg, action_title = "#94A3B8", "rgba(148, 163, 184, 0.1)", "🛑 NO SCALP ENTRY (HOLD)"
          action_desc = "Low-confluence market matrix footprint. Conserving active allocation."

     st.markdown(f"""
     <div style="background: {status_bg}; padding: 15px; border-radius: 12px; border: 1px solid {status_color}; text-align: center; margin-bottom: 20px;">
          <h2 style="color: {status_color}; font-family: 'Space Grotesk', sans-serif; font-weight: 700; margin: 0; font-size: 1.4rem;">{action_title}</h2>
          <p style="color: #E2E8F0; font-size: 0.85rem; margin: 5px 0 0 0;">{action_desc}</p>
     </div>
     """, unsafe_allow_html=True)
     
     # ORDER EXECUTION DIRECT BOARD
     st.markdown("### 🎛️ Direct Execution Terminal Node")
     with st.container(border=True):
          risk_percent = st.slider("Scalp Max Risk Allowance (%)", 0.25, 5.0, 1.0, step=0.25)
          entry_p, sl_p = shared_res.get('entry', 0.0), shared_res.get('sl', 0.0)
          price_distance = abs(entry_p - sl_p)
          
          calculated_lots = max(0.01, round((live_balance * (risk_percent / 100.0)) / (price_distance * 100.0), 2)) if price_distance > 0 else 0.10
          manual_lot = st.number_input("Execution Size (Lots)", min_value=0.01, max_value=10.0, value=calculated_lots, step=0.01, key="exec_lot_top")
          
          use_auto_sl = st.toggle("Apply Automated Guard Stop Loss", value=True)
          runtime_sl = sl_p if use_auto_sl else 0.0
          
          exec_col1, exec_col2 = st.columns(2)
          with exec_col1:
               if st.button("🟢 BUY", use_container_width=True, key="buy_top"):
                    success, msg = execute_market_order("BUY", manual_lot, runtime_sl)
                    if success: st.success(msg)
                    else: st.error(msg)
          with exec_col2:
               if st.button("🔴 SELL", use_container_width=True, key="sell_top"):
                    success, msg = execute_market_order("SELL", manual_lot, runtime_sl)
                    if success: st.success(msg)
                    else: st.error(msg)

     # LIVE MONITOR RUNNING POSITIONS LEDGER
     st.markdown("### 📈 Live Active Positions Dashboard")
     with st.container(border=True):
          if mt5.initialize():
               positions = mt5.positions_get(symbol=GOLD_SYMBOL)
               if positions is not None and len(positions) > 0:
                    for pos in positions:
                         pos_type_str = "BUY" if pos.type == 0 else "SELL"
                         pos_color = "#10B981" if pos.profit >= 0 else "#EF4444"
                         
                         pos_col1, pos_col2, pos_col3 = st.columns([1.5, 1.2, 0.8])
                         with pos_col1:
                              st.markdown(f"""
                              <span style="color:{'#10B981' if pos_type_str=='BUY' else '#EF4444'}; font-weight:bold;">{pos_type_str}</span> 
                              <code>{pos.volume} Lots</code> @ <b>${pos.price_open:.2f}</b><br/>
                              <span style="font-size:0.75rem; color:#94A3B8;">Ticket: #{pos.ticket}</span>
                              """, unsafe_allow_html=True)
                         with pos_col2:
                              st.markdown(f"<div style='font-family:\"JetBrains Mono\"; font-size:1.05rem; font-weight:600; color:{pos_color}; text-align:right; padding-top:4px;'>${pos.profit:,.2f}</div>", unsafe_allow_html=True)
                         with pos_col3:
                              if st.button("❌ Close", key=f"close_top_{pos.ticket}"):
                                   success, msg = close_active_position(pos.ticket)
                                   if success: st.rerun()
                                   else: st.error(msg)
                         st.markdown("<hr style='margin:4px 0; border-color:rgba(255,255,255,0.05);'/>", unsafe_allow_html=True)
               else:
                    st.markdown("<p style='text-align:center; font-size:0.85rem; color:#64748B;'>No open tracking positions active on MT5 terminal node.</p>", unsafe_allow_html=True)
          else:
               st.error("Positions Subsystem Offline.")

     st.markdown("### 🎯 Scalp Target Matrix")
     with st.container(border=True):
          c1, c2 = st.columns(2)
          with c1: st.markdown(f'<div style="text-align:center;">Entry<br><b>${shared_res.get("entry", 0.0):.2f}</b></div>', unsafe_allow_html=True)
          with c2: st.markdown(f'<div style="text-align:center; color:#EF4444;">SL<br><b>${shared_res.get("sl", 0.0):.2f}</b></div>', unsafe_allow_html=True)

     st.markdown("### 📬 Broadcast Signal Vectors")
     with st.container(border=True):
          verify_payload_rules = st.checkbox("Validate parameters and clear payload vectors.")
          if st.button("🚀 BROADCAST SCALP TARGETS TO TELEGRAM NETWORK"):
               if not verify_payload_rules: st.warning("Transmission Aborted: Check validation protocol.")
               else:
                    payload_text = f"⚡ <b>ALGOSPHERE ALERT</b>\nAction: {action_title}\nEntry: ${entry_p:.2f}\nSL: ${sl_p:.2f}"
                    success, err_msg = send_telegram(payload_text)
                    if success: st.success("Send successfully.")
                    else: st.error(f"Error: {err_msg}")

     # =====================================================
     # OPERATIONAL COCKPIT (BELOW TELEGRAM BROADCAST)
     # =====================================================
     st.markdown("---")
     st.markdown("## 🕹️Trading Dashboard")
     
     # Sub-section 1: Instant Buy/Sell Entry Engine
     st.markdown("### ⚡ Instant Market Order")
     with st.container(border=True):
          manual_dash_lot = st.number_input("Order Sizing (Lots)", min_value=0.01, max_value=50.0, value=0.01, step=0.01, key="dash_manual_lot")
          
          dash_btn_col1, dash_btn_col2 = st.columns(2)
          with dash_btn_col1:
               if st.button("🟢 BUY", use_container_width=True, key="dash_buy_btn"):
                    success, msg = execute_market_order("BUY", manual_dash_lot, 0.0)
                    if success: st.success(msg)
                    else: st.error(msg)
          with dash_btn_col2:
               if st.button("🔴 SELL", use_container_width=True, key="dash_sell_btn"):
                    success, msg = execute_market_order("SELL", manual_dash_lot, 0.0)
                    if success: st.success(msg)
                    else: st.error(msg)
                    
     # Sub-section 2: Real-time Operating Results & Capital Metrics
     st.markdown("### 📊 Active Account")
     with st.container(border=True):
          dash_account = get_live_terminal_metrics()
          dc1, dc2 = st.columns(2)
          with dc1:
               st.markdown(f"**Live Net Balance:**<br/><span style='font-size:1.3rem; color:#10B981; font-family:\"JetBrains Mono\"; font-weight:bold;'>${dash_account['balance']:,.2f}</span>", unsafe_allow_html=True)
          with dc2:
               st.markdown(f"**Current Equity:**<br/><span style='font-size:1.3rem; color:#38BDF8; font-family:\"JetBrains Mono\"; font-weight:bold;'>${dash_account['equity']:,.2f}</span>", unsafe_allow_html=True)
               
     # Sub-section 3: Position Guard & Running Trade Kill-Switch
     st.markdown("### 🛡️ Running Positions Stop")
     with st.container(border=True):
          if mt5.initialize():
               dash_positions = mt5.positions_get(symbol=GOLD_SYMBOL)
               if dash_positions is not None and len(dash_positions) > 0:
                    st.markdown("<p style='font-size:0.8rem; color:#94A3B8; margin-bottom:10px;'>Select '❌ Terminate Trade' to instantly liquidate running liabilities.</p>", unsafe_allow_html=True)
                    for pos in dash_positions:
                         t_type = "BUY" if pos.type == 0 else "SELL"
                         t_color = "#10B981" if pos.profit >= 0 else "#EF4444"
                         
                         row_c1, row_c2, row_c3 = st.columns([1.4, 1.0, 1.2])
                         with row_c1:
                              st.markdown(f"""
                              <b style='color:{t_color};'>{t_type}</b> | {pos.volume} Lots<br/>
                              <span style='font-size:0.75rem; color:#64748B;'>In: ${pos.price_open:.2f} (# {pos.ticket})</span>
                              """, unsafe_allow_html=True)
                         with row_c2:
                              st.markdown(f"<div style='font-family:\"JetBrains Mono\"; font-weight:600; color:{t_color}; margin-top:6px;'>${pos.profit:,.2f}</div>", unsafe_allow_html=True)
                         with row_c3:
                              if st.button("❌ Terminate Trade", key=f"dash_kill_{pos.ticket}", use_container_width=True):
                                   success, msg = close_active_position(pos.ticket)
                                   if success: st.rerun()
                                   else: st.error(msg)
                         st.markdown("<hr style='margin:6px 0; border-color:rgba(255,255,255,0.05);'/>", unsafe_allow_html=True)
               else:
                    st.markdown("<p style='text-align:center; font-size:0.85rem; color:#64748B; padding:15px 0;'>No floating risk detected. All trading positions are currently flat.</p>", unsafe_allow_html=True)
          else:
               st.error("Positions Terminal Node Offline.")


# =====================================================
# 11. ADD-ON: LIVE FOREX / GOLD NEWS + M5 MACHINE-LEARNING SCANNER
# Existing dashboard, execution, Telegram, risk and SMC features are retained.
# This add-on produces research forecasts only; it never places orders.
# =====================================================
import xml.etree.ElementTree as ET
from urllib.parse import quote_plus

try:
    from sklearn.ensemble import RandomForestClassifier
    from sklearn.metrics import accuracy_score
except ImportError:
    RandomForestClassifier = None
    accuracy_score = None


@st.cache_data(ttl=600, show_spinner=False)
def fetch_gold_forex_news():
    """Fetch recent gold/USD headlines from Google News RSS; cache for 10 minutes."""
    queries = [
        'gold price OR XAUUSD OR bullion',
        'Federal Reserve OR US inflation OR NFP OR Treasury yields'
    ]
    items = []
    for query in queries:
        url = (
            "https://news.google.com/rss/search?q="
            + quote_plus(query + " when:2d")
            + "&hl=en-US&gl=US&ceid=US:en"
        )
        try:
            response = requests.get(
                url,
                headers={"User-Agent": "Mozilla/5.0 AlgosphereNews/1.0"},
                timeout=12
            )
            response.raise_for_status()
            root = ET.fromstring(response.content)
            for item in root.findall(".//item"):
                title = (item.findtext("title") or "").strip()
                link = (item.findtext("link") or "").strip()
                published = (item.findtext("pubDate") or "").strip()
                source_node = item.find("source")
                source = (source_node.text or "").strip() if source_node is not None else "News source"
                if title and link:
                    items.append({
                        "title": title, "link": link,
                        "published": published, "source": source
                    })
        except Exception:
            # Keep the rest of the dashboard working if a news provider is unavailable.
            continue

    unique, seen = [], set()
    for item in items:
        if item["link"] not in seen:
            seen.add(item["link"])
            unique.append(item)
    return unique[:25]


def classify_news_relevance(title):
    text = title.lower()
    high_terms = (
        "federal reserve", "fed rate", "interest rate", "fomc", "cpi",
        "inflation", "nonfarm", "non-farm", "payroll", "pce", "powell",
        "central bank", "jobs report"
    )
    gold_terms = ("gold", "xau", "bullion", "precious metal", "safe haven")
    if any(term in text for term in high_terms):
        return "HIGH MACRO RELEVANCE"
    if any(term in text for term in gold_terms):
        return "GOLD MARKET"
    return "USD / MACRO"


def build_m5_ml_features(raw):
    """Create causal features from completed M5 candles only."""
    x = raw.copy().reset_index(drop=True)
    close = x["Close"].astype(float)
    open_ = x["Open"].astype(float)
    high = x["High"].astype(float)
    low = x["Low"].astype(float)
    volume_col = "Volume" if "Volume" in x.columns else "tick_volume"
    volume = pd.to_numeric(x[volume_col], errors="coerce") if volume_col in x.columns else pd.Series(0.0, index=x.index)

    feat = pd.DataFrame(index=x.index)
    feat["ret_1"] = close.pct_change(1)
    feat["ret_3"] = close.pct_change(3)
    feat["ret_6"] = close.pct_change(6)
    feat["ret_12"] = close.pct_change(12)
    candle_range = (high - low).replace(0, np.nan)
    feat["body_ratio"] = (close - open_) / candle_range
    feat["upper_wick_ratio"] = (high - pd.concat([open_, close], axis=1).max(axis=1)) / candle_range
    feat["lower_wick_ratio"] = (pd.concat([open_, close], axis=1).min(axis=1) - low) / candle_range
    feat["range_pct"] = candle_range / close.replace(0, np.nan)
    feat["ema_8_gap"] = close / close.ewm(span=8, adjust=False).mean() - 1
    feat["ema_21_gap"] = close / close.ewm(span=21, adjust=False).mean() - 1
    feat["ema_50_gap"] = close / close.ewm(span=50, adjust=False).mean() - 1
    feat["rsi_14"] = compute_rsi(close, 14) / 100.0
    feat["atr_pct"] = compute_atr(x, 14) / close.replace(0, np.nan)
    feat["volatility_12"] = feat["ret_1"].rolling(12).std()
    vol_mean = volume.rolling(20).mean()
    feat["volume_ratio"] = volume / vol_mean.replace(0, np.nan)
    return feat.replace([np.inf, -np.inf], np.nan)


def scan_m5_with_ai(raw):
    """
    Random-forest research model: estimates whether the close after three
    completed M5 bars is above or below the latest completed candle.
    Uses chronological holdout evaluation to avoid random-shuffle leakage.
    """
    if RandomForestClassifier is None:
        return {"status": "MISSING_DEPENDENCY", "message": "Install scikit-learn from requirements.txt."}
    if raw is None or raw.empty or len(raw) < 320:
        return {"status": "INSUFFICIENT_DATA", "message": "At least 320 M5 candles are required."}

    # MT5 bar zero is normally still forming. Exclude it from model features.
    candles = raw.iloc[:-1].copy().reset_index(drop=True)
    features = build_m5_ml_features(candles)
    future_close = candles["Close"].shift(-3)
    labels = pd.Series(np.where(future_close.notna(), (future_close > candles["Close"]).astype(float), np.nan), index=candles.index)
    dataset = features.copy()
    dataset["target"] = labels
    dataset = dataset.dropna()
    if len(dataset) < 220 or dataset["target"].nunique() < 2:
        return {"status": "INSUFFICIENT_DATA", "message": "Not enough clean, varied M5 history to train reliably."}

    feature_cols = list(features.columns)
    split = int(len(dataset) * 0.80)
    train, test = dataset.iloc[:split], dataset.iloc[split:]
    if len(train) < 150 or len(test) < 30:
        return {"status": "INSUFFICIENT_DATA", "message": "Not enough history for a chronological validation split."}

    model = RandomForestClassifier(
        n_estimators=300,
        max_depth=5,
        min_samples_leaf=5,
        class_weight="balanced_subsample",
        random_state=42,
        n_jobs=-1
    )
    model.fit(train[feature_cols], train["target"])
    test_pred = model.predict(test[feature_cols])
    validation_accuracy = float(accuracy_score(test["target"], test_pred))

    # Refit on all labelled observations before scoring the latest completed candle.
    final_model = RandomForestClassifier(
        n_estimators=300,
        max_depth=5,
        min_samples_leaf=5,
        class_weight="balanced_subsample",
        random_state=42,
        n_jobs=-1
    )
    final_model.fit(dataset[feature_cols], dataset["target"])
    latest_features = features.iloc[[-1]]
    if latest_features.isna().any(axis=None):
        return {"status": "INSUFFICIENT_DATA", "message": "Latest M5 candle features are incomplete."}

    probabilities = final_model.predict_proba(latest_features[feature_cols])[0]
    class_prob = {int(c): float(p) for c, p in zip(final_model.classes_, probabilities)}
    up_prob = class_prob.get(1, 0.0)
    down_prob = class_prob.get(0, 0.0)
    confidence = max(up_prob, down_prob)

    # Conservative neutral threshold; probabilities are model scores, not true odds.
    if confidence < 0.56:
        forecast = "WAIT / UNCLEAR"
    else:
        forecast = "UP BIAS" if up_prob > down_prob else "DOWN BIAS"

    last_time = candles["time"].iloc[-1] if "time" in candles.columns else None
    last_price = float(candles["Close"].iloc[-1])
    return {
        "status": "OK",
        "forecast": forecast,
        "up_score": up_prob * 100,
        "down_score": down_prob * 100,
        "confidence": confidence * 100,
        "validation_accuracy": validation_accuracy * 100,
        "samples": int(len(dataset)),
        "last_candle_time": str(last_time),
        "last_close": last_price,
        "horizon": "3 M5 candles (about 15 minutes)",
        "note": "Experimental machine-learning estimate, not a guaranteed prediction or calibrated probability."
    }


# Render as an additional section below the existing dashboard. No existing feature is removed.
st.markdown("---")
st.markdown("## 🌍 Live Forex News & Gold Market Intelligence")
st.caption("New add-on • Existing Algosphere features remain above unchanged.")

news_col, ai_col = st.columns([1.1, 1.0])

with news_col:
    st.markdown("### 📰 Latest Gold / USD headlines")
    refresh_news = st.button("↻ Refresh news feed", key="refresh_gold_news")
    if refresh_news:
        fetch_gold_forex_news.clear()
    with st.spinner("Loading recent headlines..."):
        news_items = fetch_gold_forex_news()
    if news_items:
        for item in news_items[:15]:
            st.markdown(f"**[{item['title']}]({item['link']})**")
            st.caption(
                f"{item['source']} · {item['published']} · "
                f"{classify_news_relevance(item['title'])}"
            )
            st.markdown("<hr style='margin:8px 0;border-color:#1E293B;'>", unsafe_allow_html=True)
    else:
        st.warning("News feed is currently unavailable. Check internet access and try refreshing.")

    st.markdown("#### 🧠 Financial headline sentiment (optional FinBERT)")
    st.caption("Classifies headline wording as positive, negative or neutral. It does not determine the actual market reaction.")
    if st.button("Analyse headlines with FinBERT", key="analyse_news_finbert"):
        try:
            from news_intelligence import analyze_headlines
            with st.spinner("Loading FinBERT and analysing the latest headlines..."):
                st.session_state["finbert_news_results"] = analyze_headlines([x["title"] for x in news_items[:12]])
        except Exception as news_ai_error:
            st.error(f"FinBERT is not ready: {news_ai_error}. Install requirements-news-ai.txt and restart the app.")
    for news_analysis in st.session_state.get("finbert_news_results", []):
        st.markdown(f"**{news_analysis['event']} · {news_analysis['sentiment']}**")
        st.caption(f"{news_analysis['headline']} · positive {news_analysis['positive']:.0%} / negative {news_analysis['negative']:.0%} / neutral {news_analysis['neutral']:.0%}")

with ai_col:
    st.markdown("### 🤖 AI M5 Candle Scanner")
    st.caption("Reads completed XAUUSD M5 candles from the connected MT5 terminal.")
    if st.button("🔍 Run AI M5 scan", key="run_ai_m5_scan"):
        with st.spinner("Training and validating the M5 candle model..."):
            m5_frame = fetch_live_gold_dataframe("M5")
            st.session_state["gold_m5_ai_result"] = scan_m5_with_ai(m5_frame)
    ai_result = st.session_state.get("gold_m5_ai_result")
    if ai_result is None:
        st.info("Select **Run AI M5 scan** to analyse the latest completed M5 candles.")
    elif ai_result.get("status") != "OK":
        st.warning(ai_result.get("message", "AI scan could not complete."))
    else:
        forecast = ai_result["forecast"]
        forecast_color = "#10B981" if forecast == "UP BIAS" else "#EF4444" if forecast == "DOWN BIAS" else "#D4AF37"
        st.markdown(
            f"<div class='matrix-card' style='border-left:4px solid {forecast_color};'>"
            f"<div style='color:#94A3B8;font-size:.75rem;'>MODEL FORECAST · {ai_result['horizon']}</div>"
            f"<div style='font-size:1.55rem;font-weight:700;color:{forecast_color};'>{forecast}</div>"
            f"<div style='color:#E2E8F0;'>Up score: {ai_result['up_score']:.1f}% · "
            f"Down score: {ai_result['down_score']:.1f}%</div></div>",
            unsafe_allow_html=True
        )
        m1, m2, m3 = st.columns(3)
        m1.metric("Chronological holdout accuracy", f"{ai_result['validation_accuracy']:.1f}%")
        m2.metric("Training samples", f"{ai_result['samples']:,}")
        m3.metric("Last completed close", f"${ai_result['last_close']:.2f}")
        st.caption(f"Last candle: {ai_result['last_candle_time']}")
        st.warning(ai_result["note"])

# =====================================================
# 12. MULTI-TIMEFRAME DEEP-LEARNING + BUY/SELL DECISION DESK
# All training and live analysis use the user's locally running MT5 terminal.
# Manual execution only: this module never submits an order.
# =====================================================
try:
    from deep_learning_engine import train_lstm, predict_lstm, TIMEFRAMES
    from market_analysis import analyse_all_timeframes, decide_trade
    AI_MODEL_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "models")
    DEEP_ENGINE_AVAILABLE = True
    DEEP_ENGINE_IMPORT_ERROR = ""
except Exception as deep_import_error:
    DEEP_ENGINE_AVAILABLE = False
    DEEP_ENGINE_IMPORT_ERROR = str(deep_import_error)


def fetch_multitimeframe_history(symbol, bars_by_tf):
    """Fetch local broker history for completed-candle analysis and model training."""
    if not mt5.initialize():
        raise RuntimeError(f"MT5 local terminal connection failed: {mt5.last_error()}")
    if not mt5.symbol_select(symbol, True):
        matches = [x.name for x in (mt5.symbols_get() or []) if "XAU" in x.name.upper() or "GOLD" in x.name.upper()]
        raise RuntimeError(f"Could not select MT5 symbol '{symbol}'. Available Gold-like symbols: {', '.join(matches[:25]) or 'none found'}. Check Market Watch and the broker's symbol suffix.")
    mapping = {
        "D1": mt5.TIMEFRAME_D1, "H4": mt5.TIMEFRAME_H4,
        "H1": mt5.TIMEFRAME_H1, "M30": mt5.TIMEFRAME_M30,
        "M15": mt5.TIMEFRAME_M15, "M5": mt5.TIMEFRAME_M5
    }
    frames = {}
    for tf in TIMEFRAMES:
        requested = max(100, min(int(bars_by_tf[tf]), 100000))
        rates = mt5.copy_rates_from_pos(symbol, mapping[tf], 0, requested)
        if rates is None or len(rates) == 0:
            raise RuntimeError(
                f"No {tf} history returned for {symbol}. Requested {requested} bars; "
                f"MT5 error: {mt5.last_error()}. Check the exact broker symbol, "
                "Market Watch, Max bars in chart and downloaded broker history."
            )
        frame = pd.DataFrame(rates)
        frame["time"] = pd.to_datetime(frame["time"], unit="s", utc=True)
        frame.rename(columns={"open":"Open", "high":"High", "low":"Low", "close":"Close",
                              "tick_volume":"Volume"}, inplace=True)
        frames[tf] = frame.sort_values("time").reset_index(drop=True)
    # Verify that each higher timeframe reaches far enough back to warm up its
    # indicators before the first M5 observation. Do not silently train on stale data.
    tf_minutes_check={"D1":1440,"H4":240,"H1":60,"M30":30,"M15":15}
    m5_start=frames["M5"]["time"].iloc[0]
    for tf,minutes in tf_minutes_check.items():
        required_start=m5_start-pd.Timedelta(minutes=minutes*60)
        if frames[tf]["time"].iloc[0] > required_start:
            raise RuntimeError(
                f"MT5 returned insufficient {tf} history to cover the M5 training window and indicator warm-up. "
                f"Increase MT5 Max bars in chart or request more {tf} history, then retry."
            )
    return frames


def render_ai_decision(frames, model_result, technical_result, symbol):
    decision = decide_trade(technical_result, model_result, smc_direction=st.session_state.get("algosphere_smc_bias", "NEUTRAL"))
    st.session_state["algosphere_latest_decision"] = decision
    signal = decision["signal"]
    color = "#10B981" if signal == "BUY" else "#EF4444" if signal == "SELL" else "#D4AF37"
    title = "BUY SETUP DETECTED" if signal == "BUY" else "SELL SETUP DETECTED" if signal == "SELL" else "WAIT — NO TRADE"
    st.markdown(
        f"<div class='matrix-card' style='border-left:5px solid {color};'>"
        f"<div style='font-size:.78rem;color:#94A3B8;'>ALGOSPHERE FINAL CONSENSUS · {symbol} · MODEL + D1 TO M5 ANALYSIS</div>"
        f"<div style='font-size:2rem;font-weight:800;color:{color};'>{title}</div>"
        f"<div style='color:#E2E8F0;'>Confluence index: {decision['confluence']:.1f}/100 · ML up score: {model_result['up_score']:.1f}% · down score: {model_result['down_score']:.1f}%</div>"
        f"</div>", unsafe_allow_html=True
    )
    if signal == "WAIT":
        st.warning("The system is deliberately withholding a BUY/SELL instruction because the required model and timeframe confirmations are not aligned.")
    else:
        p1,p2,p3=st.columns(3)
        p1.metric("Indicative entry", f"{decision['entry']:.2f}")
        p2.metric("Suggested stop level", f"{decision['sl']:.2f}")
        p3.metric("Indicative target (2R)", f"{decision['tp']:.2f}")
        st.caption("Levels are analytical estimates from the last completed M5 close and ATR, not live executable quotes. Confirm spread, slippage, news and risk before any manual order.")
    st.markdown("#### Why the system reached this decision")
    for reason in decision["reasons"]:
        st.write("• " + reason)
    st.markdown("#### D1 → M5 timeframe confirmation matrix")
    table_rows=[]
    for tf in TIMEFRAMES:
        r=technical_result["rows"][tf]
        table_rows.append({"Timeframe":tf,"Bias":r["direction"],"Score":f"{r['score']:+d}/5",
                           "RSI":round(r["rsi"],1),"ADX":round(r["adx"],1),"ATR":round(r["atr"],2),
                           "Support":round(r["support"],2),"Resistance":round(r["resistance"],2)})
    st.dataframe(pd.DataFrame(table_rows),use_container_width=True,hide_index=True)
    m5=frames["M5"].iloc[:-1].copy().tail(180)
    m5["EMA20"]=m5["Close"].ewm(span=20,adjust=False).mean()
    m5["EMA50"]=m5["Close"].ewm(span=50,adjust=False).mean()
    fig=go.Figure()
    fig.add_trace(go.Candlestick(x=m5["time"],open=m5["Open"],high=m5["High"],low=m5["Low"],close=m5["Close"],name="XAUUSD M5"))
    fig.add_trace(go.Scatter(x=m5["time"],y=m5["EMA20"],name="EMA 20",line=dict(width=1.3)))
    fig.add_trace(go.Scatter(x=m5["time"],y=m5["EMA50"],name="EMA 50",line=dict(width=1.3)))
    fig.update_layout(template="plotly_dark",height=430,xaxis_rangeslider_visible=False,
                      paper_bgcolor="rgba(0,0,0,0)",plot_bgcolor="rgba(0,0,0,0)",margin=dict(l=10,r=10,t=25,b=10))
    st.plotly_chart(fig,use_container_width=True)
    st.markdown("#### Technical tools — latest completed M5 candle")
    m5row=technical_result["rows"]["M5"]
    q1,q2,q3,q4,q5=st.columns(5)
    q1.metric("RSI (14)",f"{m5row['rsi']:.1f}")
    q2.metric("MACD histogram",f"{m5row['macd_hist']:.3f}")
    q3.metric("ATR (14)",f"{m5row['atr']:.2f}")
    q4.metric("ADX (14)",f"{m5row['adx']:.1f}")
    q5.metric("Volume ratio",f"{m5row['volume_ratio']:.2f}×")
    st.caption(f"Model balanced accuracy: {model_result.get('balanced_accuracy',0):.1%} · Validation accuracy: {model_result.get('validation_accuracy',0):.1%} · Training samples: {model_result.get('samples',0):,} · Model device: {model_result.get('device','unknown')}")
    if model_result.get("balanced_accuracy",0)<0.55:
        st.error("Model validation is weak (<55% balanced accuracy). Treat the result as research only and retrain with more broker history; the system's BUY/SELL gate is intentionally conservative.")
    else:
        st.info("Historical validation does not guarantee future results. This system provides decision support only and does not open, close or modify trades automatically.")


st.markdown("---")
st.markdown("## 🧠 ALGOSPHERE AI DECISION DESK — TRAIN, ANALYSE, BUY / SELL")
st.caption("Local MetaTrader 5 data · Random Forest machine learning · D1 / H4 / H1 / M30 / M15 / M5 technical tools · manual trading only")
if not DEEP_ENGINE_AVAILABLE:
    st.error("The AI engine could not load: " + DEEP_ENGINE_IMPORT_ERROR)
    st.info("Keep deep_learning_engine.py and market_analysis.py beside app.py, then install requirements-deep-learning.txt.")
else:
    try:
        terminal_ok=bool(mt5.initialize())
        terminal_info=mt5.terminal_info() if terminal_ok else None
        account_info=mt5.account_info() if terminal_ok else None
        if terminal_ok and terminal_info:
            st.success(f"Local MT5 terminal connected · {getattr(account_info,'server','Broker server unavailable') if account_info else 'Account not logged in'}")
        else:
            st.error(f"Local MT5 terminal is not connected: {mt5.last_error()}")
    except Exception as mt5_status_error:
        st.warning(f"MT5 status unavailable: {mt5_status_error}")

    cfg1,cfg2,cfg3,cfg4=st.columns(4)
    with cfg1:
        ai_symbol=st.text_input("Broker Gold symbol",value=GOLD_SYMBOL,key="ai_local_symbol").strip()
    with cfg2:
        ai_m5_bars=st.selectbox("M5 training history",[5000,10000,20000,40000,60000],index=2,key="ai_m5_history")
    with cfg3:
        ai_other_bars=st.selectbox("Minimum higher-timeframe bars",[300,500,1000,2000,3000],index=2,key="ai_other_history")
    with cfg4:
        ai_epochs=st.slider("Training progress compatibility setting",3,30,12,key="ai_train_epochs")
    st.caption("Use the exact Gold symbol shown by your broker (for example XAUUSD, XAUUSDm or GOLD). MT5 must be open, logged in and have downloaded the selected history.")
    train_col,scan_col=st.columns(2)
    with train_col:
        train_clicked=st.button("🧠 TRAIN / UPDATE MODEL FROM LOCAL MT5",key="ai_train_local",use_container_width=True)
    with scan_col:
        scan_clicked=st.button("🔎 RUN FULL BUY / SELL ANALYSIS",key="ai_run_full_scan",use_container_width=True)

    if train_clicked or scan_clicked:
        if not ai_symbol:
            st.error("Enter the exact Gold symbol from your MT5 Market Watch.")
        else:
            progress=st.progress(0)
            progress_text=st.empty()
            try:
                tf_minutes={"D1":1440,"H4":240,"H1":60,"M30":30,"M15":15}
                bars={tf:max(ai_other_bars,int(np.ceil(ai_m5_bars*5/tf_minutes[tf]))+260) for tf in tf_minutes}
                bars["M5"]=ai_m5_bars
                st.caption("Requested history (bars): " + " · ".join(f"{tf} {bars[tf]:,}" for tf in TIMEFRAMES))
                with st.spinner("Reading historical candles from your local MT5 terminal..."):
                    local_frames=fetch_multitimeframe_history(ai_symbol,bars)
                st.success("MT5 history loaded · " + " | ".join(f"{tf}: {len(local_frames[tf]):,}" for tf in TIMEFRAMES))
                if train_clicked:
                    def update_progress(epoch,total,train_loss,val_loss):
                        progress.progress(min(epoch/total,1.0))
                        progress_text.write(f"Training epoch {epoch}/{total} · loss {train_loss:.4f} · validation loss {val_loss:.4f}")
                    with st.spinner("Training Random Forest on completed multi-timeframe candles and evaluating the chronological holdout..."):
                        trained=train_lstm(local_frames,model_dir=AI_MODEL_DIR,epochs=ai_epochs,progress=update_progress)
                    st.session_state["multitf_dl_result"]=trained
                    st.success(f"Training completed. Saved model locally: {trained['model_path']}")
                    model_result=predict_lstm(local_frames,model_dir=AI_MODEL_DIR)
                    # Keep the just-measured validation metrics with the live model scores.
                    model_result.update({k:trained[k] for k in ("validation_accuracy","balanced_accuracy","samples","trained_at_utc","device","model_path") if k in trained})
                else:
                    with st.spinner("Loading your saved local model and analysing all six timeframes..."):
                        model_result=predict_lstm(local_frames,model_dir=AI_MODEL_DIR)
                technical_result=analyse_all_timeframes(local_frames)
                st.session_state["algosphere_analysis_frames"]=local_frames
                st.session_state["algosphere_model_result"]=model_result
                st.session_state["algosphere_technical_result"]=technical_result
                smc_bias=st.session_state.get("shared_prediction",{}).get("direction","NEUTRAL")
                st.session_state["algosphere_smc_bias"]=smc_bias
                final_decision=decide_trade(technical_result,model_result,smc_direction=smc_bias)
                st.session_state["algosphere_latest_decision"]=final_decision
                progress.progress(1.0)
                progress_text.success("Analysis completed using the latest completed candles.")
                st.rerun()
            except FileNotFoundError as model_missing:
                st.warning(str(model_missing) + " Press TRAIN / UPDATE MODEL FROM LOCAL MT5 first.")
            except Exception as analysis_error:
                st.error(f"MT5 training / analysis failed: {analysis_error}")

    saved_frames=st.session_state.get("algosphere_analysis_frames")
    saved_model=st.session_state.get("algosphere_model_result")
    saved_technical=st.session_state.get("algosphere_technical_result")
    if saved_frames is not None and saved_model is not None and saved_technical is not None:
        render_ai_decision(saved_frames,saved_model,saved_technical,ai_symbol)
    else:
        st.info("First press TRAIN / UPDATE MODEL FROM LOCAL MT5. After training, press RUN FULL BUY / SELL ANALYSIS whenever you want a fresh signal. The model is saved in the local models folder and can be reused after restarting the app.")

    st.markdown("#### Additional analysis tools included")
    st.write("• EMA 20 / 50 / 200 trend structure across D1, H4, H1, M30, M15 and M5")
    st.write("• RSI 14, MACD histogram, ATR 14, ADX 14 and relative tick-volume checks")
    st.write("• 50-candle support and resistance levels on every timeframe")
    st.write("• Weighted multi-timeframe trend score and ML up/down model scores")
    st.write("• Conservative final BUY / SELL / WAIT gate with indicative 1.5 ATR stop and 3 ATR target")

st.markdown(
    "**Important:** The AI learns from the historical prices supplied by your locally running MT5 broker. "
    "The model is not pre-trained on your account and must be trained locally first. News headlines are separate context; "
    "they are not yet fused into the ML. The BUY / SELL / WAIT result is a research decision aid, not a guarantee. "
    "No trade is sent automatically. Always test on a demo account and include spread, commission, slippage and event risk."
)



# =====================================================
# 13. ALGOSPHERE GOLD SCREENSHOT ANALYZER
# MT5 + TradingView screenshots | Complete rule-based analysis
# Manual decision support only: this panel never sends orders.
# =====================================================
st.markdown("---")
st.markdown("## 🖼️ ALGOSPHERE GOLD SCREENSHOT ANALYZER")
st.caption("Upload a MetaTrader 5 or TradingView chart. Screenshot interpretation is combined with completed MT5 candles when available. No automatic trading.")

try:
    from screenshot_analyzer import (
        inspect_chart_image, combine_chart_and_market_analysis,
        render_screenshot_analysis,
    )
    SCREENSHOT_ENGINE_AVAILABLE = True
    SCREENSHOT_ENGINE_ERROR = ""
except Exception as screenshot_import_error:
    SCREENSHOT_ENGINE_AVAILABLE = False
    SCREENSHOT_ENGINE_ERROR = str(screenshot_import_error)

if not SCREENSHOT_ENGINE_AVAILABLE:
    st.error("Screenshot analyzer could not load: " + SCREENSHOT_ENGINE_ERROR)
else:
    with st.container(border=True):
        upload_col, settings_col = st.columns([1.25, 1])
        with upload_col:
            screenshot_file = st.file_uploader(
                "Upload XAUUSD chart screenshot",
                type=["png", "jpg", "jpeg", "webp"],
                key="algosphere_chart_upload",
                help="Use a clear chart screenshot with visible candles, price scale and timeframe. Avoid cropped or blurry images."
            )
        with settings_col:
            screenshot_source = st.selectbox(
                "Chart platform", ["MetaTrader 5", "TradingView"], key="algosphere_chart_source"
            )
            screenshot_symbol = st.text_input(
                "Instrument", value=st.session_state.get("ai_local_symbol", GOLD_SYMBOL), key="algosphere_screenshot_symbol"
            ).strip()
            screenshot_tf = st.selectbox(
                "Chart timeframe", ["Auto-detect", "M1", "M5", "M15", "M30", "H1", "H4", "D1", "W1"],
                index=0, key="algosphere_screenshot_tf"
            )
            verify_with_mt5 = st.checkbox(
                "Verify screenshot against live broker candles (recommended)", value=True, key="algosphere_verify_mt5"
            )
        if screenshot_file is not None:
            st.image(screenshot_file, caption=f"Uploaded {screenshot_source} chart", use_container_width=True)
            if st.button("🔬 ANALYSE SCREENSHOT — BUY / SELL / WAIT", key="algosphere_run_screenshot", use_container_width=True):
                try:
                    with st.spinner("Reading chart image, extracting visible context and checking market structure..."):
                        image_bytes = screenshot_file.getvalue()
                        image_result = inspect_chart_image(
                            image_bytes, source=screenshot_source,
                            requested_symbol=screenshot_symbol, requested_timeframe=screenshot_tf
                        )
                        market_result = None
                        model_result_for_image = None
                        if verify_with_mt5:
                            if not mt5.initialize():
                                raise RuntimeError(f"MT5 verification requested but terminal is unavailable: {mt5.last_error()}")
                            image_bars = {"D1": 600, "H4": 800, "H1": 1200, "M30": 1500, "M15": 2000, "M5": 3000}
                            with st.spinner("Verifying chart context against completed MT5 candles..."):
                                image_frames = fetch_multitimeframe_history(screenshot_symbol, image_bars)
                                market_result = analyse_all_timeframes(image_frames)
                            try:
                                model_result_for_image = predict_lstm(image_frames, model_dir=AI_MODEL_DIR)
                            except Exception:
                                model_result_for_image = None
                        combined_result = combine_chart_and_market_analysis(
                            image_result, market_result, model_result_for_image
                        )
                        st.session_state["algosphere_screenshot_result"] = {
                            "image": image_result, "market": market_result,
                            "model": model_result_for_image, "combined": combined_result,
                            "source": screenshot_source, "symbol": screenshot_symbol,
                            "timeframe": screenshot_tf,
                        }
                except Exception as screenshot_error:
                    st.error(f"Screenshot analysis could not complete: {screenshot_error}")
        saved_screenshot = st.session_state.get("algosphere_screenshot_result")
        if saved_screenshot:
            render_screenshot_analysis(saved_screenshot)
    st.info("Accuracy note: an image alone cannot reliably reveal exact OHLC values, hidden candles, broker spread or future price movement. If MT5 verification is disabled or unavailable, the system will not invent precise entry, SL or TP prices. The final output is decision support, not a guarantee.")
