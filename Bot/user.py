"""user.py

Пользовательская часть:
- /start
- Создать заявку (только текст + опционально фото)
- Посмотреть "Мои заявки"

В проекте НЕТ:
- VIN, телефон
- погоды, AI, чатов и прочего
"""

import aiogram
from aiogram import F
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import (
    Message,
    CallbackQuery,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
)

from datetime import datetime, timezone, timedelta

from dispatcher import dp
from common import bot, ADMIN_CHAT_ID, EXECUTOR_CHAT_ID
from states import Form
import db
from aiogram.exceptions import TelegramBadRequest

async def safe_send_message(chat_id: int, text: str):
    try:
        await bot.send_message(chat_id, text)
        return True
    except TelegramBadRequest as e:
        if "chat not found" in str(e):
            return False
        raise


MSK = timezone(timedelta(hours=3))



def main_menu(user_id: int) -> InlineKeyboardMarkup:
    """Главное меню.

    - Обычным пользователям: создание заявки + мои заявки.
    - Исполнителю/Админу дополнительно показываем их панели.
    """

    buttons = [
        [InlineKeyboardButton(text="➕ Новая заявка", callback_data="req_new")],
        [InlineKeyboardButton(text="🗂 Мои заявки", callback_data="req_my")],
    ]

    if user_id == EXECUTOR_CHAT_ID:
        buttons.append([InlineKeyboardButton(text="🧑‍🔧 Панель исполнителя", callback_data="exec_panel")])

    if user_id == ADMIN_CHAT_ID:
        buttons.append([InlineKeyboardButton(text="🛡 Панель админа", callback_data="adm_panel")])

    return InlineKeyboardMarkup(inline_keyboard=buttons)


@dp.message(Command("start"))
async def cmd_start(message: Message, state: FSMContext):
    """Старт."""
    await state.clear()
    await message.answer("👋 Выберите действие:", reply_markup=main_menu(message.from_user.id))


@dp.callback_query(F.data == "back_to_main")
async def back_to_main(callback: CallbackQuery, state: FSMContext):
    """Вернуться в главное меню."""
    await state.clear()
    await callback.message.answer("👋 Выберите действие:", reply_markup=main_menu(callback.from_user.id))
    await callback.answer()


# -------------------- Создание заявки --------------------

@dp.callback_query(F.data == "req_new")
async def new_request(callback: CallbackQuery, state: FSMContext):
    """Начать создание заявки."""
    await state.clear()
    await callback.message.answer("✍️ Опишите заявку одним сообщением:")
    await state.set_state(Form.request_text)
    await callback.answer()


@dp.message(Form.request_text)
async def request_text(message: Message, state: FSMContext):
    """Поймали текст заявки -> предлагаем добавить фото."""
    text = (message.text or "").strip()
    if len(text) < 2:
        await message.answer("⚠️ Слишком коротко. Опишите заявку чуть подробнее.")
        return

    await state.update_data(text=text)

    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📎 Добавить фото", callback_data="req_photo_add")],
        [InlineKeyboardButton(text="🚫 Без фото", callback_data="req_photo_skip")],
        [InlineKeyboardButton(text="↩ В меню", callback_data="back_to_main")],
    ])
    await message.answer("Хотите приложить фото?", reply_markup=keyboard)


@dp.callback_query(F.data == "req_photo_add")
async def req_photo_add(callback: CallbackQuery, state: FSMContext):
    """Попросить фото."""
    await callback.message.answer("📸 Отправьте фото одним сообщением (без альбомов).")
    await state.set_state(Form.request_photo)
    await callback.answer()


@dp.callback_query(F.data == "req_photo_skip")
async def req_photo_skip(callback: CallbackQuery, state: FSMContext):
    """Создать заявку без фото."""
    data = await state.get_data()
    text = data.get("text", "").strip()
    if not text:
        await callback.message.answer("⚠️ Не найден текст заявки. Начните заново.", reply_markup=main_menu(callback.from_user.id))
        await state.clear()
        await callback.answer()
        return

    ts = datetime.now(MSK).isoformat()
    db.create_request(text=text, user_id=callback.from_user.id, timestamp=ts, photo_id=None)

    # Уведомление исполнителю и админу (оба видят новую заявку).
    ok = await safe_send_message(EXECUTOR_CHAT_ID, f"🆕 Новая заявка\n\n📝 {text}\n🕓 {ts}")
    if not ok:
        # если исполнитель не найден — сообщим админу, но не уроним бота
        await bot.send_message(ADMIN_CHAT_ID,
            "⚠️ Не смог отправить заявку исполнителю: chat not found.\n"
            "Проверь EXECUTOR_CHAT_ID и чтобы исполнитель нажал /start у бота."
        )
    await bot.send_message(ADMIN_CHAT_ID, f"🆕 Новая заявка\n\n📝 {text}\n🕓 {ts}")

    await callback.message.answer("✅ Заявка создана!", reply_markup=main_menu(callback.from_user.id))
    await state.clear()
    await callback.answer()


@dp.message(Form.request_photo, F.photo)
async def req_with_photo(message: Message, state: FSMContext):
    """Создать заявку с фото."""
    data = await state.get_data()
    text = (data.get("text") or "").strip()
    if not text:
        await message.answer("⚠️ Не найден текст заявки. Начните заново.", reply_markup=main_menu(message.from_user.id))
        await state.clear()
        return

    photo_id = message.photo[-1].file_id
    ts = message.date.astimezone(MSK).isoformat()
    db.create_request(text=text, user_id=message.from_user.id, timestamp=ts, photo_id=photo_id)

    ok = await safe_send_message(EXECUTOR_CHAT_ID, f"🆕 Новая заявка\n\n📝 {text}\n🕓 {ts}")
    if not ok:
        # если исполнитель не найден — сообщим админу, но не уроним бота
        await bot.send_message(ADMIN_CHAT_ID,
            "⚠️ Не смог отправить заявку исполнителю: chat not found.\n"
            "Проверь EXECUTOR_CHAT_ID и чтобы исполнитель нажал /start у бота."
        )
    await bot.send_photo(EXECUTOR_CHAT_ID, photo=photo_id, caption="📎 Фото к заявке")

    await bot.send_message(ADMIN_CHAT_ID, f"🆕 Новая заявка\n\n📝 {text}\n🕓 {ts}")
    await bot.send_photo(ADMIN_CHAT_ID, photo=photo_id, caption="📎 Фото к заявке")

    await message.answer("✅ Заявка создана!", reply_markup=main_menu(message.from_user.id))
    await state.clear()


@dp.message(Form.request_photo)
async def req_photo_waiting(message: Message):
    """Если прислали не фото — просим фото."""
    await message.answer("📸 Пожалуйста, отправьте фото. Или вернитесь в меню командой /start.")


# -------------------- Мои заявки --------------------

@dp.callback_query(F.data == "req_my")
async def my_requests(callback: CallbackQuery):
    """Показать заявки пользователя."""
    requests = db.list_user_requests(callback.from_user.id)

    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="↩ В меню", callback_data="back_to_main")]
    ])

    if not requests:
        await callback.message.answer("📬 У вас пока нет заявок.", reply_markup=keyboard)
        await callback.answer()
        return

    def status_label(r: dict) -> str:
        # Понятные статусы пользователю.
        if r.get("docs_received") == 1:
            return "📄 Документы получены"
        if r.get("status") == "done":
            return "✅ Выполнено"
        return "⌛ В работе"

    text = "📄 Ваши заявки:\n"
    for r in requests:
        text += (
            f"\n🆔 #{r['id']} | {status_label(r)}\n"
            f"📝 {r['text']}\n"
            f"🕓 {r['timestamp']}\n"
            "–––––"
        )

    await callback.message.answer(text, reply_markup=keyboard)
    await callback.answer()
