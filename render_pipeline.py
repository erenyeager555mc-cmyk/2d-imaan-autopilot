"""Deterministic high-quality 16:9 (1920x1080) video renderer and stitcher."""
import argparse
import base64
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from playwright.sync_api import sync_playwright

SFX_EXTRACT_JS = """
async (durationSec) => {
  const sr = 48000;
  const length = Math.max(1, Math.ceil(durationSec * sr));
  const ctx = new OfflineAudioContext(2, length, sr);
  if (typeof window.scheduleSfx === 'function') {
    window.scheduleSfx(ctx, ctx.destination, 0);
  }
  const rendered = await ctx.startRendering();
  const numCh = rendered.numberOfChannels;
  const numSamples = rendered.length;
  const dataBytes = numSamples * numCh * 2;
  const buf = new ArrayBuffer(44 + dataBytes);
  const view = new DataView(buf);
  const writeStr = (off, s) => { for (let i = 0; i < s.length; i++) view.setUint8(off + i, s.charCodeAt(i)); };
  writeStr(0, 'RIFF');
  view.setUint32(4, 36 + dataBytes, true);
  writeStr(8, 'WAVE');
  writeStr(12, 'fmt ');
  view.setUint32(16, 16, true);
  view.setUint16(20, 1, true);
  view.setUint16(22, numCh, true);
  view.setUint32(24, sr, true);
  view.setUint32(28, sr * numCh * 2, true);
  view.setUint16(32, numCh * 2, true);
  view.setUint16(34, 16, true);
  writeStr(36, 'data');
  view.setUint32(40, dataBytes, true);
  const chans = [];
  for (let c = 0; c < numCh; c++) chans.push(rendered.getChannelData(c));
  let offset = 44;
  for (let i = 0; i < numSamples; i++) {
    for (let c = 0; c < numCh; c++) {
      const s = Math.max(-1, Math.min(1, chans[c][i]));
      view.setInt16(offset, s < 0 ? s * 0x8000 : s * 0x7FFF, true);
      offset += 2;
    }
  }
  const bytes = new Uint8Array(buf);
  let binary = '';
  const chunk = 0x8000;
  for (let i = 0; i < bytes.length; i += chunk) {
    binary += String.fromCharCode.apply(null, bytes.subarray(i, i + chunk));
  }
  return btoa(binary);
}
"""

FRAME_RENDER_JS = """
(t) => {
  if (typeof window.renderAt === 'function') {
    window.renderAt(t);
  }
  const canvas = document.querySelector('canvas');
  if (!canvas) throw new Error('No <canvas> found');
  return canvas.toDataURL('image/jpeg', 0.96).split(',')[1];
}
"""


def find_browser() -> str | None:
    for cmd in ("google-chrome", "chromium", "chromium-browser"):
        found = shutil.which(cmd)
        if found:
            return found
    candidates = [
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    ]
    for path in candidates:
        if Path(path).exists():
            return path
    return None


def find_ffmpeg() -> str:
    found = shutil.which("ffmpeg")
    if found:
        return found
    winget_pkgs = Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft" / "WinGet" / "Packages"
    if winget_pkgs.exists():
        for exe in winget_pkgs.rglob("ffmpeg.exe"):
            return str(exe)
    raise FileNotFoundError("ffmpeg.exe not found in PATH or WinGet Packages")


def render_chapter(page, ffmpeg_exe: str, html_path: Path, wav_path: Path, out_mp4: Path, work_dir: Path, fps: int, crf: int) -> float:
    page_errors: list[str] = []
    page.on("pageerror", lambda err: page_errors.append(str(err)))
    page.goto(html_path.resolve().as_uri(), wait_until="load")
    file_input = page.locator('input[type="file"]').first
    file_input.set_input_files(str(wav_path.resolve()))
    try:
        page.wait_for_function(
            "() => /voice timing:\\s*measured/i.test(document.body.textContent || '')",
            timeout=45000,
        )
    except Exception:
        body_txt = (page.evaluate("() => (document.body.innerText || '').slice(0, 500)") or "").strip()
        dur_val = page.evaluate("Number(window.DURATION) || 0")
        print(f"DEBUG render_chapter timeout: body={body_txt!r} DURATION={dur_val} pageerrors={page_errors[:5]}", flush=True)
        raise
    duration = float(page.evaluate("Number(window.DURATION) || 0"))
    if duration <= 0:
        raise RuntimeError(f"Invalid window.DURATION ({duration}) for {html_path}")

    # Quick timeline smoke check across 20 points before encoding
    page.evaluate(
        """(dur) => {
          for (let i = 0; i <= 20; i++) window.renderAt((dur * i) / 20);
        }""",
        duration,
    )

    sfx_b64 = page.evaluate(SFX_EXTRACT_JS, duration)
    sfx_wav = work_dir / f"{out_mp4.stem}_sfx.wav"
    sfx_wav.write_bytes(base64.b64decode(sfx_b64))

    mixed_wav = work_dir / f"{out_mp4.stem}_mixed.wav"
    subprocess.run(
        [
            ffmpeg_exe, "-y",
            "-i", str(wav_path),
            "-i", str(sfx_wav),
            "-filter_complex",
            "[0:a]aresample=48000,aformat=channel_layouts=stereo,volume=1.0[v];"
            "[1:a]aresample=48000,aformat=channel_layouts=stereo,volume=0.85[s];"
            "[v][s]amix=inputs=2:duration=first:dropout_transition=0:normalize=0[out]",
            "-map", "[out]",
            "-t", f"{duration:.6f}",
            str(mixed_wav),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    total_frames = max(1, int(round(duration * fps)))
    ff_log = work_dir / f"{out_mp4.stem}_ffmpeg.log"
    cmd = [
        ffmpeg_exe, "-y",
        "-f", "image2pipe",
        "-vcodec", "mjpeg",
        "-r", str(fps),
        "-i", "-",
        "-i", str(mixed_wav),
        "-c:v", "libx264",
        "-preset", "fast",
        "-crf", str(crf),
        "-pix_fmt", "yuv420p",
        "-c:a", "aac",
        "-b:a", "192k",
        "-ar", "48000",
        "-movflags", "+faststart",
        "-shortest",
        str(out_mp4),
    ]
    with ff_log.open("wb") as log_fp:
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=log_fp)
        assert proc.stdin is not None
        try:
            for frame_idx in range(total_frames):
                t = frame_idx / fps
                jpg_b64 = page.evaluate(FRAME_RENDER_JS, t)
                proc.stdin.write(base64.b64decode(jpg_b64))
                if frame_idx % (fps * 5) == 0:
                    print(f"  [{out_mp4.name}] frame {frame_idx}/{total_frames} ({t:.1f}s / {duration:.1f}s)", flush=True)
            proc.stdin.close()
            ret = proc.wait()
            if ret != 0:
                stderr_data = ff_log.read_text(encoding="utf-8", errors="replace")[-1500:]
                raise RuntimeError(f"ffmpeg failed ({ret}): {stderr_data}")
        except Exception:
            proc.kill()
            raise

    return duration


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", type=Path, required=True, help="JSON list of {html, wav} objects")
    parser.add_argument("--out", type=Path, required=True, help="Final stitched 16:9 MP4 output path")
    parser.add_argument("--fps", type=int, default=30)
    parser.add_argument("--crf", type=int, default=17)
    parser.add_argument("--max-mb", type=int, default=85)
    args = parser.parse_args()

    chapters = json.loads(args.manifest.read_text(encoding="utf-8"))
    if not chapters:
        raise ValueError("Manifest contains no chapters")

    browser_exe = find_browser()
    ffmpeg_exe = find_ffmpeg()
    args.out.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="render16x9_") as tmp:
        work_dir = Path(tmp)
        chapter_mp4s: list[Path] = []
        total_duration = 0.0

        with sync_playwright() as p:
            launch_kw = {
                "headless": True,
                "args": ["--autoplay-policy=no-user-gesture-required", "--no-sandbox"],
            }
            if browser_exe:
                launch_kw["executable_path"] = browser_exe
            browser = p.chromium.launch(**launch_kw)
            page = browser.new_page(viewport={"width": 1920, "height": 1080})
            for idx, item in enumerate(chapters, start=1):
                html_path = Path(item["html"])
                wav_path = Path(item["wav"])
                chap_mp4 = work_dir / f"part_{idx:02d}.mp4"
                print(f"Rendering part {idx}/{len(chapters)}: {html_path.name} + {wav_path.name}", flush=True)
                dur = render_chapter(page, ffmpeg_exe, html_path, wav_path, chap_mp4, work_dir, args.fps, args.crf)
                total_duration += dur
                chapter_mp4s.append(chap_mp4)
            browser.close()

        if len(chapter_mp4s) == 1:
            shutil.copy2(chapter_mp4s[0], args.out)
        else:
            concat_file = work_dir / "concat.txt"
            concat_lines = [f"file '{p.resolve().as_posix()}'" for p in chapter_mp4s]
            concat_file.write_text("\n".join(concat_lines), encoding="utf-8")
            subprocess.run(
                [
                    ffmpeg_exe, "-y",
                    "-f", "concat",
                    "-safe", "0",
                    "-i", str(concat_file),
                    "-c", "copy",
                    "-movflags", "+faststart",
                    str(args.out),
                ],
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )

        max_bytes = args.max_mb * 1_000_000
        if args.out.stat().st_size > max_bytes:
            target_kbps = max(800, int(((max_bytes - 3_000_000) * 8 / max(1.0, total_duration) - 192_000) / 1000))
            capped_mp4 = work_dir / "capped_final.mp4"
            print(f"Optimizing size under {args.max_mb} MB (maxrate {target_kbps}k)...", flush=True)
            subprocess.run(
                [
                    ffmpeg_exe, "-y",
                    "-i", str(args.out),
                    "-c:v", "libx264",
                    "-preset", "medium",
                    "-crf", "19",
                    "-maxrate", f"{target_kbps}k",
                    "-bufsize", f"{target_kbps * 2}k",
                    "-pix_fmt", "yuv420p",
                    "-c:a", "copy",
                    "-movflags", "+faststart",
                    str(capped_mp4),
                ],
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            shutil.move(str(capped_mp4), str(args.out))

        print(f"DONE: {args.out} ({total_duration:.2f}s total, {args.out.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
