
import telebot
from telebot import types
import requests
import datetime

TOKEN = "9275444764:AAHyNCdljt_WDmvlo_F1IGrMWpsf3M_NnoI"
bot = http://telebot.TeleBot(TOKEN)
BINANCE = "https://fapi.binance.com"

TOP_COINS = ["GTC","BTC","ETH","SOL","DOGE","XRP","PEPE","SUI","LINK","ADA","AVAX","NEAR"]

def calc_coin(symbol):
    symbol = http://symbol.upper().strip()
    if not http://symbol.endswith("USDT"):
        symbol = symbol + "USDT"
    try:
        info = http://requests.get(f"{BINANCE}/fapi/v1/fundingInfo", timeout=10).json()
        found = next((x for x in info if x['symbol'] == symbol), None)
        if not found:
            return f"❌ {symbol} مو موجود"
        if int(found['fundingIntervalHours']) != 4:
            return f"❌ {symbol} تمويله {found['fundingIntervalHours']}H مش 4H"
        klines = http://requests.get(f"{BINANCE}/fapi/v1/klines?symbol={symbol}&interval=2h&limit=2", timeout=10).json()
        candle = klines[0]
        o = float(candle[1]); h = float(candle[2]); l = float(candle[3]); c = float(candle[4])
        prem = http://requests.get(f"{BINANCE}/fapi/v1/premiumIndex?symbol={symbol}", timeout=10).json()
        funding = float(prem['lastFundingRate']) _ 100
        if c >= o:
            rng = c - l
            target = o + rng
            net = target _ (1 - funding/100)
            typ = "UP 🟢 LONG"
        else:
            rng = h - c
            target = o - rng
            net = target _ (1 + funding/100)
            typ = "DOWN 🔴 SHORT"
        now = http://datetime.datetime.utcnow()
        hours = [0,4,8,12,16,20]
        nxt = None
        for hh in hours:
            d = http://now.replace(hour=hh, minute=0, second=0, microsecond=0)
            if d > now:
                nxt = d; break
        if not nxt:
            nxt = (now + http://datetime.timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
        diff = nxt - now
        left = f"{diff.seconds//3600}h {(diff.seconds%3600)//60}m"
        return (
            f"📊 {symbol}\n"
            f"{typ}\n\n"
            f"Entry (Open): `{o:.4f}`\n"
            f"Funding: `{funding:.4f}%`\n"
            f"🎯 Target: `{net:.4f}`\n\n"
            f"⏰ Next Funding: {nxt.strftime('%H:00 UTC')} | باقي {left}"
        )
    except:
        return "❌ خطأ، حاول مرة ثانية"

def main_keyboard():
    markup = http://types.InlineKeyboardMarkup(row_width=3)
    btns = [types.InlineKeyboardButton(c, callback_data=f"coin_{c}") for c in TOP_COINS]
    http://markup.add(_btns)
    http://markup.add(
        http://types.InlineKeyboardButton("📋 كل عملات 4H", callback_data="all_0"),
        http://types.InlineKeyboardButton("⏰ وقت الفندينج", callback_data="funding")
    )
    return markup

def all_keyboard(page=0):
    try:
        r = http://requests.get(f"{BINANCE}/fapi/v1/fundingInfo", timeout=10).json()
        coins = [x['symbol'].replace("USDT","") for x in r if int(x['fundingIntervalHours']) == 4]
    except:
        return None, []
    per_page = 18
    start = page _ per_page
    end = start + per_page
    chunk = coins[start:end]
    markup = http://types.InlineKeyboardMarkup(row_width=3)
    btns = [types.InlineKeyboardButton(c, callback_data=f"coin_{c}") for c in chunk]
    http://markup.add(_btns)
    nav = []
    if page > 0:
        http://nav.append(types.InlineKeyboardButton("⬅️ السابق", callback_data=f"all_{page-1}"))
    if end < len(coins):
        http://nav.append(types.InlineKeyboardButton("التالي ➡️", callback_data=f"all_{page+1}"))
    if nav:
        http://markup.add(*nav)
    http://markup.add(types.InlineKeyboardButton("🏠 رجوع للقائمة", callback_data="home"))
    return markup, coins

@bot.message_handler(commands=['start','help'])
def start(m):
    http://bot.send_message(m.chat.id,
        "🔥 JWD_DARK-TRADER4H\n\nاضغط على اي عملة 👇",
        reply_markup=main_keyboard()
    )

@bot.callback_query_handler(func=lambda c: True)
def callback(c):
    data = http://c.data
    if data == "home":
        http://bot.edit_message_text("🔥 JWD_DARK-TRADER4H\n\nاضغط على اي عملة 👇",
            http://c.message.chat.id, http://c.message.message_id, reply_markup=main_keyboard())
        http://bot.answer_callback_query(c.id)
        return
    if data == "funding":
        now = http://datetime.datetime.utcnow()
        hours = [0,4,8,12,16,20]
        nxt = None
        for hh in hours:
            d = http://now.replace(hour=hh, minute=0, second=0, microsecond=0)
            if d > now:
                nxt = d; break
        if not nxt:
            nxt = (now + http://datetime.timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
        diff = nxt - now
        http://bot.answer_callback_query(c.id, f"Next Funding: {nxt.strftime('%H:00 UTC')}")
        http://bot.send_message(c.message.chat.id, f"⏰ Next Funding 4H: {nxt.strftime('%H:00 UTC')}\nباقي: {diff.seconds//3600}h {(diff.seconds%3600)//60}m")
        return
    if http://data.startswith("all_"):
        page = int(data.split("_")[1])
        markup, coins = all_keyboard(page)
        http://bot.edit_message_text(f"📋 كل عملات 4H - صفحة {page+1} - العدد {len(coins)}\nاضغط على العملة:",
            http://c.message.chat.id, http://c.message.message_id, reply_markup=markup)
        http://bot.answer_callback_query(c.id)
        return
    if http://data.startswith("coin_"):
        coin = http://data.split("_")[1]
        http://bot.answer_callback_query(c.id, f"جاري حساب {coin}...")
        result = calc_coin(coin)
        markup = http://types.InlineKeyboardMarkup()
        http://markup.add(
            http://types.InlineKeyboardButton("🔄 تحديث", callback_data=f"coin_{coin}"),
            http://types.InlineKeyboardButton("🏠 القائمة", callback_data="home")
        )
        http://bot.send_message(c.message.chat.id, result, parse_mode="Markdown", reply_markup=markup)
        return

@bot.message_handler(func=lambda m: True)
def any_text(m):
    txt = http://m.text.strip().upper()
    if http://txt.isalpha() and len(txt) <= 10:
        http://bot.send_message(m.chat.id, calc_coin(txt), parse_mode="Markdown")
    else:
        http://bot.send_message(m.chat.id, "اضغط على زر او ارسل اسم العملة مثال: GTC", reply_markup=main_keyboard())

print("Bot Running...")
http://bot.infinity_polling()