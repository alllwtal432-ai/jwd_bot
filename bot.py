import hmac
import io
import os
import threading
from datetime import date, datetime, timedelta, timezone

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import requests
import telebot
from telebot import types


BOT_TOKEN = os.getenv("BOT_TOKEN")
PASSWORD = os.getenv("TRADER_PASSWORD")
EXPIRE_DATE = date(2027, 2, 1)
BASE = "https://fapi.binance.com"
TIMEOUT = 10

if not BOT_TOKEN or not PASSWORD:
    raise RuntimeError("Set the BOT_TOKEN and TRADER_PASSWORD environment variables.")

bot = telebot.TeleBot(BOT_TOKEN)
allowed_users = set()

MENU_OPTIONS = {"عملات 4H", "عملات 8H", "حساب 4H", "حساب 8H"}


def check_expire():
    return datetime.now(timezone.utc).date() <= EXPIRE_DATE


def stop_after_expiry():
    while check_expire():
        threading.Event().wait(60)
    bot.stop_polling()


def get_json(path, params=None):
    response = requests.get(f"{BASE}{path}", params=params, timeout=TIMEOUT)
    response.raise_for_status()
    return response.json()


def get_funding_info():
    return get_json("/fapi/v1/fundingInfo")


def get_premium(symbol):
    return get_json("/fapi/v1/premiumIndex", {"symbol": symbol})


def get_klines(symbol, interval, limit=40):
    return get_json(
        "/fapi/v1/klines",
        {"symbol": symbol, "interval": interval, "limit": limit},
    )


def plot_candles(symbol, interval, entry, target, typ):
    data = get_klines(symbol, interval, 30)
    fig, ax = plt.subplots(figsize=(10, 5))

    try:
        fig.patch.set_facecolor("#0a0a0a")
        ax.set_facecolor("#111111")

        for i, candle in enumerate(data):
            open_price = float(candle[1])
            high = float(candle[2])
            low = float(candle[3])
            close = float(candle[4])
            color = "#00ff88" if close >= open_price else "#ff3b3b"

            ax.plot([i, i], [low, high], color=color, linewidth=1)
            body_height = abs(close - open_price) or 0.0001
            ax.add_patch(
                plt.Rectangle(
                    (i - 0.35, min(open_price, close)),
                    0.7,
                    body_height,
                    color=color,
                )
            )

        ax.axhline(
            entry, color="#f0b90b", linestyle="--", linewidth=1.5,
            label=f"Entry {entry:.4f}",
        )
        target_color = "#00ff88" if typ == "UP" else "#ff3b3b"
        ax.axhline(
            target, color=target_color, linewidth=1.5,
            label=f"Target {target:.4f} {typ}",
        )
        ax.set_title(
            f"{symbol} - {interval} - {typ}",
            color="white",
            fontsize=14,
            fontweight="bold",
        )
        ax.tick_params(colors="white")
        ax.grid(True, color="#333333", alpha=0.5)
        ax.legend(facecolor="#222222", labelcolor="white")
        fig.tight_layout()

        image = io.BytesIO()
        fig.savefig(image, format="png", facecolor="#0a0a0a")
        image.seek(0)
        return image
    finally:
        plt.close(fig)


def main_menu():
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True)
    markup.row("عملات 4H", "عملات 8H")
    markup.row("حساب 4H", "حساب 8H")
    return markup


def next_funding(hours_list):
    now_utc = datetime.now(timezone.utc)
    for hour in hours_list:
        candidate = now_utc.replace(
            hour=hour, minute=0, second=0, microsecond=0
        )
        if candidate > now_utc:
            return candidate

    return (now_utc + timedelta(days=1)).replace(
        hour=hours_list[0], minute=0, second=0, microsecond=0
    )


def send_coin_list(chat_id, funding_hours, hours_list):
    info = get_funding_info()
    coins = sorted(
        item["symbol"].replace("USDT", "")
        for item in info
        if int(item["fundingIntervalHours"]) == funding_hours
    )
    nxt = next_funding(hours_list)

    bot.send_message(
        chat_id,
        f"عملات {funding_hours}H: {len(coins)}\n"
        f"Next Funding UTC: {nxt.strftime('%H:%M')}",
    )

    # Keep each message below Telegram's message-length limit.
    chunk = ""
    for coin in coins:
        addition = f", {coin}" if chunk else coin
        if len(chunk) + len(addition) > 3500:
            bot.send_message(chat_id, chunk)
            chunk = coin
        else:
            chunk += addition

    if chunk:
        bot.send_message(chat_id, chunk)


@bot.message_handler(commands=["start"])
def start(message):
    if not check_expire():
        bot.send_message(message.chat.id, "EXPIRED - Contact @GA73D")
        return

    if message.chat.id in allowed_users:
        bot.send_message(
            message.chat.id,
            "اهلا فيك مرة ثانية، اختر من القائمة",
            reply_markup=main_menu(),
        )
    else:
        bot.send_message(
            message.chat.id,
            "اهلا فيك في JWD_DARK-TRADER4H\n\nارسل كلمة السر للدخول:",
        )


@bot.message_handler(
    content_types=["text"],
    func=lambda message: (
        bool(message.text)
        and message.chat.id not in allowed_users
        and message.text.strip() not in MENU_OPTIONS
        and not message.text.startswith("/")
    ),
)
def check_password(message):
    if not check_expire():
        bot.send_message(message.chat.id, "EXPIRED - Contact @GA73D")
        return

    supplied = message.text.strip().upper()
    if hmac.compare_digest(supplied, PASSWORD.upper()):
        allowed_users.add(message.chat.id)
        bot.send_message(
            message.chat.id,
            "تم الدخول بنجاح ✅\nاختر من القائمة",
            reply_markup=main_menu(),
        )
    else:
        bot.send_message(
            message.chat.id,
            "كلمة السر غلط ❌\n\nللاشتراك تواصل مع @GA73D",
        )


@bot.message_handler(
    content_types=["text"],
    func=lambda message: message.chat.id in allowed_users,
)
def handle_menu(message):
    text = message.text.strip()

    if text == "عملات 4H":
        send_coin_list(message.chat.id, 4, [0, 4, 8, 12, 16, 20])
    elif text == "عملات 8H":
        send_coin_list(message.chat.id, 8, [0, 8, 16])
    elif text in ("حساب 4H", "حساب 8H"):
        funding_hours = 4 if text == "حساب 4H" else 8
        prompt = bot.send_message(
            message.chat.id, "اكتب اسم العملة مثال: GTC"
        )
        bot.register_next_step_handler(
            prompt, lambda next_message: do_calc(next_message, funding_hours)
        )
    else:
        bot.send_message(
            message.chat.id, "اختر من الازرار", reply_markup=main_menu()
        )


def do_calc(message, funding_hours):
    if message.chat.id not in allowed_users:
        bot.send_message(message.chat.id, "ارسل كلمة السر اولا")
        return
    if not check_expire():
        bot.send_message(message.chat.id, "EXPIRED - Contact @GA73D")
        return
    if not message.text:
        bot.send_message(message.chat.id, "اكتب اسم العملة كنص")
        return

    symbol = message.text.strip().upper()
    if "龙虾" in symbol:
        symbol = "LOBSTER"
    if not symbol.endswith("USDT"):
        symbol += "USDT"

    try:
        info = get_funding_info()
        found = next((item for item in info if item["symbol"] == symbol), None)
        if not found:
            bot.send_message(message.chat.id, "Coin not found")
            return

        real_hours = int(found["fundingIntervalHours"])
        if real_hours != funding_hours:
            bot.send_message(
                message.chat.id,
                f"هذه العملة تمويلها {real_hours}H مش {funding_hours}H",
            )
            return

        interval = "2h" if funding_hours == 4 else "4h"
        candles = get_klines(symbol, interval, 2)
        if not candles:
            bot.send_message(message.chat.id, "Not enough candle data")
            return

        candle = candles[0]
        open_price = float(candle[1])
        high = float(candle[2])
        low = float(candle[3])
        close = float(candle[4])

        premium = get_premium(symbol)
        funding = float(premium["lastFundingRate"]) * 100

        if close >= open_price:
            price_range = close - low
            target = open_price + price_range
            net = target * (1 - funding / 100)
            typ = "UP"
        else:
            price_range = high - close
            target = open_price - price_range
            net = target * (1 + funding / 100)
            typ = "DOWN"

        text = (
            f"{symbol} - {funding_hours}H - {typ}\n"
            f"Entry: {open_price:.4f}\n"
            f"Funding: {funding:.4f}%\n"
            f"Target: {net:.4f}\n"
            f"شمعة الحساب: {interval}"
        )
        bot.send_message(message.chat.id, text)

        image = plot_candles(symbol, interval, open_price, net, typ)
        bot.send_photo(
            message.chat.id,
            image,
            caption=f"{symbol} شموع {interval} - {typ}",
        )
    except (
        requests.RequestException,
        KeyError,
        TypeError,
        ValueError,
        OSError,
    ) as error:
        bot.send_message(message.chat.id, f"تعذر إكمال العملية: {error}")


if __name__ == "__main__":
    if not check_expire():
        print("EXPIRED - Contact @GA73D")
        raise SystemExit(0)

    print("Bot is running...")
    threading.Thread(target=stop_after_expiry, daemon=True).start()
    bot.infinity_polling(skip_pending=True)