import requests
from aiogram.types import CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.fsm.context import FSMContext
from states import Form
from datetime import datetime

API_KEY = "72adfef82a7d458289fcf71067539874"

SUPPORTED_CITIES = {
    "москва": 524901,
    "санкт-петербург": 498817,
    "казань": 551487,
    "екатеринбург": 1486209,
    "новосибирск": 1496747,
    "самара": 1493445,
    "ростов-на-дону": 501175,
    "омск": 1496153,
    "нижний новгород": 520555,
    "челябинск": 1508291
}

WEATHER_EMOJI = {
    "ясно": "☀️",
    "облачно": "☁️",
    "переменная облачность": "🌤",
    "небольшой дождь": "🌧",
    "дождь": "🌧",
    "сильный дождь": "🌧",
    "гроза": "⛈",
    "снег": "❄️",
    "туман": "🌫"
}

def wind_direction(deg: int) -> str:
    directions = ['⬆️С', '↗️СВ', '➡️В', '↘️ЮВ', '⬇️Ю', '↙️ЮЗ', '⬅️З', '↖️СЗ']
    return directions[int((deg + 22.5) / 45) % 8]

def format_unix_time(ts: int) -> str:
    return datetime.utcfromtimestamp(ts).strftime('%H:%M')

def format_weather(data: dict, location: str) -> str:
    main = data['main']
    wind = data['wind']
    weather = data['weather'][0]
    sys = data.get('sys', {})
    visibility = data.get('visibility', 0) / 1000
    emoji = WEATHER_EMOJI.get(weather['description'].lower(), '')

    return (
        f"🌦 Погода в {location}:\n"
        f"{emoji} {weather['description'].capitalize()}\n"
        f"🌡 Температура: {main['temp']}°C (мин: {main['temp_min']}°C / макс: {main['temp_max']}°C)\n"
        f"🥵 Ощущается как: {main['feels_like']}°C\n"
        f"💧 Влажность: {main['humidity']}%\n"
        f"📊 Давление: {main['pressure']} гПа\n"
        f"🌫 Видимость: {visibility:.1f} км\n"
        f"💨 Ветер: {wind['speed']} м/с {wind_direction(wind.get('deg', 0))}\n"
        f"🌅 Восход: {format_unix_time(sys.get('sunrise', 0))} | 🌇 Закат: {format_unix_time(sys.get('sunset', 0))}"
    )

def get_weather_by_city_id(city_id: int) -> str:
    url = f"https://api.openweathermap.org/data/2.5/weather?id={city_id}&appid={API_KEY}&units=metric&lang=ru"
    try:
        r = requests.get(url)
        r.raise_for_status()
        data = r.json()
        city_name = data.get('name', 'городе')
        return format_weather(data, city_name)
    except Exception as e:
        return f"⚠️ Не удалось получить данные о погоде.\nОшибка: {e}"

def get_weather_by_coordinates(lat: float, lon: float) -> str:
    url = f"https://api.openweathermap.org/data/2.5/weather?lat={lat}&lon={lon}&appid={API_KEY}&units=metric&lang=ru"
    try:
        r = requests.get(url)
        r.raise_for_status()
        data = r.json()
        city_name = data.get('name', f"{lat},{lon}")
        return format_weather(data, city_name)
    except Exception as e:
        return f"⚠️ Не удалось получить погоду по координатам.\nОшибка: {e}"

async def handle_weather_menu(callback: CallbackQuery):
    city_buttons = [
        [InlineKeyboardButton(text=city.title(), callback_data=f"weather:{city}")]
        for city in SUPPORTED_CITIES
    ]
    city_buttons.append([InlineKeyboardButton(text="↩ Назад", callback_data="extra_menu")])
    keyboard = InlineKeyboardMarkup(inline_keyboard=city_buttons)
    await callback.message.edit_text("🌆 Выберите город:", reply_markup=keyboard)
    await callback.answer()

async def handle_weather_request(callback: CallbackQuery):
    city = callback.data.split(":")[1]
    city_id = SUPPORTED_CITIES.get(city.lower())
    if not city_id:
        await callback.message.answer("❌ Город не найден.")
        await callback.answer()
        return
    weather_text = get_weather_by_city_id(city_id)
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="↩ Назад", callback_data="weather_menu")]
    ])
    await callback.message.edit_text(weather_text, reply_markup=keyboard)
    await callback.answer()

async def handle_weather_by_geo(callback: CallbackQuery, state: FSMContext):
    await callback.message.answer("📍 Отправьте геопозицию (через 📎 > Локация)")
    await callback.answer()
    await state.set_state(Form.confirm_photo)
