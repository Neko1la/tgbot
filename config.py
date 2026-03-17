# -*- coding: utf-8 -*-
"""
Конфигурация бота для мастера по маникюру
"""
import os
from pathlib import Path

# Базовая директория проекта
BASE_DIR = Path(__file__).resolve().parent

# Токен бота (получить у @BotFather)
BOT_TOKEN = os.getenv("BOT_TOKEN", "8686960527:AAFh4dhX9IlNGCcMFNHVCMhYevBfIolyZPo")

# ID администратора бота (получить у @userinfobot)
ADMIN_ID = int(os.getenv("ADMIN_ID", "1"))

# ID канала для публикации расписания
SCHEDULE_CHANNEL_ID = os.getenv("SCHEDULE_CHANNEL_ID", "-1002126859137")

# ID или @username канала для обязательной подписки
# Для публичных каналов лучше использовать @username (например @nekoll4)
CHANNEL_ID = os.getenv("CHANNEL_ID", "@nekoll4")

# Ссылка на канал для подписки
CHANNEL_LINK = os.getenv("CHANNEL_LINK", "https://t.me/nekoll4")

# Путь к базе данных SQLite
DATABASE_PATH = BASE_DIR / "database.db"

# Количество месяцев для отображения расписания
SCHEDULE_MONTHS_AHEAD = 1
