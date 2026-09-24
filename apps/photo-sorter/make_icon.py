#!/usr/bin/env python3
"""Regenerate icon.png (the app/desktop icon)."""

from PIL import Image, ImageDraw

SIZE = 256
BLUE = (43, 108, 176, 255)
WHITE = (255, 255, 255, 255)
SEMI_WHITE = (255, 255, 255, 110)
SUN = (255, 205, 60, 255)
GREEN1 = (80, 170, 95, 255)
GREEN2 = (55, 145, 80, 255)

img = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
d = ImageDraw.Draw(img)

# Rounded-square background
d.rounded_rectangle([8, 8, 248, 248], radius=52, fill=BLUE)

# Back photo card (slightly offset, semi-transparent)
d.rounded_rectangle([52, 44, 172, 172], radius=18, fill=SEMI_WHITE)

# Front photo card
d.rounded_rectangle([40, 64, 168, 192], radius=18, fill=WHITE)

# Landscape inside the front card: a sun and two mountains
d.ellipse([116, 82, 150, 116], fill=SUN)
d.polygon([(54, 176), (98, 112), (140, 176)], fill=GREEN1)
d.polygon([(108, 176), (150, 126), (184, 176)], fill=GREEN2)

# Sort arrow (pointing right, into the "destination")
d.rectangle([176, 120, 200, 136], fill=WHITE)
d.polygon([(200, 104), (228, 128), (200, 152)], fill=WHITE)

img.save("icon.png", "PNG")
print("wrote icon.png", img.size)
