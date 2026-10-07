"""
Бот для генерации скриншотов заметок iPhone.
Фон должен называться iphone.jpg (оригинальный скриншот с телефона).
"""

import os
import io
import logging
from datetime import datetime
import pytz
from PIL import Image, ImageDraw, ImageFont
from telegram import Update
from telegram.ext import (
    Application, CommandHandler, MessageHandler,
    ConversationHandler, ContextTypes, filters,
)

# ─── КОНФИГУРАЦИЯ ─────────────────────────────
BOT_TOKEN = "8674231060:AAET2CQzUQV0IBfcK6b2jLXWgRJNW3F1NMc"
TEMPLATE_PATH = "iphone.jpg"

POLAND_TZ = pytz.timezone("Europe/Warsaw")

(STATE_NAME, STATE_ACCOUNT) = range(2)

logging.basicConfig(format="%(asctime)s - %(name)s - %(levelname)s - %(message)s", level=logging.INFO)
logger = logging.getLogger(__name__)

# ─── ГЕНЕРАЦИЯ ЗАМЕТКИ ────────────────────────
def generate_note(name: str, account: str) -> bytes:
    if not os.path.exists(TEMPLATE_PATH):
        raise FileNotFoundError(f"Файл {TEMPLATE_PATH} не найден!")

    img = Image.open(TEMPLATE_PATH).convert('RGB')
    draw = ImageDraw.Draw(img)
    
    # 1. Закрашиваем старые данные черным
    # Время (левый верхний угол, от самого края)
    draw.rectangle([0, 0, 350, 150], fill=(0, 0, 0))
    # Имя и счет (центр экрана)
    draw.rectangle([0, 350, 1200, 800], fill=(0, 0, 0))
    
    # Загружаем оригинальные шрифты Apple (San Francisco)
    try:
        font_time = ImageFont.truetype("SF-Pro-Display-Semibold.otf", 44, layout_engine=ImageFont.Layout.BASIC) 
        font_name = ImageFont.truetype("SF-Pro-Display-Bold.otf", 52, layout_engine=ImageFont.Layout.BASIC)
        font_acc  = ImageFont.truetype("SF-Pro-Text-Regular.otf", 44, layout_engine=ImageFont.Layout.BASIC) # Как в оригинале
    except:
        font_time = ImageFont.load_default()
        font_name = ImageFont.load_default()
        font_acc = ImageFont.load_default()

    # 2. Пишем новые данные
    # Польское время
    time_str = datetime.now(POLAND_TZ).strftime("%H:%M")
    
    # Координаты (откалиброваны под 1206x999)
    time_x, time_y = 110, 68
    name_x, name_y = 138, 440
    acc_x, acc_y = 138, 595

    # Рисуем время
    draw.text((time_x, time_y), time_str, fill=(255, 255, 255), font=font_time)
    
    # Рисуем имя
    draw.text((name_x, name_y), name, fill=(255, 255, 255), font=font_name)
    
    # Красный пунктир под именем (ошибка орфографии iOS)
    bbox_name = draw.textbbox((name_x, name_y), name, font=font_name)
    dot_y = bbox_name[3] + 12
    for i in range(name_x, bbox_name[2], 5):
        draw.ellipse([i, dot_y, i+3, dot_y+3], fill=(255, 59, 48))
        
    # Рисуем номер счета
    draw.text((acc_x, acc_y), account, fill=(220, 220, 220), font=font_acc)
    
    # Серая линия под счетом (data detector iOS)
    bbox_acc = draw.textbbox((acc_x, acc_y), account, font=font_acc)
    line_y = bbox_acc[3] + 4
    draw.line([(acc_x, line_y), (bbox_acc[2], line_y)], fill=(100, 100, 100), width=2)

    # Сохраняем в PNG чтобы не было артефактов сжатия
    buffer = io.BytesIO()
    img.save(buffer, format="PNG")
    buffer.seek(0)
    return buffer.read()

# ─── БОТ ──────────────────────────────────────
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    context.user_data.clear()
    await update.message.reply_text("📱 *Генератор Заметок iPhone*\n\nВведите Имя и Фамилию получателя:", parse_mode="Markdown")
    return STATE_NAME

async def get_name(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    context.user_data["name"] = update.message.text.strip()
    await update.message.reply_text("Введите номер счёта (IBAN):")
    return STATE_ACCOUNT

async def get_account(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    context.user_data["account"] = update.message.text.strip()
    await update.message.reply_text("⏳ Генерирую скриншот заметки...")

    name = context.user_data.get("name")
    account = context.user_data.get("account")

    try:
        image_bytes = generate_note(name, account)
        await update.message.reply_photo(photo=image_bytes, caption=f"✅ Готово!\nВремя выставлено польское: {datetime.now(POLAND_TZ).strftime('%H:%M')}")
    except Exception as e:
        logger.exception("Error")
        await update.message.reply_text(f"❌ Ошибка генерации: {e}")

    return ConversationHandler.END

async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    await update.message.reply_text("❌ Отменено.")
    return ConversationHandler.END

def main():
    app = Application.builder().token(BOT_TOKEN).build()
    app.add_handler(ConversationHandler(
        entry_points=[CommandHandler("start", start)],
        states={
            STATE_NAME: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_name)],
            STATE_ACCOUNT: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_account)],
        },
        fallbacks=[CommandHandler("cancel", cancel)],
    ))
    logger.info("Бот для заметок запущен. Нажмите Ctrl+C для выхода.")
    app.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == "__main__":
    main()
