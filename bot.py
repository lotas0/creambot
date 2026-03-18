import telebot
from telebot import types
import datetime
import threading
import time
import sqlite3
from datetime import datetime, date, timedelta
import os

# ТВОИ ДАННЫЕ:
TOKEN = '8559379293:AAFQ_DHC-NRU6W2kLQXqSjWTcdYjLoowsl8'  # Твой токен
CHAT_ID = 1050084715  # Твой ID

bot = telebot.TeleBot(TOKEN)

# ========== РАБОТА С БАЗОЙ ДАННЫХ ==========

def init_database():
    """Создаёт базу данных при первом запуске"""
    conn = sqlite3.connect('cream_bot.db')
    cursor = conn.cursor()
    
    # Создаём таблицу для записей о креме
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS cream_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            date TEXT NOT NULL,
            morning INTEGER DEFAULT 0,
            evening INTEGER DEFAULT 0,
            UNIQUE(date)
        )
    ''')
    
    # Создаём таблицу для настроек
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS settings (
            key TEXT PRIMARY KEY,
            value TEXT
        )
    ''')
    
    # Записываем дату первого запуска, если ещё нет
    cursor.execute("SELECT value FROM settings WHERE key = 'first_run'")
    if not cursor.fetchone():
        today = date.today().isoformat()
        cursor.execute("INSERT INTO settings (key, value) VALUES (?, ?)", 
                      ('first_run', today))
    
    conn.commit()
    conn.close()
    print("✅ База данных инициализирована")

def get_today_record():
    """Получает запись за сегодня или создаёт новую"""
    conn = sqlite3.connect('cream_bot.db')
    cursor = conn.cursor()
    
    today = date.today().isoformat()
    
    # Пытаемся найти запись за сегодня
    cursor.execute("SELECT morning, evening FROM cream_log WHERE date = ?", (today,))
    record = cursor.fetchone()
    
    if record:
        morning, evening = record
    else:
        # Создаём новую запись
        cursor.execute("INSERT INTO cream_log (date, morning, evening) VALUES (?, 0, 0)", (today,))
        conn.commit()
        morning, evening = 0, 0
    
    conn.close()
    return morning, evening

def mark_morning():
    """Отмечает утреннее нанесение"""
    conn = sqlite3.connect('cream_bot.db')
    cursor = conn.cursor()
    
    today = date.today().isoformat()
    
    cursor.execute('''
        INSERT INTO cream_log (date, morning, evening) 
        VALUES (?, 1, 0)
        ON CONFLICT(date) DO UPDATE SET morning = 1
    ''', (today,))
    
    conn.commit()
    conn.close()

def mark_evening():
    """Отмечает вечернее нанесение"""
    conn = sqlite3.connect('cream_bot.db')
    cursor = conn.cursor()
    
    today = date.today().isoformat()
    
    cursor.execute('''
        INSERT INTO cream_log (date, morning, evening) 
        VALUES (?, 0, 1)
        ON CONFLICT(date) DO UPDATE SET evening = 1
    ''', (today,))
    
    conn.commit()
    conn.close()

def get_stats():
    """Получает статистику за всё время"""
    conn = sqlite3.connect('cream_bot.db')
    cursor = conn.cursor()
    
    # Общая статистика
    cursor.execute('''
        SELECT 
            COUNT(DISTINCT date) as days,
            SUM(morning) as total_morning,
            SUM(evening) as total_evening
        FROM cream_log
    ''')
    
    days, total_morning, total_evening = cursor.fetchone()
    days = days or 0
    total_morning = total_morning or 0
    total_evening = total_evening or 0
    
    # Статистика за последние 7 дней
    week_ago = (date.today() - timedelta(days=7)).isoformat()
    cursor.execute('''
        SELECT 
            SUM(morning) as week_morning,
            SUM(evening) as week_evening
        FROM cream_log 
        WHERE date >= ?
    ''', (week_ago,))
    
    week_morning, week_evening = cursor.fetchone()
    week_morning = week_morning or 0
    week_evening = week_evening or 0
    
    conn.close()
    
    return {
        'days': days,
        'total_morning': total_morning,
        'total_evening': total_evening,
        'week_morning': week_morning,
        'week_evening': week_evening
    }

def get_calendar(year=None, month=None):
    """Получает календарь с отметками за месяц"""
    if year is None or month is None:
        today = date.today()
        year = today.year
        month = today.month
    
    conn = sqlite3.connect('cream_bot.db')
    cursor = conn.cursor()
    
    # Получаем все записи за указанный месяц
    start_date = f"{year}-{month:02d}-01"
    if month == 12:
        end_date = f"{year+1}-01-01"
    else:
        end_date = f"{year}-{month+1:02d}-01"
    
    cursor.execute('''
        SELECT date, morning, evening 
        FROM cream_log 
        WHERE date >= ? AND date < ?
    ''', (start_date, end_date))
    
    records = cursor.fetchall()
    conn.close()
    
    # Преобразуем в словарь для удобства
    calendar = {}
    for date_str, morning, evening in records:
        calendar[date_str] = {'morning': morning, 'evening': evening}
    
    return calendar, year, month

def format_calendar(calendar_data, year, month):
    """Упрощённый вариант календаря-таблицы"""
    import calendar as cal
    
    months = ['Январь', 'Февраль', 'Март', 'Апрель', 'Май', 'Июнь',
              'Июль', 'Август', 'Сентябрь', 'Октябрь', 'Ноябрь', 'Декабрь']
    
    header = f"📅 **{months[month-1]} {year}**\n\n"
    
    # Заголовки дней недели
    days = " Пн          Вт          Ср          Чт          Пт          Сб          Вс \n"
    
    # Разделитель
    separator = "───────────────────────────────────────────\n"
    
    cal_matrix = cal.monthcalendar(year, month)
    
    lines = []
    for week in cal_matrix:
        week_cells = []
        for day in week:
            if day == 0:
                week_cells.append("   ")
            else:
                date_str = f"{year}-{month:02d}-{day:02d}"
                
                if date_str in calendar_data:
                    m = calendar_data[date_str]['morning']
                    e = calendar_data[date_str]['evening']
                    
                    if m and e:
                        mark = "🟢"
                    elif m:
                        mark = "🟡"
                    elif e:
                        mark = "🔵"
                    else:
                        mark = "⚪"
                else:
                    mark = "⚪"
                
                # Двузначные числа выравниваем
                if day < 10:
                    week_cells.append(f"{mark}{day} ")
                else:
                    week_cells.append(f"{mark}{day}")
        
        # Собираем строку с пробелами
        lines.append(" " + "  ".join(week_cells) + " ")
    
    calendar_text = header + days + separator + "\n".join(lines) + "\n" + separator
    
    legend = (
        "\n**Легенда:**\n"
        "🟢 - утро и вечер\n"
        "🟡 - только утро\n"
        "🔵 - только вечер\n"
        "⚪ - без крема"
    )
    
    return calendar_text + legend

# ========== КНОПКИ ==========

def get_main_keyboard():
    keyboard = types.InlineKeyboardMarkup(row_width=2)
    
    btn1 = types.InlineKeyboardButton("🌅 Нанесла утром", callback_data="done_am")
    btn2 = types.InlineKeyboardButton("🌃 Нанесла вечером", callback_data="done_pm")
    btn3 = types.InlineKeyboardButton("📊 Статистика", callback_data="stats")
    btn4 = types.InlineKeyboardButton("📅 Календарь", callback_data="calendar")
    btn5 = types.InlineKeyboardButton("❓ Помощь", callback_data="help")
    
    keyboard.add(btn1, btn2)
    keyboard.add(btn3, btn4)
    keyboard.add(btn5)
    
    return keyboard

# ========== КОМАНДЫ ==========

@bot.message_handler(commands=['start'])
def send_welcome(message):
    if message.chat.id != CHAT_ID:
        bot.reply_to(message, "Этот бот только для хозяйки 😊")
        return
    
    init_database()
    
    morning, evening = get_today_record()
    stats = get_stats()
    
    welcome_text = (
        "👋 Привет! Я бот для ухода за кожей!\n\n"
        f"📊 Статистика с {stats['days']} дней:\n"
        f"🌅 Утренних нанесений: {stats['total_morning']}\n"
        f"🌃 Вечерних нанесений: {stats['total_evening']}\n\n"
        f"Сегодня: {'✅' if morning else '❌'} утро, {'✅' if evening else '❌'} вечер\n\n"
        "Пользуйся кнопками ниже 👇"
    )
    
    bot.send_message(
        message.chat.id,
        welcome_text,
        reply_markup=get_main_keyboard()
    )

@bot.callback_query_handler(func=lambda call: True)
def handle_callback(call):
    if call.message.chat.id != CHAT_ID:
        bot.answer_callback_query(call.id, "Нельзя 😊")
        return
    
    if call.data == "done_am":
        mark_morning()
        bot.answer_callback_query(call.id, "✅ Утро отмечено!")
        
        morning, evening = get_today_record()
        stats = get_stats()
        
        bot.edit_message_text(
            f"✅ Утренний крем нанесён!\n\n"
            f"Сегодня: {'✅' if morning else '❌'} утро, {'✅' if evening else '❌'} вечер\n"
            f"Всего утренних: {stats['total_morning']}",
            call.message.chat.id,
            call.message.message_id,
            reply_markup=get_main_keyboard()
        )
    
    elif call.data == "done_pm":
        mark_evening()
        bot.answer_callback_query(call.id, "✅ Вечер отмечен!")
        
        morning, evening = get_today_record()
        stats = get_stats()
        
        bot.edit_message_text(
            f"✅ Вечерний крем нанесён!\n\n"
            f"Сегодня: {'✅' if morning else '❌'} утро, {'✅' if evening else '❌'} вечер\n"
            f"Всего вечерних: {stats['total_evening']}",
            call.message.chat.id,
            call.message.message_id,
            reply_markup=get_main_keyboard()
        )
    
    elif call.data == "stats":
        stats = get_stats()
        
        # Считаем процент выполнения
        total_possible = stats['days'] * 2  # утро + вечер каждый день
        total_done = stats['total_morning'] + stats['total_evening']
        percent = (total_done / total_possible * 100) if total_possible > 0 else 0
        
        # Статистика за неделю
        week_possible = 14  # 7 дней * 2
        week_done = stats['week_morning'] + stats['week_evening']
        week_percent = (week_done / week_possible * 100) if week_possible > 0 else 0
        
        stats_text = (
            f"📊 **Общая статистика**\n\n"
            f"Дней ведения: {stats['days']}\n"
            f"🌅 Утренних нанесений: {stats['total_morning']}\n"
            f"🌃 Вечерних нанесений: {stats['total_evening']}\n"
            f"Всего процедур: {total_done}\n"
            f"Процент выполнения: {percent:.1f}%\n\n"
            f"📈 **За последние 7 дней**\n"
            f"Утро: {stats['week_morning']}/7 ({stats['week_morning']*100//7}%)\n"
            f"Вечер: {stats['week_evening']}/7 ({stats['week_evening']*100//7}%)\n"
            f"Всего: {week_done}/14 ({week_percent:.1f}%)"
        )
        
        bot.answer_callback_query(call.id, "Статистика")
        bot.edit_message_text(
            stats_text,
            call.message.chat.id,
            call.message.message_id,
            reply_markup=get_main_keyboard(),
            parse_mode="Markdown"
        )
    
    elif call.data == "calendar":
        # Показываем текущий месяц
        calendar_data, year, month = get_calendar()
        calendar_text = format_calendar(calendar_data, year, month)
        
        # Создаём клавиатуру с навигацией
        nav_keyboard = types.InlineKeyboardMarkup(row_width=3)
        
        # Кнопки для переключения месяцев
        prev_month = types.InlineKeyboardButton("◀ Предыдущий", callback_data=f"cal_prev_{year}_{month}")
        next_month = types.InlineKeyboardButton("Следующий ▶", callback_data=f"cal_next_{year}_{month}")
        current = types.InlineKeyboardButton("📅 Текущий", callback_data="calendar")
        back = types.InlineKeyboardButton("◀ Назад в меню", callback_data="back_to_main")
        
        nav_keyboard.add(prev_month, current, next_month)
        nav_keyboard.add(back)
        
        bot.answer_callback_query(call.id, "📅 Календарь")
        bot.edit_message_text(
            calendar_text,
            call.message.chat.id,
            call.message.message_id,
            reply_markup=nav_keyboard,
            parse_mode="Markdown"
        )
    
    # Обработка навигации по месяцам
    elif call.data.startswith("cal_"):
        parts = call.data.split("_")
        action = parts[1]  # prev или next
        year = int(parts[2])
        month = int(parts[3])
        
        if action == "prev":
            if month == 1:
                month = 12
                year -= 1
            else:
                month -= 1
        elif action == "next":
            if month == 12:
                month = 1
                year += 1
            else:
                month += 1
        
        calendar_data, _, _ = get_calendar(year, month)
        calendar_text = format_calendar(calendar_data, year, month)
        
        # Та же навигация
        nav_keyboard = types.InlineKeyboardMarkup(row_width=3)
        prev_month = types.InlineKeyboardButton("◀ Предыдущий", callback_data=f"cal_prev_{year}_{month}")
        next_month = types.InlineKeyboardButton("Следующий ▶", callback_data=f"cal_next_{year}_{month}")
        current = types.InlineKeyboardButton("📅 Текущий", callback_data="calendar")
        back = types.InlineKeyboardButton("◀ Назад в меню", callback_data="back_to_main")
        
        nav_keyboard.add(prev_month, current, next_month)
        nav_keyboard.add(back)
        
        bot.edit_message_text(
            calendar_text,
            call.message.chat.id,
            call.message.message_id,
            reply_markup=nav_keyboard,
            parse_mode="Markdown"
        )
    
    # Кнопка "Назад" в главное меню
    elif call.data == "back_to_main":
        morning, evening = get_today_record()
        stats = get_stats()
        
        main_text = (
            f"📊 **Статистика**\n\n"
            f"Дней ведения: {stats['days']}\n"
            f"🌅 Утренних: {stats['total_morning']}\n"
            f"🌃 Вечерних: {stats['total_evening']}\n\n"
            f"Сегодня: {'✅' if morning else '❌'} утро, {'✅' if evening else '❌'} вечер"
        )
        
        bot.edit_message_text(
            main_text,
            call.message.chat.id,
            call.message.message_id,
            reply_markup=get_main_keyboard(),
            parse_mode="Markdown"
        ) 
   
    # Кнопка "Назад" в главное меню
    elif call.data == "back_to_main":
        morning, evening = get_today_record()
        stats = get_stats()
        
        main_text = (
            f"📊 Статистика с {stats['days']} дней:\n"
            f"🌅 Утренних: {stats['total_morning']}\n"
            f"🌃 Вечерних: {stats['total_evening']}\n\n"
            f"Сегодня: {'✅' if morning else '❌'} утро, {'✅' if evening else '❌'} вечер"
        )
        
        bot.edit_message_text(
            main_text,
            call.message.chat.id,
            call.message.message_id,
            reply_markup=get_main_keyboard()
        )

# ========== НАПОМИНАНИЯ ==========

def send_reminder(message_text):
    """Отправляет напоминание с кнопками"""
    bot.send_message(
        CHAT_ID,
        message_text,
        reply_markup=get_main_keyboard()
    )

def check_time_loop():
    """Проверяет время и отправляет напоминания"""
    while True:
        now = datetime.now()
        
        # Утреннее напоминание (10:00)
        if now.hour == 10 and now.minute == 0:
            morning, _ = get_today_record()
            if not morning:
                send_reminder("☀️ Доброе утро! Пора нанести крем!\n\nНажми кнопку, когда сделаешь 👇")
            time.sleep(60)
        
        # Вечернее напоминание (22:00)
        if now.hour == 22 and now.minute == 0:
            _, evening = get_today_record()
            if not evening:
                send_reminder("🌙 Вечер! Не забудь нанести крем перед сном!\n\nНажми кнопку, когда сделаешь 👇")
            time.sleep(60)
        
        time.sleep(30)

# ========== ЗАПУСК ==========

if __name__ == "__main__":
    # Инициализируем базу данных при запуске
    init_database()
    
    # Запускаем проверку времени в фоне
    threading.Thread(target=check_time_loop, daemon=True).start()
    
    print("🤖 Бот с базой данных запущен!")
    print(f"📅 Сегодня: {date.today().isoformat()}")
    
    # Запускаем бота
    bot.infinity_polling()