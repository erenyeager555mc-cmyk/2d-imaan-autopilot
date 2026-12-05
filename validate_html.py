"""Validate generated 16:9 2D cartoon HTML files against prompt rules."""
import argparse
import re
import sys
from pathlib import Path

MAX_CHARS = 110_000
FORBIDDEN_PATTERNS = [
    (r"\bMath\.random\s*\(", "Uses Math.random() instead of seeded PRNG"),
    (r"\bperformance\.now\s*\(", "Uses performance.now()"),
    (r"\bDate\.now\s*\(", "Uses Date.now()"),
    (r"\bnew\s+Date\b", "Uses new Date()"),
    (r"https?://", "Contains external URL"),
]
REQUIRED_PATTERNS = [
    (r"1920", "Missing 1920 width for 16:9 landscape"),
    (r"1080", "Missing 1080 height for 16:9 landscape"),
    (r"window\.DURATION\b", "Missing window.DURATION"),
    (r"window\.renderAt\b", "Missing window.renderAt"),
    (r"window\.scheduleSfx\b", "Missing window.scheduleSfx"),
    (r"Voice timing:", "Missing Voice timing status text"),
    (r"Choose voice file", "Missing Choose voice file button"),
    (r"Save video", "Missing Save video button"),
]


def validate_file(path: Path) -> list[str]:
    errors: list[str] = []
    text = path.read_text(encoding="utf-8")
    if len(text) > MAX_CHARS:
        errors.append(f"File length {len(text)} exceeds {MAX_CHARS} chars")
    for pattern, msg in REQUIRED_PATTERNS:
        if not re.search(pattern, text):
            errors.append(msg)
    for pattern, msg in FORBIDDEN_PATTERNS:
        if re.search(pattern, text):
            errors.append(msg)
    return errors


def smoke_test_html(path: Path, wav_path: Path) -> list[str]:
    """Run headless Chromium verification: file upload, measured voice timing, DURATION, and renderAt."""
    errors: list[str] = []
    try:
        from playwright.sync_api import sync_playwright
    except Exception as exc:
        return [f"Playwright unavailable for smoke test: {exc}"]

    page_errors: list[str] = []
    try:
        browser_exe = None
        try:
            from render_pipeline import find_browser
            browser_exe = find_browser()
        except Exception:
            browser_exe = None
        launch_kw = {
            "headless": True,
            "args": ["--autoplay-policy=no-user-gesture-required", "--no-sandbox"],
        }
        if browser_exe:
            launch_kw["executable_path"] = browser_exe
        with sync_playwright() as p:
            browser = p.chromium.launch(**launch_kw)
            page = browser.new_page(viewport={"width": 1920, "height": 1080})
            page.on("pageerror", lambda err: page_errors.append(str(err)))
            page.goto(path.resolve().as_uri(), wait_until="load")

            has_input = page.locator('input[type="file"]').count()
            if has_input == 0:
                errors.append("Missing <input type='file'> element for voice upload")
            else:
                page.locator('input[type="file"]').first.set_input_files(str(wav_path.resolve()))
                try:
                    page.wait_for_function(
                        "() => /voice timing:\\s*measured/i.test(document.body.textContent || '')",
                        timeout=30000,
                    )
                except Exception as exc:
                    body_txt = (page.evaluate("() => (document.body.innerText || '').slice(0, 400)") or "").strip()
                    errors.append(f"Did not reach 'Voice timing: measured' within 30s ({exc}); body text: {body_txt!r}")

            dur = float(page.evaluate("Number(window.DURATION) || 0"))
            if dur <= 0:
                errors.append(f"window.DURATION invalid after audio load ({dur})")
            else:
                try:
                    page.evaluate(
                        """(d) => {
                          if (typeof window.renderAt !== 'function') throw new Error('Missing window.renderAt');
                          if (!document.querySelector('canvas')) throw new Error('Missing <canvas>');
                          for (let i = 0; i <= 5; i++) window.renderAt((d * i) / 5);
                        }""",
                        dur,
                    )
                except Exception as exc:
                    errors.append(f"renderAt smoke test failed: {exc}")
            browser.close()
    except Exception as exc:
        errors.append(f"Chromium smoke test crashed: {exc}")

    if page_errors:
        errors.append("Uncaught JS pageerror(s): " + "; ".join(page_errors[:5]))
    return errors


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("files", nargs="+", type=Path)
    parser.add_argument("--wav", type=Path, default=None, help="Optional WAV to smoke-test Voice timing: measured in headless Chromium")
    args = parser.parse_args()
    failed = False
    for file_path in args.files:
        errs = validate_file(file_path)
        if not errs and args.wav is not None:
            errs.extend(smoke_test_html(file_path, args.wav))
        if errs:
            failed = True
            print(f"FAIL {file_path}:")
            for err in errs:
                print(f"  - {err}")
        else:
            print(f"OK {file_path} ({file_path.stat().st_size} bytes)")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
