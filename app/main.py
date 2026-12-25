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

BASE_DIR = Path(__file__).resolve().parent
API_KEY = os.getenv("TWELVE_DATA_API_KEY", "").strip()
DB_PATH = BASE_DIR.parent / "signals.db"
STATIC_DIR = BASE_DIR / "static"

app = FastAPI(
    title="POCO AI APPS",
    version="1.0.0"
)

app.mount(
    "/static",
    StaticFiles(directory=STATIC_DIR),
    name="static"
)


def init_db():
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS signals (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                symbol TEXT,
                interval TEXT,
                signal TEXT,
                price REAL,
                created_at TEXT
            )
        """)


init_db()


@app.get("/")
async def home():
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/api/health")
async def health():
    return {
        "status": "online",
        "app": "POCO AI APPS"
    }


@app.get("/api/market")
async def market(
    symbol: str = Query("EUR/USD"),
    interval: str = Query("5min")
):
    if not API_KEY:
        raise HTTPException(
            status_code=500,
            detail="Twelve Data API key is missing"
        )

    url = "https://api.twelvedata.com/time_series"

    params = {
        "symbol": symbol,
        "interval": interval,
        "outputsize": 100,
        "apikey": API_KEY
    }

    async with httpx.AsyncClient(timeout=20) as client:
        response = await client.get(url, params=params)
        data = response.json()

    if "values" not in data:
        raise HTTPException(
            status_code=400,
            detail=data.get("message", "Market data unavailable")
        )

    return data


def calculate_ema(values, period):
    if len(values) < period:
        return None

    multiplier = 2 / (period + 1)
    ema = sum(values[-period:]) / period

    for price in values[-period + 1:]:
        ema = (price - ema) * multiplier + ema

    return ema


def calculate_rsi(values, period=14):
    if len(values) < period + 1:
        return None

    gains = []
    losses = []

    for i in range(1, len(values)):
        change = values[i] - values[i - 1]
        gains.append(max(change, 0))
        losses.append(max(-change, 0))

    avg_gain = sum(gains[-period:]) / period
    avg_loss = sum(losses[-period:]) / period

    if avg_loss == 0:
        return 100

    rs = avg_gain / avg_loss
    return 100 - (100 / (1 + rs))


@app.get("/api/signal")
async def signal(
    symbol: str = Query("EUR/USD"),
    interval: str = Query("5min")
):
    data = await market(symbol, interval)

    candles = data["values"]

    closes = [
        float(candle["close"])
        for candle in reversed(candles)
    ]

    rsi = calculate_rsi(closes)
    ema_fast = calculate_ema(closes, 9)
    ema_slow = calculate_ema(closes, 21)

    if rsi is None or ema_fast is None or ema_slow is None:
        raise HTTPException(
            status_code=400,
            detail="Not enough market data"
        )

    if rsi < 30 and ema_fast > ema_slow:
        result = "BUY"
    elif rsi > 70 and ema_fast < ema_slow:
        result = "SELL"
    else:
        result = "WAIT"

    price = closes[-1]

    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            """
            INSERT INTO signals
            (symbol, interval, signal, price, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                symbol,
                interval,
                result,
                price,
                datetime.now(timezone.utc).isoformat()
            )
        )

    return {
        "symbol": symbol,
        "interval": interval,
        "signal": result,
        "price": price,
        "rsi": round(rsi, 2),
        "ema_9": round(ema_fast, 6),
        "ema_21": round(ema_slow, 6),
        "note": "Educational indicator only. Not financial advice."
    }


@app.get("/api/history")
async def history(limit: int = 20):
    limit = max(1, min(limit, 100))

    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row

        rows = conn.execute(
            """
            SELECT *
            FROM signals
            ORDER BY id DESC
            LIMIT ?
            """,
            (limit,)
        ).fetchall()

    return [dict(row) for row in rows]
