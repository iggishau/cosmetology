"""Веб-сервис записи к косметологу: REST API + раздача статики."""
import re
from contextlib import asynccontextmanager
from datetime import date
from typing import Optional

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel

import config
import availability as avail
import emailer
from db import db, init_db

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


app = FastAPI(title="Запись к косметологу", lifespan=lifespan)
app.mount("/static", StaticFiles(directory="app/static"), name="static")
templates = Jinja2Templates(directory="app/templates")


# ---------- Модели запросов ----------
class BookingRequest(BaseModel):
    date: str
    slot_time: str
    service_id: int
    master_id: int
    email: str


class WaitlistRequest(BaseModel):
    email: str
    service_id: int
    master_id: Optional[int] = None
    date: Optional[str] = None
    slot_time: Optional[str] = None


# ---------- Вспомогательные ----------
def _parse_date(value: str) -> date:
    try:
        return date.fromisoformat(value)
    except ValueError:
        raise HTTPException(status_code=400, detail="Некорректная дата")


def _check_email(email: str) -> str:
    email = email.strip()
    if not EMAIL_RE.match(email):
        raise HTTPException(status_code=400, detail="Некорректный email")
    return email


# ---------- Страница ----------
@app.get("/", response_class=HTMLResponse)
def index(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})


# ---------- API ----------
@app.get("/api/meta")
def meta():
    """Справочники: услуги с ценами, мастера и кто что делает."""
    with db() as conn:
        services = conn.execute(
            "SELECT id, name, price FROM services ORDER BY id"
        ).fetchall()
        masters = conn.execute(
            "SELECT id, name FROM masters ORDER BY id"
        ).fetchall()
        links = conn.execute(
            "SELECT master_id, service_id FROM master_services"
        ).fetchall()

    services_by_master = {}
    for row in links:
        services_by_master.setdefault(row["master_id"], []).append(row["service_id"])

    return {
        "services": [dict(s) for s in services],
        "masters": [
            {
                "id": m["id"],
                "name": m["name"],
                "service_ids": services_by_master.get(m["id"], []),
            }
            for m in masters
        ],
        "regular_slots": config.REGULAR_SLOTS,
        "special_slot": config.SPECIAL_SLOT,
    }


@app.get("/api/availability")
def availability(booking_date: str):
    """Свободные слоты по мастерам на выбранную дату."""
    _parse_date(booking_date)
    return avail.get_availability(booking_date)


@app.post("/api/bookings")
def create_booking(req: BookingRequest):
    """Создаёт запись и отправляет подтверждение на email."""
    email = _check_email(req.email)
    day = _parse_date(req.date)

    if not avail.is_open(day):
        raise HTTPException(status_code=400, detail="Салон не работает в этот день (Пн–Сб)")
    if day < date.today():
        raise HTTPException(status_code=400, detail="Нельзя записаться на прошедшую дату")

    if req.slot_time not in config.REGULAR_SLOTS and req.slot_time != config.SPECIAL_SLOT:
        raise HTTPException(status_code=400, detail="Некорректное время")

    with db() as conn:
        service = conn.execute(
            "SELECT id, name, price FROM services WHERE id = ?", (req.service_id,)
        ).fetchone()
        if service is None:
            raise HTTPException(status_code=404, detail="Услуга не найдена")

        master = conn.execute(
            "SELECT id, name FROM masters WHERE id = ?", (req.master_id,)
        ).fetchone()
        if master is None:
            raise HTTPException(status_code=404, detail="Мастер не найден")

        can_do = conn.execute(
            "SELECT 1 FROM master_services WHERE master_id = ? AND service_id = ?",
            (req.master_id, req.service_id),
        ).fetchone()
        if can_do is None:
            raise HTTPException(status_code=400, detail="Этот мастер не выполняет данную услугу")

        if req.slot_time == config.SPECIAL_SLOT:
            taken = conn.execute(
                "SELECT 1 FROM bookings WHERE booking_date = ? AND slot_time = ?",
                (req.date, config.SPECIAL_SLOT),
            ).fetchone()
            if taken is not None:
                raise HTTPException(status_code=409, detail="Слот 20:00 уже занят")
        else:
            taken = conn.execute(
                "SELECT 1 FROM bookings WHERE booking_date = ? AND slot_time = ? AND master_id = ?",
                (req.date, req.slot_time, req.master_id),
            ).fetchone()
            if taken is not None:
                raise HTTPException(status_code=409, detail="Это время уже занято")

        price = service["price"]
        cursor = conn.execute(
            "INSERT INTO bookings (booking_date, slot_time, service_id, master_id, client_email, price) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (req.date, req.slot_time, req.service_id, req.master_id, email, price),
        )
        booking_id = cursor.lastrowid

        service_name = service["name"]
        master_name = master["name"]

    email_result = emailer.send_booking_email(
        email, req.date, req.slot_time, service_name, price, master_name
    )

    return {
        "ok": True,
        "booking_id": booking_id,
        "price": price,
        "email_sent": email_result["sent"],
        "email_error": email_result["error"],
    }


@app.post("/api/waitlist")
def create_waitlist(req: WaitlistRequest):
    """Добавляет клиента в лист ожидания и отправляет письмо с пометкой в теме."""
    email = _check_email(req.email)

    with db() as conn:
        service = conn.execute(
            "SELECT id, name, price FROM services WHERE id = ?", (req.service_id,)
        ).fetchone()
        if service is None:
            raise HTTPException(status_code=404, detail="Услуга не найдена")

        master_name = None
        if req.master_id is not None:
            master = conn.execute(
                "SELECT id, name FROM masters WHERE id = ?", (req.master_id,)
            ).fetchone()
            if master is None:
                raise HTTPException(status_code=404, detail="Мастер не найден")
            can_do = conn.execute(
                "SELECT 1 FROM master_services WHERE master_id = ? AND service_id = ?",
                (req.master_id, req.service_id),
            ).fetchone()
            if can_do is None:
                raise HTTPException(status_code=400, detail="Этот мастер не выполняет данную услугу")
            master_name = master["name"]

        booking_date = req.date
        if booking_date is not None:
            _parse_date(booking_date)
        slot_time = req.slot_time

        cursor = conn.execute(
            "INSERT INTO waitlist (booking_date, slot_time, service_id, master_id, client_email) "
            "VALUES (?, ?, ?, ?, ?)",
            (booking_date, slot_time, req.service_id, req.master_id, email),
        )
        waitlist_id = cursor.lastrowid
        service_name = service["name"]

    email_result = emailer.send_waitlist_email(
        email, service_name, master_name, booking_date, slot_time
    )

    return {
        "ok": True,
        "waitlist_id": waitlist_id,
        "email_sent": email_result["sent"],
        "email_error": email_result["error"],
    }
