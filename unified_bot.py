import os
import asyncio
import logging
from datetime import datetime
import pytz
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

from playwright.async_api import async_playwright
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application, CommandHandler, CallbackQueryHandler, MessageHandler,
    ConversationHandler, ContextTypes, filters,
)

# ─── КОНФИГУРАЦИЯ ─────────────────────────────
BOT_TOKEN = "8674231060:AAET2CQzUQV0IBfcK6b2jLXWgRJNW3F1NMc"
POLAND_TZ = pytz.timezone("Europe/Warsaw")

# Состояния
(STATE_NOTE_NAME, STATE_NOTE_ACCOUNT, 
 STATE_RECEIPT_PRODUCT, STATE_RECEIPT_PRICE,
 STATE_CHECK1_PRODUCT, STATE_CHECK1_PRICE, STATE_CHECK1_ADDRESS,
 STATE_CHECK1_ORDER_DATE, STATE_CHECK1_DELIVERY_DATE,
 STATE_CHECK2_PRODUCT, STATE_CHECK2_PRICE, STATE_CHECK2_ADDRESS,
 STATE_CHECK2_ORDER_DATE, STATE_CHECK2_DELIVERY_DATE,
 STATE_CHECK3_PRODUCT, STATE_CHECK3_PRICE, STATE_CHECK3_ADDRESS,
 STATE_CHECK3_ORDER_DATE, STATE_CHECK3_DELIVERY_DATE) = range(19)

# ==========================================
# РУЧНАЯ КОРРЕКТИРОВКА СМЕЩЕНИЯ ДЛЯ ЧЕКОВ (Check1, Check2, Check3)
# ==========================================
GLOBAL_X_OFFSET = -30  # Отрицательное значение двигает текст влево, положительное - вправо
GLOBAL_Y_OFFSET = 0    # Отрицательное значение двигает текст вверх, положительное - вниз
# ==========================================

logging.basicConfig(format="%(asctime)s - %(name)s - %(levelname)s - %(message)s", level=logging.INFO)
logger = logging.getLogger(__name__)

# ─── 1. ГЕНЕРАТОР ЗАМЕТОК (HTML/Playwright) ─────
async def generate_note_html(name: str, account: str) -> bytes:
    base_dir = os.path.abspath(os.getcwd()).replace('\\', '/')
    time_str = datetime.now(POLAND_TZ).strftime("%H:%M")
    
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
    @font-face {{ font-family: 'SF Pro Display'; src: url('file:///{base_dir}/SF-Pro-Display-Semibold.otf') format('opentype'); font-weight: 600; }}
    @font-face {{ font-family: 'SF Pro Display'; src: url('file:///{base_dir}/SF-Pro-Display-Bold.otf') format('opentype'); font-weight: 700; }}
    @font-face {{ font-family: 'SF Pro Text'; src: url('file:///{base_dir}/SF-Pro-Text-Regular.otf') format('opentype'); font-weight: 400; }}

    body {{
        margin: 0; padding: 0; width: 1206px; height: 999px;
        background-image: url('file:///{base_dir}/iphone.jpg'); background-size: cover;
        background-color: black; color: white; -webkit-font-smoothing: antialiased; overflow: hidden;
    }}
    .time-cover {{ position: absolute; top: 0; left: 0; width: 350px; height: 150px; background: black; }}
    .time-text {{ position: absolute; top: 61px; left: 110px; font-family: 'SF Pro Display', sans-serif; font-weight: 600; font-size: 47px; letter-spacing: -0.5px; }}
    .content-cover {{ position: absolute; top: 350px; left: 0; width: 1206px; height: 649px; background: black; }}
    
    .name-text {{ position: absolute; top: 420px; left: 138px; font-family: 'SF Pro Display', sans-serif; font-weight: 700; font-size: 52px; letter-spacing: -0.2px; }}
    .error-underline {{ background-image: radial-gradient(circle, #ff3b30 50%, transparent 55%); background-size: 10px 10px; background-repeat: repeat-x; background-position: left bottom; padding-bottom: 8px; }}
    .account-text {{ position: absolute; top: 575px; left: 138px; font-family: 'SF Pro Display', sans-serif; font-weight: 700; font-size: 47px; color: #e5e5ea; letter-spacing: 0.1px; border-bottom: 1px solid #8e8e93; padding-bottom: 1px; }}
    </style>
    </head>
    <body>
        <div class="time-cover"></div>
        <div class="time-text">{time_str}</div>
        <div class="content-cover"></div>
        <div class="name-text"><span class="error-underline">{first_name}</span>{last_name}</div>
        <div class="account-text">{account}</div>
    </body>
    </html>
    """
    html_path = os.path.join(base_dir, "temp_note.html")
    with open(html_path, "w", encoding="utf-8") as f: f.write(html_content)

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page(viewport={"width": 1206, "height": 999})
        await page.goto(f"file:///{html_path.replace(chr(92), '/')}")
        await page.wait_for_timeout(500)
        screenshot_bytes = await page.screenshot(type="png")
        await browser.close()
    return screenshot_bytes

# ─── 2. ГЕНЕРАТОР ЧЕКА (PIL — прямая отрисовка по пикселям) ─────
def format_price_int(raw: str) -> str:
    raw = raw.replace(",", ".").replace(" ", "").strip()
    try:
        val = float(raw)
        return f"{val:.2f}"
    except:
        return raw

def split_product_lines(product: str, font: ImageFont.FreeTypeFont, max_width: int = 250):
    normalized = " ".join(product.replace("\n", " ").split())
    if not normalized:
        return "", ""

    words = normalized.split(" ")
    lines = []
    current = ""

    for word in words:
        candidate = word if not current else f"{current} {word}"
        if font.getlength(candidate) <= max_width:
            current = candidate
            continue

        if current:
            lines.append(current)
            current = word
        else:
            # Одно очень длинное слово режем по символам, чтобы не вылезало за чек.
            chunk = ""
            for ch in word:
                test = chunk + ch
                if font.getlength(test) <= max_width:
                    chunk = test
                else:
                    if chunk:
                        lines.append(chunk)
                    chunk = ch
            current = chunk

        if len(lines) >= 2:
            break

    if current and len(lines) < 2:
        lines.append(current)

    if len(lines) == 2 and words:
        # Если текст не влез полностью, ставим многоточие в конце второй строки.
        rebuilt = " ".join(lines)
        if len(rebuilt) < len(normalized):
            second = lines[1]
            while second and font.getlength(second + "...") > max_width:
                second = second[:-1]
            lines[1] = (second + "...") if second else "..."

    if len(lines) == 1:
        return lines[0], ""
    return lines[0], lines[1]

def auto_pick_text_color(
    image_bgr: np.ndarray,
    roi: tuple[int, int, int, int],
    dark_luma_threshold: int = 140,
    fallback_rgb: tuple[int, int, int] = (24, 24, 24),
) -> tuple[int, int, int]:
    """
    Универсальный автоподбор цвета текста из ROI.
    1) Берем область (x, y, w, h)
    2) Оставляем темные пиксели по яркости
    3) Возвращаем медианный RGB цвет этих пикселей
    """
    if image_bgr is None or image_bgr.size == 0:
        return fallback_rgb

    x, y, w, h = roi
    h_img, w_img = image_bgr.shape[:2]
    x0 = max(0, min(x, w_img - 1))
    y0 = max(0, min(y, h_img - 1))
    x1 = max(x0 + 1, min(x + w, w_img))
    y1 = max(y0 + 1, min(y + h, h_img))

    patch = image_bgr[y0:y1, x0:x1]
    if patch.size == 0:
        return fallback_rgb

    # luma в BGR: Y' = 0.114 B + 0.587 G + 0.299 R
    luma = 0.114 * patch[:, :, 0] + 0.587 * patch[:, :, 1] + 0.299 * patch[:, :, 2]
    dark_mask = luma < dark_luma_threshold

    if not np.any(dark_mask):
        return fallback_rgb

    dark_pixels_bgr = patch[dark_mask]
    med_bgr = np.median(dark_pixels_bgr, axis=0)
    r = int(np.clip(med_bgr[2], 0, 255))
    g = int(np.clip(med_bgr[1], 0, 255))
    b = int(np.clip(med_bgr[0], 0, 255))
    return (r, g, b)

def _draw_rotated_text(base_img, text, xy, font, fill, angle_deg, blur_radius=0.3, stroke_width=0, letter_spacing=0, noise_strength=0.32, vertical_scale=1.0):
    """Рисует текст с поворотом на заданный угол с точным позиционированием и легким размытием."""
    import math
    from PIL import ImageFilter
    import numpy as np
    
    if letter_spacing == 0:
        text_width = font.getlength(text)
    else:
        text_width = sum(font.getlength(c) for c in text) + letter_spacing * (len(text) - 1)
        
    ascent, descent = font.getmetrics()
    text_height = ascent + descent
    
    W = math.ceil(text_width) + stroke_width * 2
    H = math.ceil(text_height) + stroke_width * 2
    if W <= 0 or H <= 0:
        return
        
    txt_layer = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(txt_layer)
    
    if letter_spacing == 0:
        d.text((stroke_width, stroke_width), text, font=font, fill=fill, anchor="lt", stroke_width=stroke_width, stroke_fill=fill)
    else:
        # anchor="ls" = left-baseline, чтобы точка не улетала наверх
        baseline_y = stroke_width + ascent
        current_x = stroke_width
        for char in text:
            d.text((current_x, baseline_y), char, font=font, fill=fill, anchor="ls", stroke_width=stroke_width, stroke_fill=fill)
            current_x += font.getlength(char) + letter_spacing
    
    if blur_radius > 0:
        txt_layer = txt_layer.filter(ImageFilter.GaussianBlur(blur_radius))
    
    # Добавляем случайный шум в альфа-канал — имитируем потертость термопечати
    if noise_strength > 0:
        arr = np.array(txt_layer, dtype=np.float32)
        alpha = arr[:, :, 3]
        # Шум только там, где есть текст
        mask = alpha > 10
        noise = np.random.uniform(-noise_strength, noise_strength, alpha.shape) * 255
        alpha[mask] = np.clip(alpha[mask] + noise[mask], 0, 255)
        arr[:, :, 3] = alpha
        txt_layer = Image.fromarray(arr.astype(np.uint8), 'RGBA')
    
    # Вертикальное масштабирование: растягиваем только по высоте
    if vertical_scale != 1.0:
        orig_h = txt_layer.height
        new_h = int(orig_h * vertical_scale)
        txt_layer = txt_layer.resize((txt_layer.width, new_h), Image.LANCZOS)
        # Сдвигаем Y вверх, чтобы базовая линия осталась на месте
        xy = (xy[0], xy[1] - (new_h - orig_h))

    if abs(angle_deg) < 0.01:
        coords = (int(round(xy[0])), int(round(xy[1])))
        if base_img.mode == 'RGBA':
            temp = Image.new('RGBA', base_img.size, (0,0,0,0))
            temp.paste(txt_layer, coords)
            base_img.alpha_composite(temp)
        else:
            base_img.paste(txt_layer, coords, txt_layer)
        return
        
    theta_ccw = math.radians(-angle_deg)
    rotated = txt_layer.rotate(-angle_deg, expand=True, resample=Image.BICUBIC)
    
    cos_t = math.cos(theta_ccw)
    sin_t = math.sin(theta_ccw)
    
    cx, cy = W / 2.0, H / 2.0
    corners = [
        (-cx, -cy),
        (cx, -cy),
        (-cx, cy),
        (cx, cy)
    ]
    
    new_corners = [
        (x * cos_t + y * sin_t, -x * sin_t + y * cos_t)
        for x, y in corners
    ]
    
    new_w = max(c[0] for c in new_corners) - min(c[0] for c in new_corners)
    new_h = max(c[1] for c in new_corners) - min(c[1] for c in new_corners)
    
    tl_new_x = corners[0][0] * cos_t + corners[0][1] * sin_t
    tl_new_y = -corners[0][0] * sin_t + corners[0][1] * cos_t
    
    px = new_w / 2.0 + tl_new_x
    py = new_h / 2.0 + tl_new_y
    
    paste_x = xy[0] - px
    paste_y = xy[1] - py
    
    # Накладываем текст 1 раз, чтобы сохранить эффект размытия (термопечати)
    coords = (int(round(paste_x)), int(round(paste_y)))
    if base_img.mode == 'RGBA':
        temp = Image.new('RGBA', base_img.size, (0,0,0,0))
        temp.paste(rotated, coords)
        base_img.alpha_composite(temp)
    else:
        base_img.paste(rotated, coords, rotated)

def _draw_projected_text_layer(
    base_img: Image.Image,
    fields,
    dst_quad,
    src_size=(284, 180),
    y_offset=4,
    ink_strength=0.98,
    ink_rgb=(26, 26, 26),
    texture_keep=0.30,
):
    """
    Рисует текст на плоском слое и проецирует его в плоскость чека.
    Фон не деформируется, поэтому сохраняется помятость бумаги.
    """
    src_w, src_h = src_size
    src_quad = np.float32([
        [0, 0],
        [src_w - 1, 0],
        [src_w - 1, src_h - 1],
        [0, src_h - 1],
    ])
    dst_quad = np.float32(dst_quad)

    h_src_to_dst = cv2.getPerspectiveTransform(src_quad, dst_quad)
    h_dst_to_src = cv2.getPerspectiveTransform(dst_quad, src_quad)

    # Плоский слой с запасом, чтобы текст, выходящий за нижнюю границу dst_quad, не обрезался
    text_layer = Image.new("RGBA", (src_w + 100, src_h + 100), (0, 0, 0, 0))

    for text, xy, font, angle, align in fields:
        if not text:
            continue

        pt = np.array([[[xy[0], xy[1] + y_offset]]], dtype=np.float32)
        src_pt = cv2.perspectiveTransform(pt, h_dst_to_src)[0][0]
        src_x, src_y = float(src_pt[0]), float(src_pt[1])

        if align == "right":
            src_x -= font.getlength(text)

        # На плоском слое угол не нужен — его задает сама перспектива.
        _draw_rotated_text(text_layer, text, (src_x, src_y), font, (15, 15, 15, 255), 0.0, blur_radius=0.0)

    text_rgba = np.array(text_layer, dtype=np.uint8)
    # Усиливаем альфа-канал, чтобы текст был плотным и черным
    alpha_channel = text_rgba[:, :, 3].astype(np.int32)
    text_rgba[:, :, 3] = np.clip(alpha_channel * 3, 0, 255).astype(np.uint8)
    base_rgba = np.array(base_img, dtype=np.uint8)
    out_h, out_w = base_rgba.shape[:2]

    warped_rgba = cv2.warpPerspective(
        text_rgba,
        h_src_to_dst,
        (out_w, out_h),
        flags=cv2.INTER_CUBIC,
        borderMode=cv2.BORDER_CONSTANT,
        borderValue=(0, 0, 0, 0),
    )

    alpha = (warped_rgba[:, :, 3:4].astype(np.float32) / 255.0) * ink_strength
    base_rgb = base_rgba[:, :, :3].astype(np.float32) / 255.0
    ink_color = np.array(ink_rgb, dtype=np.float32).reshape((1, 1, 3)) / 255.0

    # Цвет чернил + часть фоновой текстуры, чтобы текст не выглядел "наклейкой".
    ink_target = base_rgb * texture_keep + ink_color * (1.0 - texture_keep)
    out_rgb = base_rgb * (1.0 - alpha) + ink_target * alpha
    out_rgb = np.clip(out_rgb * 255.0, 0, 255).astype(np.uint8)

    out_rgba = base_rgba.copy()
    out_rgba[:, :, :3] = out_rgb
    return Image.fromarray(out_rgba, mode="RGBA")

async def generate_receipt(product: str, price_val: str) -> bytes:
    base_dir = os.path.abspath(os.getcwd())
    bg_path = os.path.join(base_dir, "clean.png")
    
    if not os.path.exists(bg_path):
        raise FileNotFoundError(f"Файл {bg_path} не найден!")
        
    date_str = datetime.now(POLAND_TZ).strftime("%d-%m-%Y")
    time_str = datetime.now(POLAND_TZ).strftime("%H:%M")
    
    # Загружаем фон
    img = Image.open(bg_path).convert('RGBA')
    
    # Загружаем кастомный шрифт
    font_path = os.path.join(os.path.dirname(bg_path), "Merchant Copy.ttf")
    
    f_prod = ImageFont.truetype(font_path, 40)
    f_price1 = ImageFont.truetype(font_path, 28)
    f22 = ImageFont.truetype(font_path, 68)
    f24b = ImageFont.truetype(font_path, 46)

    amount = format_price_int(price_val)
    amount_a = amount + "A"
    
    try:
        val = float(price_val.replace(",", ".").replace(" ", "").strip())
        amount_total = f"{val + 52.0:.2f}"
    except ValueError:
        amount_total = amount
    
    # Координаты (выставленные в редакторе) и индивидуальные цвета
    # Верхний текст более тусклый, нижний — темный
    ink_light   = (70, 65, 58, 218)  # Светло-тёплый — как строки шаблона ниже товара
    ink_prod    = (80, 75, 68, 208)   # Чуть светлее ink_light — для названия товара
    ink_dark    = (45, 45, 48, 235)
    ink_suma    = (50, 48, 50, 232)  # Темно — как оригинальный текст PLN
    ink_zaplaty = (35, 32, 27, 232)  # Тёмный тёплый — как оригинал DO ZAPŁATY
    
    fields = [
        #                                                                              noise  vscale blur
        (product,      (99.0, 387.0),  f_prod,   -0.6, "left", ink_prod,    0, 0, 0.22, 1.33, 0.6),
        (amount_a,     (780.0, 384.0), f_price1, -0.2, "left", (70, 72, 80, 215),  0, 0, 0.20, 1.45, 0.5),
        (amount,       (706.0, 543.0), f22,      -0.4, "left", ink_suma,    1, 0, 0.45, 1.0,  0.6),
        (amount_total, (757.0, 739.0), f24b,     -0.6, "left", ink_zaplaty, 1, 2, 0.50, 1.0,  0.6),
    ]

    # Перспективная проекция только текста: фон остается помятым и реалистичным.
    PROJECTIVE_TEXT_MODE = False
    if PROJECTIVE_TEXT_MODE:
        # 4 угла зоны печати чека на фоне (подгоняются под шаблон clean.png).
        dst_quad = [
            (386.0, 235.0),  # top-left
            (670.0, 235.0),  # top-right
            (661.0, 414.0),  # bottom-right
            (379.0, 414.0),  # bottom-left
        ]
        img = _draw_projected_text_layer(
            img,
            fields,
            dst_quad=dst_quad,
            src_size=(284, 180),
            y_offset=4,
            ink_strength=0.96,
            ink_rgb=(10, 10, 10),
            texture_keep=0.0,
        )
    else:
        for text, xy, font, angle, align, ink, stroke, spacing, noise, vscale, blur in fields:
            if text:
                actual_x = xy[0]
                if align == "right":
                    actual_x -= font.getlength(text)
                _draw_rotated_text(img, text, (actual_x, xy[1] + 4), font, ink, angle, blur_radius=blur, stroke_width=stroke, letter_spacing=spacing, noise_strength=noise, vertical_scale=vscale)

    # Сохраняем в байты
    from io import BytesIO
    buf = BytesIO()
    img = img.convert('RGB')
    img.save(buf, format='JPEG', quality=95)
    return buf.getvalue()

async def generate_check1(product: str, price: str, address: str, order_date: str, delivery_date: str) -> bytes:
    from PIL import Image, ImageDraw, ImageFont, ImageFilter
    import random
    
    img = Image.open('check1-remove.jpg').convert('RGBA')
    txt_layer = Image.new('RGBA', img.size, (255, 255, 255, 0))
    d = ImageDraw.Draw(txt_layer)
    
    # Load fonts
    font_path_bold = "SF-Pro-Display-Bold.otf"
    font_path_reg = "SF-Pro-Text-Regular.otf"
    font_path_semi = "SF-Pro-Display-Semibold.otf"
    
    f_reg = ImageFont.truetype(font_path_reg, 32)
    f_bold = ImageFont.truetype(font_path_bold, 36)
    
    f_date = ImageFont.truetype(font_path_semi, 28)
    f_bold_51 = ImageFont.truetype(font_path_bold, 48)
    f_bold_50 = ImageFont.truetype(font_path_bold, 47)
    f_bold_46 = ImageFont.truetype(font_path_bold, 43)
    f_semi_28 = ImageFont.truetype(font_path_semi, 28)
    
    # Use pure black to match the text on the left ("1 1 3344556")
    text_color = (0, 0, 0, 216)
    
    # New IDs and Dates
    id_1 = str(random.randint(10000000, 99999999)) # 8 digits
    id_2 = str(random.randint(100000000, 999999999)) # 9 digits
    id_3 = str(random.randint(10000000000, 99999999999)) # 11 digits
    id_4 = str(random.randint(1000000, 9999999)) # 7 digits
    
    d.text((806.7 + GLOBAL_X_OFFSET, 1350.0 + GLOBAL_Y_OFFSET), order_date, font=f_date, fill=text_color, stroke_width=1, stroke_fill=text_color)
    d.text((1973.3 + GLOBAL_X_OFFSET, 1353.3 + GLOBAL_Y_OFFSET), delivery_date, font=f_date, fill=text_color, stroke_width=1, stroke_fill=text_color)
    d.text((1993.3 + GLOBAL_X_OFFSET, 1170.0 + GLOBAL_Y_OFFSET), id_1, font=f_bold_51, fill=text_color, stroke_width=1, stroke_fill=text_color)
    d.text((883.3 + GLOBAL_X_OFFSET, 1273.3 + GLOBAL_Y_OFFSET), id_2, font=f_bold_50, fill=text_color, stroke_width=1, stroke_fill=text_color)
    d.text((2196.7 + GLOBAL_X_OFFSET, 3366.7 + GLOBAL_Y_OFFSET), id_3, font=f_bold_46, fill=text_color, stroke_width=1, stroke_fill=text_color)
    
    # Новая 5-я айдишка (совпадает с 11-значным id_3)
    d.text((1816.7 + GLOBAL_X_OFFSET, 1400.0 + GLOBAL_Y_OFFSET), id_3, font=f_semi_28, fill=text_color, stroke_width=1, stroke_fill=text_color)
    
    # id_4 с вращением 0.6
    _draw_rotated_text(txt_layer, id_4, (750.0 + GLOBAL_X_OFFSET, 2060.0 + GLOBAL_Y_OFFSET), f_reg, text_color, 0.6, blur_radius=0, stroke_width=1, letter_spacing=0, noise_strength=0)
    
    # Process address
    addr_lines = [line.strip() for line in address.split('\n') if line.strip()][:3]
    y_invoice = 1560.0
    for line in addr_lines:
        d.text((530 + GLOBAL_X_OFFSET, y_invoice + GLOBAL_Y_OFFSET), line, font=f_reg, fill=text_color, stroke_width=1, stroke_fill=text_color)
        d.text((1650 + GLOBAL_X_OFFSET, y_invoice + GLOBAL_Y_OFFSET), line, font=f_reg, fill=text_color, stroke_width=1, stroke_fill=text_color)
        y_invoice += 43.3
        
    # Process prices
    try:
        P = float(price.replace(',', '.'))
    except ValueError:
        P = 0.0
        
    netto = P / 1.23
    vat = P - netto
    
    price_str = f"{P:.2f}".replace('.', ',') + " zł"
    netto_str = f"{netto:.2f}".replace('.', ',') + " zł"
    vat_str = f"{vat:.2f}".replace('.', ',') + " zł"
    
    def draw_price(x, y, text, font):
        # Base width calculated for "499,00 zł" to maintain original calibration
        base_w = d.textlength("499,00 zł", font=font)
        w = d.textlength(text, font=font)
        # Shift left if wider, shift right if narrower
        d.text((x - (w - base_w) + GLOBAL_X_OFFSET, y + GLOBAL_Y_OFFSET), text, font=font, fill=text_color, stroke_width=1, stroke_fill=text_color)

    # 1 row of product
    y_curr = 2055.7  # Adjusted UP by 6 more
    d.text((993 + GLOBAL_X_OFFSET, y_curr + GLOBAL_Y_OFFSET), product, font=f_reg, fill=text_color, stroke_width=1, stroke_fill=text_color)
    draw_price(1991, y_curr, price_str, f_reg)
    draw_price(2471, y_curr, price_str, f_reg)
        
    # Totals
    draw_price(1146, 2826, netto_str, f_reg)
    draw_price(1389, 2826, vat_str, f_reg)
    draw_price(1646, 2826, price_str, f_reg)
    draw_price(2388, 2779, price_str, f_bold)
    # ========================================================

    # === НОВЫЙ ТЕКСТ СНИЗУ ДЛЯ НАСТРОЙКИ КООРДИНАТ ===
    bottom_lines = [
        "Prosimy pamiętać, że w przypadku przesyłek częściowych otrzymają Państwo oddzielną fakturę e-mail dla każdej wysłanej paczki.",
        "Dlatego mogą Państwo otrzymać kilka faktur dotyczących jednego zamówienia.",
        "Punkt czasowy wystawienia faktury odpowiada dacie faktury."
    ]
    
    # Меняй эти координаты для настройки
    start_x = 530.0 
    start_y = 3040.0
    line_spacing = 40.0
    
    for i, line in enumerate(bottom_lines):
        _draw_rotated_text(txt_layer, line, (start_x + GLOBAL_X_OFFSET, start_y + i * line_spacing + GLOBAL_Y_OFFSET), f_reg, text_color, -0.4, blur_radius=0, stroke_width=1, letter_spacing=0, noise_strength=0)
    # =================================================

    # Apply blur to text layer to simulate camera blur and ink bleeding
    txt_layer = txt_layer.filter(ImageFilter.GaussianBlur(radius=1.6))
    
    # Composite
    img = Image.alpha_composite(img, txt_layer).convert('RGB')
    
    from io import BytesIO
    buf = BytesIO()
    img.save(buf, format='JPEG', quality=95)
    return buf.getvalue()

# ─── БОТ ЛОГИКА ──────────────────────────────
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    keyboard = [
        [InlineKeyboardButton("📱 Заметка iOS (IBAN)", callback_data='mode_note')],
        [InlineKeyboardButton("🧾 Чек Media Expert", callback_data='mode_receipt')],
        [InlineKeyboardButton("🧾 Чек 1 (A4 MediaMarkt)", callback_data='mode_check1')],
        [InlineKeyboardButton("🧾 Чек 2 (A4 MediaMarkt)", callback_data='mode_check2')],
        [InlineKeyboardButton("🧾 Чек 3 (A4 MediaMarkt)", callback_data='mode_check3')]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    text = "👋 Добро пожаловать!\nВыберите, что вы хотите сгенерировать:"
    if update.message:
        await update.message.reply_text(text, reply_markup=reply_markup)
    else:
        await update.callback_query.edit_message_text(text, reply_markup=reply_markup)
    return ConversationHandler.END

async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()
    
    if query.data == 'mode_note':
        await query.edit_message_text("📱 *Генератор Заметки*\n\nВведите Имя и Фамилию:", parse_mode="Markdown")
        return STATE_NOTE_NAME
    elif query.data == 'mode_receipt':
        await query.edit_message_text("🧾 *Генератор Чека*\n\nВведите название товара (до 60 символов):", parse_mode="Markdown")
        return STATE_RECEIPT_PRODUCT
    elif query.data == 'mode_check1':
        await query.edit_message_text("🧾 *Чек 1 (A4 MediaMarkt)*\n\nВведите название товара:", parse_mode="Markdown")
        return STATE_CHECK1_PRODUCT
    elif query.data == 'mode_check2':
        await query.edit_message_text("🧾 *Чек 2 (A4 MediaMarkt)*\n\nВведите название товара:", parse_mode="Markdown")
        return STATE_CHECK2_PRODUCT
    elif query.data == 'mode_check3':
        await query.edit_message_text("🧾 *Чек 3 (A4 MediaMarkt)*\n\nВведите название товара:", parse_mode="Markdown")
        return STATE_CHECK3_PRODUCT

# --- Ветка Заметки ---
async def note_get_name(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    context.user_data["note_name"] = update.message.text.strip()
    await update.message.reply_text("Введите номер счёта (IBAN):")
    return STATE_NOTE_ACCOUNT

async def note_get_account(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    account = update.message.text.strip()
    name = context.user_data.get("note_name")
    
    msg = await update.message.reply_text("⏳ Генерирую идеальный скриншот...")
    try:
        image_bytes = await generate_note_html(name, account)
        await update.message.reply_photo(photo=image_bytes, caption="✅ Заметка готова!")
        await msg.delete()
    except Exception as e:
        await update.message.reply_text(f"❌ Ошибка: {e}")
        
    await start(update, context) # Возврат в меню
    return ConversationHandler.END

# --- Ветка Чека ---
async def receipt_get_product(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    context.user_data["rec_product"] = update.message.text.strip()
    await update.message.reply_text("Введите цену товара (например, 820):")
    return STATE_RECEIPT_PRICE

async def receipt_get_price(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    price = format_price_int(update.message.text.strip())
    product = context.user_data.get("rec_product")
    
    msg = await update.message.reply_text("⏳ Генерирую чек...")
    try:
        image_bytes = await generate_receipt(product, price)
        await update.message.reply_photo(photo=image_bytes, caption=f"✅ Готово!\nТовар: {product}\nЦена: {price} zł")
        await msg.delete()
    except Exception as e:
        await update.message.reply_text(f"❌ Ошибка: {e}")
        
    await start(update, context) # Возврат в меню
    return ConversationHandler.END

# --- Ветка Чек 1 ---
async def check1_get_product(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    context.user_data["chk1_product"] = update.message.text.strip()
    await update.message.reply_text("Введите итоговую цену (например, 499.00):")
    return STATE_CHECK1_PRICE

async def check1_get_price(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    context.user_data["chk1_price"] = format_price_int(update.message.text.strip())
    await update.message.reply_text("Укажите свой адрес (Что б адрес был в несколько строк используйте shift + enter):")
    return STATE_CHECK1_ADDRESS

async def check1_get_address(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    context.user_data["chk1_address"] = update.message.text.strip()
    await update.message.reply_text("Введите дату заказа (например, 23.09.2023):")
    return STATE_CHECK1_ORDER_DATE

async def check1_get_order_date(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    context.user_data["chk1_order_date"] = update.message.text.strip()
    await update.message.reply_text("Введите дату высылки/фактуры (например, 25.09.2023):")
    return STATE_CHECK1_DELIVERY_DATE

async def check1_get_delivery_date(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    delivery_date = update.message.text.strip()
    order_date = context.user_data.get("chk1_order_date")
    address = context.user_data.get("chk1_address")
    price = context.user_data.get("chk1_price")
    product = context.user_data.get("chk1_product")
    
    msg = await update.message.reply_text("⏳ Генерирую Чек 1 (A4)...")
    try:
        image_bytes = await generate_check1(product, price, address, order_date, delivery_date)
        await update.message.reply_photo(photo=image_bytes, caption=f"✅ Готово!\nТовар: {product}\nЦена: {price} zł")
        await msg.delete()
    except Exception as e:
        logger.exception("Check1 generation error")
        await update.message.reply_text(f"❌ Ошибка: {e}")
        
    await start(update, context)
    return ConversationHandler.END

async def generate_check2(product: str, price: str, address: str, order_date: str, delivery_date: str) -> bytes:
    from PIL import Image, ImageDraw, ImageFont, ImageFilter
    import random
    
    img = Image.open('check2-remove.jpg').convert('RGBA')
    txt_layer = Image.new('RGBA', img.size, (255, 255, 255, 0))
    d = ImageDraw.Draw(txt_layer)
    
    font_path_bold = "SF-Pro-Display-Bold.otf"
    font_path_reg = "SF-Pro-Text-Regular.otf"
    font_path_semi = "SF-Pro-Display-Semibold.otf"
    
    f_reg = ImageFont.truetype(font_path_reg, 38)
    f_bold = ImageFont.truetype(font_path_bold, 42)
    f_date = ImageFont.truetype(font_path_semi, 30)
    f_bold_51 = ImageFont.truetype(font_path_bold, 48)
    f_bold_50 = ImageFont.truetype(font_path_bold, 47)
    f_bold_46 = ImageFont.truetype(font_path_bold, 43)
    f_reg_32 = ImageFont.truetype(font_path_reg, 32)
    f_semi_28 = ImageFont.truetype(font_path_semi, 28)
    f_semi_31 = ImageFont.truetype(font_path_semi, 31)
    
    text_color = (0, 0, 0, 216)
    
    # === ID и ДАТЫ (Новые координаты) ===
    id_1 = str(random.randint(10000000, 99999999)) # 8 digits
    id_2 = str(random.randint(100000000, 999999999)) # 9 digits
    id_3 = str(random.randint(10000000000, 99999999999)) # 11 digits
    id_4 = str(random.randint(1000000, 9999999)) # 7 digits
    
    d.text((623.3 + GLOBAL_X_OFFSET, 1187.0 + GLOBAL_Y_OFFSET), order_date, font=f_date, fill=text_color, stroke_width=1, stroke_fill=text_color)
    d.text((1973.3 + GLOBAL_X_OFFSET, 1190.3 + GLOBAL_Y_OFFSET), delivery_date, font=f_date, fill=text_color, stroke_width=1, stroke_fill=text_color)
    d.text((2046.7 + GLOBAL_X_OFFSET, 996.7 + GLOBAL_Y_OFFSET), id_1, font=f_bold_51, fill=text_color, stroke_width=1, stroke_fill=text_color)
    d.text((710.0 + GLOBAL_X_OFFSET, 1106.7 + GLOBAL_Y_OFFSET), id_2, font=f_bold_50, fill=text_color, stroke_width=1, stroke_fill=text_color)
    
    # id_3 с вращением -0.2
    _draw_rotated_text(txt_layer, id_3, (2223.3 + GLOBAL_X_OFFSET, 3473.3 + GLOBAL_Y_OFFSET), f_bold_46, text_color, -0.2, blur_radius=0, stroke_width=1, letter_spacing=0, noise_strength=0)
    
    # Новая 5-я айдишка (совпадает с 11-значным id_3), с вращением 0.6
    _draw_rotated_text(txt_layer, id_3, (1793.3 + GLOBAL_X_OFFSET, 1250.0 + GLOBAL_Y_OFFSET), f_semi_31, text_color, 0.6, blur_radius=0, stroke_width=1, letter_spacing=0, noise_strength=0)
    
    # id_4 (7 цифр, шрифт как у товара)
    d.text((556.7 + GLOBAL_X_OFFSET, 2003.3 + GLOBAL_Y_OFFSET), id_4, font=f_reg_32, fill=text_color, stroke_width=1, stroke_fill=text_color)
    # ======================================
    
    addr_lines = [line.strip() for line in address.split('\n') if line.strip()][:3]
    y_invoice = 1426.7
    for line in addr_lines:
        d.text((306.7 + GLOBAL_X_OFFSET, y_invoice + GLOBAL_Y_OFFSET), line, font=f_reg, fill=text_color, stroke_width=1, stroke_fill=text_color)
        d.text((1603.3 + GLOBAL_X_OFFSET, y_invoice + GLOBAL_Y_OFFSET), line, font=f_reg, fill=text_color, stroke_width=1, stroke_fill=text_color)
        y_invoice += 53.3
        
    try:
        P = float(price.replace(',', '.'))
    except ValueError:
        P = 0.0
        
    netto = P / 1.23
    vat = P - netto
    
    price_str = f"{P:.2f}".replace('.', ',') + " zł"
    netto_str = f"{netto:.2f}".replace('.', ',') + " zł"
    vat_str = f"{vat:.2f}".replace('.', ',') + " zł"
    
    def draw_price(x, y, text, font):
        base_w = d.textlength("499,00 zł", font=font)
        w = d.textlength(text, font=font)
        d.text((x - (w - base_w) + GLOBAL_X_OFFSET, y + GLOBAL_Y_OFFSET), text, font=font, fill=text_color, stroke_width=1, stroke_fill=text_color)

    y_curr = 1998.7  # Moved UP by 5
    d.text((833.3 + GLOBAL_X_OFFSET, y_curr + GLOBAL_Y_OFFSET), product, font=f_reg, fill=text_color, stroke_width=1, stroke_fill=text_color)
    draw_price(1991.3, y_curr - 3.0, price_str, f_reg)
    draw_price(2538.0, y_curr - 3.0, price_str, f_reg)
        
    draw_price(1032.0, 2866.7, netto_str, f_reg)
    draw_price(1312.0, 2866.7, vat_str, f_reg)
    draw_price(1593.7, 2866.7, price_str, f_reg)
    draw_price(2450.0, 2823.3, price_str, f_bold)
    
    # === НОВЫЙ ТЕКСТ СНИЗУ ===
    bottom_lines = [
        "Prosimy pamiętać, że w przypadku przesyłek częściowych otrzymają Państwo oddzielną fakturę e-mail dla każdej wysłanej paczki.",
        "Dlatego mogą Państwo otrzymać kilka faktur dotyczących jednego zamówienia.",
        "Punkt czasowy wystawienia faktury odpowiada dacie faktury."
    ]
    
    # Координаты для настройки текста снизу
    start_x = 331.7 
    start_y = 3130.0
    line_spacing = 40.0
    
    for i, line in enumerate(bottom_lines):
        _draw_rotated_text(txt_layer, line, (start_x + GLOBAL_X_OFFSET, start_y + i * line_spacing + GLOBAL_Y_OFFSET), f_reg, text_color, -0.7, blur_radius=0, stroke_width=1, letter_spacing=0, noise_strength=0)
    # =================================================

    txt_layer = txt_layer.filter(ImageFilter.GaussianBlur(radius=1.6))
    img = Image.alpha_composite(img, txt_layer).convert('RGB')
    
    from io import BytesIO
    buf = BytesIO()
    img.save(buf, format='JPEG', quality=95)
    return buf.getvalue()

# --- Ветка Чек 2 ---
async def check2_get_product(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    context.user_data["chk2_product"] = update.message.text.strip()
    await update.message.reply_text("Введите итоговую цену (например, 499.00):")
    return STATE_CHECK2_PRICE

async def check2_get_price(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    context.user_data["chk2_price"] = format_price_int(update.message.text.strip())
    await update.message.reply_text("Введите адрес магазина (можно несколько строк, разделяя переносом строки - Shift+Enter):")
    return STATE_CHECK2_ADDRESS

async def check2_get_address(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    context.user_data["chk2_address"] = update.message.text.strip()
    await update.message.reply_text("Введите дату заказа (например, 23.09.2023):")
    return STATE_CHECK2_ORDER_DATE

async def check2_get_order_date(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    context.user_data["chk2_order_date"] = update.message.text.strip()
    await update.message.reply_text("Введите дату высылки/фактуры (например, 25.09.2023):")
    return STATE_CHECK2_DELIVERY_DATE

async def check2_get_delivery_date(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    delivery_date = update.message.text.strip()
    order_date = context.user_data.get("chk2_order_date")
    address = context.user_data.get("chk2_address")
    price = context.user_data.get("chk2_price")
    product = context.user_data.get("chk2_product")
    
    msg = await update.message.reply_text("⏳ Генерирую Чек 2...")
    try:
        image_bytes = await generate_check2(product, price, address, order_date, delivery_date)
        await update.message.reply_photo(photo=image_bytes, caption=f"✅ Готово!\nТовар: {product}\nЦена: {price} zł")
        await msg.delete()
    except Exception as e:
        logger.exception("Check2 generation error")
        await update.message.reply_text(f"❌ Ошибка: {e}")
        
    await start(update, context)
    return ConversationHandler.END

# --- Ветка Чек 3 ---
async def check3_get_product(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    context.user_data["chk3_product"] = update.message.text.strip()
    await update.message.reply_text("Введите итоговую цену (например, 499.00):")
    return STATE_CHECK3_PRICE

async def check3_get_price(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    context.user_data["chk3_price"] = format_price_int(update.message.text.strip())
    await update.message.reply_text("Введите адрес магазина (можно несколько строк, разделяя переносом строки - Shift+Enter):")
    return STATE_CHECK3_ADDRESS

async def check3_get_address(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    context.user_data["chk3_address"] = update.message.text.strip()
    await update.message.reply_text("Введите дату заказа (например, 23.09.2023):")
    return STATE_CHECK3_ORDER_DATE

async def check3_get_order_date(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    context.user_data["chk3_order_date"] = update.message.text.strip()
    await update.message.reply_text("Введите дату высылки/фактуры (например, 25.09.2023):")
    return STATE_CHECK3_DELIVERY_DATE

async def check3_get_delivery_date(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    delivery_date = update.message.text.strip()
    order_date = context.user_data.get("chk3_order_date")
    address = context.user_data.get("chk3_address")
    price = context.user_data.get("chk3_price")
    product = context.user_data.get("chk3_product")
    
    msg = await update.message.reply_text("⏳ Генерирую Чек 3...")
    try:
        image_bytes = await generate_check3(product, price, address, order_date, delivery_date)
        await update.message.reply_photo(photo=image_bytes, caption=f"✅ Готово!\nТовар: {product}\nЦена: {price} zł")
        await msg.delete()
    except Exception as e:
        logger.exception("Check3 generation error")
        await update.message.reply_text(f"❌ Ошибка: {e}")
        
    await start(update, context)
    return ConversationHandler.END

async def generate_check3(product: str, price: str, address: str, order_date: str, delivery_date: str) -> bytes:
    from PIL import Image, ImageDraw, ImageFont, ImageFilter
    
    img = Image.open('check3-remove.jpg').convert('RGBA')
    txt_layer = Image.new('RGBA', img.size, (255, 255, 255, 0))
    d = ImageDraw.Draw(txt_layer)
    
    font_path_bold = "SF-Pro-Display-Bold.otf"
    font_path_reg = "SF-Pro-Text-Regular.otf"
    font_path_semi = "SF-Pro-Display-Semibold.otf"
    
    f_reg = ImageFont.truetype(font_path_reg, 38)
    f_bold = ImageFont.truetype(font_path_bold, 42)
    
    # Шрифты как в чеке 1 для дат и айдишек, но размер дат на 3 больше
    f_date = ImageFont.truetype(font_path_semi, 31)
    f_bold_51 = ImageFont.truetype(font_path_bold, 48)
    f_bold_50 = ImageFont.truetype(font_path_bold, 47)
    f_bold_46 = ImageFont.truetype(font_path_bold, 43)
    f_reg_32 = ImageFont.truetype(font_path_reg, 32)
    f_semi_31 = ImageFont.truetype(font_path_semi, 31)
    
    text_color = (0, 0, 0, 216)
    
    import random
    id_1 = str(random.randint(10000000, 99999999)) # 8 digits
    id_2 = str(random.randint(100000000, 999999999)) # 9 digits
    id_3 = str(random.randint(10000000000, 99999999999)) # 11 digits
    id_4 = str(random.randint(1000000, 9999999)) # 7 digits

    _draw_rotated_text(txt_layer, order_date, (680.0 + GLOBAL_X_OFFSET, 1252.7 + GLOBAL_Y_OFFSET), f_date, text_color, -0.4, blur_radius=0, stroke_width=1, letter_spacing=0, noise_strength=0)
    _draw_rotated_text(txt_layer, delivery_date, (2000.0 + GLOBAL_X_OFFSET, 1232.7 + GLOBAL_Y_OFFSET), f_date, text_color, -0.6, blur_radius=0, stroke_width=1, letter_spacing=0, noise_strength=0)
    _draw_rotated_text(txt_layer, id_1, (2106.7 + GLOBAL_X_OFFSET, 1043.3 + GLOBAL_Y_OFFSET), f_bold_51, text_color, -1.0, blur_radius=0, stroke_width=1, letter_spacing=0, noise_strength=0)
    _draw_rotated_text(txt_layer, id_2, (760.0 + GLOBAL_X_OFFSET, 1176.7 + GLOBAL_Y_OFFSET), f_bold_50, text_color, -1.0, blur_radius=0, stroke_width=1, letter_spacing=0, noise_strength=0)
    _draw_rotated_text(txt_layer, id_3, (2293.3 + GLOBAL_X_OFFSET, 3496.7 + GLOBAL_Y_OFFSET), f_bold_46, text_color, -0.8, blur_radius=0, stroke_width=1, letter_spacing=0, noise_strength=0)
    
    # Новая 5-я айдишка (совпадает с 11-значным id_3)
    _draw_rotated_text(txt_layer, id_3, (1820.0 + GLOBAL_X_OFFSET, 1283.3 + GLOBAL_Y_OFFSET), f_semi_31, text_color, -0.8, blur_radius=0, stroke_width=1, letter_spacing=0, noise_strength=0)
    
    _draw_rotated_text(txt_layer, id_4, (616.7 + GLOBAL_X_OFFSET, 2050.0 + GLOBAL_Y_OFFSET), f_reg_32, text_color, -0.2, blur_radius=0, stroke_width=1, letter_spacing=0, noise_strength=0)

    def draw_rot(x, y, text, font, r):
        y += 7.0
        _draw_rotated_text(txt_layer, text, (x + GLOBAL_X_OFFSET, y + GLOBAL_Y_OFFSET), font, text_color, r, blur_radius=0, stroke_width=1, letter_spacing=0, noise_strength=0)

    def draw_price_rot(x, y, text, font, r):
        base_w = d.textlength("499,00 zł", font=font)
        w = d.textlength(text, font=font)
        draw_rot(x - (w - base_w), y, text, font, r)
        
    lines = [line.strip() for line in address.split('\n') if line.strip()]
    while len(lines) < 3:
        lines.append("")
        
    draw_rot(373.3, 1480.0, lines[0], f_reg, -0.8)
    draw_rot(373.3, 1526.7, lines[1], f_reg, -1.0)
    draw_rot(373.3, 1573.3, lines[2], f_reg, -0.8)
    
    draw_rot(1640.0, 1460.0, lines[0], f_reg, -0.6)
    draw_rot(1640.0, 1503.3, lines[1], f_reg, -0.4)
    draw_rot(1636.7, 1546.7, lines[2], f_reg, -0.8)
    
    price_val = float(price.replace(',', '.').replace(' ', ''))
    price_str = f"{price_val:.2f}".replace('.', ',') + " zł"
    netto = price_val / 1.23
    vat = price_val - netto
    netto_str = f"{netto:.2f}".replace('.', ',') + " zł"
    vat_str = f"{vat:.2f}".replace('.', ',') + " zł"
    
    draw_rot(900.0, 2033.3, product, f_reg, -0.8)
    draw_price_rot(2030.0, 2020.0, price_str, f_reg, -1.2)
    draw_price_rot(2563.3, 2010.0, price_str, f_reg, -1.2)
        
    draw_price_rot(1090.3, 2890.0, netto_str, f_reg, -0.8)
    draw_price_rot(1370.0, 2886.7, vat_str, f_reg, -0.8)
    draw_price_rot(1648.3, 2883.3, price_str, f_reg, -0.8)
    draw_price_rot(2470.0, 2836.7, price_str, f_bold, -1.6)
    
    # === ТЕКСТ СНИЗУ ===
    bottom_lines = [
        "Prosimy pamiętać, że w przypadku przesyłek częściowych otrzymają Państwo oddzielną fakturę e-mail dla każdej wysłanej paczki.",
        "Dlatego mogą Państwo otrzymać kilka faktur dotyczących jednego zamówienia.",
        "Punkt czasowy wystawienia faktury odpowiada dacie faktury."
    ]
    
    # Начальные координаты для текста снизу, можно будет подстроить позже
    start_x = 410.0 
    start_y = 3190.0
    line_spacing = 40.0
    
    for i, line in enumerate(bottom_lines):
        _draw_rotated_text(txt_layer, line, (start_x + GLOBAL_X_OFFSET, start_y + i * line_spacing + GLOBAL_Y_OFFSET), f_reg_32, text_color, -0.8, blur_radius=0, stroke_width=1, letter_spacing=0, noise_strength=0)
    
    txt_layer = txt_layer.filter(ImageFilter.GaussianBlur(radius=1.6))
    img = Image.alpha_composite(img, txt_layer).convert('RGB')
    
    from io import BytesIO
    buf = BytesIO()
    img.save(buf, format='JPEG', quality=95)
    return buf.getvalue()

async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    await update.message.reply_text("❌ Отменено.")
    return ConversationHandler.END

def main():
    app = Application.builder().token(BOT_TOKEN).build()
    
    conv_handler = ConversationHandler(
        entry_points=[
            CommandHandler("start", start),
            CallbackQueryHandler(button_handler, pattern='^mode_')
        ],
        states={
            STATE_NOTE_NAME: [MessageHandler(filters.TEXT & ~filters.COMMAND, note_get_name)],
            STATE_NOTE_ACCOUNT: [MessageHandler(filters.TEXT & ~filters.COMMAND, note_get_account)],
            STATE_RECEIPT_PRODUCT: [MessageHandler(filters.TEXT & ~filters.COMMAND, receipt_get_product)],
            STATE_RECEIPT_PRICE: [MessageHandler(filters.TEXT & ~filters.COMMAND, receipt_get_price)],
            STATE_CHECK1_PRODUCT: [MessageHandler(filters.TEXT & ~filters.COMMAND, check1_get_product)],
            STATE_CHECK1_PRICE: [MessageHandler(filters.TEXT & ~filters.COMMAND, check1_get_price)],
            STATE_CHECK1_ADDRESS: [MessageHandler(filters.TEXT & ~filters.COMMAND, check1_get_address)],
            STATE_CHECK1_ORDER_DATE: [MessageHandler(filters.TEXT & ~filters.COMMAND, check1_get_order_date)],
            STATE_CHECK1_DELIVERY_DATE: [MessageHandler(filters.TEXT & ~filters.COMMAND, check1_get_delivery_date)],
            STATE_CHECK2_PRODUCT: [MessageHandler(filters.TEXT & ~filters.COMMAND, check2_get_product)],
            STATE_CHECK2_PRICE: [MessageHandler(filters.TEXT & ~filters.COMMAND, check2_get_price)],
            STATE_CHECK2_ADDRESS: [MessageHandler(filters.TEXT & ~filters.COMMAND, check2_get_address)],
            STATE_CHECK2_ORDER_DATE: [MessageHandler(filters.TEXT & ~filters.COMMAND, check2_get_order_date)],
            STATE_CHECK2_DELIVERY_DATE: [MessageHandler(filters.TEXT & ~filters.COMMAND, check2_get_delivery_date)],
            STATE_CHECK3_PRODUCT: [MessageHandler(filters.TEXT & ~filters.COMMAND, check3_get_product)],
            STATE_CHECK3_PRICE: [MessageHandler(filters.TEXT & ~filters.COMMAND, check3_get_price)],
            STATE_CHECK3_ADDRESS: [MessageHandler(filters.TEXT & ~filters.COMMAND, check3_get_address)],
            STATE_CHECK3_ORDER_DATE: [MessageHandler(filters.TEXT & ~filters.COMMAND, check3_get_order_date)],
            STATE_CHECK3_DELIVERY_DATE: [MessageHandler(filters.TEXT & ~filters.COMMAND, check3_get_delivery_date)],
        },
        fallbacks=[CommandHandler("cancel", cancel)],
    )
    
    app.add_handler(conv_handler)
    logger.info("Универсальный бот запущен.")
    app.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == "__main__":
    main()
