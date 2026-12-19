"""Конфигурация приложения (читается из переменных окружения)."""
import os

# --- База данных ---
DB_PATH = os.getenv("DB_PATH", "data/booking.db")

# --- SMTP ---
SMTP_HOST = os.getenv("SMTP_HOST", "")
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
SMTP_USER = os.getenv("SMTP_USER", "")
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")
SMTP_FROM = os.getenv("SMTP_FROM", "") or SMTP_USER
SMTP_TLS = os.getenv("SMTP_TLS", "true").lower() in ("1", "true", "yes", "on")

# --- Режим работы салона ---
OPEN_HOUR = 10          # первый слот
CLOSE_HOUR = 20         # последний час работы (20:00 — специальный слот)
# Обычные слоты: 10:00 .. 19:00 (каждый длится 1 час)
REGULAR_SLOTS = [f"{h:02d}:00" for h in range(OPEN_HOUR, CLOSE_HOUR)]
# 20:00 — единичный слот на весь салон (бронируется один раз)
SPECIAL_SLOT = "20:00"
# Дни работы: понедельник..суббота (Python: Mon=0, Sun=6)
WORKDAYS = {0, 1, 2, 3, 4, 5}
