import os
import asyncio

import aiohttp
from dotenv import load_dotenv
from aiogram import Bot, Dispatcher
from aiogram.filters import Command
from aiogram.types import Message

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN")


dp = Dispatcher()


@dp.message(Command("start"))
async def start_handler(message: Message) -> None:
    await message.answer(
        "🚀 Crypto Alert Bot\n\n"
        "Команды:\n"
        "/price BTCUSDT — цена монеты"
    )


async def fetch_price(symbol: str) -> dict | None:
    url = "https://api.bybit.com/v5/market/tickers"
    params = {"category": "spot", "symbol": symbol}

    try:
        timeout = aiohttp.ClientTimeout(total=10)
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.get(url, params=params) as response:
                data = await response.json()
    except aiohttp.ClientError:
        raise
    except asyncio.TimeoutError:
        raise

    result = data.get("result", {})
    tickers = result.get("list", [])

    if not tickers:
        return None

    return tickers[0]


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

    await message.answer(
        f"💰 {symbol}\n"
        f"Цена: {last_price} USDT\n"
        f"24h change: {price_24h}"
    )


async def main() -> None:
    if not BOT_TOKEN:
        print("Ошибка: переменная окружения BOT_TOKEN не найдена в .env")
        return

    bot = Bot(token=BOT_TOKEN)
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
