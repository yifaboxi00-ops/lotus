from PIL import Image, ImageDraw, ImageFont
import os

font = ImageFont.truetype("SF-Pro-Text-Regular.otf", 32, layout_engine=ImageFont.Layout.BASIC)
print("Original getmetrics:", font.getmetrics())

img1 = Image.new('RGB', (100, 100), 'white')
d1 = ImageDraw.Draw(img1)
d1.text((50, 50), "Test", font=font, fill='black', anchor="la")
print("Original bbox (la):", d1.textbbox((50, 50), "Test", font=font, anchor="la"))

font.getmetrics = lambda: (100, 100)
img2 = Image.new('RGB', (100, 100), 'white')
d2 = ImageDraw.Draw(img2)
d2.text((50, 50), "Test", font=font, fill='black', anchor="la")
print("Patched bbox (la):", d2.textbbox((50, 50), "Test", font=font, anchor="la"))
