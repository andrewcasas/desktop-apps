#!/usr/bin/env python3
"""Regenerate icon.png (the app/desktop icon)."""

from PIL import Image, ImageDraw

SIZE = 256
BLUE = (43, 108, 176, 255)
WHITE = (255, 255, 255, 255)
GRAY = (205, 208, 212, 255)
ACCENT = (74, 158, 255, 255)

img = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
d = ImageDraw.Draw(img)

# Rounded-square background
d.rounded_rectangle([8, 8, 248, 248], radius=52, fill=BLUE)

# White document page
d.rounded_rectangle([40, 34, 138, 208], radius=14, fill=WHITE)

# Text lines on the page
for y in (62, 92, 122, 152):
    d.rounded_rectangle([56, y, 122, y + 14], radius=6, fill=GRAY)

# Magnifying glass (scanning the page)
d.ellipse([126, 116, 206, 196], outline=ACCENT, width=13)
d.line([192, 182, 230, 220], fill=ACCENT, width=16)

img.save("icon.png", "PNG")
print("wrote icon.png", img.size)
