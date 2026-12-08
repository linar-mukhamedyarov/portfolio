"""
Бот записи для стоматологии — демо-продукт на aiogram 3.

Установка:
    pip install aiogram
Запуск (Windows PowerShell):
    $env:BOT_TOKEN="123456:AAAA..."; python bot.py

Что делает:
    /start -> выбор услуги -> выбор времени -> телефон -> запись в leads.csv
    Заявка также приходит администратору (если задан ADMIN_ID).

Переменные окружения:
    BOT_TOKEN  — токен от @BotFather (обязательно)
    ADMIN_ID   — Telegram ID администратора (необязательно)
"""

import asyncio
import csv
import os
import re
from datetime import datetime
from pathlib import Path

from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)

TOKEN = os.getenv("BOT_TOKEN", "")
ADMIN_ID = os.getenv("ADMIN_ID", "")
LEADS_FILE = Path(__file__).with_name("leads.csv")

SERVICES = {
    "pain": "Острая боль",
    "clean": "Профессиональная чистка",
    "consult": "Консультация",
    "implant": "Имплантация",
}

SLOTS = {
    "today_18": "сегодня в 18:00",
    "tomorrow_10": "завтра в 10:00",
    "tomorrow_15": "завтра в 15:00",
}


class Booking(StatesGroup):
    service = State()
    slot = State()
    phone = State()


def keyboard(rows):
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=text, callback_data=data) for text, data in row]
            for row in rows
        ]
    )


def save_lead(service: str, slot: str, phone: str, user) -> None:
    new_file = not LEADS_FILE.exists()
    with LEADS_FILE.open("a", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f, delimiter=";")
        if new_file:
            writer.writerow(["Дата", "Услуга", "Время", "Телефон", "ID", "Username"])
        writer.writerow([
            datetime.now().strftime("%d.%m.%Y %H:%M"),
            service,
            slot,
            phone,
            user.id,
            user.username or "",
        ])


dp = Dispatcher()


@dp.message(CommandStart())
async def start(message: Message, state: FSMContext):
    await state.clear()
    await message.answer(
        "Здравствуйте! Это бот стоматологии «Улыбка».\n"
        "Запишу на приём за 30 секунд. Что вас беспокоит?",
        reply_markup=keyboard([
            [("Острая боль", "svc:pain"), ("Проф. чистка", "svc:clean")],
            [("Консультация", "svc:consult"), ("Имплантация", "svc:implant")],
        ]),
    )


@dp.callback_query(F.data.startswith("svc:"))
async def choose_service(callback: CallbackQuery, state: FSMContext):
    key = callback.data.split(":", 1)[1]
    service = SERVICES.get(key, key)
    await state.update_data(service=service)
    await state.set_state(Booking.slot)
    await callback.message.answer(
        f"Понял: {service}. Когда удобно прийти?",
        reply_markup=keyboard([
            [("Сегодня 18:00", "slot:today_18"), ("Завтра 10:00", "slot:tomorrow_10")],
            [("Завтра 15:00", "slot:tomorrow_15")],
            [("Другое время", "slot:other")],
        ]),
    )
    await callback.answer()


@dp.callback_query(F.data.startswith("slot:"))
async def choose_slot(callback: CallbackQuery, state: FSMContext):
    key = callback.data.split(":", 1)[1]
    slot = SLOTS.get(key, "другое время (администратор подберёт)")
    await state.update_data(slot=slot)
    await state.set_state(Booking.phone)
    await callback.message.answer(
        f"Отлично, {slot}. Оставьте номер телефона — администратор подтвердит запись."
    )
    await callback.answer()


@dp.message(Booking.phone)
async def get_phone(message: Message, state: FSMContext):
    digits = re.sub(r"\D", "", message.text or "")
    if len(digits) < 11:
        await message.answer("Похоже, в номере ошибка. Введите телефон в формате +7 999 123-45-67.")
        return

    data = await state.get_data()
    service, slot = data["service"], data["slot"]
    save_lead(service, slot, message.text, message.from_user)

    await message.answer(
        f"Готово! Записал вас: {service}, {slot}.\n\n"
        "Адрес: Челябинск, ул. Примерная, 1.\n"
        "Если планы изменятся — напишите за 2 часа.",
        reply_markup=keyboard([[("Записаться ещё раз", "svc:again")]]),
    )
    await state.clear()

    if ADMIN_ID:
        try:
            await message.bot.send_message(
                int(ADMIN_ID),
                f"Новая запись\nУслуга: {service}\nВремя: {slot}\n"
                f"Телефон: {message.text}\nКлиент: @{message.from_user.username or message.from_user.id}",
            )
        except Exception as error:  # админ мог не нажать /start
            print("Не удалось отправить уведомление админу:", error)


@dp.callback_query(F.data == "svc:again")
async def again(callback: CallbackQuery, state: FSMContext):
    await start(callback.message, state)
    await callback.answer()


async def main():
    if not TOKEN:
        raise SystemExit("Задайте BOT_TOKEN: $env:BOT_TOKEN=\"...\"; python bot.py")
    bot = Bot(token=TOKEN)
    print("Бот запущен. Остановить — Ctrl+C")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
