"""Make every icon file from the drawing in ui/logo.py.

Run: python build/make_icon.py
  -> assets/icon.ico           (PC app, installer and shortcuts)
  -> mobile/assets/icon/*.png  (then, in mobile/: dart run flutter_launcher_icons)
"""

import os
import sys

from PIL import Image

PROJECT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT)

from ui import logo  # noqa: E402

SIZES = (16, 20, 24, 32, 40, 48, 64, 128, 256)


def to_pil(image):
    image = image.convertToFormat(image.Format.Format_RGBA8888)
    size = (image.width(), image.height())
    return Image.frombytes("RGBA", size, bytes(image.constBits()))


def pc_icon(size):
    """Drawn large, then shrunk. Tiny ones get bigger triangles."""

    zoom = 1.3 if size <= 24 else 1.15 if size <= 48 else 1.0
    large = to_pil(logo.icon_image(size * 8, rounded=True, zoom=zoom))
    return large.resize((size, size), Image.Resampling.LANCZOS)


def spread_colours(mark):
    """Give the see-through pixels around the mark its own colours. They stay
    invisible, but flutter_launcher_icons mixes them in when it shrinks the
    picture, and black ones leave a dark line around the triangles."""

    alpha = mark.getchannel("A")
    solid = alpha.point(lambda value: 255 if value > 127 else 0)
    colours = Image.new("RGB", mark.size)
    for distance in (24, 16, 8, 4, 2, 1, 0):
        for x in (-distance, 0, distance):
            for y in (-distance, 0, distance):
                colours.paste(mark.convert("RGB"), (x, y), solid)
    colours.putalpha(alpha)
    return colours


def main():
    images = [pc_icon(size) for size in SIZES]
    target = os.path.join(PROJECT, "assets", "icon.ico")
    os.makedirs(os.path.dirname(target), exist_ok=True)
    images[-1].save(
        target, sizes=[(size, size) for size in SIZES], append_images=images[:-1]
    )

    phone = os.path.join(PROJECT, "mobile", "assets", "icon")
    to_pil(logo.icon_image(1024)).convert("RGB").save(os.path.join(phone, "icon.png"))
    to_pil(logo.background_image(1024)).convert("RGB").save(
        os.path.join(phone, "background.png")
    )
    spread_colours(to_pil(logo.mark_image(1024))).save(
        os.path.join(phone, "foreground.png")
    )
    print("saved", target, "and", phone)


if __name__ == "__main__":
    main()
