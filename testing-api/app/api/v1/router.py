from fastapi import APIRouter

from app.api.v1 import auth, bot, employees, sessions, tests

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(bot.router)
api_router.include_router(sessions.router)
api_router.include_router(tests.router)
api_router.include_router(employees.router)
