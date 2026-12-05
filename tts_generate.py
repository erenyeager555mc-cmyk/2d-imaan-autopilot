"""Automated Hindi TTS generator: uses Gemini 3.8 TTS when GEMINI_API_KEY is available, else Edge Neural Hindi TTS."""
import argparse
import asyncio
import base64
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


def find_ffmpeg() -> str:
    found = shutil.which("ffmpeg")
    if found:
        return found
    winget_pkgs = Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft" / "WinGet" / "Packages"
    if winget_pkgs.exists():
        for exe in winget_pkgs.rglob("ffmpeg.exe"):
            return str(exe)
    raise FileNotFoundError("ffmpeg.exe not found")


def tts_gemini(text: str, out_wav: Path, voice: str, style: str) -> None:
    from google import genai

    client = genai.Client(http_options={"api_version": "v1beta", "timeout": 60000})
    interaction = client.interactions.create(
        model="gemini-3.8-flash-tts",
        input=[{
            "type": "user_input",
            "content": [{
                "type": "text",
                "text": text,
                "annotations": [{
                    "type": "speech_metadata",
                    "style": style,
                }],
            }],
        }],
        response_format={"type": "audio"},
        generation_config={"speech_config": [{"voice": voice}]},
    )
    audio_obj = getattr(interaction, "output_audio", None)
    if not audio_obj or not getattr(audio_obj, "data", None):
        raise RuntimeError("Gemini TTS returned no audio data")
    raw_bytes = audio_obj.data
    if isinstance(raw_bytes, str):
        raw_bytes = base64.b64decode(raw_bytes)
    with tempfile.TemporaryDirectory() as tmp:
        raw_wav = Path(tmp) / "gemini_raw.wav"
        raw_wav.write_bytes(raw_bytes)
        subprocess.run(
            [find_ffmpeg(), "-y", "-i", str(raw_wav), "-ar", "48000", "-ac", "1", str(out_wav)],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )


async def _edge_save(text: str, mp3_path: Path, voice: str, rate: str) -> None:
    import edge_tts

    comm = edge_tts.Communicate(text, voice=voice, rate=rate)
    await comm.save(str(mp3_path))


def tts_edge(text: str, out_wav: Path, voice: str, rate: str) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        mp3_path = Path(tmp) / "edge_raw.mp3"
        asyncio.run(_edge_save(text, mp3_path, voice, rate))
        subprocess.run(
            [find_ffmpeg(), "-y", "-i", str(mp3_path), "-ar", "48000", "-ac", "1", str(out_wav)],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )


def main() -> int:
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--text", type=str)
    group.add_argument("--text-file", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--gemini-voice", default="Charon")
    parser.add_argument("--gemini-style", default="deep, gripping, cinematic Hindi Islamic documentary storyteller, natural pauses and dramatic emphasis")
    parser.add_argument("--edge-voice", default="hi-IN-MadhurNeural")
    parser.add_argument("--edge-rate", default="-2%")
    args = parser.parse_args()

    text = args.text if args.text is not None else args.text_file.read_text(encoding="utf-8")
    text = " ".join(text.split())
    if not text:
        raise ValueError("Empty text provided for TTS")

    args.out.parent.mkdir(parents=True, exist_ok=True)
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if api_key and os.environ.get("DISABLE_GEMINI_TTS", "").strip() != "1":
        try:
            tts_gemini(text, args.out, args.gemini_voice, args.gemini_style)
            print(f"TTS_ENGINE=gemini-3.8-flash-tts OUT={args.out}")
            return 0
        except Exception as exc:
            print(f"Gemini TTS failed ({exc}), falling back to edge-tts", file=sys.stderr)

    tts_edge(text, args.out, args.edge_voice, args.edge_rate)
    print(f"TTS_ENGINE=edge-tts VOICE={args.edge_voice} OUT={args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
