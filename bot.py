import asyncio
import json
import logging
import os

from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command
from aiogram.methods import SendRichMessage
from aiogram.types import (
    InputRichMessage,
    KeyboardButton,
    Message,
    ReplyKeyboardMarkup,
    WebAppInfo,
)
from dotenv import load_dotenv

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
        "Жми кнопку снизу, вставляй текст с разметкой (поддерживаются таблицы, "
        "заголовки, списки, цитаты, спойлеры — почти весь GitHub-Flavored Markdown) "
        "и жми «Отправить» — пришлю его тебе же через Rich Message.",
        reply_markup=kb,
    )


@dp.message(F.web_app_data)
async def handle_webapp_data(message: Message):
    try:
        payload = json.loads(message.web_app_data.data)
        text = payload.get("text", "")
    except (json.JSONDecodeError, AttributeError):
        await message.answer("Не удалось прочитать данные из мини-аппа.")
        return

    if not text.strip():
        await message.answer("Пустой текст, нечего отправлять.")
        return

    # Rich Message (Bot API 10.1+): поле markdown принимает почти полный
    # GitHub-Flavored Markdown — таблицы, заголовки, списки, цитаты, спойлеры
    # и т.д. — практически без изменений, в отличие от старого MarkdownV2,
    # где всё приходилось жёстко экранировать вручную.
    rich_message = InputRichMessage(markdown=text)

    try:
        await bot(
            SendRichMessage(
                chat_id=message.chat.id,
                rich_message=rich_message,
            )
        )
    except Exception as e:
        logging.exception("Ошибка отправки rich-сообщения")
        await message.answer(
            "Telegram отклонил разметку (скорее всего, незакрытая таблица, "
            "незакрытый блок-цитата или превышен лимит в 500 блоков).\n"
            f"Текст ошибки: {e}"
        )


async def main():
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
