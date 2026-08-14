import math
from PIL import Image, ImageDraw, ImageFont

def draw_old(base_img, text, xy, font, fill, angle_deg):
    if abs(angle_deg) < 0.01:
        draw = ImageDraw.Draw(base_img)
        draw.text(xy, text, font=font, fill=fill)
        return
    bbox = font.getbbox(text)
    tw, th = bbox[2] - bbox[0] + 20, bbox[3] - bbox[1] + 20
    txt_layer = Image.new('RGBA', (tw, th), (0, 0, 0, 0))
    d = ImageDraw.Draw(txt_layer)
    d.text((0, 0), text, font=font, fill=fill)
    rotated = txt_layer.rotate(-angle_deg, expand=True, resample=Image.BICUBIC)
    base_img.paste(rotated, (int(xy[0]), int(xy[1])), rotated)

def draw_new(base_img, text, xy, font, fill, angle_deg):
    text_width = font.getlength(text)
    ascent, descent = font.getmetrics()
    text_height = ascent + descent
    W = math.ceil(text_width)
    H = math.ceil(text_height)
    if W == 0 or H == 0: return
    txt_layer = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(txt_layer)
    d.text((0, 0), text, font=font, fill=fill, anchor="lt")
    if abs(angle_deg) < 0.01:
        base_img.paste(txt_layer, (int(round(xy[0])), int(round(xy[1]))), txt_layer)
        return
    theta_ccw = math.radians(-angle_deg)
    rotated = txt_layer.rotate(-angle_deg, expand=True, resample=Image.BICUBIC)
    cos_t = math.cos(theta_ccw)
    sin_t = math.sin(theta_ccw)
    cx, cy = W / 2.0, H / 2.0
    corners = [(-cx, -cy), (cx, -cy), (-cx, cy), (cx, cy)]
    new_corners = [(x * cos_t + y * sin_t, -x * sin_t + y * cos_t) for x, y in corners]
    new_w = max(c[0] for c in new_corners) - min(c[0] for c in new_corners)
    new_h = max(c[1] for c in new_corners) - min(c[1] for c in new_corners)
    tl_new_x = corners[0][0] * cos_t + corners[0][1] * sin_t
    tl_new_y = -corners[0][0] * sin_t + corners[0][1] * cos_t
    px = new_w / 2.0 + tl_new_x
    py = new_h / 2.0 + tl_new_y
    paste_x = xy[0] - px
    paste_y = xy[1] - py
    base_img.paste(rotated, (int(round(paste_x)), int(round(paste_y))), rotated)

font = ImageFont.truetype("cour.ttf", 14)
img = Image.new('RGB', (200, 100), (255, 255, 255))
draw_old(img, "120", (50, 20), font, (255, 0, 0), -0.2)   # Old is RED
draw_new(img, "120", (50, 60), font, (0, 0, 255), -0.2)   # New is BLUE

draw_old(img, "dfsgksdfg", (50, 40), font, (255, 0, 0), 0.0) # RED
draw_new(img, "dfsgksdfg", (50, 80), font, (0, 0, 255), 0.0) # BLUE

img.save("comparison.png")
