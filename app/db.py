"""Работа с базой данных SQLite: подключение, схема и начальное наполнение."""
import os
import sqlite3
from contextlib import contextmanager

import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS services (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    price INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS masters (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS master_services (
    master_id INTEGER NOT NULL REFERENCES masters(id),
    service_id INTEGER NOT NULL REFERENCES services(id),
    PRIMARY KEY (master_id, service_id)
);

CREATE TABLE IF NOT EXISTS bookings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    booking_date TEXT NOT NULL,
    slot_time TEXT NOT NULL,
    service_id INTEGER NOT NULL REFERENCES services(id),
    master_id INTEGER NOT NULL REFERENCES masters(id),
    client_email TEXT NOT NULL,
    price INTEGER NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS waitlist (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    booking_date TEXT,
    slot_time TEXT,
    service_id INTEGER NOT NULL REFERENCES services(id),
    master_id INTEGER REFERENCES masters(id),
    client_email TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
"""

# Названия услуг и цены (по брифу)
SERVICES = [
    ("Чистка лица", 4000),
    ("Пилинг", 3000),
    ("Массаж лица", 2000),
]

MASTERS = ["Мастер 1", "Мастер 2", "Мастер 3"]

# Кто какую услугу выполняет
MASTER_SERVICES = {
    "Мастер 1": ["Чистка лица", "Пилинг", "Массаж лица"],
    "Мастер 2": ["Чистка лица", "Пилинг", "Массаж лица"],
    "Мастер 3": ["Чистка лица", "Пилинг"],
}


def get_conn():
    """Открывает соединение, создавая каталог БД при необходимости."""
    directory = os.path.dirname(config.DB_PATH)
    if directory:
        os.makedirs(directory, exist_ok=True)
    conn = sqlite3.connect(config.DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


@contextmanager
def db():
    """Контекстный менеджер транзакции: commit по завершении, rollback при ошибке."""
    conn = get_conn()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def seed(conn):
    """Идемпотентное начальное наполнение справочников."""
    for name, price in SERVICES:
        conn.execute(
            "INSERT OR IGNORE INTO services(name, price) VALUES (?, ?)",
            (name, price),
        )
    for name in MASTERS:
        conn.execute("INSERT OR IGNORE INTO masters(name) VALUES (?)", (name,))

    service_ids = {
        row["name"]: row["id"]
        for row in conn.execute("SELECT id, name FROM services")
    }
    master_ids = {
        row["name"]: row["id"]
        for row in conn.execute("SELECT id, name FROM masters")
    }

    for master_name, service_names in MASTER_SERVICES.items():
        mid = master_ids[master_name]
        for service_name in service_names:
            conn.execute(
                "INSERT OR IGNORE INTO master_services(master_id, service_id) VALUES (?, ?)",
                (mid, service_ids[service_name]),
            )


def init_db():
    """Создаёт схему и наполняет справочники."""
    with db() as conn:
        conn.executescript(SCHEMA)
        seed(conn)
