"""Рисует аватар и обложку сообщества «Ритм» в научпоп-стиле.

Запуск: python assets/make_images.py
Результат: assets/avatar.png (512×512), assets/cover.png (1200×400).
"""
from __future__ import annotations

import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

BASE = Path(__file__).resolve().parent
FONT_BOLD = Path("C:/Windows/Fonts/arialbd.ttf")
FONT_REGULAR = Path("C:/Windows/Fonts/arial.ttf")

NAVY_TOP = (7, 15, 34)
NAVY_BOTTOM = (13, 34, 66)
CYAN = (72, 230, 224)
CORAL = (255, 122, 89)
AMBER = (255, 200, 90)
WHITE = (240, 248, 255)


def font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    path = FONT_BOLD if bold else FONT_REGULAR
    return ImageFont.truetype(str(path), size)


def gradient(size: tuple[int, int]) -> Image.Image:
    width, height = size
    image = Image.new("RGB", size)
    draw = ImageDraw.Draw(image)
    for y in range(height):
        t = y / max(1, height - 1)
        color = tuple(int(a + (b - a) * t) for a, b in zip(NAVY_TOP, NAVY_BOTTOM))
        draw.line((0, y, width, y), fill=color)
    return image.convert("RGBA")


def grid(image: Image.Image, step: int) -> None:
    layer = Image.new("RGBA", image.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    for x in range(0, image.width, step):
        draw.line((x, 0, x, image.height), fill=(90, 150, 210, 20), width=1)
    for y in range(0, image.height, step):
        draw.line((0, y, image.width, y), fill=(90, 150, 210, 20), width=1)
    image.alpha_composite(layer)


def wave(image: Image.Image, base_y: int, amplitude: int, period: int,
         color: tuple[int, int, int] = CYAN, width: int = 4, alpha: int = 220) -> None:
    layer = Image.new("RGBA", image.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    points = []
    for x in range(0, image.width + 4, 4):
        y = base_y + amplitude * math.sin(x / period)
        points.append((x, y))
    draw.line(points, fill=(*color, 30), width=width + 12, joint="curve")
    draw.line(points, fill=(*color, 80), width=width + 5, joint="curve")
    draw.line(points, fill=(*color, alpha), width=width, joint="curve")
    image.alpha_composite(layer)


def pulse(image: Image.Image, base_y: int, color=CORAL) -> None:
    """Импульс «ритма»: ровная линия с редкими всплесками."""
    layer = Image.new("RGBA", image.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    points: list[tuple[int, int]] = []
    for x in range(0, image.width + 8, 8):
        phase = x % 240
        if 105 < phase < 125:
            y = base_y - 42 * math.sin((phase - 105) / 20 * math.pi)
        elif 150 < phase < 165:
            y = base_y + 14 * math.sin((phase - 150) / 15 * math.pi)
        else:
            y = base_y
        points.append((x, int(y)))
    draw.line(points, fill=(*color, 45), width=9, joint="curve")
    draw.line(points, fill=(*color, 210), width=3, joint="curve")
    image.alpha_composite(layer)


def atom(image: Image.Image, center: tuple[int, int], radius: int, color=CYAN) -> None:
    size = radius * 2
    layer = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    for angle in (0, 60, 120):
        orbit = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        drawer = ImageDraw.Draw(orbit)
        drawer.ellipse(
            (8, radius // 3, size - 8, size - radius // 3),
            outline=(*color, 105), width=3,
        )
        orbit = orbit.rotate(angle, resample=Image.Resampling.BICUBIC)
        layer.alpha_composite(orbit)
    drawer = ImageDraw.Draw(layer)
    drawer.ellipse((radius - 9, radius - 9, radius + 9, radius + 9), fill=(*CORAL, 230))
    drawer.ellipse((radius + radius // 2 - 6, 18, radius + radius // 2 + 6, 30), fill=(*AMBER, 220))
    image.alpha_composite(layer, (center[0] - radius, center[1] - radius))


def chip(image: Image.Image, xy: tuple[int, int], text: str,
         color=CYAN, size: int = 26) -> None:
    face = font(size)
    probe = ImageDraw.Draw(image)
    box = probe.textbbox((0, 0), text, font=face)
    width = box[2] - box[0] + 30
    height = box[3] - box[1] + 22
    layer = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    draw.rounded_rectangle(
        (0, 0, width - 1, height - 1), radius=12,
        fill=(*color, 38), outline=(*color, 140), width=2,
    )
    draw.text((15 - box[0], 11 - box[1]), text, font=face, fill=(*WHITE, 235))
    image.alpha_composite(layer, xy)


def draw_text(image: Image.Image, xy: tuple[int, int], text: str, size: int,
              color=WHITE, bold: bool = True) -> None:
    draw = ImageDraw.Draw(image)
    face = font(size, bold)
    x, y = xy
    draw.text((x + 3, y + 3), text, font=face, fill=(0, 0, 0, 130))
    draw.text((x, y), text, font=face, fill=(*color, 255) if len(color) == 3 else color)


def centered_text(image: Image.Image, center_x: int, y: int, text: str,
                  size: int, color=WHITE, bold: bool = True) -> None:
    face = font(size, bold)
    box = ImageDraw.Draw(image).textbbox((0, 0), text, font=face)
    draw_text(image, (center_x - (box[2] - box[0]) // 2, y), text, size, color, bold)


def make_cover() -> Path:
    image = gradient((1200, 400))
    grid(image, 40)
    wave(image, base_y=305, amplitude=34, period=75, color=CYAN, alpha=190)
    pulse(image, base_y=345)
    atom(image, (1020, 200), 120)
    chip(image, (790, 46), "π")
    chip(image, (890, 300), "E=mc²", color=CORAL, size=24)
    chip(image, (660, 315), "f(x)", color=AMBER, size=24)
    draw_text(image, (64, 92), "УЧЕБНАЯ СТУДИЯ", 60, WHITE)
    draw_text(image, (64, 166), "«РИТМ»", 80, AMBER)
    draw_text(image, (68, 274), "Математика и информатика — научпоп по-простому", 27, CYAN, bold=False)
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((68, 262, 310, 266), radius=2, fill=(*CORAL, 230))
    path = BASE / "cover.png"
    image.convert("RGB").save(path, quality=95)
    return path


def make_avatar() -> Path:
    image = gradient((512, 512))
    grid(image, 32)
    atom(image, (256, 190), 135, color=CYAN)
    wave(image, base_y=415, amplitude=20, period=42, color=CYAN, alpha=200)
    pulse(image, base_y=462)
    centered_text(image, 256, 178, "РИТМ", 112, WHITE)
    centered_text(image, 256, 310, "учебная студия", 34, CYAN, bold=False)
    centered_text(image, 256, 362, "математика · информатика", 19, AMBER, bold=False)
    path = BASE / "avatar.png"
    image.convert("RGB").save(path, quality=95)
    return path


if __name__ == "__main__":
    for result in (make_cover(), make_avatar()):
        print(result)
