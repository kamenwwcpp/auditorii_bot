"""
Клавиатуры для бота (только inline)
"""
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from datetime import date, timedelta
from typing import Optional

from config import TIME_SLOTS
from database import BookingStatus, Auditorium, Booking


# ================== ГЛАВНОЕ МЕНЮ ==================

def main_menu_keyboard(is_admin: bool = False, is_super_admin: bool = False, has_arrivals: bool = False) -> InlineKeyboardMarkup:
    """Главное меню (inline)"""
    buttons = [
        [InlineKeyboardButton(text="📋 Каталог аудиторий", callback_data="catalog")],
        [InlineKeyboardButton(text="🔍 Поиск свободных", callback_data="search_free")],
        [InlineKeyboardButton(text="📅 Мои бронирования", callback_data="my_bookings")],
    ]
    
    if has_arrivals:
        buttons.append([InlineKeyboardButton(text="📍 Подтвердить приход", callback_data="confirm_arrivals")])
    
    if is_admin or is_super_admin:
        buttons.append([InlineKeyboardButton(text="🔧 Управление аудиториями", callback_data="admin_auds")])
    
    if is_super_admin:
        buttons.append([InlineKeyboardButton(text="⚙️ Админ-панель", callback_data="super_admin_panel")])
    
    buttons.append([InlineKeyboardButton(text="ℹ️ Помощь", callback_data="help")])
    
    return InlineKeyboardMarkup(inline_keyboard=buttons)


# ================== КАТАЛОГ АУДИТОРИЙ ==================

def auditoriums_list_keyboard(auditoriums: list[Auditorium], for_admin: bool = False) -> InlineKeyboardMarkup:
    """Список аудиторий для выбора"""
    buttons = []
    
    for aud in auditoriums:
        prefix = f"admin_aud" if for_admin else "aud"
        building_prefix = f"[{aud.building}] " if aud.building else ""
        buttons.append([InlineKeyboardButton(
            text=f"🏫 {building_prefix}{aud.name}",
            callback_data=f"{prefix}:{aud.id}"
        )])
    
    buttons.append([InlineKeyboardButton(text="🏠 Главное меню", callback_data="main_menu")])
    
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def auditorium_info_keyboard(auditorium_id: int) -> InlineKeyboardMarkup:
    """Информация об аудитории с действиями"""
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📅 Забронировать", callback_data=f"book:{auditorium_id}")],
        [InlineKeyboardButton(text="🔄 Регулярная бронь", callback_data=f"recurring:{auditorium_id}")],
        [InlineKeyboardButton(text="◀️ К списку", callback_data="catalog")],
        [InlineKeyboardButton(text="🏠 Главное меню", callback_data="main_menu")]
    ])


# ================== ВЫБОР ДАТЫ ==================

def date_selection_keyboard(auditorium_id: int, days_ahead: int = 14, prefix: str = "date") -> InlineKeyboardMarkup:
    """Клавиатура выбора даты"""
    buttons = []
    today = date.today()
    
    row = []
    for i in range(days_ahead):
        d = today + timedelta(days=i)
        day_name = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"][d.weekday()]
        btn_text = f"{d.day:02d}.{d.month:02d} {day_name}"
        
        row.append(InlineKeyboardButton(
            text=btn_text,
            callback_data=f"{prefix}:{auditorium_id}:{d.isoformat()}"
        ))
        
        if len(row) == 3:
            buttons.append(row)
            row = []
    
    if row:
        buttons.append(row)
    
    buttons.append([InlineKeyboardButton(text="◀️ Назад", callback_data=f"aud:{auditorium_id}")])
    
    return InlineKeyboardMarkup(inline_keyboard=buttons)


# ================== ВЫБОР ВРЕМЕНИ ==================

def time_slots_keyboard(
    auditorium_id: int,
    booking_date: date,
    occupied_slots: list[int],
    prefix: str = "slot"
) -> InlineKeyboardMarkup:
    """Клавиатура выбора временного слота"""
    buttons = []
    
    for slot_num in range(1, 8):
        start, end = TIME_SLOTS[slot_num]
        
        if slot_num in occupied_slots:
            btn_text = f"❌ {slot_num} пара ({start}-{end})"
            callback_data = "slot_occupied"
        else:
            btn_text = f"✅ {slot_num} пара ({start}-{end})"
            callback_data = f"{prefix}:{auditorium_id}:{booking_date.isoformat()}:{slot_num}"
        
        buttons.append([InlineKeyboardButton(text=btn_text, callback_data=callback_data)])
    
    buttons.append([InlineKeyboardButton(text="◀️ Выбрать другую дату", callback_data=f"book:{auditorium_id}")])
    
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def confirm_booking_keyboard(
    auditorium_id: int, 
    booking_date: date, 
    time_slot: int
) -> InlineKeyboardMarkup:
    """Подтверждение бронирования"""
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(
            text="✅ Подтвердить бронь",
            callback_data=f"confirm:{auditorium_id}:{booking_date.isoformat()}:{time_slot}"
        )],
        [InlineKeyboardButton(
            text="◀️ Выбрать другое время",
            callback_data=f"date:{auditorium_id}:{booking_date.isoformat()}"
        )]
    ])


# ================== ПОИСК СВОБОДНЫХ ==================

def search_date_keyboard() -> InlineKeyboardMarkup:
    """Выбор даты для поиска свободных аудиторий"""
    buttons = []
    today = date.today()
    
    row = []
    for i in range(14):
        d = today + timedelta(days=i)
        day_name = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"][d.weekday()]
        btn_text = f"{d.day:02d}.{d.month:02d} {day_name}"
        
        row.append(InlineKeyboardButton(
            text=btn_text,
            callback_data=f"search_date:{d.isoformat()}"
        ))
        
        if len(row) == 3:
            buttons.append(row)
            row = []
    
    if row:
        buttons.append(row)
    
    buttons.append([InlineKeyboardButton(text="🏠 Главное меню", callback_data="main_menu")])
    
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def search_slot_keyboard(search_date: date) -> InlineKeyboardMarkup:
    """Выбор времени для поиска"""
    buttons = []
    
    for slot_num in range(1, 8):
        start, end = TIME_SLOTS[slot_num]
        btn_text = f"{slot_num} пара ({start}-{end})"
        buttons.append([InlineKeyboardButton(
            text=btn_text,
            callback_data=f"search_slot:{search_date.isoformat()}:{slot_num}"
        )])
    
    buttons.append([InlineKeyboardButton(text="◀️ Выбрать другую дату", callback_data="search_free")])
    
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def free_auditoriums_keyboard(auditoriums: list[Auditorium], search_date: date, time_slot: int) -> InlineKeyboardMarkup:
    """Список свободных аудиторий"""
    buttons = []
    
    for aud in auditoriums:
        building_prefix = f"[{aud.building}] " if aud.building else ""
        capacity_str = f" ({aud.capacity} мест)" if aud.capacity > 0 else ""
        buttons.append([InlineKeyboardButton(
            text=f"🏫 {building_prefix}{aud.name}{capacity_str}",
            callback_data=f"quick_book:{aud.id}:{search_date.isoformat()}:{time_slot}"
        )])
    
    buttons.append([InlineKeyboardButton(text="◀️ Другое время", callback_data=f"search_date:{search_date.isoformat()}")])
    buttons.append([InlineKeyboardButton(text="🏠 Главное меню", callback_data="main_menu")])
    
    return InlineKeyboardMarkup(inline_keyboard=buttons)


# ================== РЕГУЛЯРНЫЕ БРОНИРОВАНИЯ ==================

def recurring_weeks_keyboard(auditorium_id: int, booking_date: date, time_slot: int) -> InlineKeyboardMarkup:
    """Выбор количества недель для регулярной брони"""
    buttons = []
    
    for weeks in [2, 3, 4, 6, 8]:
        buttons.append([InlineKeyboardButton(
            text=f"📆 {weeks} недель",
            callback_data=f"recurring_confirm:{auditorium_id}:{booking_date.isoformat()}:{time_slot}:{weeks}"
        )])
    
    buttons.append([InlineKeyboardButton(
        text="◀️ Назад",
        callback_data=f"date:{auditorium_id}:{booking_date.isoformat()}"
    )])
    
    return InlineKeyboardMarkup(inline_keyboard=buttons)


# ================== МОИ БРОНИРОВАНИЯ ==================

def my_bookings_keyboard(bookings: list[tuple[Booking, Auditorium]]) -> InlineKeyboardMarkup:
    """Список бронирований пользователя с возможностью отмены"""
    buttons = []
    
    for booking, auditorium in bookings:
        date_str = booking.booking_date.strftime("%d.%m")
        status_emoji = booking_status_emoji(booking.status)
        btn_text = f"{status_emoji} {auditorium.name} | {date_str} | {booking.time_slot} пара"
        
        # Можно отменить только pending или approved
        if booking.status in [BookingStatus.PENDING, BookingStatus.APPROVED]:
            buttons.append([InlineKeyboardButton(
                text=btn_text,
                callback_data=f"view_booking:{booking.id}"
            )])
    
    if not buttons:
        buttons.append([InlineKeyboardButton(text="📋 Забронировать аудиторию", callback_data="catalog")])
    
    buttons.append([InlineKeyboardButton(text="🏠 Главное меню", callback_data="main_menu")])
    
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def booking_detail_keyboard(booking_id: int, can_cancel: bool = True) -> InlineKeyboardMarkup:
    """Детали бронирования с кнопкой отмены"""
    buttons = []
    
    if can_cancel:
        buttons.append([InlineKeyboardButton(
            text="🚫 Отменить бронь",
            callback_data=f"cancel_booking:{booking_id}"
        )])
    
    buttons.append([InlineKeyboardButton(text="◀️ К списку", callback_data="my_bookings")])
    buttons.append([InlineKeyboardButton(text="🏠 Главное меню", callback_data="main_menu")])
    
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def confirm_cancel_keyboard(booking_id: int) -> InlineKeyboardMarkup:
    """Подтверждение отмены брони"""
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="✅ Да, отменить", callback_data=f"confirm_cancel:{booking_id}"),
            InlineKeyboardButton(text="❌ Нет", callback_data=f"view_booking:{booking_id}")
        ]
    ])


# ================== АДМИН АУДИТОРИЙ ==================

def booking_admin_keyboard(booking_id: int) -> InlineKeyboardMarkup:
    """Клавиатура для админа при получении уведомления о брони"""
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="✅ Подтвердить", callback_data=f"approve:{booking_id}"),
            InlineKeyboardButton(text="❌ Отклонить", callback_data=f"reject:{booking_id}")
        ]
    ])


def admin_auditorium_actions_keyboard(auditorium_id: int) -> InlineKeyboardMarkup:
    """Действия админа с аудиторией"""
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📋 Ожидающие подтверждения", callback_data=f"pending:{auditorium_id}")],
        [InlineKeyboardButton(text="📜 Журнал бронирований", callback_data=f"journal:{auditorium_id}")],
        [InlineKeyboardButton(text="◀️ Назад", callback_data="admin_auds")],
        [InlineKeyboardButton(text="🏠 Главное меню", callback_data="main_menu")]
    ])


# ================== СУПЕР АДМИН ==================

def super_admin_panel_keyboard() -> InlineKeyboardMarkup:
    """Панель суперадмина"""
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="➕ Создать аудиторию", callback_data="sa_create_aud")],
        [InlineKeyboardButton(text="📋 Все аудитории", callback_data="sa_all_auds")],
        [InlineKeyboardButton(text="📊 Все бронирования", callback_data="sa_all_bookings")],
        [InlineKeyboardButton(text="👥 Управление админами", callback_data="sa_manage_admins")],
        [InlineKeyboardButton(text="🏠 Главное меню", callback_data="main_menu")]
    ])


def super_admin_auditorium_keyboard(auditorium_id: int) -> InlineKeyboardMarkup:
    """Управление аудиторией для суперадмина"""
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✏️ Редактировать", callback_data=f"sa_edit_aud:{auditorium_id}")],
        [InlineKeyboardButton(text="👤 Добавить админа", callback_data=f"sa_add_admin:{auditorium_id}")],
        [InlineKeyboardButton(text="👥 Список админов", callback_data=f"sa_list_admins:{auditorium_id}")],
        [InlineKeyboardButton(text="📜 Журнал бронирований", callback_data=f"journal:{auditorium_id}")],
        [InlineKeyboardButton(text="🗑 Удалить аудиторию", callback_data=f"sa_delete_aud:{auditorium_id}")],
        [InlineKeyboardButton(text="◀️ Назад", callback_data="sa_all_auds")]
    ])


def confirm_delete_keyboard(auditorium_id: int) -> InlineKeyboardMarkup:
    """Подтверждение удаления аудитории"""
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="✅ Да, удалить", callback_data=f"sa_confirm_delete:{auditorium_id}"),
            InlineKeyboardButton(text="❌ Отмена", callback_data=f"sa_aud:{auditorium_id}")
        ]
    ])


def admin_list_keyboard(admins: list, auditorium_id: int) -> InlineKeyboardMarkup:
    """Список админов аудитории с возможностью удаления"""
    buttons = []
    
    for admin in admins:
        name = admin.full_name or admin.username or f"ID: {admin.user_id}"
        buttons.append([InlineKeyboardButton(
            text=f"❌ {name}",
            callback_data=f"sa_remove_admin:{auditorium_id}:{admin.user_id}"
        )])
    
    buttons.append([InlineKeyboardButton(text="◀️ Назад", callback_data=f"sa_aud:{auditorium_id}")])
    
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def cancel_keyboard() -> InlineKeyboardMarkup:
    """Кнопка отмены"""
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="❌ Отмена", callback_data="cancel_action")]
    ])


def back_keyboard(callback_data: str) -> InlineKeyboardMarkup:
    """Кнопка назад"""
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="◀️ Назад", callback_data=callback_data)]
    ])


# ================== УТИЛИТЫ ==================

def booking_status_emoji(status: BookingStatus) -> str:
    """Эмодзи для статуса бронирования"""
    return {
        BookingStatus.PENDING: "⏳",
        BookingStatus.APPROVED: "✅",
        BookingStatus.REJECTED: "❌",
        BookingStatus.CANCELLED: "🚫",
        BookingStatus.EXPIRED: "⌛"
    }.get(status, "❓")


def booking_status_text(status: BookingStatus) -> str:
    """Текст статуса бронирования"""
    return {
        BookingStatus.PENDING: "Ожидает подтверждения",
        BookingStatus.APPROVED: "Подтверждено",
        BookingStatus.REJECTED: "Отклонено",
        BookingStatus.CANCELLED: "Отменено",
        BookingStatus.EXPIRED: "Истекло (не подтверждён приход)"
    }.get(status, "Неизвестно")
