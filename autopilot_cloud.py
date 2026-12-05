"""Cloud autopilot: picks an outlier topic, verifies Quran & 4 Hadith books, writes Hindi script, renders 16:9 MP4 + High-CTR thumbnail."""
import argparse
import datetime
import json
import os
import re
import subprocess
import sys
from pathlib import Path

from google import genai

from research_sources import research_topic_sources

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

    print("[STAGE 1/5] Selecting non-repeating viral outlier topic...", flush=True)
    topic_prompt = f"""Pick ONE fresh viral OUTLIER topic for "2D Imaan" (Hindi Islamic documentary animation, @TheVisualDeen style).
DO NOT REPEAT ANY OF THESE:
{json.dumps(past_topics, ensure_ascii=False, indent=2)}

Pick ONLY proven high-CTR outlier angles (Eschatology/End-Times, Shaytan/Psychological Traps, Downfall of Past Nations, Levels of Iman, Barzakh mysteries) that have clear Quran & authentic Hadith references.
Return ONLY valid JSON inside ```json ... ```:
{{"topic": "concise topic title in English/Hindi"}}
"""
    chosen_topic = extract_json(call_gemini(client, topic_prompt))["topic"]
    print(f"[TOPIC] {chosen_topic}", flush=True)

    print("[STAGE 2/5] Researching & live-verifying Quran and 4 Hadith books...", flush=True)
    sources_path = run_dir / "sources.json"
    verified_sources = research_topic_sources(chosen_topic, sources_path)

    print("[STAGE 3/5] Writing Hindi documentary script grounded in verified sources...", flush=True)
    plan_prompt = f"""You are producing today's video for "2D Imaan" (Hindi Islamic documentary animation, @TheVisualDeen style).

CHOSEN OUTLIER TOPIC: {chosen_topic}

VERIFIED TRUSTED SOURCES (USE ONLY THESE REFERENCES — DO NOT INVENT OTHER HADITH OR AYAH NUMBERS):
{json.dumps(verified_sources, ensure_ascii=False, indent=2)}

PRODUCTION RULES SUMMARY:
{how_to}

Write a gripping 16:9 Hindi documentary script (2 to 3 minutes long, ~260-340 words of spoken narration):
- Start with an irresistible 3-to-5 second curiosity-gap HOOK.
- Naturally cite the verified Surah:Ayah and Hadith book/number inside the narration.
- Never depict Prophets or Companions (use respectful golden light/POV in visuals).
Return ONLY valid JSON inside ```json ... ``` with these exact keys:
- "topic": "{chosen_topic}"
- "title": high-CTR YouTube Title in Hindi/Hinglish (under 85 chars)
- "description": compelling Hindi description + short "References:" list from VERIFIED TRUSTED SOURCES + ONLY 2 to 3 focused hashtags at the end
- "tags": array of 8-12 relevant YouTube search tags
- "thumbnail_headline": short 2-4 word high-CTR curiosity hook in Devanagari Hindi (e.g. "99% फंस जाते हैं!")
- "thumb_badge": short 1-3 word red badge in Devanagari Hindi
- "thumb_time": float seconds for dramatic main frame (around 3-25)
- "one_line": one-sentence visual story & mood summary across all documentary parts
- "tts_text": complete narration script in clean Devanagari Hindi with <short pause> cues for dramatic delivery
- "words": exact matching narration script word-for-word in Devanagari Hindi (strip <short pause> tags) matching tts_text
"""
    plan_text = call_gemini(client, plan_prompt)
    plan = extract_json(plan_text)
    plan["date"] = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=5, minutes=30))).strftime("%Y-%m-%d")
    (run_dir / "plan.json").write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")

    py = sys.executable
    print("[STAGE 4/5] Generating Hindi TTS audio (Gemini 3.8 TTS)...", flush=True)
    subprocess.run([py, "-u", str(BASE_DIR / "run_daily.py"), "--run-dir", str(run_dir), "--tts-only"], check=True)

    print("[STAGE 5/5] Building 16:9 2D cartoon HTML & rendering MP4 + High-CTR thumbnail...", flush=True)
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
- Ensure <input type="file"> change handler decodes the WAV (OfflineAudioContext or AudioContext), computes DP voice timing, updates window.DURATION to the audio length, and sets visible status text to exact string "Voice timing: measured" with ZERO uncaught JS errors.
"""
    def sanitize_html(code: str) -> str:
        import re as _re
        if _re.search(r"\bMath\.random\s*\(", code):
            rng_tag = (
                "<script>var _dRng=(function(){var s=1337;return function(){"
                "s=(s+0x6D2B79F5)|0;var t=Math.imul(s^(s>>>15),1|s);"
                "t=t+Math.imul(t^(t>>>7),61|t)^t;return((t^(t>>>14))>>>0)/4294967296;"
                "};})();</script>\n"
            )
            idx = code.lower().find("<script")
            code = (code[:idx] + rng_tag + code[idx:]) if idx != -1 else (rng_tag + code)
            code = _re.sub(r"\bMath\.random\s*\(", "_dRng(", code)
        code = _re.sub(r"\bperformance\.now\s*\(\s*\)", "0", code)
        code = _re.sub(r"\bDate\.now\s*\(\s*\)", "0", code)
        code = _re.sub(r"\bnew\s+Date\b(?:\s*\([^)]*\))?", "0", code)
        return code

    html_path = run_dir / "video.html"
    wav_path = run_dir / "voice.wav"
    last_err = ""
    for attempt in range(3):
        prompt_to_send = html_prompt if attempt == 0 else f"{html_prompt}\n\nPREVIOUS VALIDATION ERRORS TO FIX:\n{last_err}"
        raw_html_resp = call_gemini(client, prompt_to_send)
        html_code = sanitize_html(extract_html(raw_html_resp))
        html_path.write_text(html_code, encoding="utf-8")
        val = subprocess.run(
            [py, "-u", str(BASE_DIR / "validate_html.py"), str(html_path), "--wav", str(wav_path)],
            capture_output=True,
            text=True,
        )
        if val.returncode == 0:
            break
        last_err = (val.stdout + "\n" + val.stderr).strip()
        print(f"[HTML validation attempt {attempt + 1}/3 failed]\n{last_err}", flush=True)
        if attempt == 2:
            raise RuntimeError(f"HTML validation failed after 3 attempts:\n{last_err}")

    subprocess.run([py, "-u", str(BASE_DIR / "run_daily.py"), "--run-dir", str(run_dir), "--skip-tts"], check=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
