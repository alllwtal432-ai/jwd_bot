# jwd_bot

Telegram bot for Binance Futures funding calculations.

## Railway deployment

1. Create a new service from this GitHub repository.
2. Set `BOT_TOKEN` to the Telegram BotFather token.
3. Set `TRADER_PASSWORD` to the password users enter in the bot.
4. Railway will start the process using `Procfile`.

The bot runs as a worker and remains active until `EXPIRE_DATE` in `bot.py`.