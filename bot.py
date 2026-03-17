# -*- coding: utf-8 -*-
"""
Главный файл запуска Telegram-бота для мастера по маникюру
"""
import asyncio
import logging

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode

import config
import database
import scheduler
from handlers import common, booking, admin

# Настройка логирования
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


async def on_startup(bot: Bot):
    """Действия при запуске бота"""
    database.init_db()
    scheduler.scheduler.start()
    await scheduler.restore_reminders(bot)
    logger.info("Бот запущен")


async def on_shutdown(bot: Bot):
    """Действия при остановке бота"""
    scheduler.scheduler.shutdown(wait=False)
    logger.info("Бот остановлен")


async def main():
    """Точка входа"""
    bot = Bot(token=config.BOT_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    dp = Dispatcher()
    
    # Регистрация роутеров
    dp.include_router(common.router)
    dp.include_router(booking.router)
    dp.include_router(admin.router)
    
    dp.startup.register(on_startup)
    dp.shutdown.register(on_shutdown)
    
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
