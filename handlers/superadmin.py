"""
Обработчики для суперадминистраторов бота
"""
from aiogram import Router, F
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup

import database as db
from keyboards import (
    super_admin_panel_keyboard,
    super_admin_auditorium_keyboard,
    confirm_delete_keyboard,
    admin_list_keyboard,
    cancel_keyboard,
    booking_status_emoji,
)
from config import Config, get_time_slot_str

router = Router()


class CreateAuditorium(StatesGroup):
    """FSM для создания аудитории"""
    name = State()
    description = State()
    capacity = State()
    equipment = State()
    building = State()


class EditAuditorium(StatesGroup):
    """FSM для редактирования аудитории"""
    auditorium_id = State()
    field = State()
    value = State()


class AddAdmin(StatesGroup):
    """FSM для добавления администратора"""
    auditorium_id = State()
    user_id = State()


def is_super_admin(user_id: int, config: Config) -> bool:
    """Проверка, является ли пользователь суперадмином"""
    return user_id in config.SUPER_ADMIN_IDS


@router.callback_query(F.data == "super_admin_panel")
async def show_admin_panel(callback: CallbackQuery, config: Config):
    """Показать панель суперадмина"""
    if not is_super_admin(callback.from_user.id, config):
        await callback.answer("⚠️ У вас нет доступа к админ-панели.", show_alert=True)
        return
    
    await callback.message.edit_text(
        "⚙️ *Панель администратора*\n\n"
        "Выберите действие:",
        parse_mode="Markdown",
        reply_markup=super_admin_panel_keyboard()
    )
    await callback.answer()


@router.callback_query(F.data == "cancel")
async def cancel_action(callback: CallbackQuery, state: FSMContext):
    """Отмена текущего действия"""
    await state.clear()
    await callback.message.edit_text(
        "❌ Действие отменено.",
        reply_markup=super_admin_panel_keyboard()
    )
    await callback.answer()


# ================== СОЗДАНИЕ АУДИТОРИИ ==================

@router.callback_query(F.data == "sa_create_aud")
async def start_create_auditorium(callback: CallbackQuery, state: FSMContext, config: Config):
    """Начать создание аудитории"""
    if not is_super_admin(callback.from_user.id, config):
        await callback.answer("⚠️ Нет доступа", show_alert=True)
        return
    
    await state.set_state(CreateAuditorium.name)
    await callback.message.edit_text(
        "➕ *Создание аудитории*\n\n"
        "Шаг 1/5: Введите название аудитории (например: Д742):",
        parse_mode="Markdown",
        reply_markup=cancel_keyboard()
    )
    await callback.answer()


@router.message(CreateAuditorium.name)
async def process_auditorium_name(message: Message, state: FSMContext):
    """Обработка названия аудитории"""
    name = message.text.strip()
    
    if len(name) < 1 or len(name) > 50:
        await message.answer("⚠️ Название должно быть от 1 до 50 символов. Попробуйте снова:")
        return
    
    await state.update_data(name=name)
    await state.set_state(CreateAuditorium.description)
    
    await message.answer(
        f"📝 Название: *{name}*\n\n"
        "Шаг 2/5: Введите описание аудитории (или `-` чтобы пропустить):",
        parse_mode="Markdown",
        reply_markup=cancel_keyboard()
    )


@router.message(CreateAuditorium.description)
async def process_auditorium_description(message: Message, state: FSMContext):
    """Обработка описания"""
    description = message.text.strip()
    if description == "-":
        description = ""
    
    await state.update_data(description=description)
    await state.set_state(CreateAuditorium.capacity)
    
    await message.answer(
        "Шаг 3/5: Введите вместимость аудитории (число мест, или `-` чтобы пропустить):",
        parse_mode="Markdown",
        reply_markup=cancel_keyboard()
    )


@router.message(CreateAuditorium.capacity)
async def process_auditorium_capacity(message: Message, state: FSMContext):
    """Обработка вместимости"""
    text = message.text.strip()
    
    if text == "-":
        capacity = None
    else:
        try:
            capacity = int(text)
            if capacity < 1:
                raise ValueError
        except ValueError:
            await message.answer("⚠️ Введите положительное число или `-` чтобы пропустить:")
            return
    
    await state.update_data(capacity=capacity)
    await state.set_state(CreateAuditorium.equipment)
    
    await message.answer(
        "Шаг 4/5: Введите оборудование (например: проектор, компьютеры, доска)\n"
        "Или `-` чтобы пропустить:",
        parse_mode="Markdown",
        reply_markup=cancel_keyboard()
    )


@router.message(CreateAuditorium.equipment)
async def process_auditorium_equipment(message: Message, state: FSMContext):
    """Обработка оборудования"""
    equipment = message.text.strip()
    if equipment == "-":
        equipment = ""
    
    await state.update_data(equipment=equipment)
    await state.set_state(CreateAuditorium.building)
    
    await message.answer(
        "Шаг 5/5: Введите корпус (например: Главный корпус, Корпус Д)\n"
        "Или `-` чтобы пропустить:",
        parse_mode="Markdown",
        reply_markup=cancel_keyboard()
    )


@router.message(CreateAuditorium.building)
async def process_auditorium_building(message: Message, state: FSMContext):
    """Обработка корпуса и создание аудитории"""
    building = message.text.strip()
    if building == "-":
        building = ""
    
    data = await state.get_data()
    name = data['name']
    description = data.get('description', '')
    capacity = data.get('capacity')
    equipment = data.get('equipment', '')
    
    try:
        auditorium_id = await db.create_auditorium(
            name=name,
            description=description,
            capacity=capacity,
            equipment=equipment,
            building=building
        )
        await state.clear()
        
        info_lines = [
            f"🏫 Название: {name}",
            f"📝 Описание: {description or 'Нет'}",
            f"👥 Вместимость: {capacity or 'Не указана'}",
            f"🖥 Оборудование: {equipment or 'Не указано'}",
            f"🏢 Корпус: {building or 'Не указан'}",
            f"🆔 ID: {auditorium_id}"
        ]
        
        await message.answer(
            f"✅ *Аудитория создана!*\n\n" + "\n".join(info_lines),
            parse_mode="Markdown",
            reply_markup=super_admin_panel_keyboard()
        )
    except Exception as e:
        await message.answer(
            f"⚠️ Ошибка при создании: {e}\n"
            "Возможно, аудитория с таким названием уже существует.",
            reply_markup=super_admin_panel_keyboard()
        )
        await state.clear()


# ================== СПИСОК АУДИТОРИЙ ==================

@router.callback_query(F.data == "sa_all_auds")
async def show_all_auditoriums(callback: CallbackQuery, config: Config):
    """Показать все аудитории"""
    if not is_super_admin(callback.from_user.id, config):
        await callback.answer("⚠️ Нет доступа", show_alert=True)
        return
    
    auditoriums = await db.get_all_auditoriums()
    
    if not auditoriums:
        await callback.message.edit_text(
            "📋 *Аудитории*\n\n"
            "Пока нет созданных аудиторий.",
            parse_mode="Markdown",
            reply_markup=super_admin_panel_keyboard()
        )
        await callback.answer()
        return
    
    # Создаем клавиатуру с аудиториями для суперадмина
    from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
    
    buttons = []
    for aud in auditoriums:
        buttons.append([InlineKeyboardButton(
            text=f"🏫 {aud.name}",
            callback_data=f"sa_aud:{aud.id}"
        )])
    
    buttons.append([InlineKeyboardButton(
        text="◀️ Назад",
        callback_data="sa_back_to_panel"
    )])
    
    keyboard = InlineKeyboardMarkup(inline_keyboard=buttons)
    
    await callback.message.edit_text(
        "📋 *Все аудитории*\n\n"
        "Выберите аудиторию для управления:",
        parse_mode="Markdown",
        reply_markup=keyboard
    )
    await callback.answer()


@router.callback_query(F.data == "sa_back_to_panel")
async def back_to_panel(callback: CallbackQuery, config: Config):
    """Вернуться в панель суперадмина"""
    if not is_super_admin(callback.from_user.id, config):
        await callback.answer("⚠️ Нет доступа", show_alert=True)
        return
    
    await callback.message.edit_text(
        "⚙️ *Панель администратора*\n\n"
        "Выберите действие:",
        parse_mode="Markdown",
        reply_markup=super_admin_panel_keyboard()
    )
    await callback.answer()


@router.callback_query(F.data.startswith("sa_aud:"))
async def show_auditorium_management(callback: CallbackQuery, config: Config):
    """Показать управление аудиторией"""
    if not is_super_admin(callback.from_user.id, config):
        await callback.answer("⚠️ Нет доступа", show_alert=True)
        return
    
    auditorium_id = int(callback.data.split(":")[1])
    auditorium = await db.get_auditorium(auditorium_id)
    
    if not auditorium:
        await callback.answer("Аудитория не найдена", show_alert=True)
        return
    
    admins = await db.get_auditorium_admins(auditorium_id)
    admins_text = "Нет" if not admins else ", ".join([
        f"@{a.username}" if a.username else a.full_name or f"ID:{a.user_id}" 
        for a in admins
    ])
    
    info_lines = [
        f"📝 Описание: {auditorium.description or 'Нет'}",
        f"👥 Вместимость: {auditorium.capacity or 'Не указана'}",
        f"🖥 Оборудование: {auditorium.equipment or 'Не указано'}",
        f"🏢 Корпус: {auditorium.building or 'Не указан'}",
        f"⚙️ Админы: {admins_text}"
    ]
    
    await callback.message.edit_text(
        f"🏫 *{auditorium.name}*\n\n" + "\n".join(info_lines) + "\n\nВыберите действие:",
        parse_mode="Markdown",
        reply_markup=super_admin_auditorium_keyboard(auditorium_id)
    )
    await callback.answer()


# ================== РЕДАКТИРОВАНИЕ АУДИТОРИИ ==================

@router.callback_query(F.data.startswith("sa_edit_aud:"))
async def show_edit_auditorium_menu(callback: CallbackQuery, config: Config):
    """Показать меню редактирования аудитории"""
    if not is_super_admin(callback.from_user.id, config):
        await callback.answer("⚠️ Нет доступа", show_alert=True)
        return
    
    auditorium_id = int(callback.data.split(":")[1])
    auditorium = await db.get_auditorium(auditorium_id)
    
    if not auditorium:
        await callback.answer("Аудитория не найдена", show_alert=True)
        return
    
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📝 Название", callback_data=f"edit_field:{auditorium_id}:name")],
        [InlineKeyboardButton(text="📋 Описание", callback_data=f"edit_field:{auditorium_id}:description")],
        [InlineKeyboardButton(text="👥 Вместимость", callback_data=f"edit_field:{auditorium_id}:capacity")],
        [InlineKeyboardButton(text="🖥 Оборудование", callback_data=f"edit_field:{auditorium_id}:equipment")],
        [InlineKeyboardButton(text="🏢 Корпус", callback_data=f"edit_field:{auditorium_id}:building")],
        [InlineKeyboardButton(text="◀️ Назад", callback_data=f"sa_aud:{auditorium_id}")]
    ])
    
    await callback.message.edit_text(
        f"✏️ *Редактирование: {auditorium.name}*\n\n"
        "Выберите поле для редактирования:",
        parse_mode="Markdown",
        reply_markup=keyboard
    )
    await callback.answer()


@router.callback_query(F.data.startswith("edit_field:"))
async def start_edit_field(callback: CallbackQuery, state: FSMContext, config: Config):
    """Начать редактирование поля"""
    if not is_super_admin(callback.from_user.id, config):
        await callback.answer("⚠️ Нет доступа", show_alert=True)
        return
    
    parts = callback.data.split(":")
    auditorium_id = int(parts[1])
    field = parts[2]
    
    auditorium = await db.get_auditorium(auditorium_id)
    if not auditorium:
        await callback.answer("Аудитория не найдена", show_alert=True)
        return
    
    field_names = {
        "name": "Название",
        "description": "Описание",
        "capacity": "Вместимость",
        "equipment": "Оборудование",
        "building": "Корпус"
    }
    
    current_value = getattr(auditorium, field, "") or "Не указано"
    
    await state.set_state(EditAuditorium.value)
    await state.update_data(auditorium_id=auditorium_id, field=field)
    
    await callback.message.edit_text(
        f"✏️ *Редактирование: {field_names.get(field, field)}*\n\n"
        f"Текущее значение: `{current_value}`\n\n"
        "Введите новое значение (или `-` чтобы очистить):",
        parse_mode="Markdown",
        reply_markup=cancel_keyboard()
    )
    await callback.answer()


@router.message(EditAuditorium.value)
async def process_edit_field(message: Message, state: FSMContext):
    """Обработка нового значения поля"""
    data = await state.get_data()
    auditorium_id = data['auditorium_id']
    field = data['field']
    value = message.text.strip()
    
    if value == "-":
        value = None if field == "capacity" else ""
    elif field == "capacity":
        try:
            value = int(value)
            if value < 1:
                raise ValueError
        except ValueError:
            await message.answer("⚠️ Введите положительное число или `-` чтобы очистить:")
            return
    
    try:
        await db.update_auditorium(auditorium_id, **{field: value})
        await state.clear()
        
        auditorium = await db.get_auditorium(auditorium_id)
        await message.answer(
            f"✅ *Поле обновлено!*\n\n"
            f"🏫 {auditorium.name}",
            parse_mode="Markdown",
            reply_markup=super_admin_auditorium_keyboard(auditorium_id)
        )
    except Exception as e:
        await message.answer(
            f"⚠️ Ошибка: {e}",
            reply_markup=super_admin_auditorium_keyboard(auditorium_id)
        )
        await state.clear()


# ================== УПРАВЛЕНИЕ АДМИНАМИ ==================

@router.callback_query(F.data == "sa_manage_admins")
async def manage_admins_menu(callback: CallbackQuery, config: Config):
    """Меню управления админами"""
    if not is_super_admin(callback.from_user.id, config):
        await callback.answer("⚠️ Нет доступа", show_alert=True)
        return
    
    auditoriums = await db.get_all_auditoriums()
    
    if not auditoriums:
        await callback.message.edit_text(
            "👥 *Управление админами*\n\n"
            "Сначала создайте аудитории.",
            parse_mode="Markdown",
            reply_markup=super_admin_panel_keyboard()
        )
        await callback.answer()
        return
    
    from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
    
    buttons = []
    for aud in auditoriums:
        admins = await db.get_auditorium_admins(aud.id)
        count = len(admins)
        buttons.append([InlineKeyboardButton(
            text=f"🏫 {aud.name} (👥 {count})",
            callback_data=f"sa_aud:{aud.id}"
        )])
    
    buttons.append([InlineKeyboardButton(
        text="◀️ Назад",
        callback_data="sa_back_to_panel"
    )])
    
    keyboard = InlineKeyboardMarkup(inline_keyboard=buttons)
    
    await callback.message.edit_text(
        "👥 *Управление админами*\n\n"
        "Выберите аудиторию:",
        parse_mode="Markdown",
        reply_markup=keyboard
    )
    await callback.answer()


@router.callback_query(F.data.startswith("sa_add_admin:"))
async def start_add_admin(callback: CallbackQuery, state: FSMContext, config: Config):
    """Начать добавление админа"""
    if not is_super_admin(callback.from_user.id, config):
        await callback.answer("⚠️ Нет доступа", show_alert=True)
        return
    
    auditorium_id = int(callback.data.split(":")[1])
    auditorium = await db.get_auditorium(auditorium_id)
    
    if not auditorium:
        await callback.answer("Аудитория не найдена", show_alert=True)
        return
    
    await state.set_state(AddAdmin.user_id)
    await state.update_data(auditorium_id=auditorium_id)
    
    await callback.message.edit_text(
        f"👤 *Добавление админа для {auditorium.name}*\n\n"
        "Перешлите сообщение от пользователя, которого хотите добавить админом,\n"
        "или введите его Telegram ID:",
        parse_mode="Markdown",
        reply_markup=cancel_keyboard()
    )
    await callback.answer()


@router.message(AddAdmin.user_id)
async def process_admin_user(message: Message, state: FSMContext):
    """Обработка ID пользователя для добавления админа"""
    data = await state.get_data()
    auditorium_id = data['auditorium_id']
    
    # Получаем user_id - либо из пересланного сообщения, либо из текста
    if message.forward_from:
        user_id = message.forward_from.id
        username = message.forward_from.username or ""
        full_name = message.forward_from.full_name or ""
    else:
        try:
            user_id = int(message.text.strip())
            username = ""
            full_name = ""
        except ValueError:
            await message.answer(
                "⚠️ Неверный формат. Перешлите сообщение или введите числовой ID:",
                reply_markup=cancel_keyboard()
            )
            return
    
    auditorium = await db.get_auditorium(auditorium_id)
    
    success = await db.add_auditorium_admin(user_id, auditorium_id, username, full_name)
    await state.clear()
    
    if success:
        name_display = f"@{username}" if username else full_name or f"ID: {user_id}"
        await message.answer(
            f"✅ *Админ добавлен!*\n\n"
            f"🏫 Аудитория: {auditorium.name}\n"
            f"👤 Админ: {name_display}",
            parse_mode="Markdown",
            reply_markup=super_admin_auditorium_keyboard(auditorium_id)
        )
    else:
        await message.answer(
            "⚠️ Не удалось добавить админа. Возможно, он уже является админом этой аудитории.",
            reply_markup=super_admin_auditorium_keyboard(auditorium_id)
        )


@router.callback_query(F.data.startswith("sa_list_admins:"))
async def show_admins_list(callback: CallbackQuery, config: Config):
    """Показать список админов аудитории"""
    if not is_super_admin(callback.from_user.id, config):
        await callback.answer("⚠️ Нет доступа", show_alert=True)
        return
    
    auditorium_id = int(callback.data.split(":")[1])
    auditorium = await db.get_auditorium(auditorium_id)
    
    if not auditorium:
        await callback.answer("Аудитория не найдена", show_alert=True)
        return
    
    admins = await db.get_auditorium_admins(auditorium_id)
    
    if not admins:
        await callback.message.edit_text(
            f"🏫 *{auditorium.name}*\n\n"
            "👥 У этой аудитории пока нет админов.",
            parse_mode="Markdown",
            reply_markup=super_admin_auditorium_keyboard(auditorium_id)
        )
        await callback.answer()
        return
    
    await callback.message.edit_text(
        f"🏫 *{auditorium.name}*\n\n"
        "👥 *Администраторы:*\n"
        "Нажмите на админа, чтобы удалить его:",
        parse_mode="Markdown",
        reply_markup=admin_list_keyboard(admins, auditorium_id)
    )
    await callback.answer()


@router.callback_query(F.data.startswith("sa_remove_admin:"))
async def remove_admin(callback: CallbackQuery, config: Config):
    """Удалить админа"""
    if not is_super_admin(callback.from_user.id, config):
        await callback.answer("⚠️ Нет доступа", show_alert=True)
        return
    
    parts = callback.data.split(":")
    auditorium_id = int(parts[1])
    user_id = int(parts[2])
    
    await db.remove_auditorium_admin(user_id, auditorium_id)
    
    auditorium = await db.get_auditorium(auditorium_id)
    admins = await db.get_auditorium_admins(auditorium_id)
    
    if not admins:
        await callback.message.edit_text(
            f"🏫 *{auditorium.name}*\n\n"
            "✅ Админ удален.\n"
            "👥 У этой аудитории больше нет админов.",
            parse_mode="Markdown",
            reply_markup=super_admin_auditorium_keyboard(auditorium_id)
        )
    else:
        await callback.message.edit_text(
            f"🏫 *{auditorium.name}*\n\n"
            "✅ Админ удален.\n\n"
            "👥 *Оставшиеся администраторы:*",
            parse_mode="Markdown",
            reply_markup=admin_list_keyboard(admins, auditorium_id)
        )
    
    await callback.answer("✅ Админ удален")


# ================== УДАЛЕНИЕ АУДИТОРИИ ==================

@router.callback_query(F.data.startswith("sa_delete_aud:"))
async def confirm_delete_auditorium(callback: CallbackQuery, config: Config):
    """Подтверждение удаления аудитории"""
    if not is_super_admin(callback.from_user.id, config):
        await callback.answer("⚠️ Нет доступа", show_alert=True)
        return
    
    auditorium_id = int(callback.data.split(":")[1])
    auditorium = await db.get_auditorium(auditorium_id)
    
    if not auditorium:
        await callback.answer("Аудитория не найдена", show_alert=True)
        return
    
    await callback.message.edit_text(
        f"⚠️ *Удаление аудитории {auditorium.name}*\n\n"
        "Вы уверены? Это действие удалит:\n"
        "• Все бронирования этой аудитории\n"
        "• Всех админов аудитории\n\n"
        "Это действие нельзя отменить!",
        parse_mode="Markdown",
        reply_markup=confirm_delete_keyboard(auditorium_id)
    )
    await callback.answer()


@router.callback_query(F.data.startswith("sa_confirm_delete:"))
async def delete_auditorium(callback: CallbackQuery, config: Config):
    """Удалить аудиторию"""
    if not is_super_admin(callback.from_user.id, config):
        await callback.answer("⚠️ Нет доступа", show_alert=True)
        return
    
    auditorium_id = int(callback.data.split(":")[1])
    auditorium = await db.get_auditorium(auditorium_id)
    
    if not auditorium:
        await callback.answer("Аудитория не найдена", show_alert=True)
        return
    
    await db.delete_auditorium(auditorium_id)
    
    await callback.message.edit_text(
        f"✅ Аудитория *{auditorium.name}* удалена.",
        parse_mode="Markdown",
        reply_markup=super_admin_panel_keyboard()
    )
    await callback.answer("✅ Аудитория удалена")


# ================== ВСЕ БРОНИРОВАНИЯ ==================

@router.callback_query(F.data == "sa_all_bookings")
async def show_all_bookings(callback: CallbackQuery, config: Config):
    """Показать все бронирования"""
    if not is_super_admin(callback.from_user.id, config):
        await callback.answer("⚠️ Нет доступа", show_alert=True)
        return
    
    bookings = await db.get_all_bookings(limit=50)
    
    if not bookings:
        await callback.message.edit_text(
            "📊 *Все бронирования*\n\n"
            "Пока нет бронирований.",
            parse_mode="Markdown",
            reply_markup=super_admin_panel_keyboard()
        )
        await callback.answer()
        return
    
    text = "📊 *Все бронирования (последние 50):*\n\n"
    
    for booking, auditorium in bookings:
        date_str = booking.booking_date.strftime("%d.%m.%Y")
        slot_str = get_time_slot_str(booking.time_slot)
        status_emoji = booking_status_emoji(booking.status)
        user_tag = f"@{booking.username}" if booking.username else booking.full_name or f"ID:{booking.user_id}"
        
        text += (
            f"{status_emoji} *{auditorium.name}* | {date_str}\n"
            f"   {slot_str}\n"
            f"   👤 {user_tag}\n"
        )
    
    from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="◀️ Назад", callback_data="sa_back_to_panel")]
    ])
    
    await callback.message.edit_text(
        text,
        parse_mode="Markdown",
        reply_markup=keyboard
    )
    await callback.answer()
