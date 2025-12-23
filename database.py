import aiosqlite
from datetime import datetime, date, timedelta
from typing import Optional
from dataclasses import dataclass, field
from enum import Enum

DB_PATH = "auditorii.db"


class BookingStatus(Enum):
    PENDING = "pending"       # Ожидает подтверждения
    APPROVED = "approved"     # Подтверждено
    REJECTED = "rejected"     # Отклонено
    CANCELLED = "cancelled"   # Отменено пользователем
    EXPIRED = "expired"       # Истекло (не подтвердил приход)


@dataclass
class User:
    user_id: int            # Telegram ID
    username: str           # Telegram username
    full_name: str          # Полное имя
    email: str              # Верифицированный email
    is_verified: bool       # Пройдена ли верификация
    verification_code: str  # Код для верификации
    created_at: datetime


@dataclass
class Auditorium:
    id: int
    name: str           # Например: Д742
    description: str    # Описание аудитории
    capacity: int = 0       # Вместимость
    equipment: str = ''     # Оборудование
    building: str = ''      # Корпус
    created_at: datetime = field(default_factory=datetime.now)


@dataclass
class AuditoriumAdmin:
    id: int
    user_id: int        # Telegram ID админа
    auditorium_id: int
    username: str       # Telegram username
    full_name: str      # Полное имя


@dataclass 
class Booking:
    id: int
    auditorium_id: int
    user_id: int        # Telegram ID того, кто бронирует
    username: str       # Telegram username
    full_name: str      # Полное имя
    booking_date: date
    time_slot: int      # Номер пары (1-7)
    status: BookingStatus
    created_at: datetime
    comment: str        # Комментарий к брони
    confirmed: bool = False  # Подтвердил ли приход


async def init_db():
    """Инициализация базы данных"""
    async with aiosqlite.connect(DB_PATH) as db:
        # Таблица пользователей (верификация)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                username TEXT DEFAULT '',
                full_name TEXT DEFAULT '',
                email TEXT DEFAULT '',
                is_verified INTEGER DEFAULT 0,
                verification_code TEXT DEFAULT '',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        # Таблица аудиторий
        await db.execute("""
            CREATE TABLE IF NOT EXISTS auditoriums (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT UNIQUE NOT NULL,
                description TEXT DEFAULT '',
                capacity INTEGER DEFAULT 0,
                equipment TEXT DEFAULT '',
                building TEXT DEFAULT '',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        # Миграция: добавляем новые колонки если их нет
        try:
            await db.execute("ALTER TABLE auditoriums ADD COLUMN capacity INTEGER DEFAULT 0")
        except:
            pass
        try:
            await db.execute("ALTER TABLE auditoriums ADD COLUMN equipment TEXT DEFAULT ''")
        except:
            pass
        try:
            await db.execute("ALTER TABLE auditoriums ADD COLUMN building TEXT DEFAULT ''")
        except:
            pass
        
        # Таблица администраторов аудиторий
        await db.execute("""
            CREATE TABLE IF NOT EXISTS auditorium_admins (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                auditorium_id INTEGER NOT NULL,
                username TEXT DEFAULT '',
                full_name TEXT DEFAULT '',
                FOREIGN KEY (auditorium_id) REFERENCES auditoriums(id) ON DELETE CASCADE,
                UNIQUE(user_id, auditorium_id)
            )
        """)
        
        # Таблица бронирований
        await db.execute("""
            CREATE TABLE IF NOT EXISTS bookings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                auditorium_id INTEGER NOT NULL,
                user_id INTEGER NOT NULL,
                username TEXT DEFAULT '',
                full_name TEXT DEFAULT '',
                booking_date DATE NOT NULL,
                time_slot INTEGER NOT NULL,
                status TEXT DEFAULT 'pending',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                comment TEXT DEFAULT '',
                confirmed INTEGER DEFAULT 0,
                FOREIGN KEY (auditorium_id) REFERENCES auditoriums(id) ON DELETE CASCADE
            )
        """)
        
        # Миграция: добавляем колонку confirmed если её нет
        try:
            await db.execute("ALTER TABLE bookings ADD COLUMN confirmed INTEGER DEFAULT 0")
        except:
            pass
        
        await db.commit()


# ================== USER OPERATIONS ==================

def _row_to_user(row) -> User:
    """Преобразовать строку БД в объект User"""
    return User(
        user_id=row['user_id'],
        username=row['username'] or '',
        full_name=row['full_name'] or '',
        email=row['email'] or '',
        is_verified=bool(row['is_verified']),
        verification_code=row['verification_code'] or '',
        created_at=datetime.fromisoformat(row['created_at']) if row['created_at'] else datetime.now()
    )


async def get_user(user_id: int) -> Optional[User]:
    """Получить пользователя по Telegram ID"""
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute(
            "SELECT * FROM users WHERE user_id = ?",
            (user_id,)
        )
        row = await cursor.fetchone()
        return _row_to_user(row) if row else None


async def create_or_update_user(
    user_id: int,
    username: str = '',
    full_name: str = ''
) -> User:
    """Создать или обновить пользователя"""
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        
        # Проверяем существует ли пользователь
        cursor = await db.execute(
            "SELECT * FROM users WHERE user_id = ?",
            (user_id,)
        )
        existing = await cursor.fetchone()
        
        if existing:
            # Обновляем username и full_name
            await db.execute(
                "UPDATE users SET username = ?, full_name = ? WHERE user_id = ?",
                (username, full_name, user_id)
            )
        else:
            # Создаём нового
            await db.execute(
                "INSERT INTO users (user_id, username, full_name) VALUES (?, ?, ?)",
                (user_id, username, full_name)
            )
        
        await db.commit()
        
        cursor = await db.execute(
            "SELECT * FROM users WHERE user_id = ?",
            (user_id,)
        )
        row = await cursor.fetchone()
        return _row_to_user(row)


async def set_verification_code(user_id: int, email: str, code: str):
    """Установить код верификации"""
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "UPDATE users SET email = ?, verification_code = ? WHERE user_id = ?",
            (email, code, user_id)
        )
        await db.commit()


async def verify_user(user_id: int, code: str) -> bool:
    """Верифицировать пользователя по коду"""
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute(
            "SELECT verification_code FROM users WHERE user_id = ?",
            (user_id,)
        )
        row = await cursor.fetchone()
        
        if row and row['verification_code'] == code:
            await db.execute(
                "UPDATE users SET is_verified = 1, verification_code = '' WHERE user_id = ?",
                (user_id,)
            )
            await db.commit()
            return True
        return False


async def verify_user_direct(user_id: int) -> bool:
    """Верифицировать пользователя напрямую (без кода)"""
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "UPDATE users SET is_verified = 1, verification_code = '' WHERE user_id = ?",
            (user_id,)
        )
        await db.commit()
        return True


async def is_user_verified(user_id: int) -> bool:
    """Проверить верифицирован ли пользователь"""
    user = await get_user(user_id)
    return user.is_verified if user else False


# ================== AUDITORIUM OPERATIONS ==================

def _row_to_auditorium(row) -> Auditorium:
    """Преобразовать строку БД в объект Auditorium"""
    return Auditorium(
        id=row['id'],
        name=row['name'],
        description=row['description'] or '',
        capacity=row['capacity'] if 'capacity' in row.keys() else 0,
        equipment=row['equipment'] if 'equipment' in row.keys() else '',
        building=row['building'] if 'building' in row.keys() else '',
        created_at=datetime.fromisoformat(row['created_at']) if row['created_at'] else datetime.now()
    )


async def create_auditorium(
    name: str, 
    description: str = "",
    capacity: int = 0,
    equipment: str = "",
    building: str = ""
) -> int:
    """Создать аудиторию"""
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute(
            "INSERT INTO auditoriums (name, description, capacity, equipment, building) VALUES (?, ?, ?, ?, ?)",
            (name, description, capacity, equipment, building)
        )
        await db.commit()
        return cursor.lastrowid


async def update_auditorium(
    auditorium_id: int,
    name: str = None,
    description: str = None,
    capacity: int = None,
    equipment: str = None,
    building: str = None
) -> bool:
    """Обновить аудиторию"""
    async with aiosqlite.connect(DB_PATH) as db:
        updates = []
        values = []
        
        if name is not None:
            updates.append("name = ?")
            values.append(name)
        if description is not None:
            updates.append("description = ?")
            values.append(description)
        if capacity is not None:
            updates.append("capacity = ?")
            values.append(capacity)
        if equipment is not None:
            updates.append("equipment = ?")
            values.append(equipment)
        if building is not None:
            updates.append("building = ?")
            values.append(building)
        
        if updates:
            values.append(auditorium_id)
            await db.execute(
                f"UPDATE auditoriums SET {', '.join(updates)} WHERE id = ?",
                values
            )
            await db.commit()
        return True


async def get_all_auditoriums() -> list[Auditorium]:
    """Получить все аудитории"""
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM auditoriums ORDER BY building, name") as cursor:
            rows = await cursor.fetchall()
            return [_row_to_auditorium(row) for row in rows]


async def get_auditorium(auditorium_id: int) -> Optional[Auditorium]:
    """Получить аудиторию по ID"""
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            "SELECT * FROM auditoriums WHERE id = ?", (auditorium_id,)
        ) as cursor:
            row = await cursor.fetchone()
            if row:
                return _row_to_auditorium(row)
            return None


async def delete_auditorium(auditorium_id: int) -> bool:
    """Удалить аудиторию"""
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("DELETE FROM auditoriums WHERE id = ?", (auditorium_id,))
        await db.commit()
        return True


async def get_free_auditoriums(booking_date: date, time_slot: int) -> list[Auditorium]:
    """Получить свободные аудитории на указанную дату и время"""
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("""
            SELECT a.* FROM auditoriums a
            WHERE a.id NOT IN (
                SELECT b.auditorium_id FROM bookings b
                WHERE b.booking_date = ? AND b.time_slot = ? 
                AND b.status IN ('pending', 'approved')
            )
            ORDER BY a.building, a.name
        """, (booking_date.isoformat(), time_slot)) as cursor:
            rows = await cursor.fetchall()
            return [_row_to_auditorium(row) for row in rows]


# ================== ADMIN OPERATIONS ==================

async def add_auditorium_admin(user_id: int, auditorium_id: int, username: str = "", full_name: str = "") -> bool:
    """Добавить администратора аудитории"""
    async with aiosqlite.connect(DB_PATH) as db:
        try:
            await db.execute(
                "INSERT INTO auditorium_admins (user_id, auditorium_id, username, full_name) VALUES (?, ?, ?, ?)",
                (user_id, auditorium_id, username, full_name)
            )
            await db.commit()
            return True
        except aiosqlite.IntegrityError:
            return False


async def remove_auditorium_admin(user_id: int, auditorium_id: int) -> bool:
    """Удалить администратора аудитории"""
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "DELETE FROM auditorium_admins WHERE user_id = ? AND auditorium_id = ?",
            (user_id, auditorium_id)
        )
        await db.commit()
        return True


async def get_auditorium_admins(auditorium_id: int) -> list[AuditoriumAdmin]:
    """Получить администраторов аудитории"""
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            "SELECT * FROM auditorium_admins WHERE auditorium_id = ?",
            (auditorium_id,)
        ) as cursor:
            rows = await cursor.fetchall()
            return [AuditoriumAdmin(
                id=row['id'],
                user_id=row['user_id'],
                auditorium_id=row['auditorium_id'],
                username=row['username'],
                full_name=row['full_name']
            ) for row in rows]


async def get_admin_auditoriums(user_id: int) -> list[Auditorium]:
    """Получить аудитории, где пользователь является админом"""
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("""
            SELECT a.* FROM auditoriums a
            JOIN auditorium_admins aa ON a.id = aa.auditorium_id
            WHERE aa.user_id = ?
            ORDER BY a.building, a.name
        """, (user_id,)) as cursor:
            rows = await cursor.fetchall()
            return [_row_to_auditorium(row) for row in rows]


async def is_auditorium_admin(user_id: int, auditorium_id: int) -> bool:
    """Проверить, является ли пользователь админом аудитории"""
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            "SELECT 1 FROM auditorium_admins WHERE user_id = ? AND auditorium_id = ?",
            (user_id, auditorium_id)
        ) as cursor:
            return await cursor.fetchone() is not None


# ================== BOOKING OPERATIONS ==================

async def create_booking(
    auditorium_id: int,
    user_id: int,
    username: str,
    full_name: str,
    booking_date: date,
    time_slot: int,
    comment: str = ""
) -> int:
    """Создать бронирование"""
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute("""
            INSERT INTO bookings (auditorium_id, user_id, username, full_name, booking_date, time_slot, comment)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (auditorium_id, user_id, username, full_name, booking_date.isoformat(), time_slot, comment))
        await db.commit()
        return cursor.lastrowid


async def get_booking(booking_id: int) -> Optional[Booking]:
    """Получить бронирование по ID"""
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM bookings WHERE id = ?", (booking_id,)) as cursor:
            row = await cursor.fetchone()
            if row:
                return Booking(
                    id=row['id'],
                    auditorium_id=row['auditorium_id'],
                    user_id=row['user_id'],
                    username=row['username'],
                    full_name=row['full_name'],
                    booking_date=date.fromisoformat(row['booking_date']),
                    time_slot=row['time_slot'],
                    status=BookingStatus(row['status']),
                    created_at=datetime.fromisoformat(row['created_at']) if row['created_at'] else datetime.now(),
                    comment=row['comment'],
                    confirmed=bool(row['confirmed']) if 'confirmed' in row.keys() else False
                )
            return None


async def update_booking_status(booking_id: int, status: BookingStatus) -> bool:
    """Обновить статус бронирования"""
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "UPDATE bookings SET status = ? WHERE id = ?",
            (status.value, booking_id)
        )
        await db.commit()
        return True


async def delete_booking(booking_id: int) -> bool:
    """Удалить бронирование"""
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("DELETE FROM bookings WHERE id = ?", (booking_id,))
        await db.commit()
        return True


async def cancel_booking(booking_id: int) -> bool:
    """Отменить бронирование (пользователем)"""
    return await update_booking_status(booking_id, BookingStatus.CANCELLED)


async def create_recurring_bookings(
    auditorium_id: int,
    user_id: int,
    username: str,
    full_name: str,
    start_date: date,
    time_slot: int,
    weeks: int,
    comment: str = ""
) -> list[int]:
    """Создать регулярные бронирования на несколько недель"""
    booking_ids = []
    async with aiosqlite.connect(DB_PATH) as db:
        for i in range(weeks):
            booking_date = start_date + timedelta(weeks=i)
            
            # Проверяем, не занят ли слот
            async with db.execute("""
                SELECT 1 FROM bookings 
                WHERE auditorium_id = ? AND booking_date = ? AND time_slot = ?
                AND status IN ('pending', 'approved')
            """, (auditorium_id, booking_date.isoformat(), time_slot)) as cursor:
                if await cursor.fetchone():
                    continue  # Пропускаем занятый слот
            
            cursor = await db.execute("""
                INSERT INTO bookings (auditorium_id, user_id, username, full_name, booking_date, time_slot, comment)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (auditorium_id, user_id, username, full_name, booking_date.isoformat(), time_slot, comment))
            booking_ids.append(cursor.lastrowid)
        
        await db.commit()
    return booking_ids


async def get_bookings_for_date(auditorium_id: int, booking_date: date) -> list[Booking]:
    """Получить все бронирования на дату для аудитории"""
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("""
            SELECT * FROM bookings 
            WHERE auditorium_id = ? AND booking_date = ? AND status IN ('pending', 'approved')
            ORDER BY time_slot
        """, (auditorium_id, booking_date.isoformat())) as cursor:
            rows = await cursor.fetchall()
            return [Booking(
                id=row['id'],
                auditorium_id=row['auditorium_id'],
                user_id=row['user_id'],
                username=row['username'],
                full_name=row['full_name'],
                booking_date=date.fromisoformat(row['booking_date']),
                time_slot=row['time_slot'],
                status=BookingStatus(row['status']),
                created_at=datetime.fromisoformat(row['created_at']) if row['created_at'] else datetime.now(),
                comment=row['comment'],
                confirmed=bool(row['confirmed']) if 'confirmed' in row.keys() else False
            ) for row in rows]


async def get_occupied_slots(auditorium_id: int, booking_date: date) -> list[int]:
    """Получить занятые слоты на дату"""
    bookings = await get_bookings_for_date(auditorium_id, booking_date)
    return [b.time_slot for b in bookings]


async def get_auditorium_bookings(auditorium_id: int, status: Optional[BookingStatus] = None, limit: int = 50) -> list[Booking]:
    """Получить бронирования аудитории"""
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        
        if status:
            query = """
                SELECT * FROM bookings 
                WHERE auditorium_id = ? AND status = ?
                ORDER BY booking_date DESC, time_slot
                LIMIT ?
            """
            params = (auditorium_id, status.value, limit)
        else:
            query = """
                SELECT * FROM bookings 
                WHERE auditorium_id = ?
                ORDER BY booking_date DESC, time_slot
                LIMIT ?
            """
            params = (auditorium_id, limit)
            
        async with db.execute(query, params) as cursor:
            rows = await cursor.fetchall()
            return [Booking(
                id=row['id'],
                auditorium_id=row['auditorium_id'],
                user_id=row['user_id'],
                username=row['username'],
                full_name=row['full_name'],
                booking_date=date.fromisoformat(row['booking_date']),
                time_slot=row['time_slot'],
                status=BookingStatus(row['status']),
                created_at=datetime.fromisoformat(row['created_at']) if row['created_at'] else datetime.now(),
                comment=row['comment'],
                confirmed=bool(row['confirmed']) if 'confirmed' in row.keys() else False
            ) for row in rows]


async def get_pending_bookings(auditorium_id: int) -> list[Booking]:
    """Получить ожидающие подтверждения бронирования"""
    return await get_auditorium_bookings(auditorium_id, BookingStatus.PENDING)


async def get_user_bookings(user_id: int, limit: int = 20, active_only: bool = False) -> list[tuple[Booking, Auditorium]]:
    """Получить бронирования пользователя с информацией об аудитории"""
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        
        if active_only:
            query = """
                SELECT b.*, a.name as auditorium_name, a.description as auditorium_description,
                       a.capacity, a.equipment, a.building
                FROM bookings b
                JOIN auditoriums a ON b.auditorium_id = a.id
                WHERE b.user_id = ? AND b.status IN ('pending', 'approved')
                AND b.booking_date >= date('now')
                ORDER BY b.booking_date, b.time_slot
                LIMIT ?
            """
        else:
            query = """
                SELECT b.*, a.name as auditorium_name, a.description as auditorium_description,
                       a.capacity, a.equipment, a.building
                FROM bookings b
                JOIN auditoriums a ON b.auditorium_id = a.id
                WHERE b.user_id = ?
                ORDER BY b.booking_date DESC, b.time_slot
                LIMIT ?
            """
        
        async with db.execute(query, (user_id, limit)) as cursor:
            rows = await cursor.fetchall()
            result = []
            for row in rows:
                booking = Booking(
                    id=row['id'],
                    auditorium_id=row['auditorium_id'],
                    user_id=row['user_id'],
                    username=row['username'],
                    full_name=row['full_name'],
                    booking_date=date.fromisoformat(row['booking_date']),
                    time_slot=row['time_slot'],
                    status=BookingStatus(row['status']),
                    created_at=datetime.fromisoformat(row['created_at']) if row['created_at'] else datetime.now(),
                    comment=row['comment'] or '',
                    confirmed=bool(row['confirmed']) if 'confirmed' in row.keys() else False
                )
                auditorium = Auditorium(
                    id=row['auditorium_id'],
                    name=row['auditorium_name'],
                    description=row['auditorium_description'] or '',
                    capacity=row['capacity'] if 'capacity' in row.keys() else 0,
                    equipment=row['equipment'] if 'equipment' in row.keys() else '',
                    building=row['building'] if 'building' in row.keys() else '',
                    created_at=datetime.now()
                )
                result.append((booking, auditorium))
            return result


async def get_all_bookings(limit: int = 100) -> list[tuple[Booking, Auditorium]]:
    """Получить все бронирования (для суперадмина)"""
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("""
            SELECT b.*, a.name as auditorium_name, a.description as auditorium_description
            FROM bookings b
            JOIN auditoriums a ON b.auditorium_id = a.id
            ORDER BY b.created_at DESC
            LIMIT ?
        """, (limit,)) as cursor:
            rows = await cursor.fetchall()
            result = []
            for row in rows:
                booking = Booking(
                    id=row['id'],
                    auditorium_id=row['auditorium_id'],
                    user_id=row['user_id'],
                    username=row['username'],
                    full_name=row['full_name'],
                    booking_date=date.fromisoformat(row['booking_date']),
                    time_slot=row['time_slot'],
                    status=BookingStatus(row['status']),
                    created_at=datetime.fromisoformat(row['created_at']) if row['created_at'] else datetime.now(),
                    comment=row['comment'],
                    confirmed=bool(row['confirmed']) if 'confirmed' in row.keys() else False
                )
                auditorium = Auditorium(
                    id=row['auditorium_id'],
                    name=row['auditorium_name'],
                    description=row['auditorium_description'],
                    created_at=datetime.now()
                )
                result.append((booking, auditorium))
            return result


# ================== ПОДТВЕРЖДЕНИЕ ПРИХОДА И АВТООТМЕНА ==================

async def confirm_arrival(booking_id: int) -> bool:
    """Подтвердить приход на бронирование"""
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "UPDATE bookings SET confirmed = 1 WHERE id = ?",
            (booking_id,)
        )
        await db.commit()
        return True


async def get_unconfirmed_bookings_to_expire() -> list[Booking]:
    """
    Получить бронирования, которые нужно отменить:
    - статус approved
    - не подтверждён приход
    - время пары уже началось (прошло 15 минут)
    """
    from config import TIME_SLOTS
    
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        
        today = date.today()
        now = datetime.now()
        current_time = now.strftime("%H:%M")
        
        # Получаем все подтверждённые админом, но не подтверждённые пользователем брони на сегодня
        async with db.execute("""
            SELECT * FROM bookings 
            WHERE status = 'approved' 
            AND confirmed = 0 
            AND booking_date = ?
        """, (today.isoformat(),)) as cursor:
            rows = await cursor.fetchall()
            
            result = []
            for row in rows:
                slot = row['time_slot']
                if slot in TIME_SLOTS:
                    slot_start = TIME_SLOTS[slot][0]  # Время начала пары
                    # Добавляем 15 минут на подтверждение
                    start_hour, start_min = map(int, slot_start.split(':'))
                    grace_time = f"{start_hour:02d}:{start_min + 15:02d}"
                    
                    if current_time > grace_time:
                        result.append(Booking(
                            id=row['id'],
                            auditorium_id=row['auditorium_id'],
                            user_id=row['user_id'],
                            username=row['username'],
                            full_name=row['full_name'],
                            booking_date=date.fromisoformat(row['booking_date']),
                            time_slot=row['time_slot'],
                            status=BookingStatus(row['status']),
                            created_at=datetime.fromisoformat(row['created_at']) if row['created_at'] else datetime.now(),
                            comment=row['comment'] or '',
                            confirmed=False
                        ))
            return result


async def expire_booking(booking_id: int) -> bool:
    """Отметить бронирование как истёкшее"""
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "UPDATE bookings SET status = ? WHERE id = ?",
            (BookingStatus.EXPIRED.value, booking_id)
        )
        await db.commit()
        return True


async def get_bookings_needing_confirmation(user_id: int) -> list[tuple[Booking, Auditorium]]:
    """
    Получить бронирования пользователя, которые требуют подтверждения прихода:
    - статус approved
    - не подтверждён приход  
    - дата = сегодня
    - время пары ещё не прошло (или идёт сейчас)
    """
    from config import TIME_SLOTS
    
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        
        today = date.today()
        now = datetime.now()
        current_time = now.strftime("%H:%M")
        
        async with db.execute("""
            SELECT b.*, a.name as auditorium_name, a.description as auditorium_description,
                   a.capacity, a.equipment, a.building
            FROM bookings b
            JOIN auditoriums a ON b.auditorium_id = a.id
            WHERE b.user_id = ? 
            AND b.status = 'approved' 
            AND b.confirmed = 0 
            AND b.booking_date = ?
        """, (user_id, today.isoformat())) as cursor:
            rows = await cursor.fetchall()
            
            result = []
            for row in rows:
                slot = row['time_slot']
                if slot in TIME_SLOTS:
                    slot_start = TIME_SLOTS[slot][0]
                    slot_end = TIME_SLOTS[slot][1]
                    
                    # Показываем если пара ещё не закончилась
                    if current_time <= slot_end:
                        booking = Booking(
                            id=row['id'],
                            auditorium_id=row['auditorium_id'],
                            user_id=row['user_id'],
                            username=row['username'],
                            full_name=row['full_name'],
                            booking_date=date.fromisoformat(row['booking_date']),
                            time_slot=row['time_slot'],
                            status=BookingStatus(row['status']),
                            created_at=datetime.fromisoformat(row['created_at']) if row['created_at'] else datetime.now(),
                            comment=row['comment'] or '',
                            confirmed=False
                        )
                        auditorium = Auditorium(
                            id=row['auditorium_id'],
                            name=row['auditorium_name'],
                            description=row['auditorium_description'] or '',
                            capacity=row['capacity'] if 'capacity' in row.keys() else 0,
                            equipment=row['equipment'] if 'equipment' in row.keys() else '',
                            building=row['building'] if 'building' in row.keys() else '',
                            created_at=datetime.now()
                        )
                        result.append((booking, auditorium))
            return result
