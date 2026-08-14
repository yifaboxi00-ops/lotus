import cv2
import numpy as np

img = cv2.imread('photo_3_2026-04-26_16-36-14.jpg')

# На фото 3 чек расположен под углом.
# Мы возьмем небольшой кусок чистой бумаги с чека (например, справа или снизу)
# и размножим его (Seamless Clone или просто наложение с размытием краев) на места с текстом.

# Примерные координаты чистого участка бумаги на photo_3 (надо проверить)
# Координаты (y1:y2, x1:x2) - нужно взять чистый кусок. Допустим, пустое место:
patch = img[340:390, 480:550]  

if patch.shape[0] > 0 and patch.shape[1] > 0:
    patch = cv2.resize(patch, (100, 50)) # усредняем/масштабируем

    # Области для затирки (улучшенные координаты для photo_3)
    # y, x, h, w
    regions = [
        (160, 310, 30, 320), # Date, Time, Trans
        (190, 310, 40, 350), # Product lines
        (230, 310, 85, 380), # Prices
    ]

    cleaned = img.copy()

    for (y, x, h, w) in regions:
        # Изменяем размер патча под нужный регион
        resized_patch = cv2.resize(patch, (w, h))
        
        # Накладываем поверх с помощью Poisson Blending (Seamless Clone)
        mask = 255 * np.ones((h, w), resized_patch.dtype)
        center = (x + w // 2, y + h // 2)
        
        try:
            cleaned = cv2.seamlessClone(resized_patch, cleaned, mask, center, cv2.NORMAL_CLONE)
        except Exception as e:
            # Fallback
            cleaned[y:y+h, x:x+w] = resized_patch

    cv2.imwrite('template_seamless.jpg', cleaned)
    print("Saved template_seamless.jpg")
else:
    print("Patch is empty")
