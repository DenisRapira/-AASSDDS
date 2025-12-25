"""admin.py

Две роли:

1) Исполнитель (EXECUTOR_CHAT_ID)
   - Видит список невыполненных заявок
   - Ставит галочку "✅ Выполнено"

2) Админ (ADMIN_CHAT_ID)
   - Видит список выполненных заявок без отметки документов
   - Ставит галочку "📄 Документы получены"

Важно: здесь только заявки. Никаких VIN/телефонов/погоды/AI/чата.
"""

from aiogram import F
from aiogram.types import CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton

from dispatcher import dp
from common import bot, ADMIN_CHAT_ID, EXECUTOR_CHAT_ID
import db


# -------------------- Панель исполнителя --------------------

@dp.callback_query(F.data == "exec_panel")
async def exec_panel(callback: CallbackQuery):
    """Меню исполнителя."""
    if callback.from_user.id != EXECUTOR_CHAT_ID:
        await callback.answer("⛔ Нет доступа", show_alert=True)
        return

    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📋 Невыполненные заявки", callback_data="exec_list")],
        [InlineKeyboardButton(text="↩ В меню", callback_data="back_to_main")],
    ])
    await callback.message.answer("🧑‍🔧 Панель исполнителя:", reply_markup=keyboard)
    await callback.answer()


@dp.callback_query(F.data == "exec_list")
async def exec_list(callback: CallbackQuery):
    """Показать список заявок исполнителю (pending)."""
    if callback.from_user.id != EXECUTOR_CHAT_ID:
        await callback.answer("⛔ Нет доступа", show_alert=True)
        return

    requests = db.list_requests_for_executor()
    if not requests:
        await callback.message.answer("✅ Нет активных заявок.")
        await callback.answer()
        return

    for r in requests:
        text = (
            f"🆔 #{r['id']} | ⌛ В работе\n"
            f"📝 {r['text']}\n"
            f"🕓 {r['timestamp']}"
        )

        markup = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="✅ Выполнено", callback_data=f"exec_done:{r['id']}")]
        ])

        if r.get("photo_id"):
            await bot.send_photo(callback.from_user.id, photo=r["photo_id"], caption=text, reply_markup=markup)
        else:
            await bot.send_message(callback.from_user.id, text, reply_markup=markup)

    await callback.answer()


@dp.callback_query(F.data.startswith("exec_done:"))
async def exec_done(callback: CallbackQuery):
    """Исполнитель отмечает заявку выполненной."""
    if callback.from_user.id != EXECUTOR_CHAT_ID:
        await callback.answer("⛔ Нет доступа", show_alert=True)
        return

    req_id = int(callback.data.split(":", 1)[1])
    db.mark_done(req_id)

    # Обновляем карточку у исполнителя.
    if callback.message.photo:
        old = callback.message.caption or ""
        await callback.message.edit_caption(old + "\n✅ Выполнено")
    else:
        old = callback.message.text or ""
        await callback.message.edit_text(old + "\n✅ Выполнено")

    # Уведомляем админа, что заявку можно проверить.
    r = db.get_request(req_id)
    if r:
        await bot.send_message(
            ADMIN_CHAT_ID,
            f"✅ Заявка выполнена исполнителем\n\n🆔 #{r['id']}\n📝 {r['text']}\n🕓 {r['timestamp']}\n\nТеперь можно отметить документы.",
        )

    await callback.answer("Готово")


# -------------------- Панель админа --------------------

@dp.callback_query(F.data == "adm_panel")
async def adm_panel(callback: CallbackQuery):
    """Меню админа."""
    if callback.from_user.id != ADMIN_CHAT_ID:
        await callback.answer("⛔ Нет доступа", show_alert=True)
        return

    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📄 На проверку документов", callback_data="adm_list")],
        [InlineKeyboardButton(text="📊 Статистика", callback_data="adm_stats")],
        [InlineKeyboardButton(text="↩ В меню", callback_data="back_to_main")],
    ])
    await callback.message.answer("🛡 Панель админа:", reply_markup=keyboard)
    await callback.answer()


@dp.callback_query(F.data == "adm_list")
async def adm_list(callback: CallbackQuery):
    """Список заявок, где выполнено, но документы ещё не получены."""
    if callback.from_user.id != ADMIN_CHAT_ID:
        await callback.answer("⛔ Нет доступа", show_alert=True)
        return

    requests = db.list_requests_for_admin()
    if not requests:
        await callback.message.answer("✅ Нет заявок на проверку документов.")
        await callback.answer()
        return

    for r in requests:
        text = (
            f"🆔 #{r['id']} | ✅ Выполнено\n"
            f"📝 {r['text']}\n"
            f"🕓 {r['timestamp']}"
        )
        markup = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="📄 Документы получены", callback_data=f"adm_docs:{r['id']}")]
        ])

        if r.get("photo_id"):
            await bot.send_photo(callback.from_user.id, photo=r["photo_id"], caption=text, reply_markup=markup)
        else:
            await bot.send_message(callback.from_user.id, text, reply_markup=markup)

    await callback.answer()


@dp.callback_query(F.data.startswith("adm_docs:"))
async def adm_docs(callback: CallbackQuery):
    """Админ отмечает 'Документы получены'."""
    if callback.from_user.id != ADMIN_CHAT_ID:
        await callback.answer("⛔ Нет доступа", show_alert=True)
        return

    req_id = int(callback.data.split(":", 1)[1])
    db.mark_docs_received(req_id)

    # Обновляем карточку у админа.
    if callback.message.photo:
        old = callback.message.caption or ""
        await callback.message.edit_caption(old + "\n📄 Документы получены")
    else:
        old = callback.message.text or ""
        await callback.message.edit_text(old + "\n📄 Документы получены")

    # Можно уведомить пользователя, что всё закрыто.
    r = db.get_request(req_id)
    if r:
        try:
            await bot.send_message(r["user_id"], f"✅ Ваша заявка #{r['id']} закрыта. Документы получены.")
        except Exception:
            # Пользователь мог заблокировать бота или чат недоступен.
            pass

    await callback.answer("Готово")


@dp.callback_query(F.data == "adm_stats")
async def adm_stats(callback: CallbackQuery):
    """Короткая статистика."""
    if callback.from_user.id != ADMIN_CHAT_ID:
        await callback.answer("⛔ Нет доступа", show_alert=True)
        return

    total, done, docs = db.stats()
    pending = total - done

    text = (
        "📊 Статистика:\n"
        f"🔹 Всего заявок: {total}\n"
        f"⌛ В работе: {pending}\n"
        f"✅ Выполнено: {done}\n"
        f"📄 Документы получены: {docs}"
    )

    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="↩ Назад", callback_data="adm_panel")]
    ])

    await callback.message.answer(text, reply_markup=keyboard)
    await callback.answer()
