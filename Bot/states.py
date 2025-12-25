from aiogram.fsm.state import StatesGroup, State


class Form(StatesGroup):
    """Состояния только для создания заявки."""

    request_text = State()   # пользователь вводит текст заявки
    request_photo = State()  # пользователь отправляет фото (по желанию)
