# POCO AI APPS

POCO AI APPS is an educational market analysis dashboard.

## Features

- FastAPI backend
- Market data from Twelve Data
- RSI indicator
- EMA 9 and EMA 21 indicators
- BUY, SELL and WAIT analysis
- Signal history using SQLite
- Mobile-friendly dashboard

## Installation

Install dependencies:

pip install -r requirements.txt

## Run locally

uvicorn app.main:app --reload

## Environment Variable

Set this environment variable:

TWELVE_DATA_API_KEY=your_api_key_here

Never publish your real API key.

## Disclaimer

This application is for educational purposes only.
Signals are not guaranteed and are not financial advice.
