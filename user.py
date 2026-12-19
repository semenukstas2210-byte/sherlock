from aiogram import Router, F
from aiogram.filters import CommandStart, Command
from aiogram.types import Message
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from database import add_user, get_user, consume_credit, log_search, redeem_promo
from services.public_search import search_public_username

router = Router()

class PromoState(StatesGroup):
    waiting_code = State()

def menu_text(credits):
    return (
        "<b>SHERLOCK | Главное меню</b>\n\n"
        f"🔎 Доступно запросов: <b>{credits}</b>\n\n"
        "Отправь один публичный username (например, <code>@example</code>), "
        "чтобы найти открытые страницы и упоминания.\n\n"
        "Команды:\n"
        "/promo — активировать промокод\n"
        "/ref — получить реферальную ссылку\n"
        "/me — посмотреть баланс"
    )

@router.message(CommandStart())
async def start(message: Message):
    ref = None
    parts = (message.text or "").split(maxsplit=1)
    if len(parts) > 1 and parts[1].startswith("ref_"):
        try:
            ref = int(parts[1][4:])
        except ValueError:
            pass
    await add_user(message.from_user.id, message.from_user.username, ref)
    user = await get_user(message.from_user.id)
    await message.answer(menu_text(user["credits"]))

@router.message(Command("me"))
async def me(message: Message):
    user = await get_user(message.from_user.id)
    if not user:
        await add_user(message.from_user.id, message.from_user.username)
        user = await get_user(message.from_user.id)
    await message.answer(menu_text(user["credits"]))

@router.message(Command("ref"))
async def referral(message: Message):
    me = await message.bot.get_me()
    link = f"https://t.me/{me.username}?start=ref_{message.from_user.id}"
    await message.answer("Твоя реферальная ссылка:\n" + link +
                         "\n\nЗа нового пользователя начисляется 1 запрос после его первого запуска бота.")

@router.message(Command("promo"))
async def promo_start(message: Message, state: FSMContext):
    await state.set_state(PromoState.waiting_code)
    await message.answer("Отправь промокод одним сообщением.")

@router.message(PromoState.waiting_code)
async def promo_apply(message: Message, state: FSMContext):
    result = await redeem_promo(message.from_user.id, (message.text or "").strip())
    await state.clear()
    if result == "invalid":
        await message.answer("Промокод недействителен или закончились активации.")
    elif result == "used":
        await message.answer("Ты уже активировал этот промокод.")
    else:
        user = await get_user(message.from_user.id)
        await message.answer(f"Готово! Начислено запросов: {result}.\nБаланс: {user['credits']}")

@router.message(F.text)
async def search(message: Message):
    text = (message.text or "").strip()
    if text.startswith("/"):
        return
    if text.startswith("+") or text.replace(" ", "").isdigit():
        await message.answer("Поиск владельца номера и закрытых регистраций не поддерживается. Можно искать только публичные упоминания без установления личности.")
        return
    username = text.split()[0]
    if not username.startswith("@"):
        await message.answer("Отправь username в формате @example.")
        return
    user = await get_user(message.from_user.id)
    if not user:
        await add_user(message.from_user.id, message.from_user.username)
        user = await get_user(message.from_user.id)
    if user["credits"] <= 0:
        await message.answer("Бесплатные запросы закончились. Позже здесь можно будет подключить оплату.")
        return
    await message.answer("Ищу публичные упоминания username…")
    try:
        results = await search_public_username(username)
    except Exception:
        await message.answer("Поиск сейчас недоступен. Запрос не списан, попробуй позже.")
        return
    if not await consume_credit(message.from_user.id):
        await message.answer("Не удалось списать запрос. Попробуй ещё раз.")
        return
    await log_search(message.from_user.id, username, len(results))
    if not results:
        body = "Публичных совпадений в доступной поисковой выдаче не найдено."
    else:
        chunks = []
        for i, (title, url, desc) in enumerate(results, 1):
            chunks.append(f"{i}. <b>{title}</b>\n{url}\n{desc}")
        body = "\n\n".join(chunks)
    current = await get_user(message.from_user.id)
    await message.answer(
        f"<b>Публичные упоминания: {username}</b>\n\n{body}\n\n"
        f"Осталось запросов: <b>{current['credits']}</b>\n"
        "<i>Совпадение username не подтверждает, что страницы принадлежат одному человеку.</i>",
        disable_web_page_preview=True
    )
