# ALGOSPHERE Gold Screenshot Analyzer

This package extends the supplied ALGOSPHERE Streamlit terminal with a screenshot-analysis panel for **MetaTrader 5 and TradingView**. Existing dashboard sections are retained. The screenshot panel is manual decision support only and does not submit orders.

## Files

- `app.py` — supplied ALGOSPHERE terminal with the screenshot analyzer panel appended; query-string login bypass removed.
- `screenshot_analyzer.py` — image validation, OCR, optional local vision analysis through Ollama, and conservative fusion with MT5 analysis.
- `market_analysis.py` — completed-candle multi-timeframe technical/SMC rules and BUY/SELL/WAIT gate.
- `deep_learning_engine.py` — chronological Random Forest sequence-feature training and prediction. Legacy `train_lstm` / `predict_lstm` names remain for compatibility; this is **not an LSTM**.
- `requirements.txt` — Python dependencies.

## Windows setup

Use Python 3.11 or 3.12 (MetaTrader5 package compatibility is important). Open PowerShell in the project folder:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Configure login credentials before starting. Either add `USERNAME` and `PASSWORD` to `.streamlit/secrets.toml`:

```toml
USERNAME = "admin"
PASSWORD = "use-a-long-unique-password"
```

Or set them in the PowerShell session:

```powershell
$env:USERNAME = "admin"
$env:PASSWORD = "use-a-long-unique-password"
```

Start MetaTrader 5, log in to your broker, select the exact Gold symbol in Market Watch, and allow MT5 to download history. Then run:

```powershell
.\.venv\Scripts\python.exe -m streamlit run app.py
```

## Optional screenshot vision model

The screenshot panel always validates the uploaded image and attempts OCR if Tesseract is installed. For actual local visual chart interpretation, install Ollama, start its local service, then:

```powershell
ollama pull qwen2.5vl:7b
```

Set optional environment variables if needed:

```powershell
$env:OLLAMA_HOST = "http://127.0.0.1:11434"
$env:OLLAMA_VISION_MODEL = "qwen2.5vl:7b"
```

The vision model is advisory. If it is unavailable, the application reports that fact and uses MT5 candle analysis only. It does not claim that OCR alone can identify ICT/SMC patterns.

For OCR, install the Tesseract application for Windows and ensure `tesseract.exe` is on PATH. Python package `pytesseract` is already in requirements.

## How to use screenshot analysis

1. Open the Screenshot Analyzer section.
2. Upload a clear MT5 or TradingView PNG/JPG/WebP chart.
3. Select platform, broker symbol and chart timeframe.
4. Keep **Verify screenshot against live broker candles** enabled.
5. Click **ANALYSE SCREENSHOT — BUY / SELL / WAIT**.
6. Review the detected context, multi-timeframe matrix, rule evidence and risk levels.

A screenshot cannot provide the current executable bid/ask, broker spread, tick value or subsequent candles. With MT5 verification disabled, the system intentionally returns WAIT rather than inventing entry/SL/TP. Even with MT5 verification, confirm the live quote, spread, stop distance, lot sizing and news before making a manual decision.

## Important safeguards and limitations

- This is a research/decision-support tool, not financial advice or a guaranteed profitable strategy.
- ICT/SMC concepts are implemented as explicit approximations (swing structure, liquidity sweep, three-candle imbalance and dealing-range premium/discount). They are not a complete or universally accepted institutional rulebook.
- The Random Forest model is not an LSTM, and its class scores are not calibrated probabilities.
- Historical holdout results do not guarantee future performance. Proper walk-forward testing with spread, commission, slippage and out-of-sample data is still required.
- Existing manual order buttons in the original terminal are retained. The screenshot analyzer itself has no order-submission function.
- Run locally on the Windows machine where MetaTrader 5 is installed. A cloud-hosted Streamlit server cannot normally access your desktop MT5 terminal.
