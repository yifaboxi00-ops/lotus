from PIL import Image, ImageDraw
import sys

def check_coords():
    img = Image.open('check2-remove.jpg').convert('RGB')
    d = ImageDraw.Draw(img)
    y_curr = 2003.7
    d.line([(0, y_curr), (img.width, y_curr)], fill="red", width=3)
    img.save('check2_redline.jpg')
    print("Saved check2_redline.jpg")

check_coords()
