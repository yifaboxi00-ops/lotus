"""
calibrate.py — утилита для поиска координат текста на шаблоне чека.

Запуск: python calibrate.py
Откроется окно с изображением шаблона.
Кликай в любое место — координаты (x, y) выводятся в консоль.
Скопируй нужные значения в COORDS в bot.py.
"""

import sys
import os

try:
    import tkinter as tk
    from PIL import Image, ImageTk
except ImportError:
    print("Установи зависимости: pip install pillow")
    sys.exit(1)

TEMPLATE_PATH = "template_receipt.jpg"

if not os.path.exists(TEMPLATE_PATH):
    print(f"Шаблон '{TEMPLATE_PATH}' не найден рядом с calibrate.py!")
    sys.exit(1)

img_orig = Image.open(TEMPLATE_PATH).convert("RGB")
W, H = img_orig.size
print(f"Размер шаблона: {W} x {H} пикселей")
print("Кликай по изображению, чтобы узнать координаты.\nЗакрой окно для выхода.\n")

root = tk.Tk()
root.title("Calibrate — кликай для координат")

# Масштабируем для удобства просмотра (если картинка большая)
MAX_DISPLAY = 900
scale = min(MAX_DISPLAY / W, MAX_DISPLAY / H, 1.0)
display_w = int(W * scale)
display_h = int(H * scale)

img_display = img_orig.resize((display_w, display_h), Image.LANCZOS)
tk_img = ImageTk.PhotoImage(img_display)

canvas = tk.Canvas(root, width=display_w, height=display_h, cursor="crosshair")
canvas.pack()
canvas.create_image(0, 0, anchor="nw", image=tk_img)

coord_label = tk.Label(root, text="Кликни на шаблон", font=("Courier", 12), bg="lightyellow")
coord_label.pack(fill="x")

def on_click(event):
    real_x = int(event.x / scale)
    real_y = int(event.y / scale)
    msg = f"(x={real_x}, y={real_y})  →  display({event.x}, {event.y})"
    print(msg)
    coord_label.config(text=msg)
    # Рисуем красную точку на месте клика
    canvas.create_oval(event.x - 4, event.y - 4, event.x + 4, event.y + 4,
                       fill="red", outline="red")

canvas.bind("<Button-1>", on_click)
root.mainloop()
