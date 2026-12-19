"""Отправка email-уведомлений через реальный SMTP."""
import smtplib
from email.message import EmailMessage

import config


def _send(to: str, subject: str, text: str) -> dict:
    """Отправляет письмо. Возвращает {'sent': bool, 'error': str|None}."""
    if not config.SMTP_HOST:
        return {"sent": False, "error": "SMTP не настроен (SMTP_HOST пуст)"}

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = config.SMTP_FROM
    msg["To"] = to
    msg.set_content(text)

    try:
        if config.SMTP_PORT == 465:
            # Неявный TLS (SSL)
            with smtplib.SMTP_SSL(config.SMTP_HOST, config.SMTP_PORT, timeout=30) as server:
                if config.SMTP_USER:
                    server.login(config.SMTP_USER, config.SMTP_PASSWORD)
                server.send_message(msg)
        else:
            with smtplib.SMTP(config.SMTP_HOST, config.SMTP_PORT, timeout=30) as server:
                server.ehlo()
                if config.SMTP_TLS:
                    server.starttls()
                    server.ehlo()
                if config.SMTP_USER:
                    server.login(config.SMTP_USER, config.SMTP_PASSWORD)
                server.send_message(msg)
        return {"sent": True, "error": None}
    except Exception as exc:  # noqa: BLE001 — важно не ронять сервис из-за SMTP
        return {"sent": False, "error": str(exc)}


def send_booking_email(to, booking_date, slot_time, service_name, price, master_name):
    subject = "Подтверждение записи к косметологу"
    text = (
        "Здравствуйте!\n\n"
        "Ваша запись подтверждена.\n\n"
        f"Дата: {booking_date}\n"
        f"Время: {slot_time}\n"
        f"Услуга: {service_name}\n"
        f"Мастер: {master_name}\n"
        f"Цена: {price} руб.\n"
        f"Стоимость: {price} руб.\n\n"
        "Спасибо, что выбрали наш салон!"
    )
    return _send(to, subject, text)


def send_waitlist_email(to, service_name, master_name=None, booking_date=None, slot_time=None):
    subject = "Запись в лист ожидания!"
    lines = [
        "Здравствуйте!",
        "",
        "Вы добавлены в лист ожидания.",
        f"Услуга: {service_name}",
    ]
    if master_name:
        lines.append(f"Мастер: {master_name}")
    if booking_date:
        lines.append(f"Дата: {booking_date}")
    if slot_time:
        lines.append(f"Время: {slot_time}")
    lines += [
        "",
        "Мы свяжемся с вами, как только появится подходящее время.",
    ]
    return _send(to, subject, "\n".join(lines))
