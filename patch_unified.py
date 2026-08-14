import os

with open('unified_bot.py', 'r', encoding='utf-8') as f:
    content = f.read()

# 1. Insert os_safe_text right before _draw_rotated_text
os_safe_text_code = """
def os_safe_text(d, xy, text, font, **kwargs):
    metrics_map = {
        ('Merchant Copy.ttf', 40): (23, 4),
        ('Merchant Copy.ttf', 28): (17, 3),
        ('Merchant Copy.ttf', 68): (39, 7),
        ('Merchant Copy.ttf', 46): (27, 5),
        ('SF-Pro-Text-Regular.otf', 32): (31, 8),
        ('SF-Pro-Display-Bold.otf', 36): (35, 9),
        ('SF-Pro-Text-Regular.otf', 38): (37, 10),
        ('SF-Pro-Display-Bold.otf', 42): (40, 11),
    }
    fpath = ""
    try:
        fpath = os.path.basename(font.path)
    except:
        pass
    win_asc = metrics_map.get((fpath, getattr(font, 'size', 0)), font.getmetrics())[0]
    
    if kwargs.get('anchor') is None:
        kwargs['anchor'] = 'ls'
        xy = (xy[0], xy[1] + win_asc)
    elif kwargs.get('anchor') == 'lt':
        kwargs['anchor'] = 'ls'
        xy = (xy[0], xy[1] + win_asc)
        
    d.text(xy, text, font=font, **kwargs)

"""

# Let's replace `d.text` with `os_safe_text(d, ` where d is an ImageDraw instance.
# We have a few usages of `d.text`. Let's carefully replace them.
# First, add os_safe_text before _draw_rotated_text
if "def os_safe_text" not in content:
    content = content.replace("def _draw_rotated_text", os_safe_text_code + "def _draw_rotated_text")

# In _draw_rotated_text, change getmetrics
content = content.replace(
    "ascent, descent = font.getmetrics()",
    """try:
        fpath = os.path.basename(font.path)
    except:
        fpath = ""
    metrics_map = {
        ('Merchant Copy.ttf', 40): (23, 4),
        ('Merchant Copy.ttf', 28): (17, 3),
        ('Merchant Copy.ttf', 68): (39, 7),
        ('Merchant Copy.ttf', 46): (27, 5),
        ('SF-Pro-Text-Regular.otf', 32): (31, 8),
        ('SF-Pro-Display-Bold.otf', 36): (35, 9),
        ('SF-Pro-Text-Regular.otf', 38): (37, 10),
        ('SF-Pro-Display-Bold.otf', 42): (40, 11),
    }
    ascent, descent = metrics_map.get((fpath, getattr(font, 'size', 0)), font.getmetrics())"""
)

# Now replace `d.text(` with `os_safe_text(d, `
# We need to make sure we only replace calls where `d` is the ImageDraw object.
content = content.replace("d.text((", "os_safe_text(d, (")

# Check for check_html_overlay.py or something? No, just unified_bot.py
with open('unified_bot.py', 'w', encoding='utf-8') as f:
    f.write(content)

print("unified_bot.py patched.")
