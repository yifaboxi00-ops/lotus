"""
Диагностика: рисуем красные крестики на clean.png
ровно в тех координатах, которые дал пользователь.
Открыть результат и сравнить с editor.html
"""
from PIL import Image, ImageDraw

img = Image.open("clean.png").convert("RGB")
draw = ImageDraw.Draw(img)

# Координаты из последнего JSON пользователя
coords = {
    "date":         (427, 245),
    "time":         (427, 259),
    "prod1":        (392, 278),
    "prod2":        (391, 295),
    "price_middle": (457, 310),
    "price_1szt":   (596, 310),
    "price_suma":   (595, 334),
    "price_dozap":  (576, 358),
    "price_karta":  (590, 415),
}

# Рисуем красные крестики размером 10px
for name, (x, y) in coords.items():
    draw.line([(x-5, y), (x+5, y)], fill="red", width=2)
    draw.line([(x, y-5), (x, y+5)], fill="red", width=2)
    draw.text((x+8, y-6), name, fill="red")

img.save("diag_coords.png")
print(f"Saved diag_coords.png ({img.size[0]}x{img.size[1]})")
print("Откройте diag_coords.png и editor.html рядом и сравните позиции крестиков")
