from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message
from config import ADMIN_ID
from database import create_promo, stats

router = Router()

def is_admin(message):
    return message.from_user and message.from_user.id == ADMIN_ID

@router.message(Command("admin"))
async def admin(message: Message):
    if not is_admin(message):
        return
    await message.answer(
        "<b>SHERLOCK | Админ-панель</b>\n\n"
        "/stats — статистика\n"
        "/newpromo КОД ЗАПРОСЫ ЛИМИТ — создать промокод\n\n"
        "Пример: <code>/newpromo START10 10 100</code>"
    )

@router.message(Command("stats"))
async def admin_stats(message: Message):
    if not is_admin(message):
        return
    users, searches, referrals = await stats()
    await message.answer(f"Пользователей: {users}\nПоисков: {searches}\nРефералов: {referrals}")

@router.message(Command("newpromo"))
async def new_promo(message: Message):
    if not is_admin(message):
        return
    parts = (message.text or "").split()
    if len(parts) != 4:
        await message.answer("Формат: /newpromo КОД КОЛИЧЕСТВО_ЗАПРОСОВ ЛИМИТ")
        return
    try:
        credits, limit = int(parts[2]), int(parts[3])
        if credits < 1 or limit < 1:
            raise ValueError
        await create_promo(parts[1], credits, limit)
    except ValueError:
        await message.answer("Количество запросов и лимит должны быть положительными числами.")
        return
    await message.answer(f"Промокод <code>{parts[1].upper()}</code> создан: +{credits} запросов, активаций: {limit}.")
