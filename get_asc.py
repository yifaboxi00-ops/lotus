from PIL import ImageFont

def get_metrics():
    fonts = [
        ("SF-Pro-Text-Regular.otf", 32),
        ("SF-Pro-Display-Bold.otf", 36),
        ("SF-Pro-Text-Regular.otf", 38),
        ("SF-Pro-Display-Bold.otf", 42),
    ]
    
    for f_path, size in fonts:
        try:
            font = ImageFont.truetype(f_path, size, layout_engine=ImageFont.Layout.BASIC)
            asc, desc = font.getmetrics()
            print(f"{f_path} ({size}): ascender={asc}, descender={desc}")
        except Exception as e:
            print(f"Error loading {f_path} ({size}): {e}")

get_metrics()
