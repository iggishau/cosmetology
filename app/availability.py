"""Логика доступности: рабочие дни, слоты и занятость мастеров."""
from datetime import date

import config
from db import db


def is_open(day: date) -> bool:
    """Салон работает с понедельника по субботу."""
    return day.weekday() in config.WORKDAYS


def get_availability(booking_date: str) -> dict:
    """Возвращает свободные слоты по мастерам на конкретную дату."""
    day = date.fromisoformat(booking_date)
    result = {
        "date": booking_date,
        "open": is_open(day),
        "regular_slots": config.REGULAR_SLOTS,
        "special_slot": config.SPECIAL_SLOT,
        "special_available": False,
        "masters": [],
    }

    if not is_open(day):
        return result

    with db() as conn:
        masters = conn.execute(
            "SELECT id, name FROM masters ORDER BY id"
        ).fetchall()
        master_services = conn.execute(
            "SELECT master_id, service_id FROM master_services"
        ).fetchall()
        booked = conn.execute(
            "SELECT master_id, slot_time FROM bookings WHERE booking_date = ?",
            (booking_date,),
        ).fetchall()

    services_by_master = {}
    for row in master_services:
        services_by_master.setdefault(row["master_id"], []).append(row["service_id"])

    booked_regular = set()
    special_booked = False
    for row in booked:
        if row["slot_time"] == config.SPECIAL_SLOT:
            special_booked = True
        else:
            booked_regular.add((row["master_id"], row["slot_time"]))

    result["special_available"] = not special_booked

    for master in masters:
        mid = master["id"]
        free_slots = [
            slot for slot in config.REGULAR_SLOTS
            if (mid, slot) not in booked_regular
        ]
        result["masters"].append({
            "id": mid,
            "name": master["name"],
            "service_ids": services_by_master.get(mid, []),
            "free_slots": free_slots,
        })

    return result
