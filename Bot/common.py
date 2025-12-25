from aiogram import Bot
import os

BOT_TOKEN = os.getenv("BOT_TOKEN")
if not BOT_TOKEN:
    raise RuntimeError("Не задан BOT_TOKEN в переменных окружения")

_admin = os.getenv("ADMIN_CHAT_ID")
_exec = os.getenv("EXECUTOR_CHAT_ID")
if not _admin or not _exec:
    raise RuntimeError("Не заданы ADMIN_CHAT_ID и/или EXECUTOR_CHAT_ID в переменных окружения")

ADMIN_CHAT_ID = int(_admin)

# Исполнитель — человек, который ставит галочку "Выполнено".
# Админ — проверяет и ставит "Документы получены".
EXECUTOR_CHAT_ID = int(_exec)

bot = Bot(token=BOT_TOKEN)