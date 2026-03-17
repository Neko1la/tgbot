# -*- coding: utf-8 -*-
"""
Общие обработчики: главное меню, проверка подписки, прайсы, портфолио
"""
from aiogram import Router, F
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.filters import CommandStart, Command
from aiogram.fsm.context import FSMContext

import config

router = Router()


async def check_subscription(user_id: int, bot) -> bool:
    """Проверка подписки на канал (getChatMember)"""
    try:
        chat_id = config.CHANNEL_ID
        # Числовой ID (строка или int)
        if isinstance(chat_id, str) and chat_id.lstrip("-").isdigit():
            chat_id = int(chat_id)
        # Username без @ — добавляем @
        elif isinstance(chat_id, str) and not chat_id.startswith("@"):
            chat_id = f"@{chat_id}"
        member = await bot.get_chat_member(chat_id, user_id)
        # member, administrator, creator, restricted = подписан
        return member.status in ("member", "administrator", "creator", "restricted")
    except Exception:
        return False


def get_main_keyboard(subscribed: bool = True, user_id: int = None) -> InlineKeyboardMarkup:
    """Главное меню с inline-кнопками"""
    buttons = [
        [InlineKeyboardButton(text="📅 Записаться", callback_data="book")],
        [InlineKeyboardButton(text="❌ Отменить запись", callback_data="cancel_booking")],
        [InlineKeyboardButton(text="💰 Прайсы", callback_data="prices")],
        [InlineKeyboardButton(text="🖼 Портфолио", callback_data="portfolio")],
    ]
    if user_id == config.ADMIN_ID:
        buttons.append([InlineKeyboardButton(text="🔧 Админ-панель", callback_data="admin_panel")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def get_subscription_keyboard() -> InlineKeyboardMarkup:
    """Клавиатура для подписки на канал"""
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📢 Подписаться", url=config.CHANNEL_LINK)],
        [InlineKeyboardButton(text="✅ Проверить подписку", callback_data="check_subscription")]
    ])


@router.message(Command("admin"))
async def cmd_admin(message: Message, state: FSMContext):
    """Команда /admin — только для администратора"""
    await state.clear()
    if message.from_user.id != config.ADMIN_ID:
        await message.answer("Доступ запрещён.")
        return
    from handlers import admin
    await message.answer("🔧 Админ-панель", reply_markup=admin.admin_keyboard())


@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext):
    """Обработка команды /start"""
    await state.clear()
    subscribed = await check_subscription(message.from_user.id, message.bot)
    
    if subscribed:
        await message.answer(
            "👋 Добро пожаловать!\n\n"
            "Я бот записи к мастеру по маникюру.\n\n"
            "Выберите действие:",
            reply_markup=get_main_keyboard(user_id=message.from_user.id)
        )
    else:
        await message.answer(
            "Для записи необходимо подписаться на канал",
            reply_markup=get_subscription_keyboard()
        )


@router.callback_query(F.data == "check_subscription")
async def callback_check_subscription(callback: CallbackQuery):
    """Проверка подписки по нажатию кнопки"""
    subscribed = await check_subscription(callback.from_user.id, callback.bot)
    
    if subscribed:
        await callback.answer("✅ Подписка подтверждена!")
        await callback.message.edit_text(
            "✅ Спасибо за подписку!\n\n"
            "Выберите действие:",
            reply_markup=get_main_keyboard(user_id=callback.from_user.id)
        )
    else:
        await callback.answer(
            "❌ Подписка не найдена. Пожалуйста, подпишитесь на канал.",
            show_alert=True
        )


@router.callback_query(F.data == "prices")
async def callback_prices(callback: CallbackQuery):
    """Прайсы — без FSM"""
    await callback.answer()
    await callback.message.edit_text(
        "<b>💰 Прайс-лист</b>\n\n"
        "Френч — 1000₽\n"
        "Квадрат — 500₽",
        parse_mode="HTML",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="◀ Назад", callback_data="back_to_main")]
        ])
    )


@router.callback_query(F.data == "portfolio")
async def callback_portfolio(callback: CallbackQuery):
    """Портфолио с inline-кнопкой"""
    await callback.answer()
    await callback.message.edit_text(
        "🖼 Посмотрите наше портфолио работ:",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="Смотреть портфолио", url="https://ru.pinterest.com/crystalwithluv/_created/")],
            [InlineKeyboardButton(text="◀ Назад", callback_data="back_to_main")]
        ])
    )


@router.callback_query(F.data == "back_to_main")
async def callback_back_to_main(callback: CallbackQuery, state: FSMContext):
    """Возврат в главное меню"""
    await callback.answer()
    await state.clear()
    subscribed = await check_subscription(callback.from_user.id, callback.bot)
    
    if subscribed:
        await callback.message.edit_text(
            "👋 Главное меню\n\nВыберите действие:",
            reply_markup=get_main_keyboard(user_id=callback.from_user.id)
        )
    else:
        await callback.message.edit_text(
            "Для записи необходимо подписаться на канал",
            reply_markup=get_subscription_keyboard()
        )
