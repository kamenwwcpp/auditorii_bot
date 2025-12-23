# Handlers package
from handlers.user import router as user_router
from handlers.admin import router as admin_router
from handlers.superadmin import router as superadmin_router

__all__ = ['user_router', 'admin_router', 'superadmin_router']
