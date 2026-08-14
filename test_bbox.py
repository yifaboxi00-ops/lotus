from PIL import ImageFont, ImageDraw, Image
font = ImageFont.truetype("SF-Pro-Text-Regular.otf", 38)
d = ImageDraw.Draw(Image.new('RGB', (100, 100)))
print("bbox la:", d.textbbox((0,0), "Apple airpods pro", font=font, anchor="la"))
print("bbox lt:", d.textbbox((0,0), "Apple airpods pro", font=font, anchor="lt"))
