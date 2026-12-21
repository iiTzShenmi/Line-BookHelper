import io
import os
import secrets
import time
from pathlib import Path
import re
from PIL import Image, ImageDraw, ImageFont

IMAGE_DIR = Path("data/book_images")
IMAGE_TTL = 24 * 60 * 60


def fetch_image(key):
    if not re.fullmatch("[0-9a-f]{48}", key):
        return None
    path = IMAGE_DIR / (key + ".png")
    try:
        if time.time() < path.stat().st_mtime + IMAGE_TTL:
            return path.read_bytes()
        path.unlink()
    except OSError:
        return None


def publish(data):
    IMAGE_DIR.mkdir(mode=0o700, parents=True, exist_ok=True)
    cutoff = time.time() - IMAGE_TTL
    used = 0
    for path in IMAGE_DIR.glob("*.png"):
        if not re.fullmatch("[0-9a-f]{48}", path.stem):
            continue
        try:
            stat = path.stat()
            if stat.st_mtime <= cutoff:
                path.unlink()
            else:
                used += stat.st_size
        except FileNotFoundError:
            continue  # Another worker removed an expired file.
    if used + len(data) > 512 * 1024 * 1024:
        raise OSError("Image storage full")
    key = secrets.token_hex(24)
    path = IMAGE_DIR / (key + ".png")
    with path.open("xb") as stream:
        stream.write(data)
    return key


PAGE_SIZE = 16


def render(records, page, total, query):
    font = os.getenv("BOOK_FONT", "data/fonts/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc")
    height = 232 + len(records) * 100
    img = Image.new("RGB", (1080, height), "white")
    draw = ImageDraw.Draw(img)
    fonts = {}

    def label(x, y, text, size, width, color="#141414", anchor="mm"):
        text = " ".join(text.split())
        if size not in fonts:
            fonts[size] = ImageFont.truetype(font, size, index=3 if font.endswith(".ttc") else 0)
        face = fonts[size]
        length = draw.textlength(text, font=face)
        if length > width:
            face = face.font_variant(size=max(1, int(size * width / length)))
        draw.text((x, y), text, font=face, fill=color, anchor=anchor)

    pages = (total + PAGE_SIZE - 1) // PAGE_SIZE
    draw.rectangle((460, 0, 1079, 125), fill="#FFEF22")
    label(230, 58, f"共 {total} 筆   {page} / {pages}", 48, 420, "#414141")
    label(770, 55, query, 86, 572)
    draw.rectangle((0, 126, 1079, 231), fill="#393939")
    for x, title in [(115, "Book"), (345, "Page"), (770, "姓名")]:
        label(x, 173, title, 68, 196, "white")
    for i, (name, book, number) in enumerate(records):
        y = 232 + i * 100
        if i % 2:
            draw.rectangle((0, y, 1079, y+99), fill="#F0F4F6")
        label(115, y+44, book, 72, 208)
        label(345, y+44, number, 72, 208)
        label(485, y+44, name, 72, 570, anchor="lm")
        draw.line((0, y+99, 1079, y+99), fill="#ABB5BB", width=2)
    for x in (230, 460):
        draw.line((x, 232, x, height), fill="#ABB5BB", width=2)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    if buf.tell() > 950000:
        raise ValueError("Preview too large")
    return buf.getvalue()


def messages(records, name, start, logger):
    batch = records[start:start + PAGE_SIZE]
    if not batch:
        return "這一批沒有符合的資料。"
    try:
        base = Path("data/managed_endpoint").read_text().strip().removesuffix("/callback")
        key = publish(render(batch, start // PAGE_SIZE + 1, len(records), name))
        url = f"{base}/images/{key}.png"
        result = [dict(type="image", originalContentUrl=url, previewImageUrl=url)]
    except (OSError, ValueError):
        logger.warning("Image unavailable, using text")
        result = [dict(type="text", text="\n\n".join(
            f"{person}\n第 {book} 冊　第 {page} 頁" for person, book, page in batch))]
    if start + PAGE_SIZE < len(records):
        action = dict(type="message", label="下一張", text=f"查詢尺寸 {name} #{start // PAGE_SIZE + 2}")
        result[-1]["quickReply"] = {"items": [{"type": "action", "action": action}]}
    return result
