"""db.py

SQLite-хранилище заявок.

Требования проекта:
- Только функционал заявок.
- Два роли:
  1) Исполнитель: отмечает "Выполнено".
  2) Админ: проверяет выполненные и отмечает "Документы получены".

Схема таблицы requests (актуальная):
    id INTEGER PK
    text TEXT                 -- текст заявки
    photo_id TEXT NULL        -- опционально фото
    user_id INTEGER           -- кто создал
    status TEXT               -- 'pending' | 'done'
    docs_received INTEGER     -- 0/1
    timestamp TEXT            -- ISO datetime

Если в файле bot.db лежит старая схема, делаем миграцию.
"""

import sqlite3
from typing import List, Dict, Optional, Tuple

DB_PATH = "bot.db"


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def _table_columns(conn: sqlite3.Connection, table: str) -> List[str]:
    cur = conn.execute(f"PRAGMA table_info({table})")
    return [row[1] for row in cur.fetchall()]


def _requests_table_is_new(conn: sqlite3.Connection) -> bool:
    try:
        cols = _table_columns(conn, "requests")
    except sqlite3.OperationalError:
        return False
    required = {"id", "text", "photo_id", "user_id", "status", "docs_received", "timestamp"}
    return required.issubset(set(cols))


def init_db() -> None:
    """Создать таблицу в актуальной схеме (если её нет)."""
    conn = get_connection()
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS requests (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            text TEXT NOT NULL,
            photo_id TEXT,
            user_id INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'pending',
            docs_received INTEGER NOT NULL DEFAULT 0,
            timestamp TEXT NOT NULL
        )
        """
    )
    conn.commit()
    conn.close()


def migrate_db_if_needed() -> None:
    """Миграция со старой схемы (type/phone/vin/part...) на новую (text + docs_received)."""
    conn = get_connection()

    # Таблицы может не быть.
    try:
        old_cols = _table_columns(conn, "requests")
    except sqlite3.OperationalError:
        conn.close()
        init_db()
        return

    if _requests_table_is_new(conn):
        conn.close()
        return

    # Если это старая таблица — создаём новую и переносим данные.
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS requests_new (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            text TEXT NOT NULL,
            photo_id TEXT,
            user_id INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'pending',
            docs_received INTEGER NOT NULL DEFAULT 0,
            timestamp TEXT NOT NULL
        )
        """
    )

    # Пытаемся перенести из максимально похожей старой схемы.
    # Ожидаемые старые колонки: type, phone, vin, part, photo_id, user_id, status, timestamp
    select_cols: List[str] = []
    for c in ["type", "phone", "vin", "part", "photo_id", "user_id", "status", "timestamp"]:
        if c in old_cols:
            select_cols.append(c)

    if not select_cols:
        # Вообще непонятная схема — просто пересоздаём таблицу.
        conn.execute("DROP TABLE IF EXISTS requests")
        conn.execute("ALTER TABLE requests_new RENAME TO requests")
        conn.commit()
        conn.close()
        return

    cur = conn.execute(f"SELECT {', '.join(select_cols)} FROM requests")
    rows = cur.fetchall()

    for row in rows:
        type_ = row["type"] if "type" in row.keys() else "Заявка"
        phone = row["phone"] if "phone" in row.keys() else ""
        vin = row["vin"] if "vin" in row.keys() else ""
        part = row["part"] if "part" in row.keys() else ""
        photo_id = row["photo_id"] if "photo_id" in row.keys() else None
        user_id = int(row["user_id"]) if "user_id" in row.keys() else 0
        old_status = (row["status"] if "status" in row.keys() else "pending") or "pending"
        ts = row["timestamp"] if "timestamp" in row.keys() else ""

        # Склеиваем в текст (чтобы ничего не потерять при переносе).
        text_parts = [str(type_).strip()]
        if phone:
            text_parts.append(f"тел: {phone}")
        if vin:
            text_parts.append(f"VIN: {vin}")
        if part:
            text_parts.append(f"{part}")
        text = " | ".join([p for p in text_parts if p])

        status = "done" if ("done" in old_status.lower() or "выполн" in old_status.lower()) else "pending"

        conn.execute(
            """
            INSERT INTO requests_new (text, photo_id, user_id, status, docs_received, timestamp)
            VALUES (?, ?, ?, ?, 0, ?)
            """,
            (text, photo_id, user_id, status, ts),
        )

    conn.execute("DROP TABLE IF EXISTS requests")
    conn.execute("ALTER TABLE requests_new RENAME TO requests")
    conn.commit()
    conn.close()


def create_request(text: str, user_id: int, timestamp: str, photo_id: Optional[str] = None) -> None:
    """Создать заявку."""
    conn = get_connection()
    conn.execute(
        """
        INSERT INTO requests (text, photo_id, user_id, status, docs_received, timestamp)
        VALUES (?, ?, ?, 'pending', 0, ?)
        """,
        (text, photo_id, user_id, timestamp),
    )
    conn.commit()
    conn.close()


def list_requests_for_executor() -> List[Dict]:
    """Заявки для исполнителя: только те, что ещё не выполнены."""
    conn = get_connection()
    cur = conn.execute(
        "SELECT * FROM requests WHERE status != 'done' ORDER BY timestamp DESC"
    )
    rows = cur.fetchall()
    conn.close()
    return [dict(r) for r in rows]


def list_requests_for_admin() -> List[Dict]:
    """Заявки для админа: выполненные, но без отметки "документы получены"."""
    conn = get_connection()
    cur = conn.execute(
        """
        SELECT * FROM requests
        WHERE status = 'done' AND docs_received = 0
        ORDER BY timestamp DESC
        """
    )
    rows = cur.fetchall()
    conn.close()
    return [dict(r) for r in rows]


def list_user_requests(user_id: int) -> List[Dict]:
    """История заявок пользователя."""
    conn = get_connection()
    cur = conn.execute(
        "SELECT * FROM requests WHERE user_id = ? ORDER BY timestamp DESC",
        (user_id,),
    )
    rows = cur.fetchall()
    conn.close()
    return [dict(r) for r in rows]


def mark_done(request_id: int) -> None:
    """Отметить заявку выполненной (исполнитель)."""
    conn = get_connection()
    conn.execute("UPDATE requests SET status = 'done' WHERE id = ?", (request_id,))
    conn.commit()
    conn.close()


def mark_docs_received(request_id: int) -> None:
    """Отметить "Документы получены" (админ)."""
    conn = get_connection()
    conn.execute("UPDATE requests SET docs_received = 1 WHERE id = ?", (request_id,))
    conn.commit()
    conn.close()


def get_request(request_id: int) -> Optional[Dict]:
    conn = get_connection()
    cur = conn.execute("SELECT * FROM requests WHERE id = ?", (request_id,))
    row = cur.fetchone()
    conn.close()
    return dict(row) if row else None


def stats() -> Tuple[int, int, int]:
    """(всего, выполнено, документы_получены)"""
    conn = get_connection()
    total = conn.execute("SELECT COUNT(*) FROM requests").fetchone()[0]
    done = conn.execute("SELECT COUNT(*) FROM requests WHERE status = 'done'").fetchone()[0]
    docs = conn.execute("SELECT COUNT(*) FROM requests WHERE docs_received = 1").fetchone()[0]
    conn.close()
    return int(total), int(done), int(docs)


# Инициализация + миграция при импорте.
migrate_db_if_needed()
init_db()
