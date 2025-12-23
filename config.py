import os
from dataclasses import dataclass
from typing import Optional


# Временные слоты (пары) - вынесены для удобного импорта
TIME_SLOTS = {
    1: ("08:30", "10:05"),
    2: ("10:15", "11:50"),
    3: ("12:00", "13:35"),
    4: ("13:50", "15:25"),
    5: ("15:35", "17:10"),
    6: ("17:20", "18:55"),
    7: ("19:05", "20:40"),
}


@dataclass
class Config:
    """Конфигурация бота"""
    BOT_TOKEN: str
    SUPER_ADMIN_IDS: list[int]  # ID суперадминов бота
    
    @classmethod
    def load(cls) -> "Config":
        """Загрузка конфигурации из переменных окружения"""
        token = os.getenv("BOT_TOKEN")
        if not token:
            raise ValueError("BOT_TOKEN не установлен в переменных окружения!")
        
        admin_ids_str = os.getenv("SUPER_ADMIN_IDS", "")
        admin_ids = [int(x.strip()) for x in admin_ids_str.split(",") if x.strip()]
        
        return cls(BOT_TOKEN=token, SUPER_ADMIN_IDS=admin_ids)


def get_time_slot_str(slot_num: int) -> str:
    """Получить строковое представление временного слота"""
    if slot_num in TIME_SLOTS:
        start, end = TIME_SLOTS[slot_num]
        return f"{slot_num} пара ({start}-{end})"
    return f"{slot_num} пара"
