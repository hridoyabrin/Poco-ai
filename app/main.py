
import os
import sqlite3
from pathlib import Path
from datetime import datetime, timezone

import httpx
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"
DB_PATH = BASE_DIR / "signals.db"

app = FastAPI(title="POCO AI APPS")

API_KEY = os.getenv("TWELVE_DATA_API_KEY", "")

ALLOWED_INTERVALS = ["1min", "5min", "15min", "30min", "1h"]


def get_db():
    return sqlite3.connect(DB_PATH)


def init_db():
    with get_db() as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS signals (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                symbol TEXT NOT NULL,
                interval TEXT NOT NULL,
                signal TEXT NOT NULL,
                price REAL,
                outcome TEXT DEFAULT 'PENDING',
                created_at TEXT NOT NULL
            )
        """)


init_db()


@app.get("/")
def home():
    file = STATIC_DIR / "index.html"
    if file.exists():
        return FileResponse(file)
    return {"app": "POCO AI APPS", "status": "online"}


@app.get("/api/health")
def health():
    return {"status": "online", "app": "POCO AI APPS"}


async def market_data(symbol: str, interval: str):
    if not API_KEY:
        raise HTTPException(503, "Twelve Data API key missing")

    if interval not in ALLOWED_INTERVALS:
        raise HTTPException(400, "Invalid interval")

    url = "https://api.twelvedata.com/time_series"

    params = {
        "symbol": symbol,
        "interval": interval,
        "outputsize": 100,
        "apikey": API_KEY
    }

    async with httpx.AsyncClient(timeout=20) as client:
        response = await client.get(url, params=params)
        response.raise_for_status()
        data = response.json()

    if "values" not in data:
        raise HTTPException(502, data.get("message", "Market data unavailable"))

    return data["values"]


def ema(prices, period):
    if len(prices) < period:
        return None

    result = sum(prices[:period]) / period
    multiplier = 2 / (period + 1)

    for price in prices[period:]:
        result = price * multiplier + result * (1 - multiplier)

    return round(result, 6)


@app.get("/api/market")
async def market(symbol: str = "EUR/USD", interval: str = "1min"):
    values = await market_data(symbol, interval)

    return {
        "symbol": symbol,
        "interval": interval,
        "candles": values
    }


@app.get("/api/signal")
async def signal(symbol: str = "EUR/USD", interval: str = "1min"):
    values = await market_data(symbol, interval)

    prices = [
        float(item["close"])
        for item in reversed(values)
    ]

    ema9 = ema(prices, 9)
    ema21 = ema(prices, 21)

    if ema9 is None or ema21 is None:
        raise HTTPException(422, "Not enough market data")

    if ema9 > ema21:
        result = "CALL"
    elif ema9 < ema21:
        result = "PUT"
    else:
        result = "WAIT"

    created_at = datetime.now(timezone.utc).isoformat()

    with get_db() as db:
        cursor = db.execute("""
            INSERT INTO signals
            (symbol, interval, signal, price, created_at)
            VALUES (?, ?, ?, ?, ?)
        """, (symbol, interval, result, prices[-1], created_at))

        signal_id = cursor.lastrowid

    return {
        "id": signal_id,
        "symbol": symbol,
        "interval": interval,
        "signal": result,
        "price": prices[-1],
        "ema9": ema9,
        "ema21": ema21,
        "created_at": created_at,
        "warning": "Signals are not guaranteed to be profitable."
    }


@app.get("/api/future")
async def future(symbol: str = "EUR/USD", interval: str = "5min"):
    values = await market_data(symbol, interval)

    prices = [
        float(item["close"])
        for item in reversed(values)
    ]

    fast = ema(prices, 9)
    slow = ema(prices, 21)

    trend = "UPTREND" if fast > slow else "DOWNTREND"

    return {
        "symbol": symbol,
        "trend": trend,
        "note": "Trend observation, not a guaranteed prediction."
    }


@app.get("/api/ai/providers")
def ai_providers():
    return {
        "chatgpt": bool(os.getenv("OPENAI_API_KEY")),
        "gemini": bool(os.getenv("GEMINI_API_KEY")),
        "claude": bool(os.getenv("ANTHROPIC_API_KEY")),
        "kimi": bool(os.getenv("MOONSHOT_API_KEY"))
    }


@app.get("/api/otc")
def otc():
    return {
        "available": False,
        "message": "OTC data source is not connected."
    }


@app.get("/api/history")
def history():
    with get_db() as db:
        db.row_factory = sqlite3.Row
        rows = db.execute(
            "SELECT * FROM signals ORDER BY id DESC LIMIT 100"
        ).fetchall()

    return [dict(row) for row in rows]


class Outcome(BaseModel):
    outcome: str


@app.patch("/api/history/{signal_id}")
def update_history(signal_id: int, body: Outcome):
    if body.outcome not in ["WIN", "LOSS", "MTG", "PENDING"]:
        raise HTTPException(400, "Invalid outcome")

    with get_db() as db:
        cursor = db.execute(
            "UPDATE signals SET outcome=? WHERE id=?",
            (body.outcome, signal_id)
        )

        if cursor.rowcount == 0:
            raise HTTPException(404, "Signal not found")

    return {"success": True}


@app.get("/api/statistics")
def statistics():
    with get_db() as db:
        rows = db.execute("""
            SELECT outcome, COUNT(*)
            FROM signals GROUP BY outcome
        """).fetchall()

    return {row[0]: row[1] for row in rows}


if STATIC_DIR.exists():
    app.mount(
        "/static",
        StaticFiles(directory=STATIC_DIR),
        name="static"
    )
