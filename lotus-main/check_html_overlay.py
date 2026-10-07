from PIL import Image, ImageDraw, ImageFont
img = Image.open('clean.png')
d = ImageDraw.Draw(img)
# Draw a red line at Y=278 to see where the user's Y=278 actually is on the background!
d.line([(300, 278), (700, 278)], fill='red', width=1)
img.save('check_y278.png')
