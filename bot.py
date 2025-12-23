"""
Telegram бот для бронирования аудиторий

Запуск:
1. Установите зависимости: pip install -r requirements.txt
2. Создайте файл .env с переменными:
   BOT_TOKEN=ваш_токен_бота
   SUPER_ADMIN_IDS=123456789,987654321
3. Запустите: python bot.py
"""
import asyncio
import logging
from dotenv import load_dotenv

from aiogram import Bot, Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage

from config import Config
import database as db
from handlers import user_router, admin_router, superadmin_router

# Настройка логирования
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


async def check_expired_bookings(bot: Bot):
    """Фоновая задача для проверки и отмены неподтверждённых бронирований"""
    while True:
        try:
            # Получаем брони, которые нужно отменить
            expired = await db.get_unconfirmed_bookings_to_expire()
            
            for booking in expired:
                # Отмечаем как истёкшую
                await db.expire_booking(booking.id)
                
                # Уведомляем пользователя
                try:
                    auditorium = await db.get_auditorium(booking.auditorium_id)
                    from config import get_time_slot_str
                    slot_str = get_time_slot_str(booking.time_slot)
                    
                    await bot.send_message(
                        booking.user_id,
                        f"⚠️ *Бронь автоматически отменена*\n\n"
                        f"🏫 Аудитория: {auditorium.name}\n"
                        f"🕐 Время: {slot_str}\n\n"
                        "Причина: не подтверждён приход в течение 15 минут.",
                        parse_mode="Markdown"
                    )
                    logger.info(f"Бронь {booking.id} отменена (не подтверждён приход)")
                except Exception as e:
                    logger.error(f"Ошибка уведомления об отмене брони {booking.id}: {e}")
            
        except Exception as e:
            logger.error(f"Ошибка проверки истекших бронирований: {e}")
        
        # Проверяем каждые 5 минут
        await asyncio.sleep(300)


async def main():
    """Главная функция запуска бота"""
    # Загружаем переменные окружения
    load_dotenv()
    
    # Загружаем конфигурацию
    try:
        config = Config.load()
    except ValueError as e:
        logger.error(f"Ошибка конфигурации: {e}")
        return
    
    # Инициализируем базу данных
    await db.init_db()
    logger.info("База данных инициализирована")
    
    # Создаем бота и диспетчер
    bot = Bot(token=config.BOT_TOKEN)
    storage = MemoryStorage()
    dp = Dispatcher(storage=storage)
    
    # Регистрируем роутеры
    dp.include_router(superadmin_router)  # Суперадмин должен быть первым
    dp.include_router(admin_router)
    dp.include_router(user_router)
    
    # Передаем конфиг в middleware
    dp["config"] = config
    
    logger.info("Бот запущен!")
    
    if config.SUPER_ADMIN_IDS:
        logger.info(f"Суперадмины: {config.SUPER_ADMIN_IDS}")
    else:
        logger.warning("Внимание! Не указаны SUPER_ADMIN_IDS в переменных окружения!")
    
    # Запускаем фоновую задачу проверки истекших бронирований
    asyncio.create_task(check_expired_bookings(bot))
    logger.info("Запущена фоновая проверка неподтверждённых бронирований")
    
    # Запускаем polling
    try:
        await dp.start_polling(bot, config=config)
    except asyncio.CancelledError:
        pass
    finally:
        await bot.session.close()
        logger.info("Бот остановлен")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
