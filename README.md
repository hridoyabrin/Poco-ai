
# POCO AI APPS

Premium AI Market Signal Dashboard.

## Features

- CALL / PUT / WAIT signals
- Live market data from Twelve Data
- Multiple currency pairs
- Multiple timeframes
- EMA 9 and EMA 21 indicators
- Future trend observation
- AI provider connection status
- Signal history
- WIN / LOSS / MTG statistics
- OTC connection status

## Technology

- Python
- FastAPI
- SQLite
- HTML
- CSS
- JavaScript
- Twelve Data API

## Run locally

Install dependencies:

```bash
pip install -r requirements.txt
```

Start application:

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

## API Key

Set TWELVE_DATA_API_KEY in your environment variables.

Never publish real API keys in GitHub.

## Disclaimer

Signals are experimental and are not guaranteed to be profitable.
This application does not execute trades.
