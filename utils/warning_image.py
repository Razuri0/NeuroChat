"""Draws the warning for the trap channel: obvious to people, awkward for simple text recognition."""
import io
import math
import random
from pathlib import Path

import matplotlib
from PIL import Image, ImageDraw, ImageFont

FONT = str(Path(matplotlib.get_data_path()) / "fonts/ttf/DejaVuSans-Bold.ttf")
WIDTH, HEIGHT = 1200, 1000
YELLOW, WHITE, RED = (255, 221, 0), (255, 255, 255), (190, 0, 0)


def _wobbly_line(image, text, y, size, color):
    """Draw centred text, each letter slightly turned and shifted."""
    font = ImageFont.truetype(FONT, size)
    while font.getlength(text) > WIDTH - 120:
        size -= 2
        font = ImageFont.truetype(FONT, size)
    x = (WIDTH - font.getlength(text)) / 2
    phase = random.random() * math.tau
    for i, char in enumerate(text):
        advance = font.getlength(char)
        if char != " ":
            pad = size // 2
            tile = Image.new("RGBA", (int(advance) + 2 * pad, size * 2), (0, 0, 0, 0))
            ImageDraw.Draw(tile).text((pad, size // 3), char, font=font, fill=color, stroke_width=3, stroke_fill=(0, 0, 0))
            tile = tile.rotate(random.uniform(-7, 7), resample=Image.Resampling.BICUBIC)
            offset = math.sin(i * 0.6 + phase) * size * 0.07
            image.alpha_composite(tile, (max(0, int(x) - pad), int(y + offset - size // 3)))
        x += advance


def draw_warning() -> io.BytesIO:
    image = Image.new("RGBA", (WIDTH, HEIGHT), RED)
    draw = ImageDraw.Draw(image)
    for x in range(-HEIGHT, WIDTH, 90):  # hazard stripes, only visible as a frame
        draw.polygon([(x, HEIGHT), (x + 45, HEIGHT), (x + 45 + HEIGHT, 0), (x + HEIGHT, 0)], fill=YELLOW)
    draw.rectangle((32, 32, WIDTH - 32, HEIGHT - 32), fill=RED)

    # Stop sign with a hand-drawn "no entry" bar
    cx, cy, r = WIDTH // 2, 165, 105
    corners = [(cx + r * math.cos(math.radians(a + 22.5)), cy + r * math.sin(math.radians(a + 22.5))) for a in range(0, 360, 45)]
    draw.polygon(corners, fill=WHITE)
    draw.polygon([(cx + (px - cx) * 0.9, cy + (py - cy) * 0.9) for px, py in corners], fill=(220, 0, 0))
    draw.rectangle((cx - 65, cy - 18, cx + 65, cy + 18), fill=WHITE)

    _wobbly_line(image, "HIER NICHTS SCHREIBEN!", 300, 78, YELLOW)
    _wobbly_line(image, "Jede Nachricht hier = SOFORT BANN", 410, 52, WHITE)
    _wobbly_line(image, "DO NOT POST HERE!", 535, 92, YELLOW)
    _wobbly_line(image, "Any message here = INSTANT BAN", 660, 56, WHITE)
    _wobbly_line(image, "Falle für gehackte Accounts & Spam-Bots", 790, 40, WHITE)
    _wobbly_line(image, "Trap for hacked accounts & spam bots", 860, 40, WHITE)

    draw = ImageDraw.Draw(image)
    for _ in range(5):  # thin lines through the text
        y, phase, height = random.randint(280, 900), random.random() * math.tau, random.randint(10, 30)
        points = [(x, y + math.sin(x / 90 + phase) * height) for x in range(32, WIDTH - 32, 8)]
        draw.line(points, fill=random.choice([YELLOW, WHITE, (90, 0, 0)]), width=2)

    out = io.BytesIO()
    image.convert("RGB").save(out, "PNG", optimize=True)
    out.seek(0)
    return out
