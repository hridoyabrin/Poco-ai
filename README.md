# POCO AI APPS — starter backend

A mobile-friendly first milestone for a market-analysis app. This is **not** an automated Quotex trader.

## What is included
- FastAPI backend
- Twelve Data time-series fetch (API key stays on the server)
- Basic RSI / EMA / MACD-proxy educational indicator scoring
- SQLite signal history
- Responsive web dashboard that can be opened on Android

## Important limitations
- This does not connect to or execute trades on Quotex.
- A standard Forex data feed is not Quotex OTC data.
- The indicator score is not a probability of winning and does not guarantee results.
- Check Twelve Data plan limits, licensing and permitted redistribution before serving data to other users.

## Run locally or on a Python host
1. Install Python 3.11+.
2. `pip install -r requirements.txt`
3. Copy `.env.example` to `.env`.
4. Put your Twelve Data key in `.env` as `TWELVE_DATA_API_KEY=...`.
5. Run: `uvicorn app.main:app --host 0.0.0.0 --port 8000`
6. Open `/` for the dashboard, `/docs` for API docs.

Never commit `.env`. For deployment, set `TWELVE_DATA_API_KEY` in the host's secret/environment-variable settings.

## API endpoints
- `GET /api/health`
- `GET /api/market?symbol=EUR/USD&interval=1min`
- `GET /api/signal?symbol=EUR/USD&interval=1min`
- `GET /api/history`

The first version is a starter template, not audited trading software. Validate provider responses, timestamps, market sessions, and indicator calculations before any real-world use.
