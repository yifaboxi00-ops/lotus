import sys
import codecs
sys.stdout = codecs.getwriter('utf-8')(sys.stdout.buffer, 'strict')

from PIL import ImageFont, __version__ as pil_version
from PIL import features

def check_metrics():
    print("Pillow Version:", pil_version)
    print("Raqm supported:", features.check_feature('raqm'))
    print("FreeType version:", features.version_codec('freetype2'))
    
    font_reg = ImageFont.truetype("SF-Pro-Text-Regular.otf", 38)
    font_reg_basic = ImageFont.truetype("SF-Pro-Text-Regular.otf", 38, layout_engine=ImageFont.LAYOUT_BASIC)
    
    print("Length (default):", font_reg.getlength("499,00 zł"))
    print("Length (BASIC):", font_reg_basic.getlength("499,00 zł"))
    print("Metrics (default):", font_reg.getmetrics())
    print("Metrics (BASIC):", font_reg_basic.getmetrics())
    
    # Let's check string with spaces
    text = "ul. Marszałkowska 104/122"
    print("Length text (default):", font_reg.getlength(text))
    print("Length text (BASIC):", font_reg_basic.getlength(text))

check_metrics()
