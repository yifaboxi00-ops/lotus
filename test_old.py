import asyncio
import unified_bot
from PIL import Image

async def test_old():
    # Replace os_safe_text temporarily with d.text
    old_os_safe = unified_bot.os_safe_text
    def dummy(d, xy, text, font, **kwargs):
        # The old way was just d.text without anchor
        if 'anchor' in kwargs: del kwargs['anchor']
        d.text(xy, text, font=font, **kwargs)
    
    unified_bot.os_safe_text = dummy
    print("Generating check2 old...")
    img_bytes = await unified_bot.generate_check2("Apple airpods pro", "499.00", "Russia\nMiscow\n10000")
    with open("test_check2_old.jpg", "wb") as f:
        f.write(img_bytes)
    print("Saved to test_check2_old.jpg")
    
    # compare
    img1 = Image.open("test_check2.jpg")
    img2 = Image.open("test_check2_old.jpg")
    import numpy as np
    diff = np.sum(np.abs(np.array(img1) - np.array(img2)))
    print("Difference:", diff)

asyncio.run(test_old())
