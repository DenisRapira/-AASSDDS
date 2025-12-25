# Запуск бота на Railway

## Что добавить в Railway → Variables
- `BOT_TOKEN` — токен бота
- `ADMIN_CHAT_ID` — числовой Telegram ID администратора
- `EXECUTOR_CHAT_ID` — числовой Telegram ID исполнителя

> Важно: **бот не сможет написать пользователю, пока он не нажмёт /start у бота**. Иначе будет ошибка `Bad Request: chat not found`.

## Файлы уже добавлены в проект
- `requirements.txt` — зависимости
- `Procfile` — команда запуска (worker)
- `nixpacks.toml` и `railway.json` — фиксируют `python main.py`
- `.env.example` — пример переменных

## Как деплоить
1) Залей репозиторий на GitHub (Railway удобнее всего деплоит из Git).
2) В Railway: **New Project → Deploy from GitHub**.
3) В Variables добавь переменные (см. выше).
4) Дождись деплоя — бот запустится командой `python main.py`.

## Примечание про SQLite
SQLite-файл (`bot.db`) хранится в файловой системе контейнера. При новом деплое/пересоздании окружения он может сброситься.
Если нужна 100% сохранность данных — лучше вынести базу в Postgres (Railway умеет добавлять Postgres как плагин).
