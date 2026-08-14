import asyncio
import unified_bot
from PIL import Image

async def test():
    print("Generating check2...")
    img_bytes = await unified_bot.generate_check2("Apple airpods pro", "499.00", "Russia\nMiscow\n10000")
    with open("test_check2.jpg", "wb") as f:
        f.write(img_bytes)
    print("Saved to test_check2.jpg")

asyncio.run(test())
