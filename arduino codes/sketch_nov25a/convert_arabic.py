
from PIL import Image, ImageDraw, ImageFont
import arabic_reshaper
from bidi.algorithm import get_display

# Dimensions
TITLE_SIZE = (260, 65)
BUTTON_SIZE = (150, 55)
SUBJECT_SIZE = (180, 48)

# Couleurs
CREAM = (255, 244, 218)
DARK = (32, 54, 83)
TURQUOISE = (84, 199, 181)
BLUE = (108, 143, 232)
WHITE = (255, 255, 255)

FONT_PATH = r"C:\Windows\Fonts\arial.ttf"


def prepare_arabic(text):
    return get_display(arabic_reshaper.reshape(text))


def create_text_image(text, size, bg_color, text_color,
                      font_size, filename):

    image = Image.new("RGB", size, bg_color)
    draw = ImageDraw.Draw(image)

    font = ImageFont.truetype(FONT_PATH, font_size)
    arabic_text = prepare_arabic(text)

    bbox = draw.textbbox((0, 0), arabic_text, font=font)
    text_width = bbox[2] - bbox[0]
    text_height = bbox[3] - bbox[1]

    x = (size[0] - text_width) // 2 - bbox[0]
    y = (size[1] - text_height) // 2 - bbox[1]

    draw.text((x, y), arabic_text, font=font, fill=text_color)
    image.save(filename)
    return image


def to_rgb565(pixel):
    r, g, b = pixel
    return ((r & 0xF8) << 8) | ((g & 0xFC) << 3) | (b >> 3)


def write_array(file, name, image):
    width, height = image.size

    file.write(f"#define {name.upper()}_WIDTH {width}\n")
    file.write(f"#define {name.upper()}_HEIGHT {height}\n")

    file.write(
        f"const uint16_t {name}[{width * height}] PROGMEM = {{\n"
    )

    for y in range(height):
        pixels = [
            to_rgb565(image.getpixel((x, y)))
            for x in range(width)
        ]

        for i in range(0, width, 12):
            line = ", ".join(
                f"0x{p:04X}" for p in pixels[i:i + 12]
            )
            file.write("  " + line + ",\n")

    file.write("};\n\n")


# Images existantes
title = create_text_image(
    "ديما القدام", TITLE_SIZE, CREAM, DARK,
    42, "project_name.png"
)

button = create_text_image(
    "ابدأ", BUTTON_SIZE, TURQUOISE, WHITE,
    38, "start_button.png"
)

# Nouvelles images des matières
arabic_subject = create_text_image(
    "العربية", SUBJECT_SIZE, TURQUOISE, WHITE,
    30, "subject_arabic.png"
)

math_subject = create_text_image(
    "الرياضيات", SUBJECT_SIZE, BLUE, WHITE,
    30, "subject_math.png"
)

# Génération du fichier header
with open("arabic_texts.h", "w", encoding="utf-8") as f:
    f.write("#ifndef ARABIC_TEXTS_H\n#define ARABIC_TEXTS_H\n\n")
    f.write("#include <Arduino.h>\n#include <pgmspace.h>\n\n")

    write_array(f, "project_name", title)
    write_array(f, "start_button", button)
    write_array(f, "subject_arabic", arabic_subject)
    write_array(f, "subject_math", math_subject)

    f.write("#endif\n")

print("arabic_texts.h generated successfully!")
