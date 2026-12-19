from pathlib import Path

from PIL import Image, ImageDraw

OUT = Path(__file__).resolve().parents[1] / "src" / "claude_on_discord" / "ui" / "web"
SIZE = 1024


def draw() -> Image.Image:
    image = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    d = ImageDraw.Draw(image)
    d.rounded_rectangle((32, 32, SIZE - 32, SIZE - 32), radius=232, fill="#6d7cff")
    d.rounded_rectangle((208, 256, 816, 688), radius=176, fill="#ffffff")
    d.polygon([(320, 640), (320, 832), (512, 672)], fill="#ffffff")
    for x in (400, 624):
        d.rounded_rectangle((x - 40, 392, x + 40, 552), radius=40, fill="#14161f")
    return image


if __name__ == "__main__":
    icon = draw()
    icon.resize((256, 256), Image.LANCZOS).save(OUT / "app.png")
    icon.save(OUT / "app.ico", sizes=[(s, s) for s in (16, 20, 24, 32, 40, 48, 64, 128, 256)])
