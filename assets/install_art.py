"""Install the repository add-on icon from the source artwork in assets/.

The icon is the 512x512 PNG the repository add-on ships as
repository.dayanger/icon.png, RGB without alpha, optimized.  The source
stays in assets/ (outside the add-on folder, so it never enters the zip).

Run with: py -3 assets/install_art.py
"""
import os

from PIL import Image

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOURCE = os.path.join(REPO, "assets", "repository_icon.png")
TARGET = os.path.join(REPO, "repository.dayanger", "icon.png")
SIZE = 512


def main():
    image = Image.open(SOURCE)
    print("source:", image.format, image.mode, image.size,
          os.path.getsize(SOURCE), "bytes")
    if image.mode != "RGB":
        image = image.convert("RGB")
    if image.size != (SIZE, SIZE):
        image = image.resize((SIZE, SIZE), Image.LANCZOS)
    image.save(TARGET, "PNG", optimize=True)
    print("icon:", Image.open(TARGET).size, os.path.getsize(TARGET), "bytes")


if __name__ == "__main__":
    main()
