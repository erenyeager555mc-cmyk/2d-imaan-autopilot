"""Generate a High-CTR 1280x720 16:9 YouTube thumbnail via Gemini (using style references) with frame-capture fallback."""
import argparse
import base64
import io
import os
import textwrap
from pathlib import Path

from PIL import Image, ImageDraw, ImageEnhance, ImageFont
from playwright.sync_api import sync_playwright

BASE_DIR = Path(__file__).resolve().parent
DEFAULT_REFS = [
    BASE_DIR / "assets" / "thumb_ref_1.jpg",
    BASE_DIR / "assets" / "thumb_ref_2.jpg",
]
IMAGE_MODELS = (
    "gemini-nano-banana-2.1",
    "gemini-3.1-flash-lite-image",
    "gemini-3-pro-image",
)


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


def _extract_interaction_image(interaction) -> bytes | None:
    img_obj = getattr(interaction, "output_image", None)
    if img_obj and getattr(img_obj, "data", None):
        return base64.b64decode(img_obj.data) if isinstance(img_obj.data, str) else img_obj.data
    for step in getattr(interaction, "steps", None) or []:
        for content in getattr(step, "content", None) or []:
            if getattr(content, "type", None) == "image" and getattr(content, "data", None):
                data = content.data
                return base64.b64decode(data) if isinstance(data, str) else data
    return None


def _build_thumbnail_prompt(title: str, topic: str = "", custom_prompt: str = "") -> str:
    subject = title.strip() or topic.strip()
    extra = f" Extra visual note: {custom_prompt.strip()}" if custom_prompt.strip() else ""
    return (
        f'Create a high-CTR 16:9 YouTube thumbnail for this video titled: "{subject}". '
        "Use the attached reference thumbnails strictly as the visual style guide: clean bold 2D comic cartoon "
        "illustration with thick crisp black ink outlines, vibrant high-contrast saturated colors, clear visual "
        "storytelling (dramatic split comparison, mysterious object/scene contrast, or clean illustrated icons), "
        "expressive stylized 2D character/symbol, and large high-contrast bold outlined hook text (only 2 to 4 short "
        "punchy words in Hindi or simple Hinglish/English). Never depict any Prophet or Companion (use symbolic light, "
        "architecture, unseen shadow, or a generic cartoon viewer character). Do NOT copy the old topic text from "
        f"the references—design a completely new thumbnail tailored specifically for this video title.{extra}"
    )


def try_gemini_art(title: str, refs: list[Path], topic: str = "", custom_prompt: str = "") -> Image.Image | None:
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key or os.environ.get("USE_GEMINI_IMAGE", "").strip() == "0":
        return None
    subject = (title or topic or custom_prompt).strip()
    if not subject:
        return None

    ref_paths = [p for p in refs if p.exists()]
    prompt = _build_thumbnail_prompt(subject, topic=topic, custom_prompt=custom_prompt)

    try:
        from google import genai
        from google.genai import types
    except Exception as exc:
        print(f"Gemini SDK import failed for thumbnail: {exc}", flush=True)
        return None

    client = genai.Client(http_options={"api_version": "v1beta"})

    # 1. Interactions API (Nano Banana 2.1 primary + fallbacks)
    inter_input: list[dict] = [{"type": "text", "text": prompt}]
    for rp in ref_paths:
        mime = "image/png" if rp.suffix.lower() == ".png" else "image/jpeg"
        inter_input.append(
            {"type": "image", "data": base64.b64encode(rp.read_bytes()).decode("utf-8"), "mime_type": mime}
        )

    for model in IMAGE_MODELS:
        try:
            print(f"[Thumbnail] Generating 16:9 art with {model} (interactions)...", flush=True)
            interaction = client.interactions.create(
                model=model,
                input=inter_input,
                response_format={"type": "image", "aspect_ratio": "16:9"},
            )
            raw = _extract_interaction_image(interaction)
            if raw:
                print(f"THUMB_ENGINE=gemini:{model}", flush=True)
                return Image.open(io.BytesIO(raw)).convert("RGB").resize((1280, 720), Image.Resampling.LANCZOS)
        except Exception as exc:
            print(f"[Thumbnail] {model} (interactions) failed: {str(exc).splitlines()[0][:180]}", flush=True)

    # 2. GenerateContent fallback (e.g. if an image model requires GenerateContent ImageConfig)
    gc_contents: list = [prompt]
    for rp in ref_paths:
        mime = "image/png" if rp.suffix.lower() == ".png" else "image/jpeg"
        gc_contents.append(types.Part.from_bytes(data=rp.read_bytes(), mime_type=mime))

    for model in ("gemini-3.1-flash-lite-image", "gemini-nano-banana-2.1", "gemini-3-pro-image"):
        try:
            print(f"[Thumbnail] Generating 16:9 art with {model} (generate_content)...", flush=True)
            res = client.models.generate_content(
                model=model,
                contents=gc_contents,
                config=types.GenerateContentConfig(
                    response_modalities=["IMAGE"],
                    image_config=types.ImageConfig(aspect_ratio="16:9"),
                ),
            )
            for part in getattr(res, "parts", None) or []:
                inline = getattr(part, "inline_data", None)
                if inline and getattr(inline, "data", None):
                    raw = base64.b64decode(inline.data) if isinstance(inline.data, str) else inline.data
                    print(f"THUMB_ENGINE=gemini:{model}", flush=True)
                    return Image.open(io.BytesIO(raw)).convert("RGB").resize((1280, 720), Image.Resampling.LANCZOS)
        except Exception as exc:
            print(f"[Thumbnail] {model} (generate_content) failed: {str(exc).splitlines()[0][:180]}", flush=True)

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
    parser.add_argument("--title", default="", help="Full video title passed to Gemini for thumbnail generation")
    parser.add_argument("--topic", default="", help="Optional video topic")
    parser.add_argument("--refs", nargs="*", type=Path, default=None, help="Optional reference image paths")
    parser.add_argument("--time", type=float, default=12.0, help="Primary dramatic frame timestamp")
    parser.add_argument("--time2", type=float, default=None, help="Optional second frame for high-CTR split contrast")
    parser.add_argument("--headline", default="", help="Fallback 3-5 word Hindi/Hinglish curiosity hook")
    parser.add_argument("--badge", default="", help="Optional fallback 1-2 word red badge")
    parser.add_argument("--art-prompt", default="", help="Optional extra visual prompt note for Gemini")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()

    refs = list(args.refs) if args.refs else list(DEFAULT_REFS)
    gem_img = try_gemini_art(
        title=args.title or args.headline,
        refs=refs,
        topic=args.topic,
        custom_prompt=args.art_prompt,
    )
    if gem_img is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        gem_img.save(args.out, format="PNG")
        print(f"THUMBNAIL={args.out}")
        return 0

    print("THUMB_ENGINE=frame_fallback", flush=True)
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

    headline_txt = (args.headline or args.title).strip()
    if headline_txt:
        font = load_hindi_font(86)
        lines = textwrap.wrap(headline_txt, width=18)[:3]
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
