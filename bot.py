import asyncio
import json
import logging
import os
import re

from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command
from aiogram.types import (
    Message,
    WebAppInfo,
    KeyboardButton,
    ReplyKeyboardMarkup,
)

from dotenv import load_dotenv

from converter import markdown_to_mdv2

logging.basicConfig(level=logging.INFO)

load_dotenv()  # подхватывает переменные из файла .env рядом с bot.py

BOT_TOKEN = os.environ.get("BOT_TOKEN")
WEBAPP_URL = os.environ.get("WEBAPP_URL")

if not BOT_TOKEN:
    raise SystemExit(
        "Не задан BOT_TOKEN. Скопируй .env.example в .env и впиши токен от @BotFather."
    )
if not WEBAPP_URL:
    raise SystemExit(
        "Не задан WEBAPP_URL. Впиши в .env https-ссылку на захостенный webapp/index.html."
    )

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()


@dp.message(Command("start"))
async def start(message: Message):
    kb = ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="📝 Открыть редактор", web_app=WebAppInfo(url=WEBAPP_URL))]],
        resize_keyboard=True,
    )
    await message.answer(
        "Жми кнопку снизу, вставляй текст с разметкой (Markdown или HTML) "
        "и жми «Отправить» — пришлю его тебе же уже отформатированным.",
        reply_markup=kb,
    )


@dp.message(F.web_app_data)
async def handle_webapp_data(message: Message):
    try:
        payload = json.loads(message.web_app_data.data)
        mode = payload.get("mode", "markdown")
        text = payload.get("text", "")
    except (json.JSONDecodeError, AttributeError):
        await message.answer("Не удалось прочитать данные из мини-аппа.")
        return

    if not text.strip():
        await message.answer("Пустой текст, нечего отправлять.")
        return

    try:
        if mode == "html":
            await message.answer(text, parse_mode="HTML")
        else:
            converted = markdown_to_mdv2(text)
            await message.answer(converted, parse_mode="MarkdownV2")
    except Exception as e:
        logging.exception("Ошибка отправки отформатированного сообщения")
        await message.answer(
            f"Telegram отклонил разметку (скорее всего, незакрытый тег или сломанная вложенность).\n"
            f"Текст ошибки: {e}"
        )


async def main():
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
