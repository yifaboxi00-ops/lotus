import os
import io
import asyncio
from datetime import datetime
import pytz
from playwright.async_api import async_playwright
from telegram import Update
from telegram.ext import (
    Application, CommandHandler, MessageHandler,
    ConversationHandler, ContextTypes, filters,
)
import logging

BOT_TOKEN = "8674231060:AAET2CQzUQV0IBfcK6b2jLXWgRJNW3F1NMc"
POLAND_TZ = pytz.timezone("Europe/Warsaw")
(STATE_NAME, STATE_ACCOUNT) = range(2)

logging.basicConfig(format="%(asctime)s - %(name)s - %(levelname)s - %(message)s", level=logging.INFO)
logger = logging.getLogger(__name__)

async def generate_note_html(name: str, account: str) -> bytes:
    base_dir = os.path.abspath(os.getcwd()).replace('\\', '/')
    time_str = datetime.now(POLAND_TZ).strftime("%H:%M")
    
    # Разбиваем имя, чтобы подчеркнуть только первое слово
    name_parts = name.split(" ", 1)
    if len(name_parts) == 2:
        first_name = name_parts[0]
        last_name = " " + name_parts[1]
    else:
        first_name = name
        last_name = ""
        
    html_content = f"""
    <!DOCTYPE html>
    <html>
    <head>
    <style>
    @font-face {{
        font-family: 'SF Pro Display';
        src: url('file:///{base_dir}/SF-Pro-Display-Semibold.otf') format('opentype');
        font-weight: 600;
    }}
    @font-face {{
        font-family: 'SF Pro Display';
        src: url('file:///{base_dir}/SF-Pro-Display-Bold.otf') format('opentype');
        font-weight: 700;
    }}
    @font-face {{
        font-family: 'SF Pro Text';
        src: url('file:///{base_dir}/SF-Pro-Text-Regular.otf') format('opentype');
        font-weight: 400;
    }}

    body {{
        margin: 0;
        padding: 0;
        width: 1206px;
        height: 999px;
        background-image: url('file:///{base_dir}/iphone.jpg');
        background-size: cover;
        background-color: black;
        color: white;
        -webkit-font-smoothing: antialiased;
        overflow: hidden;
    }}

    .time-cover {{
        position: absolute;
        top: 0; left: 0;
        width: 350px; height: 150px;
        background: black;
    }}
    .time-text {{
        position: absolute;
        top: 61px; left: 110px;
        font-family: 'SF Pro Display', sans-serif;
        font-weight: 600;
        font-size: 47px;
        letter-spacing: -0.5px;
    }}

    .content-cover {{
        position: absolute;
        top: 350px; left: 0;
        width: 1206px; height: 649px;
        background: black;
    }}

    .name-text {{
        position: absolute;
        top: 420px; left: 138px;
        font-family: 'SF Pro Display', sans-serif;
        font-weight: 700;
        font-size: 52px;
        letter-spacing: -0.2px;
    }}

    .error-underline {{
        /* Специфичное красное пунктирное подчеркивание iOS (увеличенное) */
        background-image: radial-gradient(circle, #ff3b30 50%, transparent 55%);
        background-size: 10px 10px;
        background-repeat: repeat-x;
        background-position: left bottom;
        padding-bottom: 8px;
    }}

    .account-text {{
        position: absolute;
        top: 575px; left: 138px;
        font-family: 'SF Pro Display', sans-serif;
        font-weight: 700;
        font-size: 47px;
        color: #e5e5ea;
        letter-spacing: 0.1px;
        border-bottom: 1px solid #8e8e93;
        padding-bottom: 1px;
    }}
    </style>
    </head>
    <body>
        <div class="time-cover"></div>
        <div class="time-text">{time_str}</div>

        <div class="content-cover"></div>
        <div class="name-text"><span class="error-underline">{first_name}</span>{last_name}</div>
        <span class="account-text">{account}</span>
    </body>
    </html>
    """
    
    html_path = os.path.join(base_dir, "temp_note.html")
    with open(html_path, "w", encoding="utf-8") as f:
        f.write(html_content)

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page(viewport={"width": 1206, "height": 999}, device_scale_factor=1)
        await page.goto(f"file:///{html_path.replace(chr(92), '/')}")
        # Даем загрузиться шрифтам
        await page.wait_for_timeout(500)
        screenshot_bytes = await page.screenshot(type="png")
        await browser.close()

    return screenshot_bytes

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    context.user_data.clear()
    await update.message.reply_text("📱 *Идеальный Генератор Заметок (HTML Engine)*\n\nВведите Имя и Фамилию получателя:", parse_mode="Markdown")
    return STATE_NAME

async def get_name(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    context.user_data["name"] = update.message.text.strip()
    await update.message.reply_text("Введите номер счёта (IBAN):")
    return STATE_ACCOUNT

async def get_account(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    context.user_data["account"] = update.message.text.strip()
    await update.message.reply_text("⏳ Генерирую идеальный скриншот через браузерный движок...")

    name = context.user_data.get("name")
    account = context.user_data.get("account")

    try:
        image_bytes = await generate_note_html(name, account)
        await update.message.reply_photo(photo=image_bytes, caption=f"✅ Готово!\nРендер: HTML/Webkit")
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
    logger.info("Бот (HTML Engine) запущен. Нажмите Ctrl+C для выхода.")
    app.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == "__main__":
    main()
