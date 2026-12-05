"""Cloud autopilot: picks a fresh Hindi topic, generates 16:9 HTML via Gemini, renders MP4 + High-CTR thumbnail."""
import argparse
import datetime
import json
import os
import re
import subprocess
import sys
from pathlib import Path

from google import genai

BASE_DIR = Path(__file__).resolve().parent


def extract_json(text: str) -> dict:
    m = re.search(r"```json\s*(\{.*?\})\s*```", text, re.S)
    raw = m.group(1) if m else text[text.find("{"):text.rfind("}") + 1]
    return json.loads(raw)


def extract_html(text: str) -> str:
    m = re.search(r"```html\s*(<!DOCTYPE html.*?)```", text, re.S | re.I)
    if m:
        return m.group(1).strip()
    idx = text.lower().find("<!doctype html")
    if idx >= 0:
        end = text.lower().rfind("</html>")
        return text[idx:end + 7].strip() if end > idx else text[idx:].strip()
    raise ValueError("Model response did not contain HTML")


def call_gemini(client: genai.Client, prompt: str) -> str:
    for model in ("gemini-3.6-flash", "gemini-3.5-flash", "gemini-3.8-flash", "gemini-4-hydrogen", "gemma-4-31b-it"):
        try:
            print(f"[Gemini] Calling {model}...", flush=True)
            res = client.models.generate_content(model=model, contents=prompt)
            if res.text:
                print(f"[Gemini] {model} succeeded ({len(res.text)} chars)", flush=True)
                return res.text
        except Exception as exc:
            print(f"Model {model} failed ({str(exc).splitlines()[0][:180]}), trying fallback...", file=sys.stderr, flush=True)
    raise RuntimeError("All Gemini models failed")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-dir", type=Path, required=True)
    args = parser.parse_args()

    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY is required for cloud autopilot")

    run_dir = args.run_dir.resolve()
    run_dir.mkdir(parents=True, exist_ok=True)
    history = json.loads((BASE_DIR / "topic_history.json").read_text(encoding="utf-8"))
    past_topics = [v.get("topic", "") for v in history.get("published_videos", [])]
    how_to = (BASE_DIR / "HOW_TO_MAKE_VIDEO.md").read_text(encoding="utf-8")
    template = (BASE_DIR / "prompt_template.md").read_text(encoding="utf-8")

    client = genai.Client(http_options={"timeout": 180000})

    print("[STAGE 1/4] Generating Hindi documentary plan...", flush=True)
    plan_prompt = f"""You are producing today's video for the YouTube channel "2D Imaan" (Hindi Islamic documentary animation, @TheVisualDeen style).

ALREADY PUBLISHED TOPICS (DO NOT REPEAT):
{json.dumps(past_topics, ensure_ascii=False, indent=2)}

PRODUCTION RULES SUMMARY:
{how_to}

Create a fresh, viral OUTLIER 16:9 Hindi documentary topic (2 to 3 minutes long, ~260-340 words of spoken narration).
Pick ONLY proven high-CTR outlier angles (not random generic reminders):
- Eschatology & End-Times mysteries (e.g. Sur-e-Israfil, Yajuj Majuj, Imam Mahdi signs, Euphrates drying)
- Unseen Realm & Psychological Traps (e.g. "99% Fall Into This Trap of Shaytan", Waswas vs OCD, Jinn protection)
- Dramatic Downfalls of Past Nations & Timeline Deep-Dives (e.g. Firaun, Namrud, Qarun, Aad, Samood, Final Hours)
- Levels of Iman / Curiosity-Gap Self-Audits (e.g. "99% Stuck at Level 2")
Start with a razor-sharp 3-to-5 second curiosity-gap HOOK in the very first sentence.
Never depict Prophets or Companions (use respectful golden light/POV in visuals).
Return ONLY valid JSON inside ```json ... ``` with these exact keys:
- "topic": short English/Hindi topic label for history tracking
- "title": high-CTR YouTube Title in Hindi/Hinglish (under 85 chars)
- "description": compelling Hindi/Hinglish YouTube description ending with ONLY 2 to 3 focused hashtags (e.g. #2DImaan #IslamicReminder #ShaytanTraps)
- "tags": array of 8-12 relevant YouTube search tags
- "thumbnail_headline": short 2-4 word high-CTR curiosity hook in Devanagari Hindi (e.g. "99% फंस जाते हैं!")
- "thumb_badge": short 1-3 word red badge in Devanagari Hindi (e.g. "खतरनाक जाल #3")
- "thumb_time": float seconds for dramatic main frame (around 3-25)
- "thumb_time2": float seconds for contrasting second frame (around 45-100)
- "one_line": one-sentence visual story & mood summary across all documentary parts
- "tts_text": complete narration script in clean Devanagari Hindi with <short pause> cues for dramatic documentary delivery
- "words": exact matching narration script word-for-word in Devanagari Hindi (strip <short pause> tags) matching tts_text word count & punctuation cleanly
"""
    plan_text = call_gemini(client, plan_prompt)
    plan = extract_json(plan_text)
    plan["date"] = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=5, minutes=30))).strftime("%Y-%m-%d")
    (run_dir / "plan.json").write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")

    py = sys.executable
    print("[STAGE 2/4] Generating Hindi TTS audio...", flush=True)
    subprocess.run([py, "-u", str(BASE_DIR / "run_daily.py"), "--run-dir", str(run_dir), "--tts-only"], check=True)

    print("[STAGE 3/4] Generating 16:9 2D cartoon HTML...", flush=True)

    html_prompt = f"""Follow this prompt template strictly to build ONE self-contained 1920x1080 (16:9) HTML file:

{template}

USE THESE EXACT VALUES:
MY EXACT WORDS:
"{plan['words']}"

MY STORY IN ONE LINE:
{plan['one_line']}

EXTRA STRICT REMINDERS:
- Canvas MUST be width="1920" height="1080" (16:9 landscape).
- Include 20+ scenes across a dark Documentary Hook Board (cards, pins, strings, animated map) + animated story parts using 2-bone forward-bending solveIK limbs + conclusion.
- Support Unicode/Devanagari & ASCII letters in DP voice timing using /[^\\p{{L}}\\p{{N}}]/gu or equivalent.
- NEVER use Math.random(), performance.now(), Date.now(), new Date(), or http:// / https:// URLs.
- Keep total HTML under 105,000 characters.
"""
    html_path = run_dir / "video.html"
    last_err = ""
    for attempt in range(2):
        prompt_to_send = html_prompt if attempt == 0 else f"{html_prompt}\n\nPREVIOUS VALIDATION ERRORS TO FIX:\n{last_err}"
        raw_html_resp = call_gemini(client, prompt_to_send)
        html_code = extract_html(raw_html_resp)
        html_path.write_text(html_code, encoding="utf-8")
        val = subprocess.run([py, str(BASE_DIR / "validate_html.py"), str(html_path)], capture_output=True, text=True)
        if val.returncode == 0:
            break
        last_err = val.stdout + "\n" + val.stderr
        if attempt == 1:
            raise RuntimeError(f"HTML validation failed after retry:\n{last_err}")

    print("[STAGE 4/4] Rendering 1920x1080 MP4 and High-CTR thumbnail...", flush=True)
    subprocess.run([py, "-u", str(BASE_DIR / "run_daily.py"), "--run-dir", str(run_dir), "--skip-tts"], check=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
