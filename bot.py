import telebot
from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton
from datetime import datetime, timedelta
import math
import calendar  # Добавили для работы с датами
from io import BytesIO
from PIL import Image, ImageDraw, ImageFont

from backend import (
    create_user, get_all_tables, check_table_availability, create_booking, get_user_bookings, delete_booking
)
from pg_driver import PostgresDriver

BOT_TOKEN = "8627127280:AAGjVSphXINaeqAFz6ac_nWsspkOQ0cS4Jo"
bot = telebot.TeleBot(BOT_TOKEN)

user_states = {}

def get_or_create_tg_user(message_or_call):
    user = message_or_call.from_user
    tg_id = str(user.id)
    name = user.full_name

    with PostgresDriver() as db:
        row = db.fetchone('SELECT id FROM "user" WHERE telegram_id = %s', (tg_id,))
        if row:
            return row[0]

    new_user = create_user(telegram_id=tg_id, full_name=name)
    return new_user['id'] if new_user else None


def create_calendar(year=None, month=None):
    now = datetime.now()
    if year is None: year = now.year
    if month is None: month = now.month

    markup = InlineKeyboardMarkup(row_width=7)

    month_names = ["Январь", "Февраль", "Март", "Апрель", "Май", "Июнь",
                   "Июль", "Август", "Сентябрь", "Октябрь", "Ноябрь", "Декабрь"]
    markup.add(InlineKeyboardButton(f"{month_names[month - 1]} {year}", callback_data="ignore"))

    week_days = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]
    row = [InlineKeyboardButton(day, callback_data="ignore") for day in week_days]
    markup.add(*row)

    month_calendar = calendar.monthcalendar(year, month)
    for week in month_calendar:
        row = []
        for day in week:
            if day == 0:
                row.append(InlineKeyboardButton(" ", callback_data="ignore"))
            else:
                if datetime(year, month, day).date() < now.date():
                    row.append(InlineKeyboardButton("❌", callback_data="ignore"))
                else:
                    date_str = f"{year}-{month:02d}-{day:02d}"
                    row.append(InlineKeyboardButton(str(day), callback_data=f"date_{date_str}"))
        markup.add(*row)

    # Кнопки навигации
    prev_m = month - 1 if month > 1 else 12
    prev_y = year if month > 1 else year - 1
    next_m = month + 1 if month < 12 else 1
    next_y = year if month < 12 else year + 1

    nav_row = []
    if datetime(year, month, 1).date() > now.replace(day=1).date():
        nav_row.append(InlineKeyboardButton("⬅️", callback_data=f"mgo_{prev_y}_{prev_m}"))
    else:
        nav_row.append(InlineKeyboardButton(" ", callback_data="ignore"))

    nav_row.append(InlineKeyboardButton("➡️", callback_data=f"mgo_{next_y}_{next_m}"))
    markup.add(*nav_row)

    return markup


@bot.message_handler(commands=['my_bookings'])
def show_my_bookings(message):
    tg_id = str(message.from_user.id)
    bookings = get_user_bookings(tg_id)

    if not bookings:
        bot.send_message(message.chat.id, "У вас пока нет активных бронирований. 🤷‍♂️")
        return

    markup = InlineKeyboardMarkup()
    response_text = "🗓 **Ваши текущие бронирования:**\n\n"

    for b in bookings:
        date_display = b['starts_at'].strftime('%d.%m в %H:%M')
        response_text += f"📍 Стол №{b['table_number']} — {date_display}\n"

        cancel_btn = InlineKeyboardButton(
            text=f"❌ Отменить стол №{b['table_number']}",
            callback_data=f"cancel_id_{b['id']}"
        )
        markup.add(cancel_btn)

    bot.send_message(message.chat.id, response_text, reply_markup=markup, parse_mode="Markdown")


@bot.message_handler(commands=['start'])
def send_welcome(message):
    get_or_create_tg_user(message)
    bot.reply_to(message, "Привет! Я бот для бронирования столиков. 🍽\nЧтобы забронировать стол, напиши /book")


@bot.message_handler(commands=['book'])
def start_booking(message):
    user_states[message.chat.id] = {}
    bot.send_message(message.chat.id, "📅 Выберите дату бронирования:", reply_markup=create_calendar())


@bot.callback_query_handler(func=lambda call: call.data.startswith('mgo_'))
def callback_calendar_nav(call):
    """Перелистывание месяцев"""
    _, year, month = call.data.split('_')
    bot.edit_message_reply_markup(call.message.chat.id, call.message.message_id,
                                  reply_markup=create_calendar(int(year), int(month)))


@bot.callback_query_handler(func=lambda call: call.data.startswith('date_'))
def callback_calendar_pick(call):
    date_str = call.data.split('_')[1]
    user_states[call.message.chat.id] = {'date': date_str}

    bot.delete_message(call.message.chat.id, call.message.message_id)
    msg = bot.send_message(
        call.message.chat.id,
        f"📅 Выбрана дата: {date_str}\n\n"
        "⏰ Введите **время начала** брони в формате ЧЧ:ММ (например, 18:00):",
        parse_mode="Markdown"
    )
    bot.register_next_step_handler(msg, process_start_time_step)


def process_start_time_step(message):
    chat_id = message.chat.id
    try:
        time_text = message.text.strip()
        date_str = user_states[chat_id]['date']

        starts_at = datetime.strptime(f"{date_str} {time_text}", "%Y-%m-%d %H:%M")

        if starts_at < datetime.now():
            msg = bot.reply_to(message, "❌ Нельзя забронировать время в прошлом. Введите время корректно (ЧЧ:ММ):")
            bot.register_next_step_handler(msg, process_start_time_step)
            return

        user_states[chat_id]['starts_at'] = starts_at

        msg = bot.send_message(
            chat_id,
            f"✅ Начало: {time_text}\n"
            "⏰ Теперь введите **время окончания** брони (ЧЧ:ММ):",
            parse_mode="Markdown"
        )
        bot.register_next_step_handler(msg, process_end_time_step)

    except ValueError:
        msg = bot.reply_to(message, "❌ Неверный формат. Введите время как ЧЧ:ММ (например, 19:30):")
        bot.register_next_step_handler(msg, process_start_time_step)


def process_end_time_step(message):
    chat_id = message.chat.id
    try:
        time_text = message.text.strip()
        date_str = user_states[chat_id]['date']
        starts_at = user_states[chat_id]['starts_at']

        ends_at = datetime.strptime(f"{date_str} {time_text}", "%Y-%m-%d %H:%M")

        if ends_at <= starts_at:
            msg = bot.reply_to(message,
                               f"❌ Время окончания должно быть позже {starts_at.strftime('%H:%M')}. Попробуйте еще раз:")
            bot.register_next_step_handler(msg, process_end_time_step)
            return

        user_states[chat_id]['ends_at'] = ends_at

        bot.send_message(chat_id, "⏳ Проверяю свободные столы и генерирую схему...")

        image_bio, available_tables = generate_tables_image(starts_at, ends_at)

        if not available_tables:
            bot.send_photo(chat_id, image_bio, caption="К сожалению, на этот промежуток времени все столики заняты 😔")
            return

        markup = InlineKeyboardMarkup()
        row = []
        for t in available_tables:
            btn = InlineKeyboardButton(text=f"Стол №{t['number']} ({t['capacity']} мест)",
                                       callback_data=f"book_table_{t['id']}")
            row.append(btn)
            if len(row) == 2:
                markup.add(*row)
                row = []
        if row: markup.add(*row)

        caption = (
            f"🗺 **Схема зала**\n"
            f"📅 Дата: {starts_at.strftime('%d.%m.%Y')}\n"
            f"⏰ Период: {starts_at.strftime('%H:%M')} — {ends_at.strftime('%H:%M')}\n\n"
            "Выберите свободный стол:"
        )
        bot.send_photo(chat_id, image_bio, caption=caption, reply_markup=markup, parse_mode="Markdown")

    except ValueError:
        msg = bot.reply_to(message, "❌ Неверный формат. Введите время как ЧЧ:ММ (например, 22:00):")
        bot.register_next_step_handler(msg, process_end_time_step)


@bot.callback_query_handler(func=lambda call: call.data.startswith('book_table_'))
def handle_table_booking(call):
    chat_id = call.message.chat.id

    bot.answer_callback_query(call.id)

    if chat_id not in user_states or 'starts_at' not in user_states[chat_id]:
        bot.send_message(chat_id, "❌ Сессия истекла. Пожалуйста, начните сначала: /book")
        return

    try:
        table_id = int(call.data.split('_')[2])
        starts_at = user_states[chat_id]['starts_at']
        ends_at = user_states[chat_id]['ends_at']

        tg_user_id = str(call.from_user.id)
        tg_name = call.from_user.full_name

        with PostgresDriver() as db:
            row = db.fetchone('SELECT id FROM "user" WHERE phone = %s', (tg_user_id,))
            if row:
                db_user_id = row[0]
            else:
                new_user = create_user(telegram_id=tg_user_id, full_name=tg_name)
                db_user_id = new_user['id'] if new_user else None

        if not db_user_id:
            bot.send_message(chat_id, "❌ Ошибка при регистрации пользователя в базе.")
            return

        result = create_booking(
            user_id=db_user_id,
            table_id=table_id,
            starts_at=starts_at,
            ends_at=ends_at
        )

        if result:
            bot.edit_message_caption(
                chat_id=chat_id,
                message_id=call.message.message_id,
                caption=f"✅ **Столик забронирован!**\n\n📅 Дата: {starts_at.strftime('%d.%m.%Y')}\n⏰ Время: {starts_at.strftime('%H:%M')}\n📍 Стол №{table_id}\n\nЖдем вас в нашем заведении!",
                parse_mode="Markdown"
            )
            user_states.pop(chat_id, None)
        else:
            bot.send_message(chat_id, "❌ Не удалось забронировать. Возможно, стол уже заняли.")

    except Exception as e:
        print(f"Ошибка при бронировании: {e}")
        bot.send_message(chat_id, "⚠️ Произошла ошибка при обработке бронирования.")


@bot.callback_query_handler(func=lambda call: call.data.startswith('cancel_id_'))
def handle_cancel_booking(call):
    chat_id = call.message.chat.id
    booking_id = int(call.data.split('_')[2])

    if delete_booking(booking_id):
        bot.answer_callback_query(call.id, "Бронирование отменено ✅")

        bot.edit_message_text(
            chat_id=chat_id,
            message_id=call.message.message_id,
            text="✅ Бронирование успешно удалено. Ждем вас в другой раз!"
        )
    else:
        bot.answer_callback_query(call.id, "Ошибка при отмене. Попробуйте позже.", show_alert=True)

def generate_tables_image(starts_at: datetime, ends_at: datetime):

    tables = get_all_tables()
    cols = 3
    rows = math.ceil(len(tables) / cols)
    img_w = 600
    img_h = max(300, rows * 200 + 50)
    img = Image.new('RGB', (img_w, img_h), color=(255, 255, 255))
    draw = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype("arial.ttf", 24)
    except IOError:
        font = ImageFont.load_default()

    available_tables = []

    for i, t in enumerate(tables):
        col = i % cols
        row = i // cols

        cx = 100 + col * 200

        cy = 100 + row * 200

        r = 40  # Радиус стола

        is_free = check_table_availability(t['id'], starts_at, ends_at)

        capacity = t['capacity']

        for j in range(capacity):

            angle = 2 * math.pi * j / capacity

            chair_x = cx + (r + 20) * math.cos(angle)

            chair_y = cy + (r + 20) * math.sin(angle)

            chair_r = 12

            draw.ellipse(

                [chair_x - chair_r, chair_y - chair_r, chair_x + chair_r, chair_y + chair_r],

                fill=(200, 200, 200), outline=(100, 100, 100)

            )


        draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(240, 240, 240), outline=(50, 50, 50))

        if not is_free:
            draw.line([cx - r + 10, cy - r + 10, cx + r - 10, cy + r - 10], fill=(255, 0, 0), width=6)
            draw.line([cx + r - 10, cy - r + 10, cx - r + 10, cy + r - 10], fill=(255, 0, 0), width=6)

        else:

            available_tables.append(t)
            text = str(t['number'])
            text_bbox = draw.textbbox((0, 0), text, font=font)
            text_w = text_bbox[2] - text_bbox[0]
            text_h = text_bbox[3] - text_bbox[1]
            draw.text((cx - text_w / 2, cy - text_h / 2 - 5), text, fill=(0, 0, 0), font=font)


    bio = BytesIO()
    img.save(bio, 'PNG')
    bio.seek(0)

    return bio, available_tables

def process_time_step(message):
    try:
        hour = int(message.text.strip())
        if not (0 <= hour <= 23):
            raise ValueError

        chat_id = message.chat.id
        date_str = user_states[chat_id]['date']

        starts_at = datetime.strptime(f"{date_str} {hour}:00", "%Y-%m-%d %H:%M")

        if starts_at < datetime.now():
            bot.send_message(chat_id, "❌ Нельзя забронировать время в прошлом. Попробуй еще раз через /book")
            return

        ends_at = starts_at + timedelta(hours=3)
        user_states[chat_id]['starts_at'] = starts_at
        user_states[chat_id]['ends_at'] = ends_at

        bot.send_message(chat_id, "⏳ Генерирую схему зала...")
        image_bio, available_tables = generate_tables_image(starts_at, ends_at)

        if not available_tables:
            bot.send_photo(chat_id, image_bio, caption="К сожалению, на это время все столики заняты 😔")
            return

        markup = InlineKeyboardMarkup()
        row = []
        for t in available_tables:
            btn = InlineKeyboardButton(text=f"Стол №{t['number']} ({t['capacity']} мест)",
                                       callback_data=f"book_table_{t['id']}")
            row.append(btn)
            if len(row) == 2:
                markup.add(*row)
                row = []
        if row: markup.add(*row)

        bot.send_photo(chat_id, image_bio,
                       caption=f"🗺 Схема на {starts_at.strftime('%d.%m %H:%M')}\nКрестиком отмечены занятые. Выбери свободный стол:",
                       reply_markup=markup)

    except ValueError:
        bot.send_message(message.chat.id, "❌ Неверное время. Введи число от 0 до 23.")
        bot.register_next_step_handler(message, process_time_step)

if __name__ == "__main__":
    print("🤖 Бот с календарем запущен...")
    bot.infinity_polling()
