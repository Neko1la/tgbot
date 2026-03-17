# -*- coding: utf-8 -*-
"""
Планировщик напоминаний за 24 часа до записи
"""
from datetime import datetime, date, time, timedelta
from typing import Optional

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.jobstores.memory import MemoryJobStore

import database

# Глобальный планировщик
scheduler = AsyncIOScheduler(jobstores={"default": MemoryJobStore()})


def get_reminder_datetime(work_date: date, slot_time) -> datetime:
    """Вычислить момент отправки напоминания (за 24 часа)"""
    if isinstance(slot_time, str):
        h, m = map(int, slot_time.split(":"))
        slot_time = time(h, m)
    dt = datetime.combine(work_date, slot_time) - timedelta(hours=24)
    return dt


async def send_reminder(bot, user_id: int, work_date: date, slot_time):
    """Отправить напоминание пользователю"""
    slot_str = slot_time.strftime("%H:%M") if hasattr(slot_time, "strftime") else str(slot_time)
    try:
        await bot.send_message(
            user_id,
            f"Напоминаем, что вы записаны на маникюр завтра в {slot_str}.\nЖдём вас ❤️"
        )
    except Exception:
        pass


def schedule_reminder_sync(bot, booking_id: int, user_id: int, work_date: date, slot_time) -> Optional[str]:
    """
    Запланировать напоминание за 24 часа.
    Возвращает job_id или None если менее 24 часов до визита.
    """
    remind_dt = get_reminder_datetime(work_date, slot_time)
    if remind_dt <= datetime.now():
        return None
    
    job = scheduler.add_job(
        send_reminder,
        "date",
        run_date=remind_dt,
        args=[bot, user_id, work_date, slot_time],
        id=f"rem_{booking_id}_{user_id}",
        replace_existing=True
    )
    return job.id


def cancel_reminder_job(job_id: str):
    """Удалить задачу напоминания"""
    try:
        scheduler.remove_job(job_id)
    except Exception:
        pass


async def restore_reminders(bot):
    """Восстановить напоминания из БД при старте бота"""
    reminders = database.get_pending_reminders()
    for r in reminders:
        work_date = date.fromisoformat(r["work_date"])
        slot_time_str = r["slot_time"]
        remind_dt = get_reminder_datetime(work_date, slot_time_str)
        if remind_dt > datetime.now():
            job_id = f"rem_{r['id']}_{r['user_id']}"
            scheduler.add_job(
                send_reminder,
                "date",
                run_date=remind_dt,
                args=[bot, r["user_id"], work_date, slot_time_str],
                id=job_id,
                replace_existing=True
            )
            database.update_booking_reminder(r["id"], job_id)
