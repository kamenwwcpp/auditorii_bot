"""
Обработчики для обычных пользователей (студентов)
Все управление через inline кнопки
"""
import re
from datetime import date
from aiogram import Router, F, Bot
from aiogram.types import Message, CallbackQuery
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup

import database as db
from database import BookingStatus
from keyboards import (
    main_menu_keyboard,
    auditoriums_list_keyboard,
    auditorium_info_keyboard,
    date_selection_keyboard,
    time_slots_keyboard,
    confirm_booking_keyboard,
    booking_admin_keyboard,
    booking_status_emoji,
    booking_status_text,
    my_bookings_keyboard,
    booking_detail_keyboard,
    confirm_cancel_keyboard,
    search_date_keyboard,
    search_slot_keyboard,
    free_auditoriums_keyboard,
    recurring_weeks_keyboard,
    back_keyboard,
)
from config import Config, get_time_slot_str

router = Router()

# Допустимый домен для верификации
ALLOWED_EMAIL_DOMAIN = "dvfu.ru"


class Verification(StatesGroup):
    """FSM для верификации по email"""
    email = State()


def get_user_info(message_or_callback) -> tuple[str, str]:
    """Получить username и full_name пользователя"""
    if isinstance(message_or_callback, CallbackQuery):
        user = message_or_callback.from_user
    else:
        user = message_or_callback.from_user
    
    username = user.username or ""
    full_name = user.full_name or ""
    return username, full_name


async def get_menu_keyboard(user_id: int, config: Config):
    """Получить клавиатуру меню в зависимости от роли пользователя"""
    is_super_admin = user_id in config.SUPER_ADMIN_IDS
    
    # Проверяем, является ли пользователь админом какой-либо аудитории
    admin_auditoriums = await db.get_admin_auditoriums(user_id)
    is_admin = len(admin_auditoriums) > 0
    
    # Проверяем наличие броней, требующих подтверждения прихода
    arrivals = await db.get_bookings_needing_confirmation(user_id)
    has_arrivals = len(arrivals) > 0
    
    return main_menu_keyboard(is_admin=is_admin, is_super_admin=is_super_admin, has_arrivals=has_arrivals)


# ================== КОМАНДЫ ==================

@router.message(Command("start"))
async def cmd_start(message: Message, config: Config):
    """Команда /start"""
    user_id = message.from_user.id
    username, full_name = get_user_info(message)
    
    # Регистрируем/обновляем пользователя
    await db.create_or_update_user(user_id, username, full_name)
    
    # Суперадмины не требуют верификации
    if user_id in config.SUPER_ADMIN_IDS:
        keyboard = await get_menu_keyboard(user_id, config)
        await message.answer(
            "👋 *Добро пожаловать, администратор!*\n\n"
            "Выберите действие:",
            parse_mode="Markdown",
            reply_markup=keyboard
        )
        return
    
    # Проверяем верификацию
    is_verified = await db.is_user_verified(user_id)
    
    if not is_verified:
        from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
        keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="✉️ Верифицироваться", callback_data="start_verification")]
        ])
        await message.answer(
            "👋 *Добро пожаловать в систему бронирования аудиторий!*\n\n"
            "⚠️ Для использования бота необходимо пройти верификацию "
            f"по email домена `@{ALLOWED_EMAIL_DOMAIN}`\n\n"
            "Нажмите кнопку ниже:",
            parse_mode="Markdown",
            reply_markup=keyboard
        )
        return
    
    keyboard = await get_menu_keyboard(user_id, config)
    
    await message.answer(
        "👋 *Добро пожаловать в систему бронирования аудиторий!*\n\n"
        "Здесь вы можете:\n"
        "• 📋 Просмотреть каталог аудиторий\n"
        "• 🔍 Найти свободные аудитории\n"
        "• 📅 Забронировать аудиторию\n"
        "• 🔄 Создать регулярное бронирование\n\n"
        "Выберите действие:",
        parse_mode="Markdown",
        reply_markup=keyboard
    )


@router.message(Command("menu"))
async def cmd_menu(message: Message, config: Config):
    """Команда /menu"""
    keyboard = await get_menu_keyboard(message.from_user.id, config)
    await message.answer("📱 *Главное меню*", parse_mode="Markdown", reply_markup=keyboard)


# ================== ГЛАВНОЕ МЕНЮ ==================

@router.callback_query(F.data == "main_menu")
async def show_main_menu(callback: CallbackQuery, config: Config):
    """Показать главное меню"""
    keyboard = await get_menu_keyboard(callback.from_user.id, config)
    
    await callback.message.edit_text(
        "📱 *Главное меню*\n\n"
        "Выберите действие:",
        parse_mode="Markdown",
        reply_markup=keyboard
    )
    await callback.answer()


@router.callback_query(F.data == "help")
async def show_help(callback: CallbackQuery, config: Config):
    """Справка"""
    keyboard = await get_menu_keyboard(callback.from_user.id, config)
    
    await callback.message.edit_text(
        "📖 *Справка по использованию бота*\n\n"
        "*Для студентов:*\n"
        "1. Нажмите «📋 Каталог аудиторий» для просмотра\n"
        "2. Выберите аудиторию и нажмите «Забронировать»\n"
        "3. Выберите дату и свободное время\n"
        "4. Подтвердите бронирование\n"
        "5. Ожидайте подтверждения от администратора\n\n"
        "*🔍 Поиск свободных:*\n"
        "Выберите дату и время → увидите все свободные аудитории\n\n"
        "*🔄 Регулярная бронь:*\n"
        "Забронируйте на несколько недель вперед одним действием\n\n"
        "*Статусы:*\n"
        "⏳ Ожидает • ✅ Подтверждено • ❌ Отклонено • 🚫 Отменено\n\n"
        "*Временные слоты:*\n"
        "1 пара: 08:30-10:05\n"
        "2 пара: 10:15-11:50\n"
        "3 пара: 12:00-13:35\n"
        "4 пара: 13:50-15:25\n"
        "5 пара: 15:35-17:10\n"
        "6 пара: 17:20-18:55\n"
        "7 пара: 19:05-20:40",
        parse_mode="Markdown",
        reply_markup=keyboard
    )
    await callback.answer()


# ================== ВЕРИФИКАЦИЯ ПО EMAIL ==================

@router.callback_query(F.data == "start_verification")
async def start_verification(callback: CallbackQuery, state: FSMContext):
    """Начать процесс верификации"""
    await state.set_state(Verification.email)
    
    from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="❌ Отмена", callback_data="cancel_verification")]
    ])
    
    await callback.message.edit_text(
        f"✉️ *Верификация по email*\n\n"
        f"Введите ваш email с доменом `@{ALLOWED_EMAIL_DOMAIN}`\n"
        f"Например: `ivanov.aa@{ALLOWED_EMAIL_DOMAIN}`",
        parse_mode="Markdown",
        reply_markup=keyboard
    )
    await callback.answer()


@router.callback_query(F.data == "cancel_verification")
async def cancel_verification(callback: CallbackQuery, state: FSMContext):
    """Отменить верификацию"""
    await state.clear()
    
    from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✉️ Верифицироваться", callback_data="start_verification")]
    ])
    
    await callback.message.edit_text(
        "❌ Верификация отменена.\n\n"
        f"Для использования бота необходимо пройти верификацию по email `@{ALLOWED_EMAIL_DOMAIN}`",
        parse_mode="Markdown",
        reply_markup=keyboard
    )
    await callback.answer()


@router.message(Verification.email)
async def process_email(message: Message, state: FSMContext, config: Config):
    """Обработка введённого email - сразу верифицируем"""
    email = message.text.strip().lower()
    
    # Проверяем формат email
    email_pattern = rf'^[\w\.-]+@{re.escape(ALLOWED_EMAIL_DOMAIN)}$'
    if not re.match(email_pattern, email):
        from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
        keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="❌ Отмена", callback_data="cancel_verification")]
        ])
        await message.answer(
            f"⚠️ Неверный формат email или домен.\n\n"
            f"Введите email с доменом `@{ALLOWED_EMAIL_DOMAIN}`:",
            parse_mode="Markdown",
            reply_markup=keyboard
        )
        return
    
    # Сохраняем email и сразу верифицируем
    await db.set_verification_code(message.from_user.id, email, "")
    await db.verify_user_direct(message.from_user.id)
    
    await state.clear()
    keyboard = await get_menu_keyboard(message.from_user.id, config)
    
    await message.answer(
        f"✅ *Верификация успешна!*\n\n"
        f"Email: `{email}`\n\n"
        "Теперь вы можете использовать систему бронирования аудиторий.\n\n"
        "Выберите действие:",
        parse_mode="Markdown",
        reply_markup=keyboard
    )


# ================== ПОДТВЕРЖДЕНИЕ ПРИХОДА ==================

@router.callback_query(F.data == "confirm_arrivals")
async def show_arrivals_to_confirm(callback: CallbackQuery, config: Config):
    """Показать бронирования, требующие подтверждения прихода"""
    user_id = callback.from_user.id
    
    bookings = await db.get_bookings_needing_confirmation(user_id)
    
    if not bookings:
        await callback.message.edit_text(
            "✅ Нет бронирований, требующих подтверждения прихода.\n\n"
            "Подтверждение доступно только для одобренных броней на сегодня.",
            reply_markup=back_keyboard("main_menu")
        )
        await callback.answer()
        return
    
    from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
    
    buttons = []
    for booking, auditorium in bookings:
        slot_str = get_time_slot_str(booking.time_slot)
        buttons.append([InlineKeyboardButton(
            text=f"✅ {auditorium.name} | {slot_str}",
            callback_data=f"confirm_arrival:{booking.id}"
        )])
    
    buttons.append([InlineKeyboardButton(text="◀️ Назад", callback_data="main_menu")])
    
    await callback.message.edit_text(
        "📍 *Подтверждение прихода*\n\n"
        "Нажмите на бронь, чтобы подтвердить, что вы пришли.\n"
        "⚠️ Если не подтвердить в течение 15 минут после начала пары — бронь будет отменена.",
        parse_mode="Markdown",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons)
    )
    await callback.answer()


@router.callback_query(F.data.startswith("confirm_arrival:"))
async def confirm_arrival(callback: CallbackQuery, config: Config):
    """Подтвердить приход на бронирование"""
    booking_id = int(callback.data.split(":")[1])
    
    booking = await db.get_booking(booking_id)
    if not booking:
        await callback.answer("Бронирование не найдено", show_alert=True)
        return
    
    if booking.user_id != callback.from_user.id:
        await callback.answer("Это не ваше бронирование", show_alert=True)
        return
    
    await db.confirm_arrival(booking_id)
    
    auditorium = await db.get_auditorium(booking.auditorium_id)
    slot_str = get_time_slot_str(booking.time_slot)
    
    await callback.answer("✅ Приход подтверждён!", show_alert=True)
    
    # Показываем оставшиеся брони для подтверждения
    bookings = await db.get_bookings_needing_confirmation(callback.from_user.id)
    
    if not bookings:
        keyboard = await get_menu_keyboard(callback.from_user.id, config)
        await callback.message.edit_text(
            f"✅ *Приход подтверждён!*\n\n"
            f"🏫 {auditorium.name}\n"
            f"🕐 {slot_str}\n\n"
            "Все брони на сегодня подтверждены.",
            parse_mode="Markdown",
            reply_markup=keyboard
        )
    else:
        from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
        
        buttons = []
        for b, a in bookings:
            s_str = get_time_slot_str(b.time_slot)
            buttons.append([InlineKeyboardButton(
                text=f"✅ {a.name} | {s_str}",
                callback_data=f"confirm_arrival:{b.id}"
            )])
        
        buttons.append([InlineKeyboardButton(text="◀️ В меню", callback_data="main_menu")])
        
        await callback.message.edit_text(
            f"✅ *Приход подтверждён!*\n\n"
            f"🏫 {auditorium.name} | {slot_str}\n\n"
            "Подтвердите остальные брони:",
            parse_mode="Markdown",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons)
        )


# ================== КАТАЛОГ АУДИТОРИЙ ==================

@router.callback_query(F.data == "catalog")
async def show_catalog(callback: CallbackQuery):
    """Показать каталог аудиторий"""
    auditoriums = await db.get_all_auditoriums()
    
    if not auditoriums:
        await callback.message.edit_text(
            "😕 Пока нет доступных аудиторий для бронирования.",
            reply_markup=main_menu_keyboard()
        )
        await callback.answer()
        return
    
    await callback.message.edit_text(
        "📋 *Каталог аудиторий*\n\nВыберите аудиторию:",
        parse_mode="Markdown",
        reply_markup=auditoriums_list_keyboard(auditoriums)
    )
    await callback.answer()


@router.callback_query(F.data.startswith("aud:"))
async def show_auditorium(callback: CallbackQuery):
    """Показать информацию об аудитории"""
    auditorium_id = int(callback.data.split(":")[1])
    auditorium = await db.get_auditorium(auditorium_id)
    
    if not auditorium:
        await callback.answer("Аудитория не найдена", show_alert=True)
        return
    
    # Формируем информацию об аудитории
    info_parts = [f"🏫 *Аудитория {auditorium.name}*\n"]
    
    if auditorium.building:
        info_parts.append(f"🏢 Корпус: {auditorium.building}")
    
    if auditorium.capacity > 0:
        info_parts.append(f"👥 Вместимость: {auditorium.capacity} мест")
    
    if auditorium.equipment:
        info_parts.append(f"🖥 Оборудование: {auditorium.equipment}")
    
    if auditorium.description:
        info_parts.append(f"\n📝 {auditorium.description}")
    
    info_parts.append("\nВыберите действие:")
    
    await callback.message.edit_text(
        "\n".join(info_parts),
        parse_mode="Markdown",
        reply_markup=auditorium_info_keyboard(auditorium_id)
    )
    await callback.answer()


# ================== БРОНИРОВАНИЕ ==================

@router.callback_query(F.data.startswith("book:"))
async def start_booking(callback: CallbackQuery):
    """Начать бронирование - выбор даты"""
    auditorium_id = int(callback.data.split(":")[1])
    auditorium = await db.get_auditorium(auditorium_id)
    
    if not auditorium:
        await callback.answer("Аудитория не найдена", show_alert=True)
        return
    
    await callback.message.edit_text(
        f"📅 *Бронирование: {auditorium.name}*\n\n"
        "Выберите дату:",
        parse_mode="Markdown",
        reply_markup=date_selection_keyboard(auditorium_id)
    )
    await callback.answer()


@router.callback_query(F.data.startswith("date:"))
async def select_time_slot(callback: CallbackQuery):
    """Выбор временного слота"""
    parts = callback.data.split(":")
    auditorium_id = int(parts[1])
    booking_date = date.fromisoformat(parts[2])
    
    auditorium = await db.get_auditorium(auditorium_id)
    if not auditorium:
        await callback.answer("Аудитория не найдена", show_alert=True)
        return
    
    # Получаем занятые слоты
    occupied_slots = await db.get_occupied_slots(auditorium_id, booking_date)
    
    date_str = booking_date.strftime("%d.%m.%Y")
    day_name = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"][booking_date.weekday()]
    
    await callback.message.edit_text(
        f"🏫 *{auditorium.name}*\n"
        f"📅 {date_str} ({day_name})\n\n"
        "Выберите время:\n"
        "✅ свободно • ❌ занято",
        parse_mode="Markdown",
        reply_markup=time_slots_keyboard(auditorium_id, booking_date, occupied_slots)
    )
    await callback.answer()


@router.callback_query(F.data == "slot_occupied")
async def slot_occupied(callback: CallbackQuery):
    """Клик по занятому слоту"""
    await callback.answer("⚠️ Это время уже занято!", show_alert=True)


@router.callback_query(F.data.startswith("slot:"))
async def confirm_slot(callback: CallbackQuery):
    """Подтверждение выбора слота"""
    parts = callback.data.split(":")
    auditorium_id = int(parts[1])
    booking_date = date.fromisoformat(parts[2])
    time_slot = int(parts[3])
    
    auditorium = await db.get_auditorium(auditorium_id)
    if not auditorium:
        await callback.answer("Аудитория не найдена", show_alert=True)
        return
    
    date_str = booking_date.strftime("%d.%m.%Y")
    slot_str = get_time_slot_str(time_slot)
    
    await callback.message.edit_text(
        f"📋 *Подтверждение бронирования*\n\n"
        f"🏫 Аудитория: {auditorium.name}\n"
        f"📅 Дата: {date_str}\n"
        f"🕐 Время: {slot_str}\n\n"
        "Подтвердите бронирование:",
        parse_mode="Markdown",
        reply_markup=confirm_booking_keyboard(auditorium_id, booking_date, time_slot)
    )
    await callback.answer()


@router.callback_query(F.data.startswith("confirm:"))
async def create_booking(callback: CallbackQuery, bot: Bot, config: Config):
    """Создание бронирования"""
    parts = callback.data.split(":")
    auditorium_id = int(parts[1])
    booking_date = date.fromisoformat(parts[2])
    time_slot = int(parts[3])
    
    auditorium = await db.get_auditorium(auditorium_id)
    if not auditorium:
        await callback.answer("Аудитория не найдена", show_alert=True)
        return
    
    # Проверяем, не занят ли слот
    occupied = await db.get_occupied_slots(auditorium_id, booking_date)
    if time_slot in occupied:
        await callback.answer("⚠️ К сожалению, это время уже занято!", show_alert=True)
        return
    
    # Создаем бронирование
    username, full_name = get_user_info(callback)
    booking_id = await db.create_booking(
        auditorium_id=auditorium_id,
        user_id=callback.from_user.id,
        username=username,
        full_name=full_name,
        booking_date=booking_date,
        time_slot=time_slot
    )
    
    date_str = booking_date.strftime("%d.%m.%Y")
    slot_str = get_time_slot_str(time_slot)
    
    keyboard = await get_menu_keyboard(callback.from_user.id, config)
    
    # Уведомляем пользователя
    await callback.message.edit_text(
        f"✅ *Бронирование создано!*\n\n"
        f"🏫 Аудитория: {auditorium.name}\n"
        f"📅 Дата: {date_str}\n"
        f"🕐 Время: {slot_str}\n\n"
        f"⏳ Ожидайте подтверждения от администратора.",
        parse_mode="Markdown",
        reply_markup=keyboard
    )
    
    # Уведомляем администраторов аудитории
    admins = await db.get_auditorium_admins(auditorium_id)
    
    user_tag = f"@{username}" if username else full_name or f"ID: {callback.from_user.id}"
    
    # Получаем email пользователя
    user = await db.get_user(callback.from_user.id)
    email_str = user.email if user and user.email else "не указан"
    
    notification_text = (
        f"🔔 *Новая заявка на бронирование!*\n\n"
        f"🏫 Аудитория: {auditorium.name}\n"
        f"📅 Дата: {date_str}\n"
        f"🕐 Время: {slot_str}\n\n"
        f"👤 От: {full_name}\n"
        f"📱 Telegram: {user_tag}\n"
        f"✉️ Email: {email_str}"
    )
    
    for admin in admins:
        try:
            await bot.send_message(
                admin.user_id,
                notification_text,
                parse_mode="Markdown",
                reply_markup=booking_admin_keyboard(booking_id)
            )
        except Exception as e:
            print(f"Не удалось отправить уведомление админу {admin.user_id}: {e}")
    
    # Уведомляем суперадминов
    admin_ids = {admin.user_id for admin in admins}
    for super_admin_id in config.SUPER_ADMIN_IDS:
        if super_admin_id not in admin_ids:
            try:
                await bot.send_message(
                    super_admin_id,
                    notification_text,
                    parse_mode="Markdown",
                    reply_markup=booking_admin_keyboard(booking_id)
                )
            except Exception as e:
                print(f"Не удалось отправить уведомление суперадмину {super_admin_id}: {e}")
    
    await callback.answer("Бронирование создано!")


# ================== БЫСТРОЕ БРОНИРОВАНИЕ (из поиска) ==================

@router.callback_query(F.data.startswith("quick_book:"))
async def quick_book(callback: CallbackQuery, bot: Bot, config: Config):
    """Быстрое бронирование из поиска свободных"""
    parts = callback.data.split(":")
    auditorium_id = int(parts[1])
    booking_date = date.fromisoformat(parts[2])
    time_slot = int(parts[3])
    
    auditorium = await db.get_auditorium(auditorium_id)
    if not auditorium:
        await callback.answer("Аудитория не найдена", show_alert=True)
        return
    
    # Проверяем, не занят ли слот
    occupied = await db.get_occupied_slots(auditorium_id, booking_date)
    if time_slot in occupied:
        await callback.answer("⚠️ Это время уже занято!", show_alert=True)
        return
    
    # Создаем бронирование
    username, full_name = get_user_info(callback)
    booking_id = await db.create_booking(
        auditorium_id=auditorium_id,
        user_id=callback.from_user.id,
        username=username,
        full_name=full_name,
        booking_date=booking_date,
        time_slot=time_slot
    )
    
    date_str = booking_date.strftime("%d.%m.%Y")
    slot_str = get_time_slot_str(time_slot)
    
    keyboard = await get_menu_keyboard(callback.from_user.id, config)
    
    await callback.message.edit_text(
        f"✅ *Бронирование создано!*\n\n"
        f"🏫 Аудитория: {auditorium.name}\n"
        f"📅 Дата: {date_str}\n"
        f"🕐 Время: {slot_str}\n\n"
        f"⏳ Ожидайте подтверждения от администратора.",
        parse_mode="Markdown",
        reply_markup=keyboard
    )
    
    # Уведомления
    admins = await db.get_auditorium_admins(auditorium_id)
    user_tag = f"@{username}" if username else full_name or f"ID: {callback.from_user.id}"
    
    # Получаем email пользователя
    user = await db.get_user(callback.from_user.id)
    email_str = user.email if user and user.email else "не указан"
    
    notification_text = (
        f"🔔 *Новая заявка на бронирование!*\n\n"
        f"🏫 Аудитория: {auditorium.name}\n"
        f"📅 Дата: {date_str}\n"
        f"🕐 Время: {slot_str}\n\n"
        f"👤 От: {full_name}\n"
        f"📱 Telegram: {user_tag}\n"
        f"✉️ Email: {email_str}"
    )
    
    for admin in admins:
        try:
            await bot.send_message(admin.user_id, notification_text, parse_mode="Markdown", reply_markup=booking_admin_keyboard(booking_id))
        except:
            pass
    
    admin_ids = {admin.user_id for admin in admins}
    for super_admin_id in config.SUPER_ADMIN_IDS:
        if super_admin_id not in admin_ids:
            try:
                await bot.send_message(super_admin_id, notification_text, parse_mode="Markdown", reply_markup=booking_admin_keyboard(booking_id))
            except:
                pass
    
    await callback.answer("Бронирование создано!")


# ================== ПОИСК СВОБОДНЫХ АУДИТОРИЙ ==================

@router.callback_query(F.data == "search_free")
async def search_free_start(callback: CallbackQuery):
    """Начать поиск свободных аудиторий"""
    await callback.message.edit_text(
        "🔍 *Поиск свободных аудиторий*\n\n"
        "Выберите дату:",
        parse_mode="Markdown",
        reply_markup=search_date_keyboard()
    )
    await callback.answer()


@router.callback_query(F.data.startswith("search_date:"))
async def search_select_slot(callback: CallbackQuery):
    """Выбор времени для поиска"""
    search_date = date.fromisoformat(callback.data.split(":")[1])
    date_str = search_date.strftime("%d.%m.%Y")
    day_name = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"][search_date.weekday()]
    
    await callback.message.edit_text(
        f"🔍 *Поиск свободных аудиторий*\n\n"
        f"📅 Дата: {date_str} ({day_name})\n\n"
        "Выберите время:",
        parse_mode="Markdown",
        reply_markup=search_slot_keyboard(search_date)
    )
    await callback.answer()


@router.callback_query(F.data.startswith("search_slot:"))
async def search_show_results(callback: CallbackQuery):
    """Показать результаты поиска"""
    parts = callback.data.split(":")
    search_date = date.fromisoformat(parts[1])
    time_slot = int(parts[2])
    
    free_auditoriums = await db.get_free_auditoriums(search_date, time_slot)
    
    date_str = search_date.strftime("%d.%m.%Y")
    slot_str = get_time_slot_str(time_slot)
    
    if not free_auditoriums:
        await callback.message.edit_text(
            f"🔍 *Поиск свободных аудиторий*\n\n"
            f"📅 {date_str}\n"
            f"🕐 {slot_str}\n\n"
            "😕 К сожалению, все аудитории заняты в это время.",
            parse_mode="Markdown",
            reply_markup=search_slot_keyboard(search_date)
        )
        await callback.answer()
        return
    
    await callback.message.edit_text(
        f"🔍 *Свободные аудитории*\n\n"
        f"📅 {date_str}\n"
        f"🕐 {slot_str}\n\n"
        f"Найдено: {len(free_auditoriums)}\n"
        "Нажмите для быстрого бронирования:",
        parse_mode="Markdown",
        reply_markup=free_auditoriums_keyboard(free_auditoriums, search_date, time_slot)
    )
    await callback.answer()


# ================== РЕГУЛЯРНЫЕ БРОНИРОВАНИЯ ==================

@router.callback_query(F.data.startswith("recurring:"))
async def recurring_start(callback: CallbackQuery):
    """Начать регулярное бронирование"""
    auditorium_id = int(callback.data.split(":")[1])
    auditorium = await db.get_auditorium(auditorium_id)
    
    if not auditorium:
        await callback.answer("Аудитория не найдена", show_alert=True)
        return
    
    await callback.message.edit_text(
        f"🔄 *Регулярное бронирование: {auditorium.name}*\n\n"
        "Выберите первую дату:",
        parse_mode="Markdown",
        reply_markup=date_selection_keyboard(auditorium_id, prefix="recurring_date")
    )
    await callback.answer()


@router.callback_query(F.data.startswith("recurring_date:"))
async def recurring_select_slot(callback: CallbackQuery):
    """Выбор времени для регулярной брони"""
    parts = callback.data.split(":")
    auditorium_id = int(parts[1])
    booking_date = date.fromisoformat(parts[2])
    
    auditorium = await db.get_auditorium(auditorium_id)
    if not auditorium:
        await callback.answer("Аудитория не найдена", show_alert=True)
        return
    
    occupied_slots = await db.get_occupied_slots(auditorium_id, booking_date)
    date_str = booking_date.strftime("%d.%m.%Y")
    day_name = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"][booking_date.weekday()]
    
    await callback.message.edit_text(
        f"🔄 *Регулярное бронирование: {auditorium.name}*\n\n"
        f"📅 Начало: {date_str} ({day_name})\n"
        f"Бронь будет создана на каждый {day_name}\n\n"
        "Выберите время:",
        parse_mode="Markdown",
        reply_markup=time_slots_keyboard(auditorium_id, booking_date, occupied_slots, prefix="recurring_slot")
    )
    await callback.answer()


@router.callback_query(F.data.startswith("recurring_slot:"))
async def recurring_select_weeks(callback: CallbackQuery):
    """Выбор количества недель"""
    parts = callback.data.split(":")
    auditorium_id = int(parts[1])
    booking_date = date.fromisoformat(parts[2])
    time_slot = int(parts[3])
    
    auditorium = await db.get_auditorium(auditorium_id)
    if not auditorium:
        await callback.answer("Аудитория не найдена", show_alert=True)
        return
    
    date_str = booking_date.strftime("%d.%m.%Y")
    slot_str = get_time_slot_str(time_slot)
    day_name = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"][booking_date.weekday()]
    
    await callback.message.edit_text(
        f"🔄 *Регулярное бронирование: {auditorium.name}*\n\n"
        f"📅 Начало: {date_str}\n"
        f"🕐 Время: {slot_str}\n"
        f"📆 Каждый {day_name}\n\n"
        "На сколько недель создать бронь?",
        parse_mode="Markdown",
        reply_markup=recurring_weeks_keyboard(auditorium_id, booking_date, time_slot)
    )
    await callback.answer()


@router.callback_query(F.data.startswith("recurring_confirm:"))
async def recurring_create(callback: CallbackQuery, bot: Bot, config: Config):
    """Создание регулярных бронирований"""
    parts = callback.data.split(":")
    auditorium_id = int(parts[1])
    booking_date = date.fromisoformat(parts[2])
    time_slot = int(parts[3])
    weeks = int(parts[4])
    
    auditorium = await db.get_auditorium(auditorium_id)
    if not auditorium:
        await callback.answer("Аудитория не найдена", show_alert=True)
        return
    
    username, full_name = get_user_info(callback)
    
    # Создаем регулярные бронирования
    booking_ids = await db.create_recurring_bookings(
        auditorium_id=auditorium_id,
        user_id=callback.from_user.id,
        username=username,
        full_name=full_name,
        start_date=booking_date,
        time_slot=time_slot,
        weeks=weeks
    )
    
    keyboard = await get_menu_keyboard(callback.from_user.id, config)
    
    if not booking_ids:
        await callback.message.edit_text(
            "😕 Не удалось создать бронирования - все даты заняты.",
            reply_markup=keyboard
        )
        await callback.answer()
        return
    
    slot_str = get_time_slot_str(time_slot)
    
    await callback.message.edit_text(
        f"✅ *Регулярные бронирования созданы!*\n\n"
        f"🏫 Аудитория: {auditorium.name}\n"
        f"🕐 Время: {slot_str}\n"
        f"📆 Создано: {len(booking_ids)} из {weeks} бронирований\n\n"
        f"⏳ Ожидайте подтверждения от администратора.",
        parse_mode="Markdown",
        reply_markup=keyboard
    )
    
    # Уведомления (одно общее)
    admins = await db.get_auditorium_admins(auditorium_id)
    user_tag = f"@{username}" if username else full_name or f"ID: {callback.from_user.id}"
    
    # Получаем email пользователя
    user = await db.get_user(callback.from_user.id)
    email_str = user.email if user and user.email else "не указан"
    
    notification_text = (
        f"🔔 *Новые регулярные заявки!*\n\n"
        f"🏫 Аудитория: {auditorium.name}\n"
        f"🕐 Время: {slot_str}\n"
        f"📆 Количество: {len(booking_ids)} бронирований\n\n"
        f"👤 От: {full_name}\n"
        f"📱 Telegram: {user_tag}\n"
        f"✉️ Email: {email_str}"
    )
    
    for admin in admins:
        try:
            await bot.send_message(admin.user_id, notification_text, parse_mode="Markdown")
        except:
            pass
    
    admin_ids = {admin.user_id for admin in admins}
    for super_admin_id in config.SUPER_ADMIN_IDS:
        if super_admin_id not in admin_ids:
            try:
                await bot.send_message(super_admin_id, notification_text, parse_mode="Markdown")
            except:
                pass
    
    await callback.answer(f"Создано {len(booking_ids)} бронирований!")


# ================== МОИ БРОНИРОВАНИЯ ==================

@router.callback_query(F.data == "my_bookings")
async def show_my_bookings(callback: CallbackQuery):
    """Показать бронирования пользователя"""
    bookings = await db.get_user_bookings(callback.from_user.id, active_only=True)
    
    if not bookings:
        await callback.message.edit_text(
            "📅 *Мои бронирования*\n\n"
            "📭 У вас нет активных бронирований.",
            parse_mode="Markdown",
            reply_markup=my_bookings_keyboard([])
        )
        await callback.answer()
        return
    
    await callback.message.edit_text(
        "📅 *Мои бронирования*\n\n"
        "Нажмите на бронь для просмотра деталей:",
        parse_mode="Markdown",
        reply_markup=my_bookings_keyboard(bookings)
    )
    await callback.answer()


@router.callback_query(F.data.startswith("view_booking:"))
async def view_booking_detail(callback: CallbackQuery):
    """Просмотр деталей бронирования"""
    booking_id = int(callback.data.split(":")[1])
    
    booking = await db.get_booking(booking_id)
    if not booking:
        await callback.answer("Бронирование не найдено", show_alert=True)
        return
    
    # Проверяем, что это бронирование пользователя
    if booking.user_id != callback.from_user.id:
        await callback.answer("Это не ваше бронирование", show_alert=True)
        return
    
    auditorium = await db.get_auditorium(booking.auditorium_id)
    
    date_str = booking.booking_date.strftime("%d.%m.%Y")
    slot_str = get_time_slot_str(booking.time_slot)
    status_emoji = booking_status_emoji(booking.status)
    status_text = booking_status_text(booking.status)
    
    can_cancel = booking.status in [BookingStatus.PENDING, BookingStatus.APPROVED]
    
    await callback.message.edit_text(
        f"📋 *Детали бронирования*\n\n"
        f"🏫 Аудитория: {auditorium.name}\n"
        f"📅 Дата: {date_str}\n"
        f"🕐 Время: {slot_str}\n"
        f"{status_emoji} Статус: {status_text}",
        parse_mode="Markdown",
        reply_markup=booking_detail_keyboard(booking_id, can_cancel)
    )
    await callback.answer()


@router.callback_query(F.data.startswith("cancel_booking:"))
async def cancel_booking_confirm(callback: CallbackQuery):
    """Подтверждение отмены бронирования"""
    booking_id = int(callback.data.split(":")[1])
    
    booking = await db.get_booking(booking_id)
    if not booking or booking.user_id != callback.from_user.id:
        await callback.answer("Бронирование не найдено", show_alert=True)
        return
    
    auditorium = await db.get_auditorium(booking.auditorium_id)
    date_str = booking.booking_date.strftime("%d.%m.%Y")
    slot_str = get_time_slot_str(booking.time_slot)
    
    await callback.message.edit_text(
        f"🚫 *Отмена бронирования*\n\n"
        f"🏫 Аудитория: {auditorium.name}\n"
        f"📅 Дата: {date_str}\n"
        f"🕐 Время: {slot_str}\n\n"
        "Вы уверены, что хотите отменить?",
        parse_mode="Markdown",
        reply_markup=confirm_cancel_keyboard(booking_id)
    )
    await callback.answer()


@router.callback_query(F.data.startswith("confirm_cancel:"))
async def cancel_booking_execute(callback: CallbackQuery, bot: Bot, config: Config):
    """Выполнение отмены бронирования"""
    booking_id = int(callback.data.split(":")[1])
    
    booking = await db.get_booking(booking_id)
    if not booking or booking.user_id != callback.from_user.id:
        await callback.answer("Бронирование не найдено", show_alert=True)
        return
    
    auditorium = await db.get_auditorium(booking.auditorium_id)
    date_str = booking.booking_date.strftime("%d.%m.%Y")
    slot_str = get_time_slot_str(booking.time_slot)
    
    # Отменяем бронирование
    await db.cancel_booking(booking_id)
    
    keyboard = await get_menu_keyboard(callback.from_user.id, config)
    
    await callback.message.edit_text(
        f"🚫 *Бронирование отменено*\n\n"
        f"🏫 Аудитория: {auditorium.name}\n"
        f"📅 Дата: {date_str}\n"
        f"🕐 Время: {slot_str}",
        parse_mode="Markdown",
        reply_markup=keyboard
    )
    
    # Уведомляем админов
    admins = await db.get_auditorium_admins(booking.auditorium_id)
    username, full_name = get_user_info(callback)
    user_tag = f"@{username}" if username else full_name or f"ID: {callback.from_user.id}"
    
    notification_text = (
        f"🚫 *Бронирование отменено пользователем*\n\n"
        f"🏫 Аудитория: {auditorium.name}\n"
        f"📅 Дата: {date_str}\n"
        f"🕐 Время: {slot_str}\n"
        f"👤 Отменил: {user_tag}"
    )
    
    for admin in admins:
        try:
            await bot.send_message(admin.user_id, notification_text, parse_mode="Markdown")
        except:
            pass
    
    await callback.answer("Бронирование отменено!")
