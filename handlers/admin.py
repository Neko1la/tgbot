# -*- coding: utf-8 -*-
"""
Админ-панель: рабочие дни, слоты, отмена записей, просмотр расписания
"""
from datetime import date, time, timedelta

from aiogram import Router, F
from aiogram.types import CallbackQuery, Message, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup

import config
import database

router = Router()


def is_admin(user_id: int) -> bool:
    """Проверка, является ли пользователь администратором"""
    return user_id == config.ADMIN_ID


class AdminStates(StatesGroup):
    add_work_date = State()
    add_slot_date = State()
    add_slot_time = State()
    remove_slot_date = State()
    remove_slot_time = State()
    close_day_date = State()
    view_schedule_date = State()
    cancel_booking_select = State()


def admin_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="➕ Добавить рабочий день", callback_data="admin_add_day")],
        [InlineKeyboardButton(text="➕ Добавить слот", callback_data="admin_add_slot")],
        [InlineKeyboardButton(text="➖ Удалить слот", callback_data="admin_remove_slot")],
        [InlineKeyboardButton(text="🔒 Закрыть день", callback_data="admin_close_day")],
        [InlineKeyboardButton(text="📋 Расписание на дату", callback_data="admin_view_schedule")],
        [InlineKeyboardButton(text="❌ Отменить запись клиента", callback_data="admin_cancel_booking")],
        [InlineKeyboardButton(text="◀ В меню", callback_data="back_to_main")]
    ])


def calendar_for_admin(from_date: date, to_date: date, prefix: str) -> InlineKeyboardMarkup:
    """Календарь для админа"""
    buttons = []
    d = from_date
    row = []
    while d <= to_date:
        row.append(InlineKeyboardButton(text=f"{d.day:02d}.{d.month:02d}", callback_data=f"{prefix}_{d.isoformat()}"))
        if len(row) >= 4:
            buttons.append(row)
            row = []
        d += timedelta(days=1)
    if row:
        buttons.append(row)
    buttons.append([InlineKeyboardButton(text="◀ Назад", callback_data="admin_panel")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


@router.callback_query(F.data == "admin_panel")
async def admin_panel(callback: CallbackQuery, state: FSMContext):
    if not is_admin(callback.from_user.id):
        await callback.answer("Доступ запрещён.", show_alert=True)
        return
    await callback.answer()
    await state.clear()
    await callback.message.edit_text("🔧 Админ-панель", reply_markup=admin_keyboard())


# Добавить рабочий день
@router.callback_query(F.data == "admin_add_day")
async def admin_add_day_start(callback: CallbackQuery, state: FSMContext):
    if not is_admin(callback.from_user.id):
        await callback.answer("Доступ запрещён.", show_alert=True)
        return
    await callback.answer()
    await state.set_state(AdminStates.add_work_date)
    today = date.today()
    to_date = today + timedelta(days=60)
    await callback.message.edit_text(
        "Выберите дату для добавления рабочего дня:",
        reply_markup=calendar_for_admin(today, to_date, "admin_addday")
    )


@router.callback_query(F.data.startswith("admin_addday_"), AdminStates.add_work_date)
async def admin_add_day_confirm(callback: CallbackQuery, state: FSMContext):
    if not is_admin(callback.from_user.id):
        await callback.answer("Доступ запрещён.", show_alert=True)
        return
    await callback.answer()
    work_date = date.fromisoformat(callback.data.replace("admin_addday_", ""))
    database.add_working_day(work_date)
    await state.clear()
    await callback.message.edit_text(f"✅ День {work_date} добавлен. Добавьте слоты.", reply_markup=admin_keyboard())


# Добавить слот
@router.callback_query(F.data == "admin_add_slot")
async def admin_add_slot_start(callback: CallbackQuery, state: FSMContext):
    if not is_admin(callback.from_user.id):
        await callback.answer("Доступ запрещён.", show_alert=True)
        return
    await callback.answer()
    await state.set_state(AdminStates.add_slot_date)
    today = date.today()
    to_date = today + timedelta(days=60)
    await callback.message.edit_text(
        "Выберите дату для добавления слота:",
        reply_markup=calendar_for_admin(today, to_date, "admin_addslot_date")
    )


@router.callback_query(F.data.startswith("admin_addslot_date_"), AdminStates.add_slot_date)
async def admin_add_slot_date(callback: CallbackQuery, state: FSMContext):
    if not is_admin(callback.from_user.id):
        await callback.answer("Доступ запрещён.", show_alert=True)
        return
    await callback.answer()
    work_date = date.fromisoformat(callback.data.replace("admin_addslot_date_", ""))
    await state.update_data(slot_date=work_date.isoformat())
    await state.set_state(AdminStates.add_slot_time)
    
    buttons = []
    for h in range(9, 21):
        for m in [0, 30]:
            t = time(h, m)
            ts = t.strftime("%H:%M")
            buttons.append([InlineKeyboardButton(text=ts, callback_data=f"admin_addslot_time_{ts}")])
    buttons.append([InlineKeyboardButton(text="◀ Назад", callback_data="admin_add_slot")])
    
    await callback.message.edit_text(
        f"Выберите время для {work_date}:",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons)
    )


@router.callback_query(F.data.startswith("admin_addslot_time_"), AdminStates.add_slot_time)
async def admin_add_slot_time(callback: CallbackQuery, state: FSMContext):
    if not is_admin(callback.from_user.id):
        await callback.answer("Доступ запрещён.", show_alert=True)
        return
    await callback.answer()
    slot_time_str = callback.data.replace("admin_addslot_time_", "")
    h, m = map(int, slot_time_str.split(":"))
    slot_time = time(h, m)
    data = await state.get_data()
    work_date = date.fromisoformat(data["slot_date"])
    database.add_time_slot(work_date, slot_time)
    await state.clear()
    await callback.message.edit_text(f"✅ Слот {slot_time_str} на {work_date} добавлен.", reply_markup=admin_keyboard())


# Удалить слот
@router.callback_query(F.data == "admin_remove_slot")
async def admin_remove_slot_start(callback: CallbackQuery, state: FSMContext):
    if not is_admin(callback.from_user.id):
        await callback.answer("Доступ запрещён.", show_alert=True)
        return
    await callback.answer()
    await state.set_state(AdminStates.remove_slot_date)
    today = date.today()
    to_date = today + timedelta(days=60)
    slots_days = database.get_working_days(today, to_date)
    if not slots_days:
        await callback.message.edit_text("Нет дней со слотами.", reply_markup=admin_keyboard())
        await state.clear()
        return
    
    buttons = []
    row = []
    for d in slots_days[:20]:
        dd = date.fromisoformat(d) if isinstance(d, str) else d
        row.append(InlineKeyboardButton(text=f"{dd.day:02d}.{dd.month}", callback_data=f"admin_remslot_date_{dd.isoformat()}"))
        if len(row) >= 4:
            buttons.append(row)
            row = []
    if row:
        buttons.append(row)
    buttons.append([InlineKeyboardButton(text="◀ Назад", callback_data="admin_panel")])
    await callback.message.edit_text("Выберите дату:", reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons))


@router.callback_query(F.data.startswith("admin_remslot_date_"), AdminStates.remove_slot_date)
async def admin_remove_slot_date(callback: CallbackQuery, state: FSMContext):
    if not is_admin(callback.from_user.id):
        await callback.answer("Доступ запрещён.", show_alert=True)
        return
    await callback.answer()
    work_date = date.fromisoformat(callback.data.replace("admin_remslot_date_", ""))
    schedule = database.get_day_schedule(work_date)
    free_slots = [s for s in schedule if s["is_available"]]
    
    if not free_slots:
        await callback.message.edit_text("Нет свободных слотов для удаления.", reply_markup=admin_keyboard())
        await state.clear()
        return
    
    buttons = []
    for s in free_slots:
        st = s["slot_time"] if isinstance(s["slot_time"], str) else s["slot_time"].strftime("%H:%M")
        buttons.append([InlineKeyboardButton(text=st, callback_data=f"admin_remslot_time_{work_date.isoformat()}_{st}")])
    buttons.append([InlineKeyboardButton(text="◀ Назад", callback_data="admin_remove_slot")])
    
    await state.update_data(rem_date=work_date.isoformat())
    await callback.message.edit_text(
        f"Свободные слоты на {work_date}:",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons)
    )


@router.callback_query(F.data.startswith("admin_remslot_time_"), AdminStates.remove_slot_date)
async def admin_remove_slot_confirm(callback: CallbackQuery, state: FSMContext):
    if not is_admin(callback.from_user.id):
        await callback.answer("Доступ запрещён.", show_alert=True)
        return
    await callback.answer()
    parts = callback.data.replace("admin_remslot_time_", "").split("_", 2)
    work_date = date.fromisoformat(parts[0])
    slot_time_str = parts[1]
    h, m = map(int, slot_time_str.split(":"))
    slot_time = time(h, m)
    database.remove_time_slot(work_date, slot_time)
    await state.clear()
    await callback.message.edit_text("✅ Слот удалён.", reply_markup=admin_keyboard())


# Закрыть день
@router.callback_query(F.data == "admin_close_day")
async def admin_close_day_start(callback: CallbackQuery, state: FSMContext):
    if not is_admin(callback.from_user.id):
        await callback.answer("Доступ запрещён.", show_alert=True)
        return
    await callback.answer()
    await state.set_state(AdminStates.close_day_date)
    today = date.today()
    to_date = today + timedelta(days=60)
    await callback.message.edit_text(
        "Выберите дату для закрытия:",
        reply_markup=calendar_for_admin(today, to_date, "admin_closeday")
    )


@router.callback_query(F.data.startswith("admin_closeday_"), AdminStates.close_day_date)
async def admin_close_day_confirm(callback: CallbackQuery, state: FSMContext):
    if not is_admin(callback.from_user.id):
        await callback.answer("Доступ запрещён.", show_alert=True)
        return
    await callback.answer()
    work_date = date.fromisoformat(callback.data.replace("admin_closeday_", ""))
    database.close_day(work_date)
    await state.clear()
    await callback.message.edit_text(f"✅ День {work_date} закрыт.", reply_markup=admin_keyboard())


# Просмотр расписания
@router.callback_query(F.data == "admin_view_schedule")
async def admin_view_schedule_start(callback: CallbackQuery, state: FSMContext):
    if not is_admin(callback.from_user.id):
        await callback.answer("Доступ запрещён.", show_alert=True)
        return
    await callback.answer()
    await state.set_state(AdminStates.view_schedule_date)
    today = date.today()
    to_date = today + timedelta(days=60)
    await callback.message.edit_text(
        "Выберите дату:",
        reply_markup=calendar_for_admin(today, to_date, "admin_view_date")
    )


@router.callback_query(F.data.startswith("admin_view_date_"), AdminStates.view_schedule_date)
async def admin_view_schedule_show(callback: CallbackQuery, state: FSMContext):
    if not is_admin(callback.from_user.id):
        await callback.answer("Доступ запрещён.", show_alert=True)
        return
    await callback.answer()
    work_date = date.fromisoformat(callback.data.replace("admin_view_date_", ""))
    schedule = database.get_day_schedule(work_date)
    
    if database.is_day_closed(work_date):
        text = f"🔒 {work_date} — День закрыт"
    elif not schedule:
        text = f"📅 {work_date} — Нет слотов"
    else:
        lines = [f"<b>📅 {work_date}</b>\n"]
        for s in schedule:
            st = s["slot_time"] if isinstance(s["slot_time"], str) else str(s["slot_time"])[:5]
            if s["is_available"]:
                lines.append(f"• {st} — свободно")
            else:
                lines.append(f"• {st} — {s['client_name']} ({s['client_phone']}) [id:{s['booking_id']}]")
        text = "\n".join(lines)
    
    await state.clear()
    await callback.message.edit_text(text, parse_mode="HTML", reply_markup=admin_keyboard())


# Отменить запись клиента
@router.callback_query(F.data == "admin_cancel_booking")
async def admin_cancel_booking_start(callback: CallbackQuery, state: FSMContext):
    if not is_admin(callback.from_user.id):
        await callback.answer("Доступ запрещён.", show_alert=True)
        return
    await callback.answer()
    await state.set_state(AdminStates.cancel_booking_select)
    today = date.today()
    to_date = today + timedelta(days=60)
    await callback.message.edit_text(
        "Выберите дату с записью для отмены:",
        reply_markup=calendar_for_admin(today, to_date, "admin_cancel_date")
    )


@router.callback_query(F.data.startswith("admin_cancel_date_"), AdminStates.cancel_booking_select)
async def admin_cancel_booking_show(callback: CallbackQuery, state: FSMContext):
    if not is_admin(callback.from_user.id):
        await callback.answer("Доступ запрещён.", show_alert=True)
        return
    await callback.answer()
    work_date = date.fromisoformat(callback.data.replace("admin_cancel_date_", ""))
    schedule = database.get_day_schedule(work_date)
    booked = [s for s in schedule if not s["is_available"] and s.get("booking_id")]
    
    if not booked:
        await callback.message.edit_text("На эту дату нет записей.", reply_markup=admin_keyboard())
        await state.clear()
        return
    
    buttons = []
    for s in booked:
        st = s["slot_time"] if isinstance(s["slot_time"], str) else str(s["slot_time"])[:5]
        buttons.append([InlineKeyboardButton(
            text=f"{st} — {s['client_name']}",
            callback_data=f"admin_cancel_book_{s['booking_id']}"
        )])
    buttons.append([InlineKeyboardButton(text="◀ Назад", callback_data="admin_cancel_booking")])
    
    await callback.message.edit_text(
        "Выберите запись для отмены:",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons)
    )


@router.callback_query(F.data.startswith("admin_cancel_book_"))
async def admin_cancel_booking_confirm(callback: CallbackQuery, state: FSMContext):
    if not is_admin(callback.from_user.id):
        await callback.answer("Доступ запрещён.", show_alert=True)
        return
    await callback.answer()
    booking_id = int(callback.data.replace("admin_cancel_book_", ""))
    result = database.cancel_booking(booking_id)
    
    if result:
        import scheduler as sched
        if result.get("reminder_job_id"):
            sched.cancel_reminder_job(result["reminder_job_id"])
        try:
            await callback.bot.send_message(
                result["user_id"],
                "Ваша запись отменена администратором."
            )
        except Exception:
            pass
    
    await state.clear()
    await callback.message.edit_text("✅ Запись отменена.", reply_markup=admin_keyboard())
