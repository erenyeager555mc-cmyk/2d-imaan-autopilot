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


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("files", nargs="+", type=Path)
    args = parser.parse_args()
    failed = False
    for file_path in args.files:
        errs = validate_file(file_path)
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
