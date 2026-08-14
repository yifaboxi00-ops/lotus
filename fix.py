import os

files = ['bot.py', 'note_bot.py', 'unified_bot.py']

for f in files:
    with open(f, 'r', encoding='utf-8') as file:
        content = file.read()
    
    content = content.replace('ImageFont.LAYOUT_BASIC', 'ImageFont.Layout.BASIC')
    
    with open(f, 'w', encoding='utf-8') as file:
        file.write(content)

print("Files fixed.")
