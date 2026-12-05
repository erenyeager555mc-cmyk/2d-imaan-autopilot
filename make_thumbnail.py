"""Generate a High-CTR 1280x720 16:9 YouTube thumbnail in Hindi/Hinglish."""
import argparse
import base64
import io
import os
import textwrap
from pathlib import Path

from PIL import Image, ImageDraw, ImageEnhance, ImageFont
from playwright.sync_api import sync_playwright


def find_browser() -> str | None:
    import shutil
    for cmd in ("google-chrome", "chromium", "chromium-browser"):
        found = shutil.which(cmd)
        if found:
            return found
    for path in (
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    ):
        if Path(path).exists():
            return path
    return None


def load_hindi_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    # Nirmala.ttc index 1 on Windows; NotoSansDevanagari-Bold on Linux (GitHub Actions)
    nirmala = Path(r"C:\Windows\Fonts\Nirmala.ttc")
    if nirmala.exists():
        return ImageFont.truetype(str(nirmala), size, index=1)
    for fp in (
        "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Bold.ttf",
        "/usr/share/fonts/opentype/noto/NotoSansDevanagari-Bold.ttf",
        "/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf",
        r"C:\Windows\Fonts\impact.ttf",
        r"C:\Windows\Fonts\arialbd.ttf",
    ):
        if Path(fp).exists():
            return ImageFont.truetype(fp, size)
    return ImageFont.load_default()


def try_gemini_art(prompt: str) -> Image.Image | None:
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key or not prompt.strip() or os.environ.get("USE_GEMINI_IMAGE", "").strip() != "1":
        return None
    try:
        from google import genai
        client = genai.Client()
        interaction = client.interactions.create(
            model="gemini-nano-banana-2.1",
            input=prompt,
            response_format={"type": "image"},
            generation_config={"aspect_ratio": "16:9"},
        )
        img_obj = getattr(interaction, "output_image", None)
        if img_obj and getattr(img_obj, "data", None):
            raw = base64.b64decode(img_obj.data) if isinstance(img_obj.data, str) else img_obj.data
            return Image.open(io.BytesIO(raw)).convert("RGB").resize((1280, 720), Image.Resampling.LANCZOS)
    except Exception:
        return None
    return None


def capture_frame(html_path: Path, t: float) -> Image.Image:
    with sync_playwright() as p:
        bexe = find_browser()
        launch_kw = {"headless": True, "args": ["--no-sandbox"]}
        if bexe:
            launch_kw["executable_path"] = bexe
        browser = p.chromium.launch(**launch_kw)
        page = browser.new_page(viewport={"width": 1920, "height": 1080})
        page.goto(html_path.resolve().as_uri(), wait_until="load")
        b64 = page.evaluate(
            "(t) => { window.renderAt(t); return document.querySelector('canvas').toDataURL('image/png').split(',')[1]; }",
            t,
        )
        browser.close()
    return Image.open(io.BytesIO(base64.b64decode(b64))).convert("RGB")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--html", type=Path, required=True)
    parser.add_argument("--time", type=float, default=12.0, help="Primary dramatic frame timestamp")
    parser.add_argument("--time2", type=float, default=None, help="Optional second frame for high-CTR split contrast")
    parser.add_argument("--headline", required=True, help="Short 3-5 word Hindi/Hinglish curiosity hook")
    parser.add_argument("--badge", default="", help="Optional 1-2 word red badge (e.g. सच या झूठ / 5 नाम)")
    parser.add_argument("--art-prompt", default="", help="Optional Gemini 2D cartoon thumbnail prompt")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()

    base = try_gemini_art(args.art_prompt)
    if base is None:
        f1 = capture_frame(args.html, args.time)
        # Crop below top caption bar (y >= 220) so no caption bleeds into the thumbnail
        f1_crop = f1.crop((60, 220, 1860, 1080)).resize((1280, 720), Image.Resampling.LANCZOS)
        if args.time2 is not None:
            f2 = capture_frame(args.html, args.time2)
            f2_crop = f2.crop((60, 220, 1860, 1080)).resize((1280, 720), Image.Resampling.LANCZOS)
            base = Image.new("RGB", (1280, 720))
            base.paste(f1_crop.crop((0, 0, 640, 720)), (0, 0))
            base.paste(f2_crop.crop((640, 0, 1280, 720)), (640, 0))
            split_draw = ImageDraw.Draw(base)
            split_draw.line([(640, 0), (640, 720)], fill=(255, 224, 48), width=10)
        else:
            base = f1_crop

    base = ImageEnhance.Contrast(base).enhance(1.18)
    base = ImageEnhance.Color(base).enhance(1.22)

    # High-CTR bottom/left dark gradient scrim for instant mobile readability
    overlay = Image.new("RGBA", (1280, 720), (0, 0, 0, 0))
    odraw = ImageDraw.Draw(overlay)
    for y in range(360, 720):
        alpha = int(225 * ((y - 360) / 360) ** 1.15)
        odraw.line([(0, y), (1280, y)], fill=(8, 10, 18, alpha))
    for x in range(0, 680):
        alpha = int(170 * (1 - x / 680) ** 1.4)
        odraw.line([(x, 0), (x, 720)], fill=(8, 10, 18, alpha))
    comp = Image.alpha_composite(base.convert("RGBA"), overlay).convert("RGB")

    draw = ImageDraw.Draw(comp)
    # Subtle glowing gold outer frame for high-CTR visual pop
    draw.rectangle([(6, 6), (1273, 713)], outline=(255, 215, 45), width=8)

    if args.badge.strip():
        bfont = load_hindi_font(42)
        bbox = draw.textbbox((0, 0), args.badge.strip(), font=bfont)
        bw, bh = bbox[2] - bbox[0], bbox[3] - bbox[1]
        pad_x, pad_y = 24, 16
        draw.rounded_rectangle([(44, 36), (44 + bw + pad_x * 2, 36 + bh + pad_y * 2)], radius=14, fill=(220, 38, 38), outline=(255, 255, 255), width=4)
        draw.text((44 + pad_x - bbox[0], 36 + pad_y - bbox[1]), args.badge.strip(), font=bfont, fill=(255, 255, 255))

    font = load_hindi_font(86)
    lines = textwrap.wrap(args.headline.strip(), width=18)[:3]
    y = 720 - 52 - len(lines) * 106
    for idx, line in enumerate(lines):
        color = (255, 224, 48) if idx % 2 == 0 else (255, 255, 255)
        draw.text((54, y + 6), line, font=font, fill=(0, 0, 0))
        draw.text((48, y), line, font=font, fill=color, stroke_width=8, stroke_fill=(0, 0, 0))
        y += 106

    args.out.parent.mkdir(parents=True, exist_ok=True)
    comp.save(args.out, format="PNG")
    print(f"THUMBNAIL={args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
