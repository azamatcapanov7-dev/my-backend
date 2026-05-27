import os
import asyncio

import aiohttp
from dotenv import load_dotenv
from aiogram import Bot, Dispatcher
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.exceptions import TelegramNetworkError
from aiogram.filters import Command
from aiogram.types import Message
from openai import AsyncOpenAI


load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN")
PROXY_URL = os.getenv("PROXY_URL")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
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

ai_client = AsyncOpenAI(api_key=OPENAI_API_KEY) if OPENAI_API_KEY else None

dp = Dispatcher()


@dp.message(Command("start"))
async def start_handler(message: Message) -> None:
    await message.answer(
        "🚀 Crypto Alert Bot\n\n"
        "Команды:\n"
        "/price BTCUSDT — подробная цена монеты\n"
        "/markets — популярные монеты Bybit\n"
        "/top — топ роста за 24ч\n"
        "/recommend — watchlist для наблюдения\n"
        "/ask вопрос — AI помощник"
    )


@dp.message(Command("help"))
async def help_handler(message: Message) -> None:
    await message.answer(
        "📌 Команды:\n\n"
        "/start — запустить бота\n"
        "/help — список команд\n"
        "/ping — проверить работу бота\n"
        "/price BTCUSDT — подробная цена монеты\n"
        "/markets — список популярных монет\n"
        "/markets all — первые 50 пар Bybit\n"
        "/top — топ монет по росту за 24ч\n"
        "/recommend — монеты для наблюдения\n"
        "/ai — как пользоваться AI помощником\n"
        "/ask вопрос — спросить AI помощника\n\n"
        "⚠️ Это не финансовый совет. Всегда проверяй график, риск и объём сам."
    )


@dp.message(Command("ping"))
async def ping_handler(message: Message) -> None:
    await message.answer("pong ✅")


@dp.message(Command("ai"))
async def ai_info_handler(message: Message) -> None:
    await message.answer(
        "🤖 AI Crypto Assistant\n\n"
        "Я могу объяснять крипто-термины, помогать читать рынок и подсказывать, на что обратить внимание.\n\n"
        "Примеры:\n"
        "/ask что значит 24h change?\n"
        "/ask как оценить монету перед покупкой?\n"
        "/ask почему BTC может падать?\n\n"
        "⚠️ Я не даю гарантии прибыли и не заменяю твой анализ."
    )


async def ask_ai(question: str) -> str:
    if not ai_client:
        return "AI помощник пока не настроен. Добавь OPENAI_API_KEY в .env"

    response = await ai_client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[
            {
                "role": "system",
                "content": (
                    "Ты AI помощник внутри Telegram-бота для криптовалют. "
                    "Отвечай по-русски, просто, структурировано и полезно. "
                    "Не обещай прибыль, не говори что монета точно вырастет. "
                    "Всегда напоминай, что это не финансовый совет. "
                    "Если пользователь просит что купить, дай критерии анализа и риски, а не гарантию."
                ),
            },
            {"role": "user", "content": question},
        ],
        temperature=0.4,
        max_tokens=500,
    )

    return response.choices[0].message.content or "Не получилось получить ответ от AI."


@dp.message(Command("ask"))
async def ask_handler(message: Message) -> None:
    parts = message.text.split(maxsplit=1) if message.text else []

    if len(parts) < 2:
        await message.answer("Использование: /ask твой вопрос")
        return

    question = parts[1].strip()
    await message.answer("🤖 Думаю над ответом...")

    try:
        answer = await ask_ai(question)
    except Exception:
        await message.answer("Ошибка AI помощника, попробуйте позже")
        return

    await message.answer("🤖 AI Crypto Assistant\n\n" + answer)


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


def format_price(value: str | None) -> str:
    number = to_float(value)

    if number >= 1000:
        return f"{number:,.2f}"
    if number >= 1:
        return f"{number:,.4f}"
    if number > 0:
        return f"{number:.8f}".rstrip("0").rstrip(".")
    return "N/A"


def format_percent(value: str | None) -> str:
    percent = to_float(value) * 100
    sign = "+" if percent > 0 else ""
    return f"{sign}{percent:.2f}%"


def format_volume(value: str | None) -> str:
    number = to_float(value)

    if number >= 1_000_000_000:
        return f"{number / 1_000_000_000:.2f}B"
    if number >= 1_000_000:
        return f"{number / 1_000_000:.2f}M"
    if number >= 1_000:
        return f"{number / 1_000:.2f}K"
    return f"{number:.2f}"


def get_market_state(change: float) -> tuple[str, str]:
    if change >= 10:
        return "🟢 Сильный импульс", "⚠️ Возможен перегрев после резкого роста"
    if change >= 3:
        return "🟢 Покупатели активны", "⚠️ Не входить без проверки графика"
    if change > 0:
        return "🟡 Умеренный рост", "⚠️ Нужен объём и подтверждение движения"
    if change <= -5:
        return "🔴 Давление продавцов", "⚠️ Возможен дальнейший откат"
    return "🔴 Слабость рынка", "⚠️ Лучше дождаться признаков разворота"


def format_price_report(ticker: dict) -> str:
    symbol = ticker.get("symbol", "N/A")
    price = format_price(ticker.get("lastPrice"))
    change_raw = to_float(ticker.get("price24hPcnt")) * 100
    change = format_percent(ticker.get("price24hPcnt"))
    high = format_price(ticker.get("highPrice24h"))
    low = format_price(ticker.get("lowPrice24h"))
    turnover = format_volume(ticker.get("turnover24h"))
    volume = format_volume(ticker.get("volume24h"))
    state, risk = get_market_state(change_raw)

    return (
        f"📊 {symbol} | Bybit Spot\n\n"
        f"Цена сейчас:\n"
        f"💵 {price} USDT\n\n"
        f"Движение:\n"
        f"📈 24ч: {change}\n"
        f"🔺 High 24ч: {high}\n"
        f"🔻 Low 24ч: {low}\n\n"
        f"Активность:\n"
        f"💸 Оборот 24ч: {turnover} USDT\n"
        f"📦 Объём 24ч: {volume}\n\n"
        f"Состояние:\n"
        f"{state}\n"
        f"{risk}\n\n"
        f"Команды:\n"
        f"/top — кто растёт\n"
        f"/recommend — идеи для наблюдения"
    )


def format_short_card(index: int, ticker: dict) -> str:
    symbol = ticker.get("symbol", "N/A")
    price = format_price(ticker.get("lastPrice"))
    change = format_percent(ticker.get("price24hPcnt"))
    turnover = format_volume(ticker.get("turnover24h"))
    change_number = to_float(ticker.get("price24hPcnt"))
    emoji = "🟢" if change_number > 0 else "🔴"

    return (
        f"{emoji} {index}. {symbol}\n"
        f"💵 {price} USDT\n"
        f"📈 24ч: {change}\n"
        f"💸 Оборот: {turnover} USDT"
    )


def format_recommend_card(index: int, ticker: dict) -> str:
    symbol = ticker.get("symbol", "N/A")
    price = format_price(ticker.get("lastPrice"))
    change_raw = to_float(ticker.get("price24hPcnt")) * 100
    change = format_percent(ticker.get("price24hPcnt"))
    turnover = format_volume(ticker.get("turnover24h"))
    high = format_price(ticker.get("highPrice24h"))
    low = format_price(ticker.get("lowPrice24h"))
    state, risk = get_market_state(change_raw)

    return (
        f"🎯 {index}. {symbol}\n"
        f"━━━━━━━━━━━━━━\n"
        f"💵 Цена: {price} USDT\n"
        f"📈 24ч: {change}\n"
        f"🔺 High: {high}\n"
        f"🔻 Low: {low}\n"
        f"💸 Оборот: {turnover} USDT\n\n"
        f"Оценка:\n"
        f"{state}\n"
        f"{risk}"
    )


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

    await message.answer(format_price_report(ticker))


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
        await message.answer("🪙 Первые 50 пар Bybit Spot:\n\n" + "\n".join(symbols))
        return

    popular = [ticker for ticker in tickers if ticker.get("symbol") in TOP_SYMBOLS]
    popular.sort(key=lambda item: TOP_SYMBOLS.index(item.get("symbol")))
    lines = [format_short_card(index, ticker) for index, ticker in enumerate(popular, start=1)]
    await message.answer("🪙 Популярные монеты | Bybit Spot\n\n" + "\n\n".join(lines))


@dp.message(Command("top"))
async def top_handler(message: Message) -> None:
    try:
        tickers = await fetch_tickers()
    except (aiohttp.ClientError, asyncio.TimeoutError):
        await message.answer("Ошибка соединения с API, попробуйте позже")
        return

    usdt_tickers = [ticker for ticker in tickers if ticker.get("symbol", "").endswith("USDT")]
    top = sorted(usdt_tickers, key=lambda item: to_float(item.get("price24hPcnt")), reverse=True)[:7]

    if not top:
        await message.answer("Монеты не найдены")
        return

    lines = [format_short_card(index, ticker) for index, ticker in enumerate(top, start=1)]
    await message.answer(
        "🚀 TOP GAINERS | 24H\n\n"
        + "\n\n".join(lines)
        + "\n\n⚠️ Не финсовет. Проверяй график, ликвидность и риск."
    )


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
    selected = [item[0] for item in candidates[:5]]

    if not selected:
        await message.answer("Сейчас нет понятных идей для наблюдения")
        return

    lines = [format_recommend_card(index, ticker) for index, ticker in enumerate(selected, start=1)]
    await message.answer(
        "🎯 Watchlist на сейчас\n\n"
        "Авто-фильтр ищет монеты с ростом, объёмом и активностью на Bybit Spot.\n\n"
        + "\n\n".join(lines)
        + "\n\n⚠️ Это не финансовый совет. Бот не гарантирует рост. Перед входом проверь график, новости и риск-менеджмент."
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
