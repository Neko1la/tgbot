# -*- coding: utf-8 -*-
"""
Модуль работы с базой данных SQLite
"""
import sqlite3
from datetime import date, time
from pathlib import Path
from typing import Optional

import config


def get_connection():
    """Создание соединения с БД"""
    conn = sqlite3.connect(str(config.DATABASE_PATH))
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    """Инициализация базы данных"""
    conn = get_connection()
    cursor = conn.cursor()
    
    # Таблица рабочих дней
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS working_days (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            work_date DATE UNIQUE NOT NULL,
            is_closed INTEGER DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    
    # Таблица временных слотов
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS time_slots (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            work_date DATE NOT NULL,
            slot_time TIME NOT NULL,
            is_available INTEGER DEFAULT 1,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (work_date) REFERENCES working_days(work_date),
            UNIQUE(work_date, slot_time)
        )
    """)
    
    # Таблица записей
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS bookings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            work_date DATE NOT NULL,
            slot_time TIME NOT NULL,
            client_name TEXT NOT NULL,
            client_phone TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            reminder_sent INTEGER DEFAULT 0,
            reminder_job_id TEXT,
            FOREIGN KEY (work_date) REFERENCES working_days(work_date)
        )
    """)
    
    # Индексы для оптимизации
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_bookings_user ON bookings(user_id)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_bookings_date ON bookings(work_date)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_slots_date ON time_slots(work_date)")
    
    conn.commit()
    conn.close()


def add_working_day(work_date: date) -> bool:
    """Добавить рабочий день"""
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            "INSERT OR IGNORE INTO working_days (work_date, is_closed) VALUES (?, 0)",
            (work_date.isoformat(),)
        )
        conn.commit()
        return cursor.rowcount > 0
    finally:
        conn.close()


def close_day(work_date: date):
    """Полностью закрыть день"""
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            "INSERT OR REPLACE INTO working_days (work_date, is_closed) VALUES (?, 1)",
            (work_date.isoformat(),)
        )
        conn.commit()
    finally:
        conn.close()


def add_time_slot(work_date: date, slot_time: time) -> bool:
    """Добавить временной слот"""
    conn = get_connection()
    cursor = conn.cursor()
    try:
        add_working_day(work_date)
        cursor.execute(
            "INSERT OR IGNORE INTO time_slots (work_date, slot_time, is_available) VALUES (?, ?, 1)",
            (work_date.isoformat(), slot_time.strftime("%H:%M"))
        )
        conn.commit()
        return cursor.rowcount > 0
    finally:
        conn.close()


def remove_time_slot(work_date: date, slot_time: time):
    """Удалить временной слот (только если он свободен)"""
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            "DELETE FROM time_slots WHERE work_date = ? AND slot_time = ? AND is_available = 1",
            (work_date.isoformat(), slot_time.strftime("%H:%M"))
        )
        conn.commit()
    finally:
        conn.close()


def get_available_slots(work_date: date) -> list:
    """Получить свободные слоты на дату"""
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("""
            SELECT slot_time FROM time_slots 
            WHERE work_date = ? AND is_available = 1
            AND NOT EXISTS (SELECT 1 FROM working_days wd WHERE wd.work_date = time_slots.work_date AND wd.is_closed = 1)
            ORDER BY slot_time
        """, (work_date.isoformat(),))
        return [row["slot_time"] for row in cursor.fetchall()]
    finally:
        conn.close()


def get_day_schedule(work_date: date) -> list:
    """Получить расписание на дату (для админа)"""
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("""
            SELECT ts.slot_time, ts.is_available, b.client_name, b.client_phone, b.user_id, b.id as booking_id
            FROM time_slots ts
            LEFT JOIN bookings b ON ts.work_date = b.work_date AND ts.slot_time = b.slot_time
            WHERE ts.work_date = ?
            ORDER BY ts.slot_time
        """, (work_date.isoformat(),))
        return [dict(row) for row in cursor.fetchall()]
    finally:
        conn.close()


def is_day_closed(work_date: date) -> bool:
    """Проверить, закрыт ли день"""
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("SELECT is_closed FROM working_days WHERE work_date = ?", (work_date.isoformat(),))
        row = cursor.fetchone()
        return row and row["is_closed"] == 1
    finally:
        conn.close()


def get_working_days(from_date: date, to_date: date) -> list:
    """Получить рабочие дни в диапазоне"""
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("""
            SELECT work_date FROM time_slots
            WHERE work_date BETWEEN ? AND ?
            AND is_available = 1
            AND NOT EXISTS (SELECT 1 FROM working_days wd WHERE wd.work_date = time_slots.work_date AND wd.is_closed = 1)
            GROUP BY work_date
            HAVING COUNT(*) > 0
            ORDER BY work_date
        """, (from_date.isoformat(), to_date.isoformat()))
        return [row["work_date"] for row in cursor.fetchall()]
    finally:
        conn.close()


def has_user_booking(user_id: int) -> Optional[dict]:
    """Проверить, есть ли у пользователя активная запись"""
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("""
            SELECT id, work_date, slot_time, client_name, client_phone, reminder_job_id
            FROM bookings
            WHERE user_id = ? AND work_date >= date('now')
            ORDER BY work_date, slot_time
            LIMIT 1
        """, (user_id,))
        row = cursor.fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def create_booking(user_id: int, work_date: date, slot_time: time, 
                   client_name: str, client_phone: str, reminder_job_id: str = None) -> int:
    """Создать запись и пометить слот как занятый"""
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("""
            INSERT INTO bookings (user_id, work_date, slot_time, client_name, client_phone, reminder_job_id)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (user_id, work_date.isoformat(), slot_time.strftime("%H:%M"), client_name, client_phone, reminder_job_id))
        booking_id = cursor.lastrowid
        cursor.execute(
            "UPDATE time_slots SET is_available = 0 WHERE work_date = ? AND slot_time = ?",
            (work_date.isoformat(), slot_time.strftime("%H:%M"))
        )
        conn.commit()
        return booking_id
    finally:
        conn.close()


def cancel_booking(booking_id: int) -> Optional[dict]:
    """Отменить запись и освободить слот"""
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("SELECT work_date, slot_time, user_id, reminder_job_id FROM bookings WHERE id = ?", (booking_id,))
        row = cursor.fetchone()
        if not row:
            return None
        cursor.execute("UPDATE time_slots SET is_available = 1 WHERE work_date = ? AND slot_time = ?",
                       (row["work_date"], row["slot_time"]))
        cursor.execute("DELETE FROM bookings WHERE id = ?", (booking_id,))
        conn.commit()
        return dict(row)
    finally:
        conn.close()


def cancel_booking_by_user(user_id: int) -> Optional[dict]:
    """Отменить запись пользователя по user_id"""
    booking = has_user_booking(user_id)
    if booking:
        return cancel_booking(booking["id"])
    return None


def get_booking(booking_id: int) -> Optional[dict]:
    """Получить запись по ID"""
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("SELECT * FROM bookings WHERE id = ?", (booking_id,))
        row = cursor.fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def update_booking_reminder(booking_id: int, job_id: str):
    """Сохранить ID задачи напоминания"""
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("UPDATE bookings SET reminder_job_id = ? WHERE id = ?", (job_id, booking_id))
        conn.commit()
    finally:
        conn.close()


def get_pending_reminders() -> list:
    """Получить все записи, для которых нужно восстановить напоминание при старте бота"""
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("""
            SELECT id, user_id, work_date, slot_time
            FROM bookings
            WHERE work_date >= date('now') 
            AND datetime(work_date || ' ' || slot_time) > datetime('now', '+24 hours')
        """)
        return [dict(row) for row in cursor.fetchall()]
    finally:
        conn.close()
