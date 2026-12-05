"""Research and live-verify Quran & 4 Famous Hadith Books (Bukhari, Muslim, Abu Dawud, Tirmidhi) before scripting."""
import argparse
import json
import os
import re
import sys
import urllib.request
from pathlib import Path

from google import genai

HADITH_EDITIONS = {
    "bukhari": ("Sahih al-Bukhari", "eng-bukhari"),
    "muslim": ("Sahih Muslim", "eng-muslim"),
    "abudawud": ("Sunan Abi Dawud", "eng-abudawud"),
    "tirmidhi": ("Jami' at-Tirmidhi", "eng-tirmidhi"),
}


def fetch_json(url: str) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": "2d-imaan-source-verifier/1.0"})
    with urllib.request.urlopen(req, timeout=15) as resp:
        return json.loads(resp.read().decode("utf-8"))


def fetch_quran_ayah(ref: str) -> dict | None:
    m = re.match(r"^\s*(\d+)\s*:\s*(\d+)\s*$", str(ref))
    if not m:
        return None
    surah, ayah = m.group(1), m.group(2)
    try:
        hi = fetch_json(f"https://api.alquran.cloud/v1/ayah/{surah}:{ayah}/hi.hindi")["data"]
        en = fetch_json(f"https://api.alquran.cloud/v1/ayah/{surah}:{ayah}/en.sahih")["data"]
        return {
            "type": "Quran",
            "surah": hi["surah"]["englishName"],
            "reference": f"Surah {hi['surah']['englishName']} ({surah}:{ayah})",
            "hindi_text": hi["text"],
            "english_text": en["text"],
        }
    except Exception:
        return None


def fetch_hadith(book_key: str, number: int | str) -> dict | None:
    key = book_key.lower().strip()
    if key not in HADITH_EDITIONS:
        return None
    num = re.sub(r"[^0-9]", "", str(number))
    if not num:
        return None
    book_name, edition = HADITH_EDITIONS[key]
    try:
        data = fetch_json(f"https://cdn.jsdelivr.net/gh/fawazahmed0/hadith-api@1/editions/{edition}/{num}.json")
        hadiths = data.get("hadiths", [])
        if not hadiths:
            return None
        h = hadiths[0]
        grades = h.get("grades", [])
        return {
            "type": "Hadith",
            "book": book_name,
            "reference": f"{book_name} #{num}",
            "text": h.get("text", "").strip(),
            "grades": grades,
        }
    except Exception:
        return None


def call_gemini(client: genai.Client, prompt: str) -> str:
    for model in ("gemini-3.6-flash", "gemini-3.5-flash", "gemini-3.8-flash", "gemini-4-hydrogen", "gemma-4-31b-it"):
        try:
            res = client.models.generate_content(model=model, contents=prompt)
            if res.text:
                return res.text
        except Exception:
            continue
    raise RuntimeError("All Gemini models failed during source research")


def extract_json(text: str) -> dict:
    m = re.search(r"```json\s*(\{.*?\})\s*```", text, re.S)
    raw = m.group(1) if m else text[text.find("{"):text.rfind("}") + 1]
    return json.loads(raw)


def research_topic_sources(topic: str, out_path: Path) -> dict:
    if not os.environ.get("GEMINI_API_KEY", "").strip():
        raise RuntimeError("GEMINI_API_KEY is required")
    client = genai.Client(http_options={"timeout": 120000})

    cand_prompt = f"""Topic for 2D Imaan Hindi Islamic documentary: "{topic}"

List candidate authentic references to verify live from:
1. The Noble Quran (2 to 3 exact "surah:ayah" numbers, e.g. "107:4", "7:17")
2. The 4 famous Hadith books ONLY ("bukhari", "muslim", "abudawud", "tirmidhi") — give 4 to 6 well-known hadith numbers on this exact topic.

Return ONLY valid JSON inside ```json ... ```:
{{
  "quran_refs": ["107:4", "107:5"],
  "hadith_refs": [{{"book": "bukhari", "number": 6499}}, {{"book": "muslim", "number": 2985}}]
}}
"""
    cand = extract_json(call_gemini(client, cand_prompt))

    fetched_quran = []
    for ref in cand.get("quran_refs", [])[:4]:
        item = fetch_quran_ayah(ref)
        if item:
            fetched_quran.append(item)

    fetched_hadith = []
    for h in cand.get("hadith_refs", [])[:8]:
        item = fetch_hadith(h.get("book", ""), h.get("number", ""))
        if item and item["text"]:
            fetched_hadith.append(item)

    verify_prompt = f"""Topic: "{topic}"

Below are LIVE-FETCHED texts from the Quran and the 4 famous Hadith books (Sahih al-Bukhari, Sahih Muslim, Sunan Abi Dawud, Jami' at-Tirmidhi).
Select ONLY the references whose actual fetched text genuinely matches this topic (discard any mismatched numbers or weak/irrelevant entries).

LIVE FETCHED QURAN:
{json.dumps(fetched_quran, ensure_ascii=False, indent=2)}

LIVE FETCHED HADITH:
{json.dumps(fetched_hadith, ensure_ascii=False, indent=2)}

Return ONLY valid JSON inside ```json ... ```:
{{
  "topic": "{topic}",
  "verified_quran": [ ...exact objects from LIVE FETCHED QURAN that match... ],
  "verified_hadith": [ ...exact objects from LIVE FETCHED HADITH that match... ],
  "reference_lines_hindi": ["Surah ... (X:Y)", "Sahih al-Bukhari #N"]
}}
"""
    verified = extract_json(call_gemini(client, verify_prompt))
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(verified, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"SOURCES_VERIFIED quran={len(verified.get('verified_quran', []))} hadith={len(verified.get('verified_hadith', []))} out={out_path}", flush=True)
    return verified


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--topic", required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    research_topic_sources(args.topic, args.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
