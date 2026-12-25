import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

import httpx
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

load_dotenv()
API_KEY = os.getenv("TWELVE_DATA_API_KEY", "").strip()
DB_PATH = Path(__file__).resolve().parent.parent / "signals.db"
STATIC_DIR = Path(__file__).resolve().parent / "static"

app = FastAPI(title="POCO AI APPS API", version="0.1.0")
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


def db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("""
        CREATE TABLE IF NOT EXISTS signals (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            created_at TEXT NOT NULL,
            symbol TEXT NOT NULL,
            interval TEXT NOT NULL,
            direction TEXT NOT NULL,
            confidence INTEGER NOT NULL,
            reason TEXT NOT NULL
        )
    """)
    conn.commit()
    return conn


@app.get("/")
def home():
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/api/health")
def health():
    return {"ok": True, "service": "POCO AI APPS", "api_key_configured": bool(API_KEY)}


@app.get("/api/market")
async def market(
    symbol: str = Query("EUR/USD", min_length=3, max_length=20),
    interval: str = Query("1min", pattern="^(1min|5min|15min|30min|1h)$"),
):
    if not API_KEY:
        raise HTTPException(503, "Backend API key is not configured.")
    url = "https://api.twelvedata.com/time_series"
    params = {"symbol": symbol, "interval": interval, "outputsize": 100, "apikey": API_KEY}
    async with httpx.AsyncClient(timeout=20) as client:
        response = await client.get(url, params=params)
    if response.status_code != 200:
        raise HTTPException(502, "Market data provider request failed.")
    data = response.json()
    if data.get("status") == "error" or "values" not in data:
        raise HTTPException(502, data.get("message", "No market data returned."))
    return {
        "symbol": data.get("meta", {}).get("symbol", symbol),
        "interval": interval,
        "values": data["values"],
        "source": "Twelve Data",
        "note": "Provider data may be delayed or plan-limited. OTC prices are not represented unless the provider explicitly supplies them."
    }


def ema(values, period):
    alpha = 2 / (period + 1)
    result = values[0]
    for value in values[1:]:
        result = alpha * value + (1 - alpha) * result
    return result


def rsi(closes, period=14):
    changes = [closes[i] - closes[i-1] for i in range(1, len(closes))]
    gains = [max(x, 0) for x in changes[-period:]]
    losses = [abs(min(x, 0)) for x in changes[-period:]]
    avg_gain = sum(gains) / period
    avg_loss = sum(losses) / period
    if avg_loss == 0:
        return 100.0
    rs = avg_gain / avg_loss
    return 100 - (100 / (1 + rs))


@app.get("/api/signal")
async def signal(
    symbol: str = Query("EUR/USD", min_length=3, max_length=20),
    interval: str = Query("1min", pattern="^(1min|5min|15min|30min|1h)$"),
):
    result = await market(symbol=symbol, interval=interval)
    candles = list(reversed(result["values"]))
    closes = [float(c["close"]) for c in candles if c.get("close") is not None]
    if len(closes) < 30:
        raise HTTPException(422, "Not enough candles for indicator analysis.")
    rsi_value = rsi(closes)
    ema_fast = ema(closes[-30:], 9)
    ema_slow = ema(closes[-30:], 21)
    macd_proxy = ema(closes[-26:], 12) - ema(closes[-26:], 26)

    score = 0
    reasons = []
    if rsi_value < 45:
        score += 1
        reasons.append("RSI below 45")
    elif rsi_value > 55:
        score -= 1
        reasons.append("RSI above 55")
    if ema_fast > ema_slow:
        score += 1
        reasons.append("EMA 9 above EMA 21")
    else:
        score -= 1
        reasons.append("EMA 9 below EMA 21")
    if macd_proxy > 0:
        score += 1
        reasons.append("MACD proxy positive")
    else:
        score -= 1
        reasons.append("MACD proxy negative")

    direction = "CALL" if score == 3 else "PUT" if score == -3 else "WAIT"
    confidence = 50 + abs(score) * 10 if direction != "WAIT" else 0
    reason = "; ".join(reasons)
    created = datetime.now(timezone.utc).isoformat()

    conn = db()
    try:
        conn.execute(
            "INSERT INTO signals(created_at,symbol,interval,direction,confidence,reason) VALUES(?,?,?,?,?,?)",
            (created, symbol, interval, direction, confidence, reason)
        )
        conn.commit()
    finally:
        conn.close()

    return {
        "symbol": symbol, "interval": interval, "direction": direction,
        "confidence_score": confidence, "indicators": {
            "rsi_14": round(rsi_value, 2),
            "ema_9": round(ema_fast, 6),
            "ema_21": round(ema_slow, 6),
            "macd_proxy": round(macd_proxy, 6)
        },
        "reason": reason,
        "created_at": created,
        "warning": "Educational indicator output only; not a guarantee or financial advice. This starter does not execute trades and does not verify Quotex OTC prices."
    }


@app.get("/api/history")
def history(limit: int = Query(20, ge=1, le=100)):
    conn = db()
    try:
        rows = conn.execute(
            "SELECT * FROM signals ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
        return {"items": [dict(row) for row in rows]}
    finally:
        conn.close()
