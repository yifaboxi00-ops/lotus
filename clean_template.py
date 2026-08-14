import cv2
import numpy as np

# Загружаем фото
img = cv2.imread('photo_3_2026-04-26_16-36-14.jpg')

# Координаты областей с текстом, которые нужно затереть (x, y, w, h)
# Мы закрасим эти области средним цветом бумаги
regions_to_clean = [
    # Дата и время
    (340, 165, 300, 20),
    # Товар (Kingston...)
    (340, 190, 280, 35),
    # Цена и сумма (Ilość, Kwota, Suma Brutto, Razem)
    (340, 225, 360, 85),
]

cleaned = img.copy()

for (x, y, w, h) in regions_to_clean:
    # Берем пиксели вокруг области для вычисления среднего цвета бумаги
    top_patch = img[max(0, y-5):y, x:x+w]
    bottom_patch = img[y+h:y+h+5, x:x+w]
    
    # Средний цвет
    bg_color = np.median(np.vstack((top_patch, bottom_patch)), axis=(0, 1))
    
    # Закрашиваем
    cv2.rectangle(cleaned, (x, y), (x+w, y+h), bg_color.tolist(), -1)
    
    # Немного размываем края
    patch = cleaned[y-2:y+h+2, x-2:x+w+2]
    cleaned[y-2:y+h+2, x-2:x+w+2] = cv2.GaussianBlur(patch, (5, 5), 0)

cv2.imwrite('test_clean.jpg', cleaned)
print("Saved test_clean.jpg")
