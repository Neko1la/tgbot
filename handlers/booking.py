# -*- coding: utf-8 -*-
"""
Обработчики записи: выбор даты, времени, подтверждение
"""
from datetime import date, time, timedelta

from aiogram import Router, F
from aiogram.types import CallbackQuery, Message, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup

import config
import database
from handlers.common import check_subscription, get_main_keyboard, get_subscription_keyboard

router = Router()


class BookingStates(StatesGroup):
    """FSM для процесса записи"""
    select_date = State()
    select_time = State()
    enter_name = State()
    enter_phone = State()
    confirm = State()


def generate_calendar(year: int, month: int) -> InlineKeyboardMarkup:
    """Генерация календаря на месяц"""
    today = date.today()
    from_date = today
    to_date = today + timedelta(days=30)
    
    working_days = database.get_working_days(from_date, to_date)
    
    buttons = []
    row = []
    for d in working_days:
        d_date = date.fromisoformat(d) if isinstance(d, str) else d
        row.append(InlineKeyboardButton(
            text=str(d_date.day),
            callback_data=f"date_{d_date.isoformat()}"
        ))
        if len(row) >= 5:
            buttons.append(row)
            row = []
    if row:
        buttons.append(row)
    buttons.append([InlineKeyboardButton(text="◀ Назад", callback_data="back_to_main")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def get_time_keyboard(work_date: date) -> InlineKeyboardMarkup:
    """Клавиатура выбора времени"""
    slots = database.get_available_slots(work_date)
    buttons = []
    row = []
    for s in slots:
        slot_str = s if isinstance(s, str) else s.strftime("%H:%M") if hasattr(s, 'strftime') else str(s)
        row.append(InlineKeyboardButton(text=slot_str, callback_data=f"time_{work_date.isoformat()}_{slot_str}"))
        if len(row) >= 3:
            buttons.append(row)
            row = []
    if row:
        buttons.append(row)
    buttons.append([InlineKeyboardButton(text="◀ К датам", callback_data="book")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


@router.callback_query(F.data == "book")
async def callback_book(callback: CallbackQuery, state: FSMContext):
    """Начало записи — проверка подписки и существующих записей"""
    await callback.answer()
    
    subscribed = await check_subscription(callback.from_user.id, callback.bot)
    if not subscribed:
        await callback.message.edit_text(
            "Для записи необходимо подписаться на канал",
            reply_markup=get_subscription_keyboard()
        )
        return
    
    existing = database.has_user_booking(callback.from_user.id)
    if existing:
        b = existing
        await callback.message.edit_text(
            f"⚠ У вас уже есть запись:\n"
            f"📅 {b['work_date']} в {b['slot_time']}\n"
            f"Вы можете отменить её и записаться на другую дату.",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="❌ Отменить запись", callback_data="cancel_booking")],
                [InlineKeyboardButton(text="◀ Назад", callback_data="back_to_main")]
            ])
        )
        return
    
    await state.set_state(BookingStates.select_date)
    calendar = generate_calendar(date.today().year, date.today().month)
    await callback.message.edit_text(
        "📅 Выберите дату для записи:",
        reply_markup=calendar
    )


@router.callback_query(F.data.startswith("date_"), BookingStates.select_date)
async def callback_select_date(callback: CallbackQuery, state: FSMContext):
    """Выбор даты"""
    await callback.answer()
    work_date = date.fromisoformat(callback.data.replace("date_", ""))
    await state.update_data(work_date=work_date.isoformat())
    await state.set_state(BookingStates.select_time)
    
    kb = get_time_keyboard(work_date)
    slots = database.get_available_slots(work_date)
    
    if not slots:
        await callback.message.edit_text(
            f"😔 На {work_date.strftime('%d.%m.%Y')} нет свободных слотов.",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="◀ К датам", callback_data="book")]
            ])
        )
        await state.set_state(BookingStates.select_date)
        return
    
    await callback.message.edit_text(
        f"📅 {work_date.strftime('%d.%m.%Y')}\n\nВыберите время:",
        reply_markup=kb
    )


@router.callback_query(F.data.startswith("time_"), BookingStates.select_time)
async def callback_select_time(callback: CallbackQuery, state: FSMContext):
    """Выбор времени"""
    await callback.answer()
    parts = callback.data.replace("time_", "").split("_")
    work_date = date.fromisoformat(parts[0])
    slot_time = parts[1]
    
    await state.update_data(slot_time=slot_time)
    await state.set_state(BookingStates.enter_name)
    
    await callback.message.edit_text("✏ Введите ваше имя:")


@router.message(BookingStates.enter_name, F.text)
async def process_name(message: Message, state: FSMContext):
    """Получение имени"""
    name = message.text.strip()
    if len(name) < 2:
        await message.answer("Введите корректное имя (минимум 2 символа):")
        return
    await state.update_data(client_name=name)
    await state.set_state(BookingStates.enter_phone)
    await message.answer("📱 Введите номер телефона:")


@router.message(BookingStates.enter_phone, F.text)
async def process_phone(message: Message, state: FSMContext):
    """Получение телефона"""
    phone = message.text.strip()
    if len(phone) < 10:
        await message.answer("Введите корректный номер телефона (минимум 10 цифр):")
        return
    await state.update_data(client_phone=phone)
    await state.set_state(BookingStates.confirm)
    
    data = await state.get_data()
    work_date = data["work_date"]
    slot_time = data["slot_time"]
    
    await message.answer(
        f"<b>Подтвердите запись</b>\n\n"
        f"📅 Дата: {work_date}\n"
        f"🕐 Время: {slot_time}\n"
        f"👤 Имя: {data['client_name']}\n"
        f"📱 Телефон: {phone}\n\n"
        f"Всё верно?",
        parse_mode="HTML",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="✅ Подтвердить", callback_data="confirm_booking"),
             InlineKeyboardButton(text="❌ Отмена", callback_data="book")]
        ])
    )


@router.callback_query(F.data == "confirm_booking", BookingStates.confirm)
async def callback_confirm_booking(callback: CallbackQuery, state: FSMContext):
    """Подтверждение и сохранение записи"""
    await callback.answer()
    data = await state.get_data()
    
    work_date = date.fromisoformat(data["work_date"])
    slot_time_str = data["slot_time"]
    h, m = map(int, slot_time_str.split(":"))
    slot_time = time(h, m)
    
    user_id = callback.from_user.id
    
    existing = database.has_user_booking(user_id)
    if existing:
        await callback.message.edit_text("⚠ У вас уже есть активная запись.")
        await state.clear()
        await callback.message.answer("Выберите действие:", reply_markup=get_main_keyboard(user_id=callback.from_user.id))
        return
    
    # Проверка доступности слота
    slots = database.get_available_slots(work_date)
    if slot_time_str not in [str(s) for s in slots]:
        await callback.message.edit_text("😔 Этот слот уже занят. Выберите другую дату.")
        await state.clear()
        await callback.message.answer("Выберите действие:", reply_markup=get_main_keyboard(user_id=callback.from_user.id))
        return
    
    # Создаём запись (reminder_job_id будет установлен в bot.py после планирования)
    booking_id = database.create_booking(
        user_id=user_id,
        work_date=work_date,
        slot_time=slot_time,
        client_name=data["client_name"],
        client_phone=data["client_phone"],
        reminder_job_id=None
    )
    
    # Планируем напоминание (за 24 часа, если визит через 24+ часов)
    import scheduler as sched
    job_id = sched.schedule_reminder_sync(callback.bot, booking_id, user_id, work_date, slot_time)
    if job_id:
        database.update_booking_reminder(booking_id, job_id)
    
    await state.clear()
    
    await callback.message.edit_text(
        f"✅ Запись подтверждена!\n\n"
        f"📅 {work_date.strftime('%d.%m.%Y')} в {slot_time_str}\n"
        f"Ждём вас!",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="◀ В меню", callback_data="back_to_main")]
        ])
    )
    
    # Уведомление админу
    await callback.bot.send_message(
        config.ADMIN_ID,
        f"<b>Новая запись</b>\n\n"
        f"👤 {data['client_name']}\n"
        f"📱 {data['client_phone']}\n"
        f"📅 {work_date.strftime('%d.%m.%Y')} в {slot_time_str}\n"
        f"🆔 User ID: {user_id}",
        parse_mode="HTML"
    )
    
    # В канал расписания
    try:
        await callback.bot.send_message(
            config.SCHEDULE_CHANNEL_ID,
            f"📅 <b>{work_date.strftime('%d.%m.%Y')}</b> — {slot_time_str} — {data['client_name']}",
            parse_mode="HTML"
        )
    except Exception:
        pass


@router.callback_query(F.data == "cancel_booking")
async def callback_cancel_booking(callback: CallbackQuery, state: FSMContext):
    """Отмена записи пользователем"""
    await callback.answer()
    await state.clear()
    
    result = database.cancel_booking_by_user(callback.from_user.id)
    
    if result:
        import scheduler as sched
        if result.get("reminder_job_id"):
            sched.cancel_reminder_job(result["reminder_job_id"])
        
        await callback.message.edit_text(
            "✅ Ваша запись отменена. Слот снова доступен.",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="◀ В меню", callback_data="back_to_main")]
            ])
        )
    else:
        await callback.message.edit_text(
            "У вас нет активных записей.",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="◀ В меню", callback_data="back_to_main")]
            ])
        )
