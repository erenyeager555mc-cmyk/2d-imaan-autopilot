"""Master 16:9 daily pipeline runner: Hindi TTS -> HTML validation -> 1920x1080 render -> High-CTR Thumbnail."""
import argparse
import json
import subprocess
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-dir", type=Path, required=True, help="Folder containing plan.json and video.html (or chapter_*.html)")
    parser.add_argument("--fps", type=int, default=30)
    parser.add_argument("--crf", type=int, default=17)
    parser.add_argument("--tts-only", action="store_true")
    parser.add_argument("--skip-tts", action="store_true")
    args = parser.parse_args()

    run_dir = args.run_dir.resolve()
    plan_path = run_dir / "plan.json"
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    py = sys.executable

    manifest = []
    html_files = []

    if "chapters" in plan and plan["chapters"]:
        for ch in plan["chapters"]:
            cid = ch["id"]
            html_path = run_dir / f"chapter_{cid}.html"
            txt_path = run_dir / f"chapter_{cid}.txt"
            wav_path = run_dir / f"chapter_{cid}.wav"
            tts_input = ch.get("tts_text") or ch["words"]
            txt_path.write_text(tts_input, encoding="utf-8")
            if not args.skip_tts and not wav_path.exists():
                print(f"[1/4] Generating Hindi TTS for part {cid}...", flush=True)
                subprocess.run(
                    [py, str(BASE_DIR / "tts_generate.py"), "--text-file", str(txt_path), "--out", str(wav_path)],
                    check=True,
                )
            html_files.append(str(html_path))
            manifest.append({"html": str(html_path), "wav": str(wav_path)})
        thumb_html = run_dir / f"chapter_{plan['chapters'][0]['id']}.html"
    else:
        html_path = run_dir / plan.get("html_file", "video.html")
        txt_path = run_dir / "voice.txt"
        wav_path = run_dir / "voice.wav"
        tts_input = plan.get("tts_text") or plan["words"]
        txt_path.write_text(tts_input, encoding="utf-8")
        if not args.skip_tts and not wav_path.exists():
            print("[1/4] Generating Hindi TTS voice-over...", flush=True)
            subprocess.run(
                [py, str(BASE_DIR / "tts_generate.py"), "--text-file", str(txt_path), "--out", str(wav_path)],
                check=True,
            )
        html_files.append(str(html_path))
        manifest.append({"html": str(html_path), "wav": str(wav_path)})
        thumb_html = html_path

    if args.tts_only:
        print("TTS_ONLY_DONE", flush=True)
        return 0

    print("[2/4] Validating 16:9 HTML...", flush=True)
    subprocess.run([py, str(BASE_DIR / "validate_html.py"), *html_files], check=True)

    manifest_path = run_dir / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    final_mp4 = run_dir / "final_video.mp4"
    print("[3/4] Rendering 16:9 (1920x1080) video with measured timing + SFX...", flush=True)
    subprocess.run(
        [
            py,
            str(BASE_DIR / "render_pipeline.py"),
            "--manifest",
            str(manifest_path),
            "--out",
            str(final_mp4),
            "--fps",
            str(args.fps),
            "--crf",
            str(args.crf),
        ],
        check=True,
    )

    thumb_png = run_dir / "thumbnail.png"
    print("[4/4] Generating High-CTR 1280x720 thumbnail...", flush=True)
    thumb_cmd = [
        py,
        str(BASE_DIR / "make_thumbnail.py"),
        "--html",
        str(thumb_html),
        "--title",
        plan["title"],
        "--time",
        str(plan.get("thumb_time", 12.0)),
        "--headline",
        plan.get("thumbnail_headline", plan["title"][:32]),
        "--out",
        str(thumb_png),
    ]
    if plan.get("topic"):
        thumb_cmd.extend(["--topic", plan["topic"]])
    if plan.get("thumb_time2") is not None:
        thumb_cmd.extend(["--time2", str(plan["thumb_time2"])])
    if plan.get("thumb_badge"):
        thumb_cmd.extend(["--badge", plan["thumb_badge"]])
    if plan.get("thumb_art_prompt"):
        thumb_cmd.extend(["--art-prompt", plan["thumb_art_prompt"]])
    subprocess.run(thumb_cmd, check=True)

    print(f"PIPELINE_READY VIDEO={final_mp4} THUMB={thumb_png}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
