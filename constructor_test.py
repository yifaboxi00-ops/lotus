import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import io

# 1. Создаем плоский чек (2D)
def create_flat_receipt(product, price_val, date_str, time_str, name, account):
    # Размеры плоского чека
    w, h = 400, 700
    img = Image.new('RGB', (w, h), (248, 248, 245))  # Цвет бумаги
    draw = ImageDraw.Draw(img)
    
    # Загрузка шрифтов
    try:
        font_reg = ImageFont.truetype("cour.ttf", 15)
        font_bold = ImageFont.truetype("courbd.ttf", 16)
        font_logo = ImageFont.truetype("courbd.ttf", 26)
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

    # Шапка
    center("mediaexpert >", 30, font_logo)
    center("MEDIAEXPERT", 70)
    center("ul. Za Dworcem 1D", 90)
    center("77-400 Zlotow", 110)
    center("NIP 7671011122", 130)
    
    center("RACHUNEK KASOWY", 170, font_bold)
    
    # Данные
    left("Nr Trans.: 789456", 210)
    left(f"Data: {date_str}", 230)
    right(f"Czas: {time_str}", 230)
    
    # Товар
    left(product[:35], 260)
    if len(product) > 35:
        left(product[35:70], 280)
        y = 310
    else:
        y = 290
        
    left(f"Ilość: 1 szt. x Cena: {price_val} zl", y)
    right(f"{price_val} zl", y)
    y += 25
    left("Kwota:", y)
    right(f"{price_val} zl", y)
    
    # Линия
    draw.line([(20, y+20), (w-20, y+20)], fill=(100,100,100), width=1)
    
    y += 35
    left("Suma Brutto:", y)
    right(f"{price_val} zl", y)
    y += 25
    left("Razem do zaplaty:", y, font_bold)
    right(f"{price_val} ZL", y, font_bold)
    
    # Линия
    draw.line([(20, y+25), (w-20, y+25)], fill=(100,100,100), width=1)
    
    # Футер
    y += 40
    left("Sposob platnosci:", y)
    left("Karta kredytowa (Visa)", y+20)
    left("Platnosc karta:", y+40)
    right(f"{price_val} ZL", y+40)
    
    left("Kod kasy: TM-001-RM", y+70)
    left("Kasa nr.: 02", y+90)
    
    # Доп инфа (реквизиты)
    y += 130
    left("Dane do przelewu:", y)
    left(name, y+20)
    left(account, y+40)
    
    return img

# 2. Накладываем на фото с перспективой
def warp_receipt_onto_bg(receipt_pil, bg_path):
    # Загружаем фон
    bg = cv2.imread(bg_path)
    if bg is None:
        # Создаем искусственный фон если нет
        bg = np.zeros((600, 1000, 3), dtype=np.uint8)
        bg[:] = (80, 120, 160)
        
    h_bg, w_bg = bg.shape[:2]
    
    # Исходные координаты плоского чека
    rec_cv = cv2.cvtColor(np.array(receipt_pil), cv2.COLOR_RGB2BGR)
    h_r, w_r = rec_cv.shape[:2]
    src_pts = np.float32([[0, 0], [w_r, 0], [w_r, h_r], [0, h_r]])
    
    # Координаты куда вставить чек на фоне (имитация фото 1)
    # Искажение: верх уже, низ шире, наклон вправо
    dst_pts = np.float32([
        [350, 50],   # Top left
        [620, 90],   # Top right
        [750, 550],  # Bottom right
        [300, 550]   # Bottom left
    ])
    
    # Матрица трансформации
    M = cv2.getPerspectiveTransform(src_pts, dst_pts)
    
    # Искажаем чек
    warped_rec = cv2.warpPerspective(rec_cv, M, (w_bg, h_bg))
    
    # Создаем маску
    mask = np.zeros((h_bg, w_bg), dtype=np.uint8)
    cv2.fillConvexPoly(mask, dst_pts.astype(int), 255)
    
    # Размываем маску для мягких краев
    mask = cv2.GaussianBlur(mask, (5, 5), 0)
    mask_3d = cv2.cvtColor(mask, cv2.COLOR_GRAY2BGR) / 255.0
    
    # Накладываем тень (сдвигаем маску)
    shadow_M = np.float32([[1, 0, 10], [0, 1, 10]])
    shadow_mask = cv2.warpAffine(mask, shadow_M, (w_bg, h_bg))
    bg_with_shadow = bg.copy()
    bg_with_shadow[shadow_mask > 0] = bg_with_shadow[shadow_mask > 0] * 0.6
    
    # Финальное наложение
    result = bg_with_shadow * (1 - mask_3d) + warped_rec * mask_3d
    
    return Image.fromarray(cv2.cvtColor(result.astype(np.uint8), cv2.COLOR_BGR2RGB))

# Тест
if __name__ == "__main__":
    rec = create_flat_receipt("Kingston Fury Beast RAM DDR5 5600MHz", "820,00", "26-04-2026", "13:20", "Beata Wozniak", "91291000060000000003639830")
    
    # Создаем чистый деревянный фон из кусочка оригинального фото
    img = cv2.imread('photo_1_2026-04-26_16-36-14.jpg')
    wood_patch = img[300:500, 50:250] # Чистое дерево
    wood_bg = cv2.resize(wood_patch, (1024, 559)) # Растягиваем/тайлим фон
    cv2.imwrite('wood_bg.jpg', wood_bg)
    
    final = warp_receipt_onto_bg(rec, 'wood_bg.jpg')
    final.save("test_constructor.jpg", quality=95)
    print("Saved test_constructor.jpg")
