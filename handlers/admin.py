"""
Обработчики для администраторов аудиторий
"""
from aiogram import Router, F, Bot
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton

import database as db
from database import BookingStatus
from keyboards import (
    auditoriums_list_keyboard,
    admin_auditorium_actions_keyboard,
    booking_status_emoji,
    booking_status_text,
    back_keyboard,
    main_menu_keyboard,
)
from config import Config, get_time_slot_str

router = Router()


@router.callback_query(F.data == "admin_auds")
async def show_admin_auditoriums(callback: CallbackQuery, config: Config):
    """Показать аудитории, которыми управляет админ"""
    user_id = callback.from_user.id
    
    # Суперадмины видят все аудитории
    if user_id in config.SUPER_ADMIN_IDS:
        auditoriums = await db.get_all_auditoriums()
    else:
        auditoriums = await db.get_admin_auditoriums(user_id)
    
    if not auditoriums:
        await callback.message.edit_text(
            "😕 Вы не являетесь администратором ни одной аудитории.",
            reply_markup=main_menu_keyboard()
        )
        await callback.answer()
        return
    
    await callback.message.edit_text(
        "🔧 *Управление аудиториями*\n\n"
        "Выберите аудиторию:",
        parse_mode="Markdown",
        reply_markup=auditoriums_list_keyboard(auditoriums, for_admin=True)
    )
    await callback.answer()


@router.callback_query(F.data.startswith("admin_aud:"))
async def show_admin_auditorium_actions(callback: CallbackQuery, config: Config):
    """Показать действия админа для аудитории"""
    auditorium_id = int(callback.data.split(":")[1])
    user_id = callback.from_user.id
    
    # Проверяем права (суперадмины имеют доступ ко всем)
    is_super = user_id in config.SUPER_ADMIN_IDS
    is_admin = await db.is_auditorium_admin(user_id, auditorium_id)
    
    if not is_super and not is_admin:
        await callback.answer("⚠️ У вас нет прав на управление этой аудиторией", show_alert=True)
        return
    
    auditorium = await db.get_auditorium(auditorium_id)
    if not auditorium:
        await callback.answer("Аудитория не найдена", show_alert=True)
        return
    
    # Получаем количество ожидающих заявок
    pending = await db.get_pending_bookings(auditorium_id)
    pending_count = len(pending)
    
    pending_text = f"📬 Ожидающих заявок: {pending_count}" if pending_count > 0 else "📭 Нет ожидающих заявок"
    
    await callback.message.edit_text(
        f"🏫 *{auditorium.name}*\n\n"
        f"{pending_text}\n\n"
        "Выберите действие:",
        parse_mode="Markdown",
        reply_markup=admin_auditorium_actions_keyboard(auditorium_id)
    )
    await callback.answer()


@router.callback_query(F.data.startswith("pending:"))
async def show_pending_bookings(callback: CallbackQuery):
    """Показать ожидающие подтверждения бронирования"""
    auditorium_id = int(callback.data.split(":")[1])
    
    auditorium = await db.get_auditorium(auditorium_id)
    if not auditorium:
        await callback.answer("Аудитория не найдена", show_alert=True)
        return
    
    pending = await db.get_pending_bookings(auditorium_id)
    
    if not pending:
        await callback.message.edit_text(
            f"🏫 *{auditorium.name}*\n\n"
            "📭 Нет заявок, ожидающих подтверждения.",
            parse_mode="Markdown",
            reply_markup=back_keyboard(f"admin_aud:{auditorium_id}")
        )
        await callback.answer()
        return
    
    # Создаем кнопки для каждой заявки
    buttons = []
    for booking in pending:
        date_str = booking.booking_date.strftime("%d.%m")
        slot_str = f"{booking.time_slot} пара"
        user_name = booking.full_name or booking.username or f"ID:{booking.user_id}"
        
        buttons.append([
            InlineKeyboardButton(
                text=f"✅",
                callback_data=f"approve:{booking.id}"
            ),
            InlineKeyboardButton(
                text=f"❌",
                callback_data=f"reject:{booking.id}"
            ),
            InlineKeyboardButton(
                text=f"{date_str} | {slot_str} | {user_name[:15]}",
                callback_data=f"booking_info:{booking.id}"
            )
        ])
    
    buttons.append([InlineKeyboardButton(text="◀️ Назад", callback_data=f"admin_aud:{auditorium_id}")])
    
    await callback.message.edit_text(
        f"🏫 *{auditorium.name}*\n"
        f"📋 *Ожидающие подтверждения:* {len(pending)}\n\n"
        "✅ подтвердить • ❌ отклонить",
        parse_mode="Markdown",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons)
    )
    await callback.answer()


@router.callback_query(F.data.startswith("booking_info:"))
async def show_booking_info(callback: CallbackQuery):
    """Показать информацию о бронировании"""
    booking_id = int(callback.data.split(":")[1])
    
    booking = await db.get_booking(booking_id)
    if not booking:
        await callback.answer("Бронирование не найдено", show_alert=True)
        return
    
    auditorium = await db.get_auditorium(booking.auditorium_id)
    date_str = booking.booking_date.strftime("%d.%m.%Y")
    slot_str = get_time_slot_str(booking.time_slot)
    user_tag = f"@{booking.username}" if booking.username else f"ID: {booking.user_id}"
    status_text = booking_status_text(booking.status)
    
    # Получаем email пользователя
    user = await db.get_user(booking.user_id)
    email_str = user.email if user and user.email else "не указан"
    
    text = (
        f"📋 *Информация о бронировании*\n\n"
        f"🏫 Аудитория: {auditorium.name}\n"
        f"📅 Дата: {date_str}\n"
        f"🕐 Время: {slot_str}\n"
        f"📊 Статус: {status_text}\n\n"
        f"👤 Имя: {booking.full_name}\n"
        f"📱 Telegram: {user_tag}\n"
        f"✉️ Email: {email_str}"
    )
    
    await callback.answer(text[:200], show_alert=True)


@router.callback_query(F.data.startswith("journal:"))
async def show_booking_journal(callback: CallbackQuery):
    """Показать журнал бронирований"""
    auditorium_id = int(callback.data.split(":")[1])
    
    auditorium = await db.get_auditorium(auditorium_id)
    if not auditorium:
        await callback.answer("Аудитория не найдена", show_alert=True)
        return
    
    bookings = await db.get_auditorium_bookings(auditorium_id, limit=30)
    
    if not bookings:
        await callback.message.edit_text(
            f"🏫 *{auditorium.name}*\n\n"
            "📭 Журнал бронирований пуст.",
            parse_mode="Markdown",
            reply_markup=back_keyboard(f"admin_aud:{auditorium_id}")
        )
        await callback.answer()
        return
    
    buttons = []
    for booking in bookings:
        date_str = booking.booking_date.strftime("%d.%m")
        status_emoji = booking_status_emoji(booking.status)
        user_tag = f"@{booking.username}" if booking.username else booking.full_name or f"ID:{booking.user_id}"
        
        btn_text = f"{status_emoji} {date_str} | {booking.time_slot}п | {user_tag[:12]}"
        buttons.append([InlineKeyboardButton(
            text=btn_text,
            callback_data=f"del_booking:{auditorium_id}:{booking.id}"
        )])
    
    buttons.append([InlineKeyboardButton(text="◀️ Назад", callback_data=f"admin_aud:{auditorium_id}")])
    
    await callback.message.edit_text(
        f"🏫 *{auditorium.name}*\n"
        f"📜 *Журнал бронирований*\n\n"
        "Нажмите для удаления:",
        parse_mode="Markdown",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons)
    )
    await callback.answer()


@router.callback_query(F.data.startswith("approve:"))
async def approve_booking(callback: CallbackQuery, bot: Bot, config: Config):
    """Одобрить бронирование"""
    booking_id = int(callback.data.split(":")[1])
    
    booking = await db.get_booking(booking_id)
    if not booking:
        await callback.answer("Бронирование не найдено", show_alert=True)
        return
    
    user_id = callback.from_user.id
    is_super = user_id in config.SUPER_ADMIN_IDS
    is_admin = await db.is_auditorium_admin(user_id, booking.auditorium_id)
    
    if not is_super and not is_admin:
        await callback.answer("⚠️ У вас нет прав", show_alert=True)
        return
    
    if booking.status != BookingStatus.PENDING:
        await callback.answer("⚠️ Заявка уже обработана", show_alert=True)
        return
    
    await db.update_booking_status(booking_id, BookingStatus.APPROVED)
    
    auditorium = await db.get_auditorium(booking.auditorium_id)
    date_str = booking.booking_date.strftime("%d.%m.%Y")
    slot_str = get_time_slot_str(booking.time_slot)
    
    # Обновляем сообщение
    try:
        await callback.message.edit_text(
            callback.message.text + "\n\n✅ *Заявка одобрена!*",
            parse_mode="Markdown"
        )
    except:
        pass
    
    # Уведомляем пользователя
    try:
        await bot.send_message(
            booking.user_id,
            f"✅ *Ваша бронь подтверждена!*\n\n"
            f"🏫 Аудитория: {auditorium.name}\n"
            f"📅 Дата: {date_str}\n"
            f"🕐 Время: {slot_str}",
            parse_mode="Markdown"
        )
    except:
        pass
    
    await callback.answer("✅ Заявка одобрена!")


@router.callback_query(F.data.startswith("reject:"))
async def reject_booking(callback: CallbackQuery, bot: Bot, config: Config):
    """Отклонить бронирование"""
    booking_id = int(callback.data.split(":")[1])
    
    booking = await db.get_booking(booking_id)
    if not booking:
        await callback.answer("Бронирование не найдено", show_alert=True)
        return
    
    user_id = callback.from_user.id
    is_super = user_id in config.SUPER_ADMIN_IDS
    is_admin = await db.is_auditorium_admin(user_id, booking.auditorium_id)
    
    if not is_super and not is_admin:
        await callback.answer("⚠️ У вас нет прав", show_alert=True)
        return
    
    if booking.status != BookingStatus.PENDING:
        await callback.answer("⚠️ Заявка уже обработана", show_alert=True)
        return
    
    await db.update_booking_status(booking_id, BookingStatus.REJECTED)
    
    auditorium = await db.get_auditorium(booking.auditorium_id)
    date_str = booking.booking_date.strftime("%d.%m.%Y")
    slot_str = get_time_slot_str(booking.time_slot)
    
    try:
        await callback.message.edit_text(
            callback.message.text + "\n\n❌ *Заявка отклонена!*",
            parse_mode="Markdown"
        )
    except:
        pass
    
    try:
        await bot.send_message(
            booking.user_id,
            f"❌ *Ваша бронь отклонена*\n\n"
            f"🏫 Аудитория: {auditorium.name}\n"
            f"📅 Дата: {date_str}\n"
            f"🕐 Время: {slot_str}\n\n"
            "Свяжитесь с администратором для уточнения причины.",
            parse_mode="Markdown"
        )
    except:
        pass
    
    await callback.answer("❌ Заявка отклонена!")


@router.callback_query(F.data.startswith("del_booking:"))
async def confirm_delete_booking(callback: CallbackQuery):
    """Подтверждение удаления бронирования"""
    parts = callback.data.split(":")
    auditorium_id = int(parts[1])
    booking_id = int(parts[2])
    
    booking = await db.get_booking(booking_id)
    if not booking:
        await callback.answer("Бронирование не найдено", show_alert=True)
        return
    
    auditorium = await db.get_auditorium(auditorium_id)
    date_str = booking.booking_date.strftime("%d.%m.%Y")
    slot_str = get_time_slot_str(booking.time_slot)
    user_tag = f"@{booking.username}" if booking.username else booking.full_name or f"ID: {booking.user_id}"
    
    # Получаем email пользователя
    user = await db.get_user(booking.user_id)
    email_str = user.email if user and user.email else "не указан"
    
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="✅ Да, удалить", callback_data=f"confirm_del:{auditorium_id}:{booking_id}"),
            InlineKeyboardButton(text="❌ Отмена", callback_data=f"journal:{auditorium_id}")
        ]
    ])
    
    await callback.message.edit_text(
        f"🗑 *Удаление бронирования*\n\n"
        f"🏫 Аудитория: {auditorium.name}\n"
        f"📅 Дата: {date_str}\n"
        f"🕐 Время: {slot_str}\n"
        f"👤 Пользователь: {user_tag}\n"
        f"✉️ Email: {email_str}\n\n"
        "Удалить эту бронь?",
        parse_mode="Markdown",
        reply_markup=keyboard
    )
    await callback.answer()


@router.callback_query(F.data.startswith("confirm_del:"))
async def delete_booking(callback: CallbackQuery, bot: Bot):
    """Удалить бронирование"""
    parts = callback.data.split(":")
    auditorium_id = int(parts[1])
    booking_id = int(parts[2])
    
    booking = await db.get_booking(booking_id)
    if not booking:
        await callback.answer("Бронирование не найдено", show_alert=True)
        return
    
    auditorium = await db.get_auditorium(auditorium_id)
    date_str = booking.booking_date.strftime("%d.%m.%Y")
    slot_str = get_time_slot_str(booking.time_slot)
    user_id = booking.user_id
    
    await db.delete_booking(booking_id)
    
    # Уведомляем пользователя
    try:
        await bot.send_message(
            user_id,
            f"🗑 *Ваша бронь удалена администратором*\n\n"
            f"🏫 Аудитория: {auditorium.name}\n"
            f"📅 Дата: {date_str}\n"
            f"🕐 Время: {slot_str}",
            parse_mode="Markdown"
        )
    except:
        pass
    
    await callback.answer("✅ Бронирование удалено!")
    
    # Возвращаемся в журнал
    bookings = await db.get_auditorium_bookings(auditorium_id, limit=30)
    
    if not bookings:
        await callback.message.edit_text(
            f"🏫 *{auditorium.name}*\n\n"
            "✅ Бронирование удалено.\n📭 Журнал пуст.",
            parse_mode="Markdown",
            reply_markup=back_keyboard(f"admin_aud:{auditorium_id}")
        )
        return
    
    buttons = []
    for b in bookings:
        d_str = b.booking_date.strftime("%d.%m")
        s_emoji = booking_status_emoji(b.status)
        u_tag = f"@{b.username}" if b.username else b.full_name or f"ID:{b.user_id}"
        
        btn_text = f"{s_emoji} {d_str} | {b.time_slot}п | {u_tag[:12]}"
        buttons.append([InlineKeyboardButton(
            text=btn_text,
            callback_data=f"del_booking:{auditorium_id}:{b.id}"
        )])
    
    buttons.append([InlineKeyboardButton(text="◀️ Назад", callback_data=f"admin_aud:{auditorium_id}")])
    
    await callback.message.edit_text(
        f"🏫 *{auditorium.name}*\n\n"
        "✅ Бронирование удалено.\n\n📜 *Журнал:*",
        parse_mode="Markdown",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons)
    )
