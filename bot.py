"""
Telegram-бот (Конструктор чеков Media Expert).
Бот генерирует плоский чек 2D, а затем накладывает его с 3D-перспективой 
(искажением и тенями) на деревянный фон, как настоящее фото!
"""

import os
import io
import logging
from datetime import datetime
import pytz
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from telegram import Update
from telegram.ext import (
    Application, CommandHandler, MessageHandler,
    ConversationHandler, ContextTypes, filters,
)

# ─── КОНФИГУРАЦИЯ ─────────────────────────────
BOT_TOKEN = "8674231060:AAET2CQzUQV0IBfcK6b2jLXWgRJNW3F1NMc"
POLAND_TZ = pytz.timezone("Europe/Warsaw")

(STATE_PRODUCT, STATE_PRICE, STATE_NAME, STATE_ACCOUNT) = range(4)

logging.basicConfig(format="%(asctime)s - %(name)s - %(levelname)s - %(message)s", level=logging.INFO)
logger = logging.getLogger(__name__)

# ─── ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ ───────────────────
def get_poland_datetime() -> tuple[str, str]:
    now = datetime.now(POLAND_TZ)
    return now.strftime("%d-%m-%Y"), now.strftime("%H:%M")

def format_price(raw: str) -> str:
    raw = raw.replace(",", ".").replace(" ", "").strip()
    try:
        val = float(raw)
        return f"{val:,.2f}".replace(",", " ").replace(".", ",")
    except ValueError:
        return raw

# ─── 1. СОЗДАНИЕ 2D-ЧЕКА (Идеальный текст) ─────
def create_flat_receipt(product: str, price_val: str, date_str: str, time_str: str, name: str, account: str) -> Image.Image:
    # Размеры 2D чека
    w, h = 420, 750
    img = Image.new('RGB', (w, h), (248, 248, 245))  # Цвет кассовой бумаги
    draw = ImageDraw.Draw(img)
    
    # Загрузка шрифтов
    try:
        font_reg = ImageFont.truetype("cour.ttf", 15, layout_engine=ImageFont.Layout.BASIC)
        font_bold = ImageFont.truetype("courbd.ttf", 16, layout_engine=ImageFont.Layout.BASIC)
        font_logo = ImageFont.truetype("courbd.ttf", 26, layout_engine=ImageFont.Layout.BASIC)
    except:
        font_reg = ImageFont.load_default()
        font_bold = font_reg
        font_logo = font_reg

    text_color = (30, 30, 30)
    
    def center(text, y, font=font_reg):
        bbox = draw.textbbox((0, 0), text, font=font)
        draw.text(((w - (bbox[2]-bbox[0]))//2, y), text, font=font, fill=text_color)
        
    def right(text, y, font=font_reg, margin=20):
        bbox = draw.textbbox((0, 0), text, font=font)
        draw.text((w - (bbox[2]-bbox[0]) - margin, y), text, font=font, fill=text_color)
        
    def left(text, y, font=font_reg, margin=20):
        draw.text((margin, y), text, font=font, fill=text_color)

    # --- Шапка ---
    center("mediaexpert >", 30, font_logo)
    center("MEDIAEXPERT", 70)
    center("ul. Za Dworcem 1D", 90)
    center("77-400 Zlotow", 110)
    center("NIP 7671011122", 130)
    
    center("RACHUNEK KASOWY", 170, font_bold)
    
    # --- Данные чека ---
    left("Nr Trans.: 789456", 210)
    left(f"Data: {date_str}", 230)
    right(f"Czas: {time_str}", 230)
    
    # Товар (разбивка на 2 строки)
    left(product[:35], 270)
    if len(product) > 35:
        left(product[35:70], 290)
        y = 320
    else:
        y = 300
        
    left(f"Ilość: 1 szt. x Cena: {price_val} zl", y)
    right(f"{price_val} zl", y)
    y += 25
    left("Kwota:", y)
    right(f"{price_val} zl", y)
    
    # Пунктирная линия
    draw.line([(20, y+20), (w-20, y+20)], fill=(100,100,100), width=1)
    
    y += 35
    left("Suma Brutto:", y)
    right(f"{price_val} zl", y)
    y += 25
    left("Razem do zaplaty:", y, font_bold)
    right(f"{price_val} ZL", y, font_bold)
    
    draw.line([(20, y+25), (w-20, y+25)], fill=(100,100,100), width=1)
    
    # --- Подвал ---
    y += 40
    left("Sposob platnosci:", y)
    left("Karta kredytowa (Visa)", y+20)
    left("Platnosc karta:", y+40)
    right(f"{price_val} ZL", y+40)
    
    left("Kod kasy: TM-001-RM", y+80)
    left("Kasa nr.: 02", y+100)
    
    # --- Реквизиты перевода ---
    y += 140
    left("Dane do przelewu:", y)
    left(name, y+20)
    left(account, y+40)
    
    return img

# ─── 2. ИСКАЖЕНИЕ И НАЛОЖЕНИЕ НА ФОН ───────────
def warp_receipt_onto_bg(receipt_pil: Image.Image) -> bytes:
    """Накладывает плоский чек на сгенерированный деревянный стол (3D)."""
    
    # Создаем деревянный фон 1024x600 (берем паттерн стола)
    w_bg, h_bg = 1024, 600
    bg = np.zeros((h_bg, w_bg, 3), dtype=np.uint8)
    bg[:] = (100, 130, 160)  # Резервный цвет фона BGR (коричневый оттенок)
    
    # Конвертируем чек из PIL в OpenCV (BGR)
    rec_cv = cv2.cvtColor(np.array(receipt_pil), cv2.COLOR_RGB2BGR)
    h_r, w_r = rec_cv.shape[:2]
    
    # Координаты углов плоского чека
    src_pts = np.float32([[0, 0], [w_r, 0], [w_r, h_r], [0, h_r]])
    
    # Координаты углов чека на финальной 3D фотографии 
    # (Искажение: верх уже, низ шире, наклон)
    dst_pts = np.float32([
        [320, 40],   # Левый верхний
        [660, 80],   # Правый верхний
        [780, 560],  # Правый нижний
        [280, 560]   # Левый нижний
    ])
    
    # Матрица перспективного преобразования (искажение)
    M = cv2.getPerspectiveTransform(src_pts, dst_pts)
    warped_rec = cv2.warpPerspective(rec_cv, M, (w_bg, h_bg))
    
    # Маска (чтобы вырезать края чека и наложить тень)
    mask = np.zeros((h_bg, w_bg), dtype=np.uint8)
    cv2.fillConvexPoly(mask, dst_pts.astype(int), 255)
    
    # Сглаживание краев чека (Anti-aliasing)
    mask = cv2.GaussianBlur(mask, (3, 3), 0)
    mask_3d = cv2.cvtColor(mask, cv2.COLOR_GRAY2BGR) / 255.0
    
    # Тень (сдвигаем маску чека на 15 пикселей вниз-вправо)
    shadow_M = np.float32([[1, 0, 15], [0, 1, 15]])
    shadow_mask = cv2.warpAffine(mask, shadow_M, (w_bg, h_bg))
    shadow_mask = cv2.GaussianBlur(shadow_mask, (15, 15), 0)
    
    # Затемняем фон там, где падает тень
    bg_with_shadow = bg.copy()
    bg_with_shadow[shadow_mask > 0] = bg_with_shadow[shadow_mask > 0] * 0.5
    
    # Финальное наложение чека поверх тени и фона
    result = bg_with_shadow * (1 - mask_3d) + warped_rec * mask_3d
    
    # Конвертируем обратно в байты JPEG
    final_pil = Image.fromarray(cv2.cvtColor(result.astype(np.uint8), cv2.COLOR_BGR2RGB))
    
    # Добавим небольшой эффект зернистости как на фото
    final_pil = final_pil.filter(ImageFilter.SHARPEN)
    
    buffer = io.BytesIO()
    final_pil.save(buffer, format="JPEG", quality=95)
    buffer.seek(0)
    return buffer.read()

# ─── ТЕЛЕГРАМ БОТ ──────────────────────────────
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    context.user_data.clear()
    await update.message.reply_text("🧾 *Генератор 3D-чека Media Expert*\n\nШаг 1/4: Название товара:", parse_mode="Markdown")
    return STATE_PRODUCT

async def get_product(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    context.user_data["product"] = update.message.text.strip()
    await update.message.reply_text("Шаг 2/4: Цена (число, например 820):")
    return STATE_PRICE

async def get_price(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    context.user_data["price"] = update.message.text.strip()
    await update.message.reply_text("Шаг 3/4: Имя Фамилия получателя:")
    return STATE_NAME

async def get_name(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    context.user_data["name"] = update.message.text.strip()
    await update.message.reply_text("Шаг 4/4: Номер счёта (IBAN):")
    return STATE_ACCOUNT

async def get_account(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    context.user_data["account"] = update.message.text.strip()
    await update.message.reply_text("⏳ Генерирую чек (применяю 3D-искажения)...")

    product = context.user_data.get("product")
    price_raw = context.user_data.get("price")
    name = context.user_data.get("name")
    account = context.user_data.get("account")

    date_str, time_str = get_poland_datetime()
    price_val = format_price(price_raw)

    try:
        # 1. Генерируем плоский идеальный текст
        flat_receipt = create_flat_receipt(product, price_val, date_str, time_str, name, account)
        
        # 2. Искажаем его на фото стола
        image_bytes = warp_receipt_onto_bg(flat_receipt)
        
        await update.message.reply_photo(photo=image_bytes, caption=f"✅ Готово!\nТовар: {product}\nЦена: {price_val} zł")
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
            STATE_PRODUCT: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_product)],
            STATE_PRICE: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_price)],
            STATE_NAME: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_name)],
            STATE_ACCOUNT: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_account)],
        },
        fallbacks=[CommandHandler("cancel", cancel)],
    ))
    logger.info("Бот запущен. Нажмите Ctrl+C для выхода.")
    app.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == "__main__":
    main()
