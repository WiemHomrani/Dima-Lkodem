"""Render shaped Arabic text into compact 4-bit alpha bitmaps for the ESP32."""
import struct
from pathlib import Path

import arabic_reshaper
from bidi.algorithm import get_display
from PIL import Image, ImageDraw, ImageFont


MAGIC = b"DAR1"
FONT_PATH = Path(r"C:\Windows\Fonts\arial.ttf")
SCALE = 2


class ArabicTextError(ValueError):
    pass


def _visual_text(text):
    return get_display(arabic_reshaper.reshape(text))


def _measure(draw, text, font):
    bbox = draw.textbbox((0, 0), text, font=font)
    return bbox, bbox[2] - bbox[0], bbox[3] - bbox[1]


def _wrap(text, draw, font, max_width):
    words = text.split()
    if not words:
        raise ArabicTextError("Arabic text bitmap source is empty")
    lines = []
    line = ""
    for word in words:
        candidate = f"{line} {word}".strip()
        _, width, _ = _measure(draw, _visual_text(candidate), font)
        if width <= max_width:
            line = candidate
        elif line:
            lines.append(line)
            line = word
            _, width, _ = _measure(draw, _visual_text(line), font)
            if width > max_width:
                raise ArabicTextError("Arabic word is wider than its display area")
        else:
            raise ArabicTextError("Arabic word is wider than its display area")
    if line:
        lines.append(line)
    return lines


def render_text_bitmap(text, width, height, font_sizes):
    """Return DAR1 data: dimensions followed by row-padded 4-bit alpha."""
    if not isinstance(text, str) or not text.strip():
        raise ArabicTextError("Arabic text bitmap source is empty")
    if not FONT_PATH.is_file():
        raise ArabicTextError(f"Arabic font not found: {FONT_PATH}")

    canvas_width, canvas_height = width * SCALE, height * SCALE
    chosen = None
    measure_image = Image.new("L", (1, 1))
    measure_draw = ImageDraw.Draw(measure_image)
    for size in font_sizes:
        font = ImageFont.truetype(str(FONT_PATH), size * SCALE)
        try:
            lines = _wrap(text, measure_draw, font, canvas_width)
        except ArabicTextError:
            continue
        bounds = [_measure(measure_draw, _visual_text(line), font)[0] for line in lines]
        line_heights = [box[3] - box[1] for box in bounds]
        line_gap = max(2, size // 5) * SCALE
        total_height = sum(line_heights) + line_gap * (len(lines) - 1)
        if total_height <= canvas_height:
            chosen = (font, lines, bounds, line_heights, line_gap, total_height)
            break
    if chosen is None:
        raise ArabicTextError("Arabic text does not fit the configured display area")

    font, lines, bounds, line_heights, line_gap, total_height = chosen
    mask = Image.new("L", (canvas_width, canvas_height), 0)
    draw = ImageDraw.Draw(mask)
    y = (canvas_height - total_height) // 2
    for line, bbox, line_height in zip(lines, bounds, line_heights):
        visual = _visual_text(line)
        line_width = bbox[2] - bbox[0]
        x = (canvas_width - line_width) // 2 - bbox[0]
        draw.text((x, y - bbox[1]), visual, font=font, fill=255)
        y += line_height + line_gap

    mask = mask.resize((width, height), Image.Resampling.LANCZOS)
    output = bytearray(struct.pack("<4sHH", MAGIC, width, height))
    for row in range(height):
        for x in range(0, width, 2):
            high = mask.getpixel((x, row)) >> 4
            low = (mask.getpixel((x + 1, row)) >> 4) if x + 1 < width else 0
            output.append((high << 4) | low)

    return bytes(output)


def write_text_bitmap(text, path, width, height, font_sizes):
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(render_text_bitmap(text, width, height, font_sizes))
    return target
