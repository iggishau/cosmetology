"""Smoke-тест ядра (без FastAPI): синтаксис, seed, доступность, email."""
import os
import py_compile
import sys
import tempfile
from datetime import date, timedelta

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ROOT, "app"))

# 1) Проверка синтаксиса всех модулей
for f in ["config.py", "db.py", "availability.py", "emailer.py", "main.py"]:
    py_compile.compile(os.path.join(ROOT, "app", f), doraise=True)
    print("[compile ok]", f)

# 2) Изолированная БД
os.environ["DB_PATH"] = os.path.join(tempfile.mkdtemp(), "test.db")

import config  # noqa: E402
import db  # noqa: E402
import availability  # noqa: E402
import emailer  # noqa: E402

db.init_db()

with db.db() as conn:
    services = conn.execute("SELECT id, name, price FROM services ORDER BY id").fetchall()
    masters = conn.execute("SELECT id, name FROM masters ORDER BY id").fetchall()
    links = conn.execute(
        "SELECT master_id, service_id FROM master_services ORDER BY master_id, service_id"
    ).fetchall()

assert [(s["name"], s["price"]) for s in services] == [
    ("Чистка лица", 4000), ("Пилинг", 3000), ("Массаж лица", 2000)
], services
assert [m["name"] for m in masters] == ["Мастер 1", "Мастер 2", "Мастер 3"], masters
# Мастер 3 (id=3) не делает массаж (id=3)
m3_services = [l["service_id"] for l in links if l["master_id"] == 3]
assert m3_services == [1, 2], m3_services
print("[seed ok]", [s["name"] for s in services])

# 3) Доступность: ближайший понедельник открыт, 10 обычных слотов у каждого
day = date.today()
while day.weekday() != 0:
    day += timedelta(days=1)
iso = day.isoformat()

av = availability.get_availability(iso)
assert av["open"] is True
assert av["special_available"] is True
assert av["regular_slots"] == [f"{h:02d}:00" for h in range(10, 20)]
for m in av["masters"]:
    assert len(m["free_slots"]) == 10, m
print("[availability ok]", iso, "regular:", len(av["regular_slots"]), "slots")

# Воскресенье закрыто
assert availability.get_availability((day + timedelta(days=6)).isoformat())["open"] is False
print("[sunday closed ok]")

# 4) Имитация броней: слот 20:00 один на салон, обычный слот по мастеру
with db.db() as conn:
    conn.execute(
        "INSERT INTO bookings(booking_date, slot_time, service_id, master_id, client_email, price) "
        "VALUES (?,?,?,?,?,?)", (iso, "20:00", 1, 1, "a@b.com", 4000),
    )
assert availability.get_availability(iso)["special_available"] is False
print("[20:00 single-slot ok]")

with db.db() as conn:
    conn.execute(
        "INSERT INTO bookings(booking_date, slot_time, service_id, master_id, client_email, price) "
        "VALUES (?,?,?,?,?,?)", (iso, "10:00", 1, 1, "b@b.com", 4000),
    )
av = availability.get_availability(iso)
m1 = next(m for m in av["masters"] if m["id"] == 1)
assert "10:00" not in m1["free_slots"], m1["free_slots"]
assert len(m1["free_slots"]) == 9
print("[regular slot booking ok]")

# 5) Email без SMTP — не падает, возвращает причину
res = emailer.send_booking_email("a@b.com", iso, "10:00", "Пилинг", 3000, "Мастер 1")
assert res["sent"] is False and res["error"], res
print("[email fallback ok]", res["error"][:40])

print("\nALL OK")
