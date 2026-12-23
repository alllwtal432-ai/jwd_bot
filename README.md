# jwd_bot

Telegram bot for Binance Futures funding calculations.

## Secure web page

`webapp.py` serves the web calculator and proxies Binance requests through
authenticated server endpoints. The password is read from `TRADER_PASSWORD`;
it is never embedded in the page. The same UTC expiry date is enforced on the
server. Run it locally with `python webapp.py` and open `http://localhost:8080`.
For local HTTP testing only, set `SESSION_COOKIE_SECURE=0`; production must use
HTTPS and keep the secure-cookie default enabled.

## Railway deployment

To keep the Telegram bot and web page running at the same time, create two
Railway services from this repository:

1. Keep the existing worker service (`Procfile`) with `BOT_TOKEN` and
   `TRADER_PASSWORD`.
2. Create a second service and set its start command to `python webapp.py`.
   Add `TRADER_PASSWORD`; Railway supplies `PORT` and HTTPS automatically.

The web service enforces the expiration date on the server and requires login
for Binance API requests.