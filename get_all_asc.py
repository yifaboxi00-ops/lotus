from PIL import ImageFont

def get_metrics():
    fonts = [
        ("Merchant Copy.ttf", 40),
        ("Merchant Copy.ttf", 28),
        ("Merchant Copy.ttf", 68),
        ("Merchant Copy.ttf", 46),
        ("SF-Pro-Text-Regular.otf", 32),
        ("SF-Pro-Display-Bold.otf", 36),
        ("SF-Pro-Text-Regular.otf", 38),
        ("SF-Pro-Display-Bold.otf", 42),
    ]
    
    print("MOCK_METRICS = {")
    for f_path, size in fonts:
        try:
            font = ImageFont.truetype(f_path, size, layout_engine=ImageFont.Layout.BASIC)
            asc, desc = font.getmetrics()
            print(f"    ('{f_path}', {size}): ({asc}, {desc}),")
        except Exception as e:
            print(f"Error loading {f_path} ({size}): {e}")
    print("}")

get_metrics()
