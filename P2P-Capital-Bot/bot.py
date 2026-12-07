import asyncio
import logging
import os
import re
import sqlite3
import uuid
import json
import hmac
import hashlib
from urllib.parse import parse_qsl
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from html import escape
from pathlib import Path
from urllib.parse import quote

from aiohttp import web
from aiogram import Bot, Dispatcher, F
from aiogram.enums import ParseMode
from aiogram.client.default import DefaultBotProperties
from aiogram.filters import CommandStart, Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton,
    ReplyKeyboardMarkup, KeyboardButton, FSInputFile, WebAppInfo
)
TOKEN = os.getenv("BOT_TOKEN", "").strip()
MINI_APP_URL = os.getenv("MINI_APP_URL", "").strip()
BOT_USERNAME = ""
ADMIN_IDS = {int(x) for x in os.getenv("ADMIN_IDS", "9216132946").replace(";", ",").split(",") if x.strip().isdigit()}
REQUIRED_CHANNEL = "@shop_p2p_capital"
DB_PATH = Path("data/p2p_capital.db")
REVIEWS_URL = "https://t.me/reviews_p2p_capital"
SUPPORT_USERNAME = "Dimonch1x"
MENU_IMAGE = Path(__file__).parent / "assets" / "menu_banner.png"
PREMIUM_EMOJI_IDS = {
    "☑️": "5469724495944131871",
    "⭐": "5438496463044752972",
    "💎": "5427168083074628963",
    "💱": "5402186569006210455",
    "📊": "5231200819986047254",
    "🎧": "5251203410396458957",
    "🔐": "5296369303661067030",
    "📦": "5334544901428229844",
    "📋": "5305265301917549162",
    "⚙️": "5341715473882955310",
    "🌐": "5447410659077661506",
    "🟢": "5449683594425410231",
    "🔵": "5447183459602669338",
    "✍️": "5467538555158943525",
    "⚠️": "5274099962655816924",
    "🔴": "5210952531676504517",
    "🧾": "5206607081334906820",
    "✅": "5210956306952758910",
    "💬": "5443038326535759644",
    "⛔": "5260293700088511294",
    "🆕": "5282843764451195532",
    "🔔": "5458603043203327669",
    "💠": "5427168083074628963",
    "👤": "5461117441612462242",
    "✉️": "5253742260054409879",
    "✖️": "5210952531676504517",
    "📈": "5244837092042750681",
    "👥": "5461117441612462242",
    "🔄": "5386367538735104399",
    "💰": "5409048419211682843",
    "🕒": "5386367538735104399",
    "🔧": "5361741454685256344",
    "🏠": "5416041192905265756",
}

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
log = logging.getLogger("p2p-capital")

LANGS = {
    "ru": {
        "welcome": "⭐ <b>P2P CAPITAL</b>  <code>PREMIUM</code>\n<blockquote>Добро пожаловать в P2P-сервис заявок.</blockquote>\n💎 <b>Быстрый доступ к обменным заявкам</b>\nВыберите нужный раздел:",
        "buy_sell": "💱 Купить / Продать", "rates": "📊 Курсы", "stock": "📦 Наличие",
        "my_orders": "📋 Мои заявки", "support": "🎧 Поддержка", "reviews": "⭐ Отзывы",
        "settings": "⚙️ Настройки", "language": "🌐 Язык",
        "choose_lang": "🌐 <b>Выберите язык интерфейса</b>",
        "choose_direction": "💱 <b>Выберите направление</b>",
        "buy": "🟢 Купить", "sell": "🔵 Продать", "choose_asset": "Выберите актив:",
        "amount": "✍️ Введите количество <b>{asset}</b>.\n\nНапример: <code>25</code> или <code>12.5</code>",
        "bad_amount": "⚠️ Введите корректное число больше нуля.",
        "no_stock": "🔴 <b>Сейчас {asset} нет в наличии.</b>\n\nПокупка этого актива временно недоступна. Попробуйте позже или обратитесь к менеджеру: @{manager}",
        "not_enough": "⚠️ <b>Недостаточно актива в наличии.</b>\nЗапрошено: <b>{requested} {asset}</b>\nДоступно: <b>{available} {asset}</b>\n\nВведите другое количество или отмените заявку.",
        "limit": "⚠️ Превышен лимит {direction}: <b>{limit} UAH</b>.\nУменьшите сумму заявки и попробуйте снова.",
        "confirm": "🧾 <b>ПРОВЕРЬТЕ ЗАЯВКУ</b>\n\n<b>Направление:</b> {direction}\n<b>Актив:</b> {asset}\n<b>Количество:</b> {amount} {asset}\n<b>Курс:</b> {rate} UAH\n<b>Ориентировочная сумма:</b> {total} UAH\n\n<blockquote>Это предварительная заявка. Сделка не считается подтверждённой до ответа оператора.</blockquote>",
        "created": "✅ <b>Заявка #{id} отправлена администратору.</b>\n\nОператор свяжется с вами в Telegram. Не отправляйте пароли, коды подтверждения или приватные ключи.",
        "cancel": "Заявка отменена.", "confirm_btn": "✅ Отправить заявку",
        "no_orders": "У вас пока нет заявок.", "status": "Статус",
        "stock_empty": "Наличие пока не указано администратором.",
        "support_prompt": "💬 Напишите сообщение. Оно будет отправлено администратору вместе с вашим Telegram-профилем.",
        "support_sent": "✅ Сообщение отправлено администратору. Ваш ID обращения: #{id}.",
        "admin_only": "⛔ Эта функция доступна только администратору.",
        "admin": "🔐 Админ-панель", "admin_orders": "📋 Последние заявки",
        "admin_rates": "📊 Изменить курс", "admin_stock": "📦 Изменить наличие",
        "admin_limits": "⚖️ Лимиты покупки / продажи",
        "enter_limits": "Отправьте одну строку для изменения лимита:\n<code>BUY 10000</code> или <code>SELL 20000</code>\n\nСумма указывается в UAH. Текущие лимиты можно менять отдельно.",
        "limits_saved": "✅ Лимит {direction} установлен: <b>{limit} UAH</b>.",
        "enter_rate": "Отправьте одной строкой:\n<code>USDT 45 43</code>\nили <code>GRAM 66 61</code>\n\nФормат: АКТИВ КУРС_ПОКУПКИ КУРС_ПРОДАЖИ",
        "rate_saved": "✅ Курсы обновлены.",
        "enter_stock": "Отправьте одной строкой:\n<code>USDT 1500</code>\nили <code>GRAM 25000</code>\n\nУкажите 0, чтобы отключить покупку актива.",
        "stock_saved": "✅ Наличие обновлено.",
        "support_contact": "Менеджер: @{name}",
        "reviews_text": "⭐ Открыть канал отзывов:",
        "language_saved": "✅ Язык сохранён.",
        "demo_notice": "⚠️ <b>Важно:</b> бот принимает заявки и передаёт их оператору. Он не принимает платежи и не выполняет переводы.",
"profile": "👤 Профиль", "edit_nick": "✏️ Изменить ник", "enter_nick": "Введите новый ник (до 24 символов):", "nick_saved": "✅ Ник обновлён.", "subscription_required": "🔒 Подпишитесь на @shop_p2p_capital и нажмите «Проверить подписку».", "maintenance": "🛠 Бот временно на технических работах. Попробуйте позже.",
                "admin_home": "🔐 <b>P2P CAPITAL · ADMIN</b>\n\nВыберите действие:",
        "admin_new": "🆕 <b>НОВАЯ ЗАЯВКА #{id}</b>",
        "admin_ticket": "🎧 <b>НОВОЕ ОБРАЩЕНИЕ #{id}</b>",
        "admin_reply_usage": "Ответить клиенту: <code>/reply USER_ID текст сообщения</code>\n\nID клиента и username указаны в уведомлении.",
        "reply_ok": "✅ Сообщение отправлено пользователю.",
        "reply_fail": "Не удалось отправить сообщение. Проверьте Telegram ID и то, что пользователь запускал бота.",
        "status_help": "Использование: <code>/status ORDER_ID NEW|ACCEPTED|PROCESSING|COMPLETED|CANCELLED|REJECTED</code>",
        "status_updated": "✅ Статус заявки #{id} изменён на <b>{status}</b>.",
        "user_status": "🔔 <b>Ваша заявка #{id} {action}.</b>\n\nНаправление: <b>{direction}</b>\nАктив: <b>{amount} {asset}</b>\nСумма: <b>{total} UAH</b>\nСтатус: <b>{status}</b>.",
        "empty_orders": "Заявок пока нет.",
    },
    "uk": {
        "welcome": "⭐ <b>P2P CAPITAL</b>  <code>PREMIUM</code>\n<blockquote>Вітаємо у P2P-сервісі заявок.</blockquote>\n💎 <b>Швидкий доступ до заявок на обмін</b>\nОберіть потрібний розділ:",
        "buy_sell": "💱 Купити / Продати", "rates": "📊 Курси", "stock": "📦 Наявність",
        "my_orders": "📋 Мої заявки", "support": "🎧 Підтримка", "reviews": "⭐ Відгуки",
        "settings": "⚙️ Налаштування", "language": "🌐 Мова",
        "choose_lang": "🌐 <b>Оберіть мову інтерфейсу</b>",
        "choose_direction": "💱 <b>Оберіть напрямок</b>",
        "buy": "🟢 Купити", "sell": "🔵 Продати", "choose_asset": "Оберіть актив:",
        "amount": "✍️ Введіть кількість <b>{asset}</b>.\n\nНаприклад: <code>25</code> або <code>12.5</code>",
        "bad_amount": "⚠️ Введіть коректне число більше нуля.",
        "no_stock": "🔴 <b>Зараз {asset} немає в наявності.</b>\n\nКупівля цього активу тимчасово недоступна. Спробуйте пізніше або зверніться до менеджера: @{manager}",
        "not_enough": "⚠️ <b>Недостатньо активу в наявності.</b>\nЗапитано: <b>{requested} {asset}</b>\nДоступно: <b>{available} {asset}</b>\n\nВведіть іншу кількість або скасуйте заявку.",
        "limit": "⚠️ Перевищено ліміт {direction}: <b>{limit} UAH</b>.\nЗменште суму заявки та спробуйте ще раз.",
        "confirm": "🧾 <b>ПЕРЕВІРТЕ ЗАЯВКУ</b>\n\n<b>Напрямок:</b> {direction}\n<b>Актив:</b> {asset}\n<b>Кількість:</b> {amount} {asset}\n<b>Курс:</b> {rate} UAH\n<b>Орієнтовна сума:</b> {total} UAH\n\n<blockquote>Це попередня заявка. Угода не підтверджена до відповіді оператора.</blockquote>",
        "created": "✅ <b>Заявку #{id} надіслано адміністратору.</b>\n\nОператор зв’яжеться з вами в Telegram. Не надсилайте паролі, коди підтвердження або приватні ключі.",
        "cancel": "Заявку скасовано.", "confirm_btn": "✅ Надіслати заявку",
        "no_orders": "У вас поки немає заявок.", "status": "Статус",
        "stock_empty": "Наявність ще не вказана адміністратором.",
        "support_prompt": "💬 Напишіть повідомлення. Його буде надіслано адміністратору разом із вашим Telegram-профілем.",
        "support_sent": "✅ Повідомлення надіслано адміністратору. ID звернення: #{id}.",
        "admin_only": "⛔ Ця функція доступна лише адміністратору.",
        "admin": "🔐 Адмін-панель", "admin_orders": "📋 Останні заявки",
        "admin_rates": "📊 Змінити курс", "admin_stock": "📦 Змінити наявність",
        "admin_limits": "⚖️ Ліміти купівлі / продажу",
        "enter_limits": "Надішліть один рядок для зміни ліміту:\n<code>BUY 10000</code> або <code>SELL 20000</code>\n\nСума вказується в UAH. Ліміти можна змінювати окремо.",
        "limits_saved": "✅ Ліміт {direction} встановлено: <b>{limit} UAH</b>.",
        "enter_rate": "Надішліть одним рядком:\n<code>USDT 45 43</code>\nабо <code>GRAM 66 61</code>\n\nФормат: АКТИВ КУРС_КУПІВЛІ КУРС_ПРОДАЖУ",
        "rate_saved": "✅ Курси оновлено.",
        "enter_stock": "Надішліть одним рядком:\n<code>USDT 1500</code>\nабо <code>GRAM 25000</code>\n\nВкажіть 0, щоб вимкнути купівлю активу.",
        "stock_saved": "✅ Наявність оновлено.",
        "support_contact": "Менеджер: @{name}",
        "reviews_text": "⭐ Відкрити канал відгуків:",
        "language_saved": "✅ Мову збережено.",
        "demo_notice": "⚠️ <b>Важливо:</b> бот приймає заявки та передає їх оператору. Він не приймає платежі й не виконує перекази.",
"profile": "👤 Профіль", "edit_nick": "✏️ Змінити нік", "enter_nick": "Введіть новий нік (до 24 символів):", "nick_saved": "✅ Нік оновлено.", "subscription_required": "🔒 Підпишіться на @shop_p2p_capital і натисніть «Перевірити підписку».", "maintenance": "🛠 Бот тимчасово на технічних роботах. Спробуйте пізніше.",
                "admin_home": "🔐 <b>P2P CAPITAL · ADMIN</b>\n\nОберіть дію:",
        "admin_new": "🆕 <b>НОВА ЗАЯВКА #{id}</b>",
        "admin_ticket": "🎧 <b>НОВЕ ЗВЕРНЕННЯ #{id}</b>",
        "admin_reply_usage": "Відповісти клієнту: <code>/reply USER_ID текст повідомлення</code>\n\nID клієнта та username вказані в сповіщенні.",
        "reply_ok": "✅ Повідомлення надіслано користувачу.",
        "reply_fail": "Не вдалося надіслати повідомлення. Перевірте Telegram ID і чи запускав користувач бота.",
        "status_help": "Використання: <code>/status ORDER_ID NEW|ACCEPTED|PROCESSING|COMPLETED|CANCELLED|REJECTED</code>",
        "status_updated": "✅ Статус заявки #{id} змінено на <b>{status}</b>.",
        "user_status": "🔔 <b>Вашу заявку #{id} {action}.</b>\n\nНапрямок: <b>{direction}</b>\nАктив: <b>{amount} {asset}</b>\nСума: <b>{total} UAH</b>\nСтатус: <b>{status}</b>.",
        "empty_orders": "Заявок поки немає.",
    },
    "en": {
        "welcome": "⭐ <b>P2P CAPITAL</b>  <code>PREMIUM</code>\n<blockquote>Welcome to the P2P request service.</blockquote>\n💎 <b>Quick access to exchange requests</b>\nChoose a section:",
        "buy_sell": "💱 Buy / Sell", "rates": "📊 Rates", "stock": "📦 Availability",
        "my_orders": "📋 My requests", "support": "🎧 Support", "reviews": "⭐ Reviews",
        "settings": "⚙️ Settings", "language": "🌐 Language",
        "choose_lang": "🌐 <b>Choose interface language</b>",
        "choose_direction": "💱 <b>Choose direction</b>",
        "buy": "🟢 Buy", "sell": "🔵 Sell", "choose_asset": "Choose an asset:",
        "amount": "✍️ Enter the amount of <b>{asset}</b>.\n\nExample: <code>25</code> or <code>12.5</code>",
        "bad_amount": "⚠️ Enter a valid number greater than zero.",
        "no_stock": "🔴 <b>{asset} is currently unavailable.</b>\n\nBuying this asset is temporarily unavailable. Try again later or contact the manager: @{manager}",
        "not_enough": "⚠️ <b>Insufficient availability.</b>\nRequested: <b>{requested} {asset}</b>\nAvailable: <b>{available} {asset}</b>\n\nEnter a lower amount or cancel.",
        "limit": "⚠️ The {direction} limit was exceeded: <b>{limit} UAH</b>.\nReduce the request amount and try again.",
        "confirm": "🧾 <b>REVIEW YOUR REQUEST</b>\n\n<b>Direction:</b> {direction}\n<b>Asset:</b> {asset}\n<b>Quantity:</b> {amount} {asset}\n<b>Rate:</b> {rate} UAH\n<b>Estimated total:</b> {total} UAH\n\n<blockquote>This is a preliminary request. It is not confirmed until an operator responds.</blockquote>",
        "created": "✅ <b>Request #{id} has been sent to the administrator.</b>\n\nThe operator will contact you on Telegram. Never send passwords, verification codes, or private keys.",
        "cancel": "Request cancelled.", "confirm_btn": "✅ Send request",
        "no_orders": "You have no requests yet.", "status": "Status",
        "stock_empty": "Availability has not been set by an administrator yet.",
        "support_prompt": "💬 Send a message. It will be forwarded to the administrator with your Telegram profile.",
        "support_sent": "✅ Message sent to the administrator. Ticket ID: #{id}.",
        "admin_only": "⛔ This feature is for administrators only.",
        "admin": "🔐 Admin panel", "admin_orders": "📋 Recent requests",
        "admin_rates": "📊 Change rates", "admin_stock": "📦 Change availability",
        "admin_limits": "⚖️ Buy / sell limits",
        "enter_limits": "Send one line to change a limit:\n<code>BUY 10000</code> or <code>SELL 20000</code>\n\nThe amount is in UAH. Each limit can be changed separately.",
        "limits_saved": "✅ {direction} limit set to <b>{limit} UAH</b>.",
        "enter_rate": "Send one line:\n<code>USDT 45 43</code>\nor <code>GRAM 66 61</code>\n\nFormat: ASSET BUY_RATE SELL_RATE",
        "rate_saved": "✅ Rates updated.",
        "enter_stock": "Send one line:\n<code>USDT 1500</code>\nor <code>GRAM 25000</code>\n\nSet 0 to disable buying this asset.",
        "stock_saved": "✅ Availability updated.",
        "support_contact": "Manager: @{name}",
        "reviews_text": "⭐ Open the reviews channel:",
        "language_saved": "✅ Language saved.",
        "demo_notice": "⚠️ <b>Important:</b> this bot collects requests and forwards them to an operator. It does not accept payments or execute transfers.",
"profile": "👤 Profile", "edit_nick": "✏️ Change nickname", "enter_nick": "Enter a new nickname (up to 24 characters):", "nick_saved": "✅ Nickname updated.", "subscription_required": "🔒 Subscribe to @shop_p2p_capital and tap “Check subscription”.", "maintenance": "🛠 The bot is temporarily under maintenance. Please try again later.",
                "admin_home": "🔐 <b>P2P CAPITAL · ADMIN</b>\n\nChoose an action:",
        "admin_new": "🆕 <b>NEW REQUEST #{id}</b>",
        "admin_ticket": "🎧 <b>NEW SUPPORT MESSAGE #{id}</b>",
        "admin_reply_usage": "Reply to a client: <code>/reply USER_ID message text</code>\n\nThe user ID and username are shown in the notification.",
        "reply_ok": "✅ Message sent to the user.",
        "reply_fail": "Could not send the message. Check the Telegram ID and whether the user has started the bot.",
        "status_help": "Usage: <code>/status ORDER_ID NEW|ACCEPTED|PROCESSING|COMPLETED|CANCELLED|REJECTED</code>",
        "status_updated": "✅ Request #{id} status changed to <b>{status}</b>.",
        "user_status": "🔔 <b>Your request #{id} was {action}.</b>\n\nDirection: <b>{direction}</b>\nAsset: <b>{amount} {asset}</b>\nTotal: <b>{total} UAH</b>\nStatus: <b>{status}</b>.",
        "empty_orders": "No requests yet.",
    }
}

def premium_text(text: str) -> str:
    """Use configured Telegram custom emoji IDs; fall back to normal Unicode emoji."""
    for fallback, emoji_id in PREMIUM_EMOJI_IDS.items():
        if emoji_id and emoji_id.isdigit():
            text = text.replace(fallback, f'<tg-emoji emoji-id="{emoji_id}">{fallback}</tg-emoji>')
    return text

async def edit_screen(message: Message, text: str, reply_markup=None):
    """Edit a photo-caption menu or a regular text message without sending clutter."""
    text = premium_text(text)
    if message.photo:
        await message.edit_caption(caption=text, reply_markup=reply_markup)
    else:
        await message.edit_text(text, reply_markup=reply_markup)

async def show_main_menu(message: Message, uid: int):
    caption = premium_text(t(uid, "welcome") + "\n\n" + t(uid, "demo_notice"))
    if MENU_IMAGE.exists():
        await message.answer_photo(FSInputFile(MENU_IMAGE), caption=caption, reply_markup=main_kb(uid))
    else:
        await message.answer(caption, reply_markup=main_kb(uid))

def now():
    return datetime.now(timezone.utc).isoformat()

def connect():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(DB_PATH, timeout=20)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys=ON")
    return con

def init_db():
    with connect() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS users(
            telegram_id INTEGER PRIMARY KEY, username TEXT, first_name TEXT, nick TEXT,
            premium_badge INTEGER NOT NULL DEFAULT 0, language TEXT NOT NULL DEFAULT 'ru', created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS bot_settings(key TEXT PRIMARY KEY, value TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS rates(
            asset TEXT PRIMARY KEY, buy_rate TEXT NOT NULL, sell_rate TEXT NOT NULL, updated_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS inventory(
            asset TEXT PRIMARY KEY, quantity TEXT NOT NULL DEFAULT '0', enabled INTEGER NOT NULL DEFAULT 0,
            updated_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS orders(
            id TEXT PRIMARY KEY, telegram_id INTEGER NOT NULL, direction TEXT NOT NULL,
            asset TEXT NOT NULL CHECK(asset IN ('USDT','GRAM')), amount TEXT NOT NULL,
            rate TEXT NOT NULL, total_uah TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'NEW',
            created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS tickets(
            id TEXT PRIMARY KEY, telegram_id INTEGER NOT NULL, message TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'OPEN', created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS ticket_messages(
            id INTEGER PRIMARY KEY AUTOINCREMENT, ticket_id TEXT NOT NULL, sender TEXT NOT NULL,
            message TEXT NOT NULL, created_at TEXT NOT NULL,
            FOREIGN KEY(ticket_id) REFERENCES tickets(id)
        );
        CREATE TABLE IF NOT EXISTS order_limits(
            direction TEXT PRIMARY KEY CHECK(direction IN ('BUY','SELL')),
            max_uah TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        """)
        c.execute("INSERT OR IGNORE INTO bot_settings VALUES('maintenance','0')")
        # Safe migration for databases created by previous bot versions.
        order_cols = {r[1] for r in c.execute("PRAGMA table_info(orders)")}
        if "amount_currency" not in order_cols: c.execute("ALTER TABLE orders ADD COLUMN amount_currency TEXT NOT NULL DEFAULT 'ASSET'")
        if "input_amount" not in order_cols: c.execute("ALTER TABLE orders ADD COLUMN input_amount TEXT NOT NULL DEFAULT '0'")
        ticket_cols = {r[1] for r in c.execute("PRAGMA table_info(tickets)")}
        if "order_id" not in ticket_cols: c.execute("ALTER TABLE tickets ADD COLUMN order_id TEXT")
        # Preserve the first message of tickets created by older bot versions.
        for ticket in c.execute("SELECT id,message,created_at FROM tickets WHERE id NOT IN (SELECT ticket_id FROM ticket_messages)").fetchall():
            c.execute("INSERT INTO ticket_messages(ticket_id,sender,message,created_at) VALUES(?,?,?,?)", (ticket['id'],'USER',ticket['message'],ticket['created_at']))
        cols = {r[1] for r in c.execute("PRAGMA table_info(users)")}
        if "nick" not in cols: c.execute("ALTER TABLE users ADD COLUMN nick TEXT")
        if "premium_badge" not in cols: c.execute("ALTER TABLE users ADD COLUMN premium_badge INTEGER NOT NULL DEFAULT 0")
        c.execute("INSERT OR IGNORE INTO order_limits VALUES('BUY','10000',?)", (now(),))
        c.execute("INSERT OR IGNORE INTO order_limits VALUES('SELL','10000',?)", (now(),))
        for asset, buy, sell in [("USDT","45","43"),("GRAM","66","61")]:
            c.execute("INSERT OR IGNORE INTO rates VALUES(?,?,?,?)", (asset,buy,sell,now()))
            c.execute("INSERT OR IGNORE INTO inventory VALUES(?,?,?,?)", (asset,"0",0,now()))

def ensure_user(user):
    with connect() as c:
        c.execute("""INSERT INTO users(telegram_id,username,first_name,language,created_at)
        VALUES(?,?,?,?,?) ON CONFLICT(telegram_id) DO UPDATE SET
        username=excluded.username, first_name=excluded.first_name""",
        (user.id, user.username, user.first_name, "ru", now()))

def lang(uid):
    with connect() as c:
        row = c.execute("SELECT language FROM users WHERE telegram_id=?", (uid,)).fetchone()
    return row["language"] if row and row["language"] in LANGS else "ru"

def t(uid, key):
    return LANGS[lang(uid)][key]

def fmt_num(value):
    d = Decimal(str(value))
    return format(d.normalize(), "f")

def get_order_limit(direction: str) -> Decimal:
    with connect() as c:
        row = c.execute("SELECT max_uah FROM order_limits WHERE direction=?", (direction,)).fetchone()
    return Decimal(row["max_uah"]) if row else Decimal("0")

def limit_message(uid: int, direction: str, limit: Decimal) -> str:
    direction_label = t(uid, "buy") if direction == "BUY" else t(uid, "sell")
    return t(uid, "limit").format(direction=direction_label, limit=fmt_num(limit))

def user_profile(uid, username, first_name):
    name = f"@{escape(username)}" if username else "username отсутствует"
    first = escape(first_name or "без имени")
    return f"<a href=\"tg://user?id={uid}\">{first}</a> · {name}\n<code>{uid}</code>"

def order_status_label(status: str) -> str:
    return {
        "NEW": "🕒 Ожидает рассмотрения",
        "ACCEPTED": "🟢 Принята · в процессе",
        "PROCESSING": "🟢 В процессе",
        "COMPLETED": "✅ Выполнена",
        "REJECTED": "❌ Отклонена",
        "CANCELLED": "✖️ Отменена",
    }.get(status, status)


def get_order(order_id: str):
    with connect() as c:
        return c.execute("SELECT * FROM orders WHERE id=?", (order_id,)).fetchone()


def complete_order(order_id: str):
    """Finalize once; update stock and status atomically."""
    with connect() as c:
        c.execute("BEGIN IMMEDIATE")
        order = c.execute("SELECT * FROM orders WHERE id=?", (order_id,)).fetchone()
        if not order:
            return None, "NOT_FOUND"
        if order["status"] not in {"ACCEPTED", "PROCESSING"}:
            return order, "BAD_STATUS"
        amount = Decimal(order["amount"])
        inv = c.execute("SELECT * FROM inventory WHERE asset=?", (order["asset"],)).fetchone()
        current = Decimal(inv["quantity"]) if inv else Decimal("0")
        # BUY removes crypto from shop stock; SELL adds crypto to shop stock.
        updated = current - amount if order["direction"] == "BUY" else current + amount
        if updated < 0:
            return order, "NOT_ENOUGH_STOCK"
        c.execute(
            "UPDATE inventory SET quantity=?, enabled=?, updated_at=? WHERE asset=?",
            (str(updated), int(updated > 0), now(), order["asset"])
        )
        c.execute(
            "UPDATE orders SET status='COMPLETED' WHERE id=? AND status IN ('ACCEPTED','PROCESSING')",
            (order_id,)
        )
        return order, "OK"


def user_order_card(order):
    direction = "Покупка" if order["direction"] == "BUY" else "Продажа"
    return (
        f"📋 <b>ЗАЯВКА #{escape(order['id'])}</b>\n\n"
        f"Направление: <b>{direction}</b>\n"
        f"Актив: <b>{escape(order['asset'])}</b>\n"
        f"Количество: <b>{fmt_num(order['amount'])} {escape(order['asset'])}</b>\n"
        f"Сумма: <b>{fmt_num(order['total_uah'])} UAH</b>\n"
        f"Статус: <b>{order_status_label(order['status'])}</b>"
    )


def setting(key: str, default="0"):
    with connect() as c:
        row = c.execute("SELECT value FROM bot_settings WHERE key=?", (key,)).fetchone()
    return row["value"] if row else default

def set_setting(key: str, value: str):
    with connect() as c:
        c.execute("INSERT INTO bot_settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (key,value))

async def is_subscribed(bot: Bot, uid: int) -> bool:
    try:
        member = await bot.get_chat_member(REQUIRED_CHANNEL, uid)
        return member.status in {"member", "administrator", "creator"}
    except Exception:
        log.exception("Subscription check failed; ensure bot is admin/member of %s", REQUIRED_CHANNEL)
        return False

def subscription_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="📢 Подписаться", url="https://t.me/shop_p2p_capital")],[InlineKeyboardButton(text="✅ Проверить подписку", callback_data="sub:check")]])

def bot_profile_url(uid: int) -> str:
    if not BOT_USERNAME:
        return "https://t.me/"
    return f"https://t.me/{BOT_USERNAME}?start=profile_{uid}"


def share_profile_url(uid: int) -> str:
    """Open Telegram's share chooser with the bot's internal profile deep link."""
    profile_url = bot_profile_url(uid)
    share_text = "Мой профиль в P2P CAPITAL ⭐"
    return (
        "https://t.me/share/url?url=" + quote(profile_url, safe="")
        + "&text=" + quote(share_text, safe="")
    )

async def profile_text(uid: int):
    with connect() as c:
        u=c.execute("SELECT * FROM users WHERE telegram_id=?",(uid,)).fetchone()
        bought = {asset: c.execute(
            "SELECT COALESCE(SUM(CAST(amount AS REAL)),0) FROM orders "
            "WHERE telegram_id=? AND direction='BUY' AND asset=? AND status='COMPLETED'",
            (uid, asset)).fetchone()[0] for asset in ("USDT", "GRAM")}
        sold = {asset: c.execute(
            "SELECT COALESCE(SUM(CAST(amount AS REAL)),0) FROM orders "
            "WHERE telegram_id=? AND direction='SELL' AND asset=? AND status='COMPLETED'",
            (uid, asset)).fetchone()[0] for asset in ("USDT", "GRAM")}
    display=escape(u["nick"] or u["first_name"] or "Без имени")
    badge=" ☑️" if u["premium_badge"] else ""
    joined=(u["created_at"] or "")[:10]
    return (
        f"👤 <b>ПРОФИЛЬ</b>{badge}\n\nИмя: <b>{display}</b>{badge}\n"
        f"ID: <code>{uid}</code>\nВ боте с: <b>{joined}</b>\n\n"
        f"🟢 Куплено: <b>{fmt_num(bought['USDT'])} USDT</b> · <b>{fmt_num(bought['GRAM'])} GRAM</b>\n"
        f"🔵 Продано: <b>{fmt_num(sold['USDT'])} USDT</b> · <b>{fmt_num(sold['GRAM'])} GRAM</b>"
    )


def main_kb(uid):
    L = LANGS[lang(uid)]
    # Telegram inline-button labels accept regular Unicode emoji, but not
    # Premium custom-emoji entities. Premium custom emoji are used in the
    # menu caption; buttons keep matching standard emoji as a safe fallback.
    rows = [
        [(f"💱 {L['buy_sell'].split(' ', 1)[-1]}", "menu:buy_sell"),
         (f"📊 {L['rates'].split(' ', 1)[-1]}", "menu:rates")],
        [(f"📦 {L['stock'].split(' ', 1)[-1]}", "menu:stock"),
         (f"📋 {L['my_orders'].split(' ', 1)[-1]}", "menu:my_orders")],
        [(f"🎧 {L['support'].split(' ', 1)[-1]}", "menu:support"),
         (f"💬 {L['reviews'].split(' ', 1)[-1]}", "menu:reviews")],
        [(f"👤 {L['profile']}", "menu:profile")],
        [(f"⚙️ {L['settings'].split(' ', 1)[-1]}", "menu:settings"),
         (f"🌐 {L['language'].split(' ', 1)[-1]}", "menu:language")],
    ]
    if MINI_APP_URL:
        rows.insert(0, [("✨ Открыть P2P CAPITAL Mini App", "webapp:open")])
    if uid in ADMIN_IDS:
        rows.append([(L["admin"], "menu:admin")])
    markup = ikb(rows)
    if MINI_APP_URL:
        markup.inline_keyboard.insert(0, [InlineKeyboardButton(text="✨ Открыть P2P CAPITAL Mini App", web_app=WebAppInfo(url=MINI_APP_URL))])
        # Remove the placeholder callback row inserted above.
        markup.inline_keyboard.pop(1)
    return markup


def ikb(rows):
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=label, callback_data=data) for label,data in row]
        for row in rows
    ])

def mini_app_notice_kb():
    if not MINI_APP_URL:
        return None
    return InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(
        text="✨ Открыть P2P CAPITAL Mini App", web_app=WebAppInfo(url=MINI_APP_URL)
    )]])

class Flow(StatesGroup):
    direction = State()
    asset = State()
    amount = State()
    nick = State()
    admin_badge = State()
    confirm = State()
    support = State()
    rate = State()
    stock = State()
    limits = State()
    admin_support_reply = State()
    admin_order_reply = State()

def is_state(current, state):
    return current == state.state

async def start(m: Message, state: FSMContext):
    await state.clear()
    ensure_user(m.from_user)
    # /start opens the main menu directly; language is changed in Settings.
    try:
        await m.delete()
    except Exception:
        pass
    payload = (m.text or "").split(maxsplit=1)
    if len(payload) > 1 and payload[1].startswith("profile_"):
        target_raw = payload[1][8:]
        if target_raw.isdigit():
            target_id = int(target_raw)
            with connect() as c:
                exists = c.execute("SELECT 1 FROM users WHERE telegram_id=?", (target_id,)).fetchone()
            if exists:
                if not await is_subscribed(m.bot, m.from_user.id):
                    await m.answer(t(m.from_user.id, "subscription_required"), reply_markup=subscription_keyboard()); return
                if m.from_user.id not in ADMIN_IDS and setting("maintenance") == "1":
                    await m.answer(t(m.from_user.id, "maintenance")); return
                await m.answer(premium_text(await profile_text(target_id)), reply_markup=ikb([[ ("👤 Мой профиль", "menu:profile") ],[("🏠 В меню", "menu:home")]]))
                return
    if not await is_subscribed(m.bot, m.from_user.id):
        await m.answer(t(m.from_user.id,"subscription_required"), reply_markup=subscription_keyboard()); return
    if m.from_user.id not in ADMIN_IDS and setting("maintenance") == "1":
        await m.answer(t(m.from_user.id, "maintenance")); return
    await show_main_menu(m, m.from_user.id)

async def choose_language(cq: CallbackQuery):
    selected = cq.data.split(":")[1]
    with connect() as c:
        c.execute("UPDATE users SET language=? WHERE telegram_id=?", (selected,cq.from_user.id))
    await edit_screen(cq.message, LANGS[selected]["welcome"] + "\n\n" + LANGS[selected]["demo_notice"],
                               reply_markup=main_kb(cq.from_user.id))
    await cq.answer(LANGS[selected]["language_saved"])

async def notify_admins(bot: Bot, text: str, reply_markup=None):
    for admin_id in ADMIN_IDS:
        try:
            await bot.send_message(admin_id, text, reply_markup=reply_markup)
        except Exception:
            log.exception("Cannot notify admin %s", admin_id)

async def broadcast_maintenance(bot: Bot, enabled: bool):
    """Send a maintenance-start/end notice to all registered users."""
    with connect() as c:
        ids = [row[0] for row in c.execute("SELECT telegram_id FROM users").fetchall()]
    texts = {
        True: {
            "ru": "🛠 <b>P2P CAPITAL временно на технических работах.</b>\n\nСервис скоро снова будет доступен.",
            "uk": "🛠 <b>P2P CAPITAL тимчасово на технічних роботах.</b>\n\nСервіс скоро знову буде доступний.",
            "en": "🛠 <b>P2P CAPITAL is temporarily under maintenance.</b>\n\nThe service will be available again soon.",
        },
        False: {
            "ru": "✅ <b>Технические работы завершены!</b>\n\nP2P CAPITAL снова работает.",
            "uk": "✅ <b>Технічні роботи завершено!</b>\n\nP2P CAPITAL знову працює.",
            "en": "✅ <b>Maintenance is complete!</b>\n\nP2P CAPITAL is back online.",
        },
    }
    for user_id in ids:
        try:
            await bot.send_message(user_id, texts[enabled].get(lang(user_id), texts[enabled]["ru"]))
        except Exception:
            log.info("Maintenance notice could not be delivered to %s", user_id)

async def handle_text(m: Message, state: FSMContext):
    uid = m.from_user.id
    txt = (m.text or "").strip()
    L = LANGS[lang(uid)]
    current = await state.get_state()
    # Remove typed input after receiving it; bot replies and inline controls remain.
    try:
        await m.delete()
    except Exception:
        pass

    if uid not in ADMIN_IDS:
        if not await is_subscribed(m.bot, uid):
            await m.answer(t(uid,"subscription_required"), reply_markup=subscription_keyboard()); return
        if setting("maintenance") == "1":
            await m.answer(t(uid,"maintenance")); return

    if txt in {L["language"], L["settings"]}:
        await m.answer(t(uid,"choose_lang"), reply_markup=ikb([[("🇺🇦 Українська","lang:uk"),("🇷🇺 Русский","lang:ru"),("🇬🇧 English","lang:en")]])); return

    if txt == L["buy_sell"]:
        await state.clear()
        await state.set_state(Flow.direction)
        await m.answer(t(uid,"choose_direction"), reply_markup=ikb([[(L["buy"],"dir:BUY"),(L["sell"],"dir:SELL")],[("⬅️ В меню","menu:home")]])); return

    if txt == L["rates"]:
        with connect() as c:
            rows = c.execute("SELECT * FROM rates ORDER BY asset").fetchall()
        body = "📊 <b>P2P CAPITAL · КУРСЫ</b>\n\n" + "\n\n".join(
            f"💠 <b>{r['asset']}</b>\nПокупка: <b>{r['buy_rate']} UAH</b>\nПродажа: <b>{r['sell_rate']} UAH</b>"
            for r in rows)
        await m.answer(body); return

    if txt == L["stock"]:
        with connect() as c:
            rows = c.execute("SELECT * FROM inventory ORDER BY asset").fetchall()
        body = "📦 <b>P2P CAPITAL · НАЛИЧИЕ</b>\n\n" + "\n\n".join(
            f"💠 <b>{r['asset']}</b>\n" + (f"🟢 Доступно: <b>{r['quantity']} {r['asset']}</b>" if r["enabled"] and Decimal(r["quantity"]) > 0 else "🔴 Сейчас нет в наличии")
            for r in rows)
        await m.answer(body); return

    if txt == L["my_orders"]:
        with connect() as c:
            rows = c.execute(
                "SELECT * FROM orders WHERE telegram_id=? ORDER BY created_at DESC LIMIT 10",
                (uid,)
            ).fetchall()
        if not rows:
            await m.answer(t(uid, "no_orders"))
            return
        body = "📋 <b>ВАШИ ЗАЯВКИ</b>\n\nВыберите заявку, чтобы посмотреть подробности и статус."
        order_buttons = [
            [(f"#{r['id']} · {r['direction']} · {r['amount']} {r['asset']}", f"userorder:{r['id']}")]
            for r in rows
        ]
        order_buttons.append([("⬅️ В меню", "menu:home")])
        await m.answer(body, reply_markup=ikb(order_buttons))
        return

    if txt == L.get("profile", "👤 Профиль"):
        await m.answer(await profile_text(uid), reply_markup=ikb([[ (L.get("edit_nick","✏️ Изменить ник"),"profile:nick") ],[("⬅️ В меню","menu:home")]])); return

    if txt == L["support"]:
        await state.set_state(Flow.support)
        await m.answer(t(uid,"support_prompt"), reply_markup=ikb([[ ("⬅️ В меню","menu:home") ]])); return

    if txt == L["reviews"]:
        await m.answer(t(uid,"reviews_text"), reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="⭐ Открыть отзывы", url=REVIEWS_URL)]
        ])); return

    if txt == L["admin"] and uid in ADMIN_IDS:
        await m.answer(premium_text(t(uid,"admin_home")), reply_markup=ikb([
            [(L["admin_orders"],"adm:orders")],
            [(L["admin_rates"],"adm:rates"),(L["admin_stock"],"adm:stock")],
            [(L["admin_limits"],"adm:limits")],
            [("🛠 Тех работы: ВКЛ/ВЫКЛ","adm:maintenance")],
            [("☑️ Выдать/снять галочку","adm:badge")]
        ])); return

    if is_state(current, Flow.amount):
        data = await state.get_data()
        try:
            amount = Decimal(txt.replace(",", "."))
            if not amount.is_finite() or amount <= 0:
                raise InvalidOperation
        except (InvalidOperation, ValueError):
            await m.answer(t(uid,"bad_amount")); return

        asset, direction = data["asset"], data["direction"]
        with connect() as c:
            rate_row = c.execute("SELECT * FROM rates WHERE asset=?", (asset,)).fetchone()
            inv = c.execute("SELECT * FROM inventory WHERE asset=?", (asset,)).fetchone()
        rate = Decimal(rate_row["buy_rate"] if direction == "BUY" else rate_row["sell_rate"])
        if rate <= 0:
            await m.answer("⚠️ Для цього активу курс ще не налаштований адміністратором."); return
        currency=data.get("amount_currency", "asset")
        entered_amount=amount
        if currency == "uah":
            amount=(amount/rate).quantize(Decimal("0.000001"),rounding=ROUND_HALF_UP)
        if direction == "BUY":
            available = Decimal(inv["quantity"]) if inv and inv["enabled"] else Decimal("0")
            if available <= 0:
                await state.clear()
                await m.answer(t(uid,"no_stock").format(asset=asset,manager=SUPPORT_USERNAME), reply_markup=main_kb(uid)); return
            if amount > available:
                await m.answer(t(uid,"not_enough").format(requested=fmt_num(amount),asset=asset,available=fmt_num(available))); return

        if rate <= 0:
            await m.answer("⚠️ Для цього активу курс ще не налаштований адміністратором."); return
        total = (amount * rate).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        current_limit = get_order_limit(direction)
        if total > current_limit:
            await m.answer(limit_message(uid, direction, current_limit)); return

        await state.update_data(amount=str(amount), input_amount=str(entered_amount), rate=str(rate), total=str(total))
        await state.set_state(Flow.confirm)
        direction_label = L["buy"] if direction == "BUY" else L["sell"]
        await m.answer(t(uid,"confirm").format(direction=direction_label,asset=asset,amount=fmt_num(amount),rate=fmt_num(rate),total=fmt_num(total)),
            reply_markup=ikb([[(t(uid,"confirm_btn"),"order:confirm")],[(t(uid,"cancel"),"order:cancel")],[("⬅️ В меню","menu:home")]])); return

    if is_state(current, Flow.support):
        if not txt:
            await m.answer(t(uid,"support_prompt"), reply_markup=ikb([[ ("⬅️ В меню","menu:home") ]])); return
        ticket_id = uuid.uuid4().hex[:8].upper()
        with connect() as c:
            stamp=now()
            c.execute("INSERT INTO tickets(id,telegram_id,message,status,created_at) VALUES(?,?,?,'OPEN',?)",(ticket_id,uid,txt,stamp))
            c.execute("INSERT INTO ticket_messages(ticket_id,sender,message,created_at) VALUES(?,?,?,?)",(ticket_id,'USER',txt,stamp))
        profile = user_profile(uid,m.from_user.username,m.from_user.first_name)
        admin_text = f"{t(uid,'admin_ticket').format(id=ticket_id)}\n\n👤 <b>Клиент:</b> {profile}\n\n💬 <b>Сообщение:</b>\n{escape(txt)}\n\n{t(uid,'admin_reply_usage')}"
        await notify_admins(m.bot,admin_text,reply_markup=ikb([[("✉️ Ответить клиенту",f"supportreply:{ticket_id}:{uid}")]]))
        await state.clear()
        await m.answer(t(uid,"support_sent").format(id=ticket_id), reply_markup=main_kb(uid)); return

    if is_state(current, Flow.admin_order_reply) and uid in ADMIN_IDS:
        data = await state.get_data()
        target = int(data.get("order_reply_target", 0))
        order_id = data.get("order_reply_id", "")
        if not txt:
            await m.answer("Отправьте непустое сообщение клиенту.")
            return
        try:
            await m.bot.send_message(
                target,
                f"💬 <b>Сообщение менеджера P2P Capital по заявке #{escape(str(order_id))}</b>\n\n" + escape(txt)
            )
            await m.answer("✅ Сообщение отправлено клиенту.")
        except Exception:
            await m.answer(t(uid, "reply_fail"))
        await state.clear()
        return

    if is_state(current, Flow.admin_support_reply) and uid in ADMIN_IDS:
        data = await state.get_data()
        target = int(data.get("support_target", 0))
        try:
            await m.bot.send_message(target, "💬 <b>Ответ поддержки P2P Capital</b>\n\n" + escape(txt), reply_markup=ikb([[ ("✉️ Ответить поддержке","menu:support") ]]))
            await m.answer("✅ Ответ отправлен клиенту.")
        except Exception:
            await m.answer(t(uid,"reply_fail"))
        await state.clear(); return

    if is_state(current, Flow.nick):
        nick=txt.strip()
        if not nick or len(nick)>24 or any(ord(ch)<32 for ch in nick):
            await m.answer(t(uid,"enter_nick")); return
        with connect() as c: c.execute("UPDATE users SET nick=? WHERE telegram_id=?",(nick,uid))
        await state.clear(); await m.answer(t(uid,"nick_saved"),reply_markup=main_kb(uid)); return

    if is_state(current, Flow.admin_badge) and uid in ADMIN_IDS:
        parts=txt.split()
        if len(parts)!=2 or not parts[0].isdigit() or parts[1].lower() not in {"on","off","1","0","да","нет"}:
            await m.answer("Формат: USER_ID on/off"); return
        target=int(parts[0]); value=1 if parts[1].lower() in {"on","1","да"} else 0
        with connect() as c:
            exists=c.execute("SELECT telegram_id FROM users WHERE telegram_id=?",(target,)).fetchone()
            if not exists: await m.answer("Пользователь ещё не запускал бота."); return
            c.execute("UPDATE users SET premium_badge=? WHERE telegram_id=?",(value,target))
        await state.clear(); await m.answer("☑️ Галочка включена." if value else "Галочка снята.",reply_markup=main_kb(uid)); return

    if is_state(current, Flow.rate) and uid in ADMIN_IDS:
        try:
            asset,buy,sell = txt.upper().split()
            if asset not in {"USDT","GRAM"} or Decimal(buy) <= 0 or Decimal(sell) <= 0: raise ValueError
            with connect() as c:
                c.execute("UPDATE rates SET buy_rate=?,sell_rate=?,updated_at=? WHERE asset=?",(buy,sell,now(),asset))
            await state.clear(); await m.answer(t(uid,"rate_saved"), reply_markup=main_kb(uid))
        except Exception:
            await m.answer(t(uid,"enter_rate"))
        return

    if is_state(current, Flow.stock) and uid in ADMIN_IDS:
        try:
            asset,qty = txt.upper().split()
            q = Decimal(qty)
            if asset not in {"USDT","GRAM"} or not q.is_finite() or q < 0: raise ValueError
            with connect() as c:
                c.execute("UPDATE inventory SET quantity=?,enabled=?,updated_at=? WHERE asset=?",(str(q),int(q>0),now(),asset))
            await state.clear(); await m.answer(t(uid,"stock_saved"), reply_markup=main_kb(uid))
        except Exception:
            await m.answer(t(uid,"enter_stock"))
        return

    if is_state(current, Flow.limits) and uid in ADMIN_IDS:
        try:
            direction, raw_limit = txt.upper().split()
            limit = Decimal(raw_limit.replace(",", "."))
            if direction not in {"BUY", "SELL"} or not limit.is_finite() or limit <= 0:
                raise ValueError
            with connect() as c:
                c.execute(
                    "INSERT INTO order_limits(direction,max_uah,updated_at) VALUES(?,?,?) "
                    "ON CONFLICT(direction) DO UPDATE SET max_uah=excluded.max_uah, updated_at=excluded.updated_at",
                    (direction, str(limit), now())
                )
            await state.clear()
            await m.answer(
                t(uid, "limits_saved").format(
                    direction=("покупки" if direction == "BUY" else "продажи") if lang(uid) == "ru"
                    else ("купівлі" if direction == "BUY" else "продажу") if lang(uid) == "uk"
                    else ("buy" if direction == "BUY" else "sell"),
                    limit=fmt_num(limit)
                ),
                reply_markup=main_kb(uid)
            )
        except Exception:
            await m.answer(t(uid, "enter_limits"))
        return

async def callbacks(cq: CallbackQuery, state: FSMContext):
    uid, data = cq.from_user.id, cq.data
    if data == "sub:check":
        if await is_subscribed(cq.bot,uid):
            await edit_screen(cq.message,t(uid,"welcome")+"\n\n"+t(uid,"demo_notice"),reply_markup=main_kb(uid)); await cq.answer("Подписка подтверждена!")
        else: await cq.answer("Подписка не найдена. Подпишитесь и проверьте снова.",show_alert=True)
        return
    if uid not in ADMIN_IDS and (not await is_subscribed(cq.bot,uid) or setting("maintenance")=="1") and not data.startswith("menu:home"):
        if setting("maintenance")=="1": await cq.answer(t(uid,"maintenance"),show_alert=True)
        else: await cq.message.answer(t(uid,"subscription_required"),reply_markup=subscription_keyboard()); await cq.answer()
        return
    if data.startswith("menu:"):
        action = data.split(":", 1)[1]
        L = LANGS[lang(uid)]
        if action == "home":
            await state.clear()
            # If this is a notification, replace it with a fresh menu; if it's a menu/photo, edit it.
            if cq.message.photo:
                await edit_screen(cq.message, t(uid,"welcome") + "\n\n" + t(uid,"demo_notice"), reply_markup=main_kb(uid))
            else:
                try:
                    await cq.message.delete()
                except Exception:
                    pass
                await show_main_menu(cq.message, uid)
        elif action in {"settings", "language"}:
            await state.clear()
            await edit_screen(cq.message, t(uid,"choose_lang"), reply_markup=ikb([[ ("🇺🇦 Українська","lang:uk"), ("🇷🇺 Русский","lang:ru"), ("🇬🇧 English","lang:en") ], [("⬅️ В меню","menu:home")]]))
        elif action == "profile":
            await state.clear(); await edit_screen(cq.message, await profile_text(uid), reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text=L.get("edit_nick", "✏️ Изменить ник"), callback_data="profile:nick")],
                [InlineKeyboardButton(text="📤 Поделиться профилем", url=share_profile_url(uid))],
                [InlineKeyboardButton(text="⬅️ В меню", callback_data="menu:home")]
            ]))
        elif action == "buy_sell":
            await state.clear(); await state.set_state(Flow.direction)
            await edit_screen(cq.message, t(uid,"choose_direction"), reply_markup=ikb([[(L["buy"],"dir:BUY"),(L["sell"],"dir:SELL")],[("⬅️ Назад","menu:home")]]))
        elif action == "rates":
            with connect() as c: rows = c.execute("SELECT * FROM rates ORDER BY asset").fetchall()
            body = "📊 <b>P2P CAPITAL · КУРСЫ</b>\n\n" + "\n\n".join(f"💠 <b>{r['asset']}</b>\nПокупка: <b>{r['buy_rate']} UAH</b>\nПродажа: <b>{r['sell_rate']} UAH</b>" for r in rows)
            await edit_screen(cq.message, body, reply_markup=ikb([[ ("⬅️ В меню","menu:home") ]]))
        elif action == "stock":
            with connect() as c: rows = c.execute("SELECT * FROM inventory ORDER BY asset").fetchall()
            body = "📦 <b>P2P CAPITAL · НАЛИЧИЕ</b>\n\n" + "\n\n".join(f"💠 <b>{r['asset']}</b>\n" + (f"🟢 Доступно: <b>{r['quantity']} {r['asset']}</b>" if r["enabled"] and Decimal(r["quantity"]) > 0 else "🔴 Сейчас нет в наличии") for r in rows)
            await edit_screen(cq.message, body, reply_markup=ikb([[ ("⬅️ В меню","menu:home") ]]))
        elif action == "my_orders":
            with connect() as c:
                rows = c.execute("SELECT * FROM orders WHERE telegram_id=? ORDER BY created_at DESC LIMIT 10",(uid,)).fetchall()
            body = t(uid,"no_orders") if not rows else (
                "📋 <b>ВАШИ ЗАЯВКИ</b>\n\nВыберите заявку, чтобы посмотреть подробности и статус."
            )
            buttons = [
                [(f"#{r['id']} · {r['direction']} · {r['amount']} {r['asset']}", f"userorder:{r['id']}")]
                for r in rows
            ]
            buttons.append([("⬅️ В меню", "menu:home")])
            await edit_screen(cq.message, body, reply_markup=ikb(buttons))
        elif action == "support":
            await state.set_state(Flow.support)
            await edit_screen(cq.message, "🎧 <b>ПОДДЕРЖКА P2P CAPITAL</b>\n\n" + t(uid,"support_prompt") + "\n\nВаши сообщения и ответы менеджера будут идти в этой переписке.", reply_markup=ikb([[ ("✖️ Закрыть","support:close") ],[("⬅️ В меню","menu:home")]]))
        elif action == "reviews":
            await edit_screen(cq.message, t(uid,"reviews_text"), reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="⭐ Открыть отзывы",url=REVIEWS_URL)],[InlineKeyboardButton(text="⬅️ В меню",callback_data="menu:home")]]))
        elif action == "admin" and uid in ADMIN_IDS:
            with connect() as c:
                total_orders = c.execute("SELECT COUNT(*) FROM orders").fetchone()[0]
                new_orders = c.execute("SELECT COUNT(*) FROM orders WHERE status='NEW'").fetchone()[0]
                open_tickets = c.execute("SELECT COUNT(*) FROM tickets WHERE status='OPEN'").fetchone()[0]
                users_total = c.execute("SELECT COUNT(*) FROM users").fetchone()[0]
            dashboard = (
                "🔐 <b>P2P CAPITAL · CONTROL CENTER</b>\n"
                "<i>Панель управления сервисом</i>\n\n"
                "<blockquote>📈 <b>ОБЩАЯ СТАТИСТИКА</b>\n"
                f"👥 Пользователей: <b>{users_total}</b>\n"
                f"📋 Всего заявок: <b>{total_orders}</b>\n"
                f"🆕 Новых заявок: <b>{new_orders}</b>\n"
                f"🎧 Открытых обращений: <b>{open_tickets}</b></blockquote>\n"
                "Выберите нужный инструмент:")
            await edit_screen(cq.message, dashboard, reply_markup=ikb([
                [("📋 Заявки", "adm:orders"), ("🎧 Поддержка", "adm:tickets")],
                [("📊 Курсы", "adm:rates"), ("📦 Остатки", "adm:stock")],
                [("⚖️ Лимиты", "adm:limits")],
                [("🛠 Тех работы: ВКЛ/ВЫКЛ", "adm:maintenance"), ("☑️ Галочка", "adm:badge")],
                [("🔄 Обновить", "menu:admin")],
                [("⬅️ В главное меню", "menu:home")]
            ]))
        await cq.answer(); return
    if data == "notice:close":
        try:
            await cq.message.delete()
        except Exception:
            pass
        await show_main_menu(cq.message, uid)
        await cq.answer("Закрыто.")
        return
    if data == "support:close":
        await state.clear()
        await edit_screen(cq.message, t(uid,"welcome") + "\n\n" + t(uid,"demo_notice"), reply_markup=main_kb(uid))
        await cq.answer(); return
    if data.startswith("supportreply:"):
        if uid not in ADMIN_IDS:
            await cq.answer(t(uid,"admin_only"),show_alert=True); return
        _, ticket_id, target = data.split(":",2)
        await state.set_state(Flow.admin_support_reply)
        await state.update_data(support_target=int(target), ticket_id=ticket_id)
        await cq.message.reply("✉️ <b>Режим ответа в поддержку</b>\nОтправьте следующим сообщением текст клиенту. Для выхода используйте /cancel.")
        await cq.answer(); return
    if data.startswith("lang:"):
        await choose_language(cq); return
    if data.startswith("dir:"):
        await state.update_data(direction=data.split(":")[1])
        await state.set_state(Flow.asset)
        await edit_screen(cq.message, t(uid,"choose_asset"), reply_markup=ikb([ [("USDT","asset:USDT"),("GRAM","asset:GRAM")],[("⬅️ В меню","menu:home")] ]))
        await cq.answer(); return
    if data.startswith("asset:"):
        asset = data.split(":")[1]
        if asset not in {"USDT","GRAM"}:
            await cq.answer("Недоступный актив", show_alert=True); return
        data_state = await state.get_data()
        if data_state.get("direction") == "BUY":
            with connect() as c:
                inv = c.execute("SELECT * FROM inventory WHERE asset=?", (asset,)).fetchone()
            if not inv or not inv["enabled"] or Decimal(inv["quantity"]) <= 0:
                await state.clear()
                await edit_screen(cq.message, t(uid,"no_stock").format(asset=asset,manager=SUPPORT_USERNAME), reply_markup=ikb([[ ("⬅️ В меню","menu:home") ]]))
                await cq.answer(); return
        await state.update_data(asset=asset)
        await state.set_state(Flow.amount)
        with connect() as c: rr=c.execute("SELECT * FROM rates WHERE asset=?",(asset,)).fetchone()
        rate=rr["buy_rate"] if data_state.get("direction")=="BUY" else rr["sell_rate"]
        await edit_screen(cq.message, f"📊 Текущий курс: <b>1 {asset} = {rate} UAH</b>\n\nВыберите, в какой валюте указать сумму:", reply_markup=ikb([[ (f"{asset}","amountcurrency:asset"),("🇺🇦 UAH","amountcurrency:uah") ],[("⬅️ В меню","menu:home")]]))
        await cq.answer(); return
    if data.startswith("amountcurrency:"):
        currency=data.split(":",1)[1]
        await state.update_data(amount_currency=currency)
        d=await state.get_data(); asset=d["asset"]; direction=d["direction"]
        with connect() as c: rr=c.execute("SELECT * FROM rates WHERE asset=?",(asset,)).fetchone()
        rate=Decimal(rr["buy_rate"] if direction=="BUY" else rr["sell_rate"])
        unit=asset if currency=="asset" else "UAH"
        prompt=f"✍️ Введите сумму в <b>{unit}</b>.\n\nКурс сейчас: <b>1 {asset} = {fmt_num(rate)} UAH</b>\n"
        await edit_screen(cq.message,prompt,reply_markup=ikb([[ ("⬅️ В меню","menu:home")]])); await cq.answer(); return
    if data.startswith("profile:"):
        if data=="profile:nick":
            await state.set_state(Flow.nick); await cq.message.answer(t(uid,"enter_nick")); await cq.answer(); return
    if data == "order:cancel":
        await state.clear()
        # Replace the confirmation screen with the main menu (no extra message).
        await edit_screen(cq.message, t(uid,"welcome") + "\n\n" + t(uid,"demo_notice"), reply_markup=main_kb(uid))
        await cq.answer(t(uid, "cancel")); return
    if data == "order:confirm":
        d = await state.get_data()
        if not d or "asset" not in d:
            await cq.answer("Заявка устарела. Начните заново.", show_alert=True); return
        order_id = uuid.uuid4().hex[:10].upper()
        # Recheck inventory and limits at confirmation time to avoid stale availability.
        with connect() as c:
            if d["direction"] == "BUY":
                inv = c.execute("SELECT * FROM inventory WHERE asset=?", (d["asset"],)).fetchone()
                available = Decimal(inv["quantity"]) if inv and inv["enabled"] else Decimal("0")
                if Decimal(d["amount"]) > available or available <= 0:
                    await edit_screen(cq.message, t(uid,"no_stock").format(asset=d["asset"],manager=SUPPORT_USERNAME), reply_markup=ikb([[ ("⬅️ В меню","menu:home") ]]))
                    await state.clear(); await cq.answer(); return
            current_limit = get_order_limit(d["direction"])
            if Decimal(d["total"]) > current_limit:
                await edit_screen(cq.message, limit_message(uid, d["direction"], current_limit), reply_markup=main_kb(uid))
                await state.clear(); await cq.answer(); return
            c.execute("INSERT INTO orders(id,telegram_id,direction,asset,amount,rate,total_uah,status,created_at,amount_currency,input_amount) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                (order_id,uid,d["direction"],d["asset"],d["amount"],d["rate"],d["total"],"NEW",now(),str(d.get("amount_currency","asset")).upper(),str(d.get("input_amount",d["amount"]))))
        user = cq.from_user
        profile = user_profile(uid,user.username,user.first_name)
        admin_text = (
            f"{t(uid,'admin_new').format(id=order_id)}\n\n"
            f"👤 <b>Клиент:</b> {profile}\n"
            f"🔄 <b>Направление:</b> {escape(d['direction'])}\n"
            f"💠 <b>Актив:</b> {d['asset']}\n"
            f"📦 <b>Количество:</b> {escape(d['amount'])} {d['asset']}\n"
            f"📊 <b>Курс:</b> {escape(d['rate'])} UAH\n"
            f"💰 <b>Сумма:</b> {escape(d['total'])} UAH\n"
            f"🕒 <b>Время:</b> {now()}"
        )
        await notify_admins(
            cq.bot,
            admin_text,
            reply_markup=ikb([
                [("✅ Принять", f"orderaccept:{order_id}"),
                 ("❌ Отклонить", f"orderreject:{order_id}")],
                [("✉️ Написать пользователю", f"orderreply:{order_id}")]
            ])
        )
        await state.clear()
        await edit_screen(cq.message, t(uid,"created").format(id=order_id))
        await cq.answer(); return
    if data.startswith("usercancel:"):
        order_id = data.split(":", 1)[1]
        with connect() as c:
            order = c.execute(
                "SELECT * FROM orders WHERE id=? AND telegram_id=?", (order_id, uid)
            ).fetchone()
            if not order:
                await cq.answer("Заявка не найдена.", show_alert=True)
                return
            cur = c.execute(
                "UPDATE orders SET status='CANCELLED' WHERE id=? AND telegram_id=? AND status='NEW'",
                (order_id, uid)
            )
            changed = cur.rowcount
        if not changed:
            await cq.answer("Заявку нельзя отменить: возможно, она уже обработана.", show_alert=True)
            return
        await cq.answer("Заявка отменена.")
        with connect() as c:
            remaining = c.execute("SELECT * FROM orders WHERE telegram_id=? ORDER BY created_at DESC LIMIT 10", (uid,)).fetchall()
        body = (
            "📋 <b>ВАШИ ЗАЯВКИ</b>\n\nВыберите заявку, чтобы посмотреть подробности и статус."
            if remaining else t(uid, "no_orders")
        )
        buttons = [
            [(f"#{r['id']} · {r['direction']} · {r['amount']} {r['asset']}", f"userorder:{r['id']}")]
            for r in remaining
        ]
        buttons.append([("⬅️ В меню", "menu:home")])
        await edit_screen(cq.message, body, reply_markup=ikb(buttons))
        await notify_admins(
            cq.bot,
            f"✖️ <b>ПОЛЬЗОВАТЕЛЬ ОТМЕНИЛ ЗАЯВКУ #{escape(order_id)}</b>\nID: <code>{uid}</code>"
        )
        return

    if data.startswith("userorder:"):
        order_id = data.split(":", 1)[1]
        with connect() as c:
            order = c.execute("SELECT * FROM orders WHERE id=? AND telegram_id=?", (order_id, uid)).fetchone()
        if not order:
            await cq.answer("Заявка не найдена.", show_alert=True)
            return
        buttons = []
        if order["status"] == "NEW":
            buttons.append([(f"✖️ Отменить заявку #{order_id}", f"usercancel:{order_id}")])
        buttons.extend([[("⬅️ К списку заявок", "menu:my_orders")], [("🏠 В меню", "menu:home")]])
        await edit_screen(cq.message, user_order_card(order), reply_markup=ikb(buttons))
        await cq.answer()
        return

    if data.startswith("admorder:"):
        if uid not in ADMIN_IDS:
            await cq.answer(t(uid, "admin_only"), show_alert=True)
            return
        order_id = data.split(":", 1)[1]
        order = get_order(order_id)
        if not order:
            await cq.answer("Заявка не найдена.", show_alert=True)
            return
        direction = "Покупка" if order["direction"] == "BUY" else "Продажа"
        card = (
            f"📋 <b>ЗАЯВКА #{escape(order_id)}</b>\n\n"
            f"Пользователь: <code>{order['telegram_id']}</code>\n"
            f"Направление: <b>{direction}</b>\n"
            f"Актив: <b>{order['asset']}</b>\n"
            f"Количество: <b>{fmt_num(order['amount'])} {order['asset']}</b>\n"
            f"Сумма: <b>{fmt_num(order['total_uah'])} UAH</b>\n"
            f"Статус: <b>{order_status_label(order['status'])}</b>"
        )
        buttons = []
        if order["status"] == "NEW":
            buttons.append([("✅ Принять", f"orderaccept:{order_id}"), ("❌ Отклонить", f"orderreject:{order_id}")])
        elif order["status"] in {"ACCEPTED", "PROCESSING"}:
            buttons.append([("✅ Выполнено", f"ordercomplete:{order_id}")])
        if order["status"] not in {"COMPLETED", "REJECTED", "CANCELLED"}:
            buttons.append([("✉️ Написать пользователю", f"orderreply:{order_id}")])
        buttons.extend([[("⬅️ К списку заявок", "adm:orders")], [("⬅️ В админ-панель", "menu:admin")]])
        await edit_screen(cq.message, card, reply_markup=ikb(buttons))
        await cq.answer()
        return

    if data.startswith("ordercomplete:"):
        if uid not in ADMIN_IDS:
            await cq.answer(t(uid, "admin_only"), show_alert=True)
            return
        order_id = data.split(":", 1)[1]
        order, result = complete_order(order_id)
        if result == "NOT_FOUND":
            await cq.answer("Заявка не найдена.", show_alert=True)
            return
        if result == "BAD_STATUS":
            await cq.answer("Заявка уже завершена или ещё не принята.", show_alert=True)
            return
        if result == "NOT_ENOUGH_STOCK":
            await cq.answer("Недостаточно криптовалюты в наличии. Обновите остаток.", show_alert=True)
            return
        try:
            await cq.bot.send_message(
                order["telegram_id"],
                f"✅ <b>Заявка #{escape(order_id)} выполнена.</b>\n\n"
                f"Актив: <b>{order['asset']}</b>\n"
                f"Количество: <b>{fmt_num(order['amount'])} {order['asset']}</b>\n"
                f"Сумма: <b>{fmt_num(order['total_uah'])} UAH</b>",
                reply_markup=ikb([[("📋 Мои заявки", "menu:my_orders")], [("🏠 В меню", "menu:home")]])
            )
        except Exception:
            log.exception("Could not notify user about completed order")
        await edit_screen(
            cq.message,
            f"✅ <b>Заявка #{escape(order_id)} выполнена.</b>\nОстаток {order['asset']} обновлён.",
            reply_markup=ikb([[("⬅️ К списку заявок", "adm:orders")], [("⬅️ В админ-панель", "menu:admin")]])
        )
        await cq.answer("Сделка закрыта.")
        return

    if data.startswith("orderaccept:") or data.startswith("orderreject:"):
        if uid not in ADMIN_IDS:
            await cq.answer(t(uid, "admin_only"), show_alert=True)
            return
        action, order_id = data.split(":", 1)
        new_status = "ACCEPTED" if action == "orderaccept" else "REJECTED"
        with connect() as c:
            order = c.execute(
                "SELECT * FROM orders WHERE id=?", (order_id,)
            ).fetchone()
            if not order:
                await cq.answer("Заявка не найдена.", show_alert=True)
                return
            cur = c.execute(
                "UPDATE orders SET status=? WHERE id=? AND status='NEW'",
                (new_status, order_id)
            )
            changed = cur.rowcount
        if not changed:
            await cq.answer("Эта заявка уже обработана.", show_alert=True)
            return
        try:
            accepted = new_status == "ACCEPTED"
            action_text = (
                "принята" if accepted else "отклонена"
            ) if lang(order["telegram_id"]) == "ru" else (
                "прийнята" if accepted else "відхилена"
            ) if lang(order["telegram_id"]) == "uk" else (
                "accepted" if accepted else "rejected"
            )
            status_text = (
                "ПРИНЯТА" if accepted else "ОТКЛОНЕНА"
            ) if lang(order["telegram_id"]) == "ru" else (
                "ПРИЙНЯТА" if accepted else "ВІДХИЛЕНА"
            ) if lang(order["telegram_id"]) == "uk" else (
                "ACCEPTED" if accepted else "REJECTED"
            )
            await cq.bot.send_message(
                order["telegram_id"],
                t(order["telegram_id"], "user_status").format(
                    id=order_id, action=action_text, status=status_text,
                    direction=escape(order["direction"]),
                    amount=escape(order["amount"]), asset=escape(order["asset"]),
                    total=escape(order["total_uah"])
                ),
                reply_markup=ikb([[("✖️ Закрыть", "notice:close")],
                                  [("🏠 В меню", "menu:home")]])
            )
        except Exception:
            log.exception("Could not notify user about order decision")
        refreshed = get_order(order_id)
        direction = "Покупка" if refreshed["direction"] == "BUY" else "Продажа"
        card = (
            f"📋 <b>ЗАЯВКА #{escape(order_id)}</b>\n\n"
            f"Пользователь: <code>{refreshed['telegram_id']}</code>\n"
            f"Направление: <b>{direction}</b>\n"
            f"Актив: <b>{refreshed['asset']}</b>\n"
            f"Количество: <b>{fmt_num(refreshed['amount'])} {refreshed['asset']}</b>\n"
            f"Сумма: <b>{fmt_num(refreshed['total_uah'])} UAH</b>\n"
            f"Статус: <b>{order_status_label(refreshed['status'])}</b>"
        )
        admin_buttons = []
        if new_status == "ACCEPTED":
            admin_buttons.extend([
                [("✅ Выполнено", f"ordercomplete:{order_id}")],
                [("✉️ Написать пользователю", f"orderreply:{order_id}")]
            ])
        admin_buttons.extend([[("⬅️ К списку заявок", "adm:orders")], [("⬅️ В админ-панель", "menu:admin")]])
        await edit_screen(cq.message, card, reply_markup=ikb(admin_buttons))
        await cq.answer("Заявка принята." if new_status == "ACCEPTED" else "Заявка отклонена.")
        return

    if data.startswith("orderreply:"):
        if uid not in ADMIN_IDS:
            await cq.answer(t(uid, "admin_only"), show_alert=True)
            return
        order_id = data.split(":", 1)[1]
        with connect() as c:
            order = c.execute(
                "SELECT telegram_id FROM orders WHERE id=?", (order_id,)
            ).fetchone()
        if not order:
            await cq.answer("Заявка не найдена.", show_alert=True)
            return
        await state.set_state(Flow.admin_order_reply)
        await state.update_data(
            order_reply_target=int(order["telegram_id"]),
            order_reply_id=order_id
        )
        await cq.message.answer(
            f"✉️ <b>Ответ пользователю по заявке #{escape(order_id)}</b>\n"
            "Отправьте следующим сообщением текст для клиента. Для выхода нажмите /cancel."
        )
        await cq.answer()
        return

    if data.startswith("contact:"):
        if uid not in ADMIN_IDS:
            await cq.answer(t(uid,"admin_only"),show_alert=True); return
        target = data.split(":")[1]
        await cq.answer("Откройте профиль клиента или используйте /reply USER_ID текст.",show_alert=True)
        return
    if data.startswith("adm:"):
        if uid not in ADMIN_IDS:
            await cq.answer(t(uid,"admin_only"),show_alert=True); return
        action = data.split(":")[1]
        if action == "maintenance":
            value="0" if setting("maintenance")=="1" else "1"; set_setting("maintenance",value)
            await broadcast_maintenance(cq.bot, value == "1")
            await edit_screen(cq.message,"🛠 Технические работы: <b>"+("ВКЛЮЧЕНЫ" if value=="1" else "ВЫКЛЮЧЕНЫ")+"</b>",reply_markup=ikb([[ ("🔄 Переключить","adm:maintenance") ],[("⬅️ В админ-панель","menu:admin")]])); await cq.answer(); return
        elif action == "badge":
            await state.set_state(Flow.admin_badge); await edit_screen(cq.message,"Введите: <code>USER_ID on</code> или <code>USER_ID off</code> для выдачи/снятия галочки.",reply_markup=ikb([[ ("⬅️ В админ-панель","menu:admin")]])); await cq.answer(); return
        elif action == "tickets":
            with connect() as c:
                rows = c.execute("SELECT id,telegram_id,message,status,created_at FROM tickets ORDER BY created_at DESC LIMIT 15").fetchall()
            body = "🎧 <b>ОБРАЩЕНИЯ В ПОДДЕРЖКУ</b>\n\n" + ("\n\n".join(
                f"<b>#{r['id']}</b> · <code>{r['telegram_id']}</code> · {r['status']}\n{escape(r['message'][:500])}"
                for r in rows) or "Новых обращений пока нет.")
            await edit_screen(cq.message, body, reply_markup=ikb([[ ("⬅️ В админ-панель", "menu:admin") ], [("🏠 В главное меню", "menu:home")]]))
        elif action == "orders":
            with connect() as c:
                rows = c.execute("SELECT * FROM orders ORDER BY created_at DESC LIMIT 15").fetchall()
            body = "📋 <b>ЗАЯВКИ</b>\n\nВыберите заявку для управления." if rows else t(uid, "empty_orders")
            buttons = [
                [(f"#{r['id']} · {r['direction']} · {r['amount']} {r['asset']} · {r['status']}", f"admorder:{r['id']}")]
                for r in rows
            ]
            buttons.extend([[("⬅️ В админ-панель", "menu:admin")], [("🏠 В главное меню", "menu:home")]])
            await edit_screen(cq.message, body, reply_markup=ikb(buttons))
        elif action == "rates":
            await state.set_state(Flow.rate); await edit_screen(cq.message, t(uid,"enter_rate"), reply_markup=ikb([[ ("⬅️ В админ-панель","menu:admin") ], [("🏠 В главное меню","menu:home")]]))
        elif action == "stock":
            await state.set_state(Flow.stock); await edit_screen(cq.message, t(uid,"enter_stock"), reply_markup=ikb([[ ("⬅️ В админ-панель","menu:admin") ], [("🏠 В главное меню","menu:home")]]))
        elif action == "limits":
            if uid not in ADMIN_IDS:
                await cq.answer(t(uid,"admin_only"), show_alert=True); return
            buy_limit = get_order_limit("BUY")
            sell_limit = get_order_limit("SELL")
            body = (
                "⚖️ <b>ЛИМИТЫ ЗАЯВОК</b>\n\n"
                f"🟢 Покупка: <b>{fmt_num(buy_limit)} UAH</b>\n"
                f"🔵 Продажа: <b>{fmt_num(sell_limit)} UAH</b>\n\n"
                + t(uid, "enter_limits")
            )
            await state.set_state(Flow.limits)
            await edit_screen(cq.message, body, reply_markup=ikb([[("⬅️ В админ-панель","menu:admin")]]))
        await cq.answer(); return

async def admin_reply(m: Message):
    if m.from_user.id not in ADMIN_IDS:
        await m.answer(t(m.from_user.id,"admin_only")); return
    parts = (m.text or "").split(maxsplit=2)
    if len(parts) < 3 or not parts[1].isdigit():
        await m.answer(t(m.from_user.id,"admin_reply_usage")); return
    target = int(parts[1])
    message = parts[2]
    try:
        await m.bot.send_message(target, "💬 <b>Сообщение от менеджера P2P Capital</b>\n\n" + escape(message))
        await m.answer(t(m.from_user.id,"reply_ok"))
    except Exception:
        await m.answer(t(m.from_user.id,"reply_fail"))

async def admin_status(m: Message):
    if m.from_user.id not in ADMIN_IDS:
        await m.answer(t(m.from_user.id,"admin_only")); return
    parts = (m.text or "").split(maxsplit=2)
    if len(parts) != 3:
        await m.answer(t(m.from_user.id,"status_help")); return
    order_id, status = parts[1], parts[2].upper()
    allowed = {"NEW","ACCEPTED","PROCESSING","COMPLETED","CANCELLED","REJECTED"}
    if status not in allowed:
        await m.answer(t(m.from_user.id,"status_help")); return
    if status == "COMPLETED":
        order, result = complete_order(order_id)
        if result == "NOT_FOUND":
            await m.answer("Заявка не найдена."); return
        if result == "NOT_ENOUGH_STOCK":
            await m.answer("Недостаточно криптовалюты в наличии для завершения покупки."); return
        if result != "OK":
            await m.answer("Завершить можно только принятую заявку."); return
        await m.answer(t(m.from_user.id,"status_updated").format(id=order_id,status=status))
        try:
            await m.bot.send_message(
                order["telegram_id"],
                f"✅ <b>Заявка #{escape(order_id)} выполнена.</b>\n"
                f"Актив: <b>{order['asset']}</b> · Количество: <b>{fmt_num(order['amount'])} {order['asset']}</b>",
                reply_markup=ikb([[("📋 Мои заявки", "menu:my_orders")]])
            )
        except Exception:
            log.exception("Could not notify user about completed order")
        return

    with connect() as c:
        row = c.execute("SELECT telegram_id FROM orders WHERE id=?",(order_id,)).fetchone()
        if not row:
            await m.answer("Заявка не найдена."); return
        c.execute("UPDATE orders SET status=? WHERE id=?",(status,order_id))
    await m.answer(t(m.from_user.id,"status_updated").format(id=order_id,status=status))
    try:
        await m.bot.send_message(row["telegram_id"],t(row["telegram_id"],"user_status").format(id=order_id,status=status))
    except Exception:
        log.exception("Could not notify user about status")

async def cancel_command(m: Message, state: FSMContext):
    await state.clear()
    try:
        await m.delete()
    except Exception:
        pass
    await show_main_menu(m, m.from_user.id)
def verify_telegram_init_data(init_data: str) -> dict:
    if not TOKEN or not init_data:
        raise ValueError("Откройте приложение через Telegram")
    pairs = dict(parse_qsl(init_data, keep_blank_values=True))
    received_hash = pairs.pop("hash", "")
    if not received_hash:
        raise ValueError("Не удалось проверить Telegram-пользователя")
    check_string = "\n".join(f"{k}={v}" for k, v in sorted(pairs.items()))
    secret = hmac.new(b"WebAppData", TOKEN.encode(), hashlib.sha256).digest()
    calculated = hmac.new(secret, check_string.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(calculated, received_hash):
        raise ValueError("Ошибка проверки авторизации Telegram")
    try:
        auth_date = int(pairs.get("auth_date", "0"))
        if abs(datetime.now(timezone.utc).timestamp() - auth_date) > 86400:
            raise ValueError("Сессия устарела. Перезапустите Mini App")
        user = json.loads(pairs.get("user", "{}"))
        uid = int(user["id"])
    except (ValueError, KeyError, TypeError, json.JSONDecodeError):
        raise ValueError("Некорректные данные Telegram")
    return {"id": uid, "username": user.get("username"), "first_name": user.get("first_name", "User")}

async def api_user(request):
    try:
        user = verify_telegram_init_data(request.headers.get("X-Telegram-Init-Data", ""))
        return user
    except ValueError as e:
        raise web.HTTPUnauthorized(text=json.dumps({"error": str(e)}, ensure_ascii=False), content_type="application/json")

async def api_init(request):
    user = await api_user(request)
    uid = user["id"]
    if uid not in ADMIN_IDS:
        if setting("maintenance") == "1":
            raise web.HTTPServiceUnavailable(text=json.dumps({"error":"Сервис временно на технических работах"}, ensure_ascii=False), content_type="application/json")
        if not await is_subscribed(request.app["bot"], uid):
            raise web.HTTPForbidden(text=json.dumps({"error":"Подпишитесь на @shop_p2p_capital и перезапустите приложение"}, ensure_ascii=False), content_type="application/json")
    with connect() as c:
        c.execute("INSERT INTO users(telegram_id,username,first_name,created_at) VALUES(?,?,?,?) ON CONFLICT(telegram_id) DO UPDATE SET username=excluded.username, first_name=excluded.first_name", (uid,user.get("username"),user.get("first_name"),now()))
        rates = [dict(r) for r in c.execute("SELECT asset,buy_rate,sell_rate FROM rates ORDER BY asset").fetchall()]
        inventory = [dict(r) for r in c.execute("SELECT asset,quantity,enabled FROM inventory ORDER BY asset").fetchall()]
        orders = [dict(r) for r in c.execute("SELECT id,direction,asset,amount,rate,total_uah,status,created_at,amount_currency,input_amount FROM orders WHERE telegram_id=? ORDER BY created_at DESC LIMIT 10", (uid,)).fetchall()]
        tickets = [dict(r) for r in c.execute("SELECT id,status,created_at FROM tickets WHERE telegram_id=? ORDER BY created_at DESC LIMIT 20", (uid,)).fetchall()]
    labels={"NEW":"Новая","ACCEPTED":"Принята","PROCESSING":"В обработке","COMPLETED":"Выполнена","CANCELLED":"Отменена","REJECTED":"Отклонена"}
    for o in orders: o["status_label"] = labels.get(o["status"],o["status"])
    return web.json_response({"user":{"id":uid,"name":user.get("first_name") or user.get("username") or "Пользователь"},"rates":rates,"inventory":inventory,"orders":orders,"tickets":tickets,"is_admin":uid in ADMIN_IDS})

async def api_create_order(request):
    user = await api_user(request)
    uid=user["id"]
    if uid not in ADMIN_IDS:
        if setting("maintenance") == "1":
            raise web.HTTPServiceUnavailable(text=json.dumps({"error":"Сервис временно на технических работах"}, ensure_ascii=False), content_type="application/json")
        if not await is_subscribed(request.app["bot"], uid):
            raise web.HTTPForbidden(text=json.dumps({"error":"Требуется подписка на канал"}, ensure_ascii=False), content_type="application/json")
    try:
        data=await request.json()
        direction=str(data.get("direction","")); asset=str(data.get("asset",""))
        entered=Decimal(str(data.get("amount","0")))
        amount_currency=str(data.get("amount_currency","ASSET")).upper()
        if direction not in {"BUY","SELL"} or asset not in {"USDT","GRAM"} or amount_currency not in {"ASSET","UAH"} or not entered.is_finite() or entered<=0 or entered>Decimal("100000000"):
            raise ValueError
    except (ValueError,InvalidOperation,TypeError):
        raise web.HTTPBadRequest(text=json.dumps({"error":"Проверьте направление, актив и количество"}, ensure_ascii=False), content_type="application/json")
    with connect() as c:
        rate_row=c.execute("SELECT * FROM rates WHERE asset=?",(asset,)).fetchone()
        inv=c.execute("SELECT * FROM inventory WHERE asset=?",(asset,)).fetchone()
        limit_row=c.execute("SELECT max_uah FROM order_limits WHERE direction=?",(direction,)).fetchone()
        if not rate_row: raise web.HTTPBadRequest(text=json.dumps({"error":"Курс не настроен"},ensure_ascii=False),content_type="application/json")
        rate=Decimal(rate_row["buy_rate"] if direction=="BUY" else rate_row["sell_rate"])
        if rate<=0: raise web.HTTPBadRequest(text=json.dumps({"error":"Курс временно недоступен"},ensure_ascii=False),content_type="application/json")
        amount=(entered/rate).quantize(Decimal("0.000001"),rounding=ROUND_HALF_UP) if amount_currency=="UAH" else entered
        if direction=="BUY":
            available=Decimal(inv["quantity"]) if inv and inv["enabled"] else Decimal("0")
            if available<=0: raise web.HTTPConflict(text=json.dumps({"error":f"{asset} сейчас нет в наличии"},ensure_ascii=False),content_type="application/json")
            if amount>available: raise web.HTTPConflict(text=json.dumps({"error":f"Доступно только {fmt_num(available)} {asset}"},ensure_ascii=False),content_type="application/json")
        total=(entered if amount_currency=="UAH" else amount*rate).quantize(Decimal("0.01"),rounding=ROUND_HALF_UP)
        limit=Decimal(limit_row["max_uah"]) if limit_row else Decimal("10000")
        if total>limit: raise web.HTTPBadRequest(text=json.dumps({"error":f"Превышен лимит {fmt_num(limit)} UAH"},ensure_ascii=False),content_type="application/json")
        order_id=uuid.uuid4().hex[:10].upper()
        c.execute("INSERT INTO orders(id,telegram_id,direction,asset,amount,rate,total_uah,status,created_at,amount_currency,input_amount) VALUES(?,?,?,?,?,?,?,?,?,?,?)",(order_id,uid,direction,asset,str(amount),str(rate),str(total),"NEW",now(),amount_currency,str(entered)))
    profile=f'<a href="tg://user?id={uid}">{escape(user.get("first_name") or "Клиент")}</a> · <code>{uid}</code>'
    msg=(f"🆕 <b>НОВАЯ ЗАЯВКА #{order_id}</b>\n\n👤 {profile}\n🔄 Направление: <b>{direction}</b>\n💠 Актив: <b>{asset}</b>\n📦 Количество: <b>{escape(str(amount))} {asset}</b>\n📊 Курс: <b>{fmt_num(rate)} UAH</b>\n💰 Сумма: <b>{fmt_num(total)} UAH</b>\n\n<i>Создано через Mini App. Предварительная заявка, без оплаты и автоматического перевода.</i>")
    await notify_admins(request.app["bot"],msg,reply_markup=ikb([[('📋 Открыть заявку',f'admorder:{order_id}'),('✉️ Написать клиенту',f'orderreply:{order_id}')]]))
    return web.json_response({"ok":True,"id":order_id})


async def require_admin(request):
    user = await api_user(request)
    if user["id"] not in ADMIN_IDS:
        raise web.HTTPForbidden(text=json.dumps({"error":"Доступ только для администратора"}, ensure_ascii=False), content_type="application/json")
    return user

async def api_admin_dashboard(request):
    await require_admin(request)
    with connect() as c:
        stats = {
            "users": c.execute("SELECT COUNT(*) FROM users").fetchone()[0],
            "orders": c.execute("SELECT COUNT(*) FROM orders").fetchone()[0],
            "new_orders": c.execute("SELECT COUNT(*) FROM orders WHERE status='NEW'").fetchone()[0],
            "open_tickets": c.execute("SELECT COUNT(*) FROM tickets WHERE status='OPEN'").fetchone()[0],
        }
        rates = [dict(x) for x in c.execute("SELECT asset,buy_rate,sell_rate FROM rates ORDER BY asset")]
        inventory = [dict(x) for x in c.execute("SELECT asset,quantity,enabled FROM inventory ORDER BY asset")]
        limits = {x["direction"]: x["max_uah"] for x in c.execute("SELECT direction,max_uah FROM order_limits")}
        orders = [dict(x) for x in c.execute("SELECT id,telegram_id,direction,asset,amount,total_uah,status,created_at FROM orders ORDER BY created_at DESC LIMIT 15")]
        tickets = [dict(x) for x in c.execute("SELECT t.id,t.telegram_id,t.message,t.status,t.created_at,t.order_id,(SELECT message FROM ticket_messages m WHERE m.ticket_id=t.id ORDER BY m.id DESC LIMIT 1) AS last_message FROM tickets t ORDER BY t.created_at DESC LIMIT 30")]
    return web.json_response({"stats":stats,"rates":rates,"inventory":inventory,"limits":limits,"orders":orders,"tickets":tickets,"maintenance":setting("maintenance")=="1"})

async def api_admin_rates(request):
    await require_admin(request)
    try:
        d=await request.json(); asset=str(d.get("asset","")); buy=Decimal(str(d.get("buy_rate",""))); sell=Decimal(str(d.get("sell_rate","")))
        if asset not in {"USDT","GRAM"} or not buy.is_finite() or not sell.is_finite() or buy<=0 or sell<=0: raise ValueError
    except Exception:
        raise web.HTTPBadRequest(text=json.dumps({"error":"Укажите корректный актив и положительные курсы"},ensure_ascii=False),content_type="application/json")
    with connect() as c: c.execute("UPDATE rates SET buy_rate=?,sell_rate=?,updated_at=? WHERE asset=?",(str(buy),str(sell),now(),asset))
    return web.json_response({"ok":True})

async def api_admin_inventory(request):
    await require_admin(request)
    try:
        d=await request.json(); asset=str(d.get("asset","")); quantity=Decimal(str(d.get("quantity","")))
        if asset not in {"USDT","GRAM"} or not quantity.is_finite() or quantity<0: raise ValueError
    except Exception:
        raise web.HTTPBadRequest(text=json.dumps({"error":"Укажите корректный остаток"},ensure_ascii=False),content_type="application/json")
    with connect() as c: c.execute("UPDATE inventory SET quantity=?,enabled=?,updated_at=? WHERE asset=?",(str(quantity),int(quantity>0),now(),asset))
    return web.json_response({"ok":True})

async def api_admin_limits(request):
    await require_admin(request)
    try:
        d=await request.json(); values={k:Decimal(str(d[k])) for k in ("BUY","SELL")}
        if any(not v.is_finite() or v<=0 for v in values.values()): raise ValueError
    except Exception:
        raise web.HTTPBadRequest(text=json.dumps({"error":"Лимиты должны быть положительными числами"},ensure_ascii=False),content_type="application/json")
    with connect() as c:
        for direction,value in values.items(): c.execute("UPDATE order_limits SET max_uah=?,updated_at=? WHERE direction=?",(str(value),now(),direction))
    return web.json_response({"ok":True})

async def api_admin_maintenance(request):
    await require_admin(request)
    d=await request.json(); enabled=bool(d.get("enabled"))
    set_setting("maintenance","1" if enabled else "0")
    await broadcast_maintenance(request.app["bot"],enabled)
    return web.json_response({"ok":True,"enabled":enabled})

async def api_admin_order_status(request):
    admin=await require_admin(request)
    try:
        d=await request.json(); order_id=str(d.get("id","")); status=str(d.get("status",""))
        if not order_id or status not in {"NEW","ACCEPTED","PROCESSING","COMPLETED","CANCELLED","REJECTED"}: raise ValueError
    except Exception:
        raise web.HTTPBadRequest(text=json.dumps({"error":"Некорректный ID или статус"},ensure_ascii=False),content_type="application/json")
    existing=get_order(order_id)
    if not existing:
        raise web.HTTPNotFound(text=json.dumps({"error":"Заявка не найдена"},ensure_ascii=False),content_type="application/json")
    if existing["status"]=="COMPLETED" and status!="COMPLETED":
        raise web.HTTPConflict(text=json.dumps({"error":"Завершённую заявку нельзя перевести в другой статус"},ensure_ascii=False),content_type="application/json")
    if status=="COMPLETED":
        order,result=complete_order(order_id)
        if result=="NOT_FOUND": raise web.HTTPNotFound(text=json.dumps({"error":"Заявка не найдена"},ensure_ascii=False),content_type="application/json")
        if result=="NOT_ENOUGH_STOCK": raise web.HTTPConflict(text=json.dumps({"error":"Недостаточно остатка для завершения заявки"},ensure_ascii=False),content_type="application/json")
        if result!="OK": raise web.HTTPConflict(text=json.dumps({"error":"Сначала примите заявку или переведите её в обработку"},ensure_ascii=False),content_type="application/json")
    else:
        with connect() as c:
            row=c.execute("SELECT telegram_id FROM orders WHERE id=?",(order_id,)).fetchone()
            if not row: raise web.HTTPNotFound(text=json.dumps({"error":"Заявка не найдена"},ensure_ascii=False),content_type="application/json")
            c.execute("UPDATE orders SET status=? WHERE id=?",(status,order_id))
        order=get_order(order_id)
    try:
        labels={"NEW":"Новая","ACCEPTED":"Принята","PROCESSING":"В обработке","COMPLETED":"Выполнена","CANCELLED":"Отменена","REJECTED":"Отклонена"}
        await request.app["bot"].send_message(order["telegram_id"],f"🔔 <b>Обновление заявки #{escape(order_id)}</b>\n\nНовый статус: <b>{labels[status]}</b>", reply_markup=mini_app_notice_kb())
    except Exception: log.exception("Could not notify user about Mini App admin status change")
    return web.json_response({"ok":True})

async def api_user_tickets(request):
    user=await api_user(request); uid=user["id"]
    with connect() as c:
        tickets=[dict(x) for x in c.execute("SELECT id,status,created_at,order_id FROM tickets WHERE telegram_id=? ORDER BY created_at DESC LIMIT 20",(uid,))]
        for ticket in tickets:
            ticket["messages"]=[dict(x) for x in c.execute("SELECT sender,message,created_at FROM ticket_messages WHERE ticket_id=? ORDER BY id",(ticket["id"],))]
    return web.json_response({"tickets":tickets})

async def api_user_ticket_create(request):
    user=await api_user(request); uid=user["id"]
    try:
        d=await request.json(); message=str(d.get("message","")).strip(); order_id=str(d.get("order_id","")).strip() or None
        if not message or len(message)>3000: raise ValueError
    except Exception:
        raise web.HTTPBadRequest(text=json.dumps({"error":"Введите сообщение до 3000 символов"},ensure_ascii=False),content_type="application/json")
    ticket_id=uuid.uuid4().hex[:8].upper(); stamp=now()
    with connect() as c:
        if order_id and not c.execute("SELECT 1 FROM orders WHERE id=? AND telegram_id=?",(order_id,uid)).fetchone():
            raise web.HTTPNotFound(text=json.dumps({"error":"Заявка не найдена"},ensure_ascii=False),content_type="application/json")
        c.execute("INSERT INTO tickets(id,telegram_id,message,status,created_at,order_id) VALUES(?,?,?,'OPEN',?,?)",(ticket_id,uid,message,stamp,order_id))
        c.execute("INSERT INTO ticket_messages(ticket_id,sender,message,created_at) VALUES(?,?,?,?)",(ticket_id,'USER',message,stamp))
    await notify_admins(request.app["bot"],f"🎧 <b>Новое обращение #{ticket_id}</b>\nПользователь: <code>{uid}</code>"+(f"\nЗаявка: <b>#{escape(order_id)}</b>" if order_id else "")+f"\n{escape(message)}", reply_markup=mini_app_notice_kb())
    return web.json_response({"ok":True,"id":ticket_id})

async def api_user_ticket_message(request):
    user=await api_user(request); uid=user["id"]
    try:
        d=await request.json(); ticket_id=str(d.get("id","")); message=str(d.get("message","")).strip()
        if not ticket_id or not message or len(message)>3000: raise ValueError
    except Exception:
        raise web.HTTPBadRequest(text=json.dumps({"error":"Введите сообщение до 3000 символов"},ensure_ascii=False),content_type="application/json")
    with connect() as c:
        ticket=c.execute("SELECT status FROM tickets WHERE id=? AND telegram_id=?",(ticket_id,uid)).fetchone()
        if not ticket: raise web.HTTPNotFound(text=json.dumps({"error":"Обращение не найдено"},ensure_ascii=False),content_type="application/json")
        if ticket["status"]!="OPEN": raise web.HTTPConflict(text=json.dumps({"error":"Чат закрыт. Создайте новое обращение."},ensure_ascii=False),content_type="application/json")
        c.execute("INSERT INTO ticket_messages(ticket_id,sender,message,created_at) VALUES(?,?,?,?)",(ticket_id,'USER',message,now()))
        c.execute("UPDATE tickets SET message=? WHERE id=?",(message,ticket_id))
    await notify_admins(request.app["bot"],f"💬 <b>Новое сообщение в обращении #{ticket_id}</b>\nПользователь: <code>{uid}</code>\n{escape(message)}")
    return web.json_response({"ok":True})

async def api_admin_order_contact(request):
    await require_admin(request)
    try:
        d=await request.json(); order_id=str(d.get("id","")).strip(); message=str(d.get("message","По вашей заявке готовы помочь. Напишите, пожалуйста, здесь.")).strip()
        if not order_id or not message or len(message)>3000: raise ValueError
    except Exception:
        raise web.HTTPBadRequest(text=json.dumps({"error":"Некорректная заявка или сообщение"},ensure_ascii=False),content_type="application/json")
    order=get_order(order_id)
    if not order: raise web.HTTPNotFound(text=json.dumps({"error":"Заявка не найдена"},ensure_ascii=False),content_type="application/json")
    ticket_id=uuid.uuid4().hex[:8].upper(); stamp=now()
    with connect() as c:
        c.execute("INSERT INTO tickets(id,telegram_id,message,status,created_at,order_id) VALUES(?,?,?,'OPEN',?,?)",(ticket_id,order["telegram_id"],message,stamp,order_id))
        c.execute("INSERT INTO ticket_messages(ticket_id,sender,message,created_at) VALUES(?,?,?,?)",(ticket_id,'ADMIN',message,stamp))
    try:
        await request.app["bot"].send_message(order["telegram_id"],f"🎧 <b>Администратор написал вам по заявке #{escape(order_id)}</b>\n\n{escape(message)}",reply_markup=mini_app_notice_kb())
    except Exception: log.exception("Could not notify user about admin order contact")
    return web.json_response({"ok":True,"ticket_id":ticket_id})

async def api_admin_ticket_detail(request):
    await require_admin(request); ticket_id=request.match_info["ticket_id"]
    with connect() as c:
        ticket=c.execute("SELECT * FROM tickets WHERE id=?",(ticket_id,)).fetchone()
        if not ticket: raise web.HTTPNotFound(text=json.dumps({"error":"Обращение не найдено"},ensure_ascii=False),content_type="application/json")
        messages=[dict(x) for x in c.execute("SELECT sender,message,created_at FROM ticket_messages WHERE ticket_id=? ORDER BY id",(ticket_id,))]
    return web.json_response({"ticket":dict(ticket),"messages":messages})

async def api_admin_ticket_reply(request):
    await require_admin(request)
    try:
        d=await request.json(); ticket_id=str(d.get("id","")); message=str(d.get("message","")).strip()
        if not ticket_id or not message or len(message)>3000: raise ValueError
    except Exception:
        raise web.HTTPBadRequest(text=json.dumps({"error":"Введите ответ до 3000 символов"},ensure_ascii=False),content_type="application/json")
    with connect() as c:
        ticket=c.execute("SELECT telegram_id,status FROM tickets WHERE id=?",(ticket_id,)).fetchone()
        if not ticket: raise web.HTTPNotFound(text=json.dumps({"error":"Обращение не найдено"},ensure_ascii=False),content_type="application/json")
        if ticket["status"]!="OPEN": raise web.HTTPConflict(text=json.dumps({"error":"Чат уже закрыт"},ensure_ascii=False),content_type="application/json")
        c.execute("INSERT INTO ticket_messages(ticket_id,sender,message,created_at) VALUES(?,?,?,?)",(ticket_id,'ADMIN',message,now()))
    try: await request.app["bot"].send_message(ticket["telegram_id"],"🎧 <b>Новое сообщение поддержки</b>\n\n"+escape(message), reply_markup=mini_app_notice_kb())
    except Exception: log.exception("Could not notify user about support reply")
    return web.json_response({"ok":True})

async def api_admin_ticket_close(request):
    await require_admin(request)
    try: d=await request.json(); ticket_id=str(d.get("id",""))
    except Exception: ticket_id=""
    with connect() as c:
        ticket=c.execute("SELECT telegram_id FROM tickets WHERE id=?",(ticket_id,)).fetchone()
        if not ticket: raise web.HTTPNotFound(text=json.dumps({"error":"Обращение не найдено"},ensure_ascii=False),content_type="application/json")
        c.execute("UPDATE tickets SET status='CLOSED' WHERE id=?",(ticket_id,))
    try: await request.app["bot"].send_message(ticket["telegram_id"],f"🔒 Обращение #{escape(ticket_id)} закрыто поддержкой. Если нужна помощь, создайте новое обращение.", reply_markup=mini_app_notice_kb())
    except Exception: log.exception("Could not notify user about closed ticket")
    return web.json_response({"ok":True})


async def health_check(request):
    return web.Response(text="P2P Capital Bot is running!")

async def mini_app(request):
    return web.FileResponse(Path(__file__).parent / "webapp" / "index.html")


async def mini_asset(request):
    name = request.match_info["name"]

    if name not in {"css", "js"}:
        raise web.HTTPNotFound()

    file_path = Path(__file__).parent / "webapp" / f"app.{name}"

    if not file_path.is_file():
        raise web.HTTPNotFound()

    return web.FileResponse(file_path)


async def start_web_server(bot):
    app = web.Application()
    app["bot"] = bot
    app.router.add_get("/", mini_app)
    app.router.add_get("/health", health_check)
    app.router.add_get("/app.{name:css|js}", mini_asset)
    app.router.add_get("/api/init", api_init)
    app.router.add_post("/api/orders", api_create_order)
    app.router.add_get("/api/tickets", api_user_tickets)
    app.router.add_post("/api/tickets", api_user_ticket_create)
    app.router.add_post("/api/tickets/message", api_user_ticket_message)
    app.router.add_get("/api/admin/dashboard", api_admin_dashboard)
    app.router.add_get("/api/admin/tickets/{ticket_id}", api_admin_ticket_detail)
    app.router.add_post("/api/admin/tickets/reply", api_admin_ticket_reply)
    app.router.add_post("/api/admin/tickets/close", api_admin_ticket_close)
    app.router.add_post("/api/admin/rates", api_admin_rates)
    app.router.add_post("/api/admin/inventory", api_admin_inventory)
    app.router.add_post("/api/admin/limits", api_admin_limits)
    app.router.add_post("/api/admin/maintenance", api_admin_maintenance)
    app.router.add_post("/api/admin/orders/status", api_admin_order_status)
    app.router.add_post("/api/admin/orders/contact", api_admin_order_contact)

    runner = web.AppRunner(app)
    await runner.setup()

    port = int(os.getenv("PORT", 10000))
    site = web.TCPSite(runner, "0.0.0.0", port)
    await site.start()

    log.info(f"HTTP server started on port {port}")
    return runner
async def main():
    if not TOKEN:
        raise RuntimeError("Укажи BOT_TOKEN в Environment Variables")

    init_db()

    bot = Bot(
        TOKEN,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML)
    )
    global BOT_USERNAME
    BOT_USERNAME = (await bot.get_me()).username or ""

    dp = Dispatcher()

    dp.message.register(start, CommandStart())
    dp.message.register(admin_status, Command("status"))
    dp.message.register(cancel_command, Command("cancel"))
    dp.message.register(admin_reply, Command("reply"))
    dp.message.register(handle_text, F.text)
    dp.callback_query.register(callbacks)

    runner = await start_web_server(bot)

    log.info("P2P Capital bot started")

    try:
        await dp.start_polling(bot)
    finally:
        await runner.cleanup()
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
