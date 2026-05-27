import os
import asyncio

import aiohttp
from dotenv import load_dotenv
from aiogram import Bot, Dispatcher
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.exceptions import TelegramNetworkError
from aiogram.filters import Command
from aiogram.types import Message


load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN")
PROXY_URL = os.getenv("PROXY_URL")
BYBIT_TICKERS_URL = "https://api.bybit.com/v5/market/tickers"

TOP_SYMBOLS = [
    "BTCUSDT",
    "ETHUSDT",
    "SOLUSDT",
    "BNBUSDT",
    "XRPUSDT",
    "DOGEUSDT",
    "ADAUSDT",
    "AVAXUSDT",
    "TONUSDT",
    "LINKUSDT",
]

dp = Dispatcher()


@dp.message(Command("start"))
async def start_handler(message: Message) -> None:
    await message.answer(
        "🚀 Crypto Alert Bot\n\n"
        "Команды:\n"
        "/price BTCUSDT — цена монеты\n"
        "/markets — популярные монеты Bybit\n"
        "/top — топ по росту за 24ч\n"
        "/recommend — идеи для наблюдения"
    )


@dp.message(Command("help"))
async def help_handler(message: Message) -> None:
    await message.answer(
        "📌 Команды:\n\n"
        "/start — запустить бота\n"
        "/help — список команд\n"
        "/ping — проверить работу бота\n"
        "/price BTCUSDT — цена монеты\n"
        "/markets — список популярных монет\n"
        "/markets all — первые 50 пар Bybit\n"
        "/top — топ монет по росту за 24ч\n"
        "/recommend — монеты для наблюдения\n\n"
        "⚠️ Это не финансовый совет. Всегда проверяй риски сам."
    )


@dp.message(Command("ping"))
async def ping_handler(message: Message) -> None:
    await message.answer("pong ✅")


async def fetch_tickers() -> list[dict]:
    params = {"category": "spot"}

    try:
        timeout = aiohttp.ClientTimeout(total=10)
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.get(BYBIT_TICKERS_URL, params=params) as response:
                data = await response.json()
    except (aiohttp.ClientError, asyncio.TimeoutError):
        raise

    result = data.get("result", {})
    return result.get("list", [])


async def fetch_price(symbol: str) -> dict | None:
    params = {"category": "spot", "symbol": symbol}

    try:
        timeout = aiohttp.ClientTimeout(total=10)
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.get(BYBIT_TICKERS_URL, params=params) as response:
                data = await response.json()
    except (aiohttp.ClientError, asyncio.TimeoutError):
        raise

    result = data.get("result", {})
    tickers = result.get("list", [])

    if not tickers:
        return None

    return tickers[0]


def to_float(value: str | None) -> float:
    try:
        return float(value or 0)
    except ValueError:
        return 0.0


def format_ticker_line(ticker: dict) -> str:
    symbol = ticker.get("symbol", "N/A")
    price = ticker.get("lastPrice", "N/A")
    change = ticker.get("price24hPcnt", "N/A")
    return f"{symbol}: {price} USDT | 24h: {change}"


@dp.message(Command("price"))
async def price_handler(message: Message) -> None:
    parts = message.text.split() if message.text else []

    if len(parts) != 2:
        await message.answer("Использование: /price BTCUSDT")
        return

    symbol = parts[1].upper()

    try:
        ticker = await fetch_price(symbol)
    except (aiohttp.ClientError, asyncio.TimeoutError):
        await message.answer("Ошибка соединения с API, попробуйте позже")
        return

    if ticker is None:
        await message.answer("Монета не найдена")
        return

    last_price = ticker.get("lastPrice", "N/A")
    price_24h = ticker.get("price24hPcnt", "N/A")
    high_price = ticker.get("highPrice24h", "N/A")
    low_price = ticker.get("lowPrice24h", "N/A")

    await message.answer(
        f"💰 {symbol}\n"
        f"Цена: {last_price} USDT\n"
        f"24h change: {price_24h}\n"
        f"24h high: {high_price}\n"
        f"24h low: {low_price}"
    )


@dp.message(Command("markets"))
async def markets_handler(message: Message) -> None:
    parts = message.text.split() if message.text else []

    try:
        tickers = await fetch_tickers()
    except (aiohttp.ClientError, asyncio.TimeoutError):
        await message.answer("Ошибка соединения с API, попробуйте позже")
        return

    if not tickers:
        await message.answer("Монеты не найдены")
        return

    if len(parts) > 1 and parts[1].lower() == "all":
        symbols = [ticker.get("symbol", "N/A") for ticker in tickers[:50]]
        await message.answer("🪙 Первые 50 пар Bybit:\n\n" + "\n".join(symbols))
        return

    popular = [ticker for ticker in tickers if ticker.get("symbol") in TOP_SYMBOLS]
    lines = [format_ticker_line(ticker) for ticker in popular]
    await message.answer("🪙 Популярные монеты:\n\n" + "\n".join(lines))


@dp.message(Command("top"))
async def top_handler(message: Message) -> None:
    try:
        tickers = await fetch_tickers()
    except (aiohttp.ClientError, asyncio.TimeoutError):
        await message.answer("Ошибка соединения с API, попробуйте позже")
        return

    usdt_tickers = [ticker for ticker in tickers if ticker.get("symbol", "").endswith("USDT")]
    top = sorted(usdt_tickers, key=lambda item: to_float(item.get("price24hPcnt")), reverse=True)[:10]

    if not top:
        await message.answer("Монеты не найдены")
        return

    lines = [f"{index}. {format_ticker_line(ticker)}" for index, ticker in enumerate(top, start=1)]
    await message.answer("🚀 Топ роста за 24ч:\n\n" + "\n".join(lines))


@dp.message(Command("recommend"))
async def recommend_handler(message: Message) -> None:
    try:
        tickers = await fetch_tickers()
    except (aiohttp.ClientError, asyncio.TimeoutError):
        await message.answer("Ошибка соединения с API, попробуйте позже")
        return

    usdt_tickers = [ticker for ticker in tickers if ticker.get("symbol", "").endswith("USDT")]
    candidates = []

    for ticker in usdt_tickers:
        change = to_float(ticker.get("price24hPcnt"))
        turnover = to_float(ticker.get("turnover24h"))

        if 0.01 <= change <= 0.15 and turnover > 1_000_000:
            candidates.append((ticker, change, turnover))

    candidates.sort(key=lambda item: (item[1], item[2]), reverse=True)
    selected = candidates[:7]

    if not selected:
        await message.answer("Сейчас нет понятных идей для наблюдения")
        return

    lines = []
    for index, (ticker, _change, turnover) in enumerate(selected, start=1):
        lines.append(f"{index}. {format_ticker_line(ticker)} | turnover: {turnover:.0f}")

    await message.answer(
        "👀 Монеты для наблюдения:\n\n"
        + "\n".join(lines)
        + "\n\n⚠️ Это не финансовый совет. Команда показывает монеты с ростом и объёмом, но не гарантирует прибыль."
    )


async def main() -> None:
    if not BOT_TOKEN:
        print("Ошибка: переменная окружения BOT_TOKEN не найдена в .env")
        return

    if PROXY_URL:
        session = AiohttpSession(proxy=PROXY_URL)
        bot = Bot(token=BOT_TOKEN, session=session)
        print("Бот запускается через proxy")
    else:
        bot = Bot(token=BOT_TOKEN)
        print("Бот запускается без proxy")

    try:
        await dp.start_polling(bot)
    except TelegramNetworkError:
        print("Ошибка соединения с Telegram API. Проверь PROXY_URL или сеть.")
    except Exception as e:
        print(f"Ошибка запуска бота: {e}")
    finally:
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
