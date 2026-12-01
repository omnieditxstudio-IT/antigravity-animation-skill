#!/usr/bin/env python3
"""
Deterministic Playwright + Chromium Frame Renderer, Storyboard & Motion-Grid Visual QA,
FFmpeg H.264/AAC Muxer, and Technical Video Audit.
"""

import argparse
import functools
import http.server
import json
import re
import socketserver
import subprocess
import sys
import threading
import webbrowser
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont
from playwright.sync_api import sync_playwright

SKILL_ROOT = Path(__file__).resolve().parent.parent
ENGINE_DIR = SKILL_ROOT / "engine"
SHARED_ASSETS_DIR = SKILL_ROOT / "assets"

sys.path.insert(0, str(Path(__file__).resolve().parent))
import history_db  # noqa: E402


class DualRootHandler(http.server.SimpleHTTPRequestHandler):
    """Serve `/engine/*`, `/shared-assets/*`, and `/project/*` from active project dir."""

    def __init__(self, *args, engine_dir: Path, project_dir: Path, **kwargs):
        self.engine_dir = engine_dir
        self.project_dir = project_dir
        super().__init__(*args, **kwargs)

    def translate_path(self, path: str) -> str:
        clean = path.split("?", 1)[0].split("#", 1)[0]
        if clean.startswith("/engine/"):
            rel = clean[len("/engine/"):]
            return str((self.engine_dir / rel).resolve())
        if clean.startswith("/shared-assets/"):
            rel = clean[len("/shared-assets/"):]
            return str((SHARED_ASSETS_DIR / rel).resolve())
        if clean.startswith("/project/"):
            rel = clean[len("/project/"):]
            return str((self.project_dir / rel).resolve())
        return str((self.project_dir / clean.lstrip("/")).resolve())

    def log_message(self, format: str, *args: Any) -> None:
        return  # Keep stdout clean


def start_server(project_dir: Path) -> tuple[socketserver.ThreadingTCPServer, int]:
    handler = functools.partial(DualRootHandler, engine_dir=ENGINE_DIR, project_dir=project_dir)
    httpd = socketserver.ThreadingTCPServer(("127.0.0.1", 0), handler)
    port = httpd.server_address[1]
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    return httpd, port


def make_contact_sheet(images_with_labels: list[tuple[Path, str]], out_path: Path, cols: int = 3) -> None:
    if not images_with_labels:
        return
    thumbs: list[tuple[Image.Image, str]] = []
    for img_path, label in images_with_labels:
        im = Image.open(img_path).convert("RGB")
        im.thumbnail((480, 640))
        thumbs.append((im, label))

    cell_w = max(im.width for im, _ in thumbs) + 16
    cell_h = max(im.height for im, _ in thumbs) + 42
    rows = (len(thumbs) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * cell_w + 16, rows * cell_h + 16), (14, 18, 28))
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.load_default()

    for idx, (im, label) in enumerate(thumbs):
        r, c = divmod(idx, cols)
        x = 8 + c * cell_w + (cell_w - 16 - im.width) // 2
        y = 8 + r * cell_h
        sheet.paste(im, (x, y))
        draw.text((8 + c * cell_w + 4, y + im.height + 6), label[:48], fill=(226, 232, 240), font=font)

    sheet.save(out_path, quality=92)


def run_stills(page: Any, timeline: dict[str, Any], out_dir: Path) -> None:
    board_dir = out_dir / "board"
    board_dir.mkdir(parents=True, exist_ok=True)
    items: list[tuple[Path, str]] = []

    for b in timeline["beats"]:
        s_f, e_f = b["start_frame"], b["end_frame"]
        mid_f = s_f + max(0, (e_f - s_f) // 2)
        key_f = int(b.get("key_frame", mid_f))
        page.evaluate(f"window.__RENDER_FRAME({key_f})")
        png_path = board_dir / f"{b['id']}_{b['style']}.png"
        page.locator("#stage").screenshot(path=str(png_path))
        items.append((png_path, f"{b['id']} | {b['style']} | f{key_f}"))

    sheet_path = out_dir / "storyboard.jpg"
    make_contact_sheet(items, sheet_path, cols=3)
    print(f"[render_video] Storyboard saved: {sheet_path} ({len(items)} shots)")


def run_motion_grid(page: Any, timeline: dict[str, Any], out_dir: Path) -> None:
    grid_dir = out_dir / "motion_frames"
    grid_dir.mkdir(parents=True, exist_ok=True)
    items: list[tuple[Path, str]] = []

    # Sample 6 frames across key action / transition moments
    total = max(1, timeline["total_frames"])
    beats = timeline["beats"]
    sample_frames: list[tuple[int, str]] = []
    for b in beats[:6]:
        s_f, e_f = b["start_frame"], b["end_frame"]
        span = max(1, e_f - s_f)
        for frac, tag in [(0.1, "enter"), (0.5, "act"), (0.88, "settle")]:
            f = min(total - 1, s_f + int(span * frac))
            sample_frames.append((f, f"{b['id']}:{tag} f{f}"))

    for idx, (f, label) in enumerate(sample_frames):
        page.evaluate(f"window.__RENDER_FRAME({f})")
        png_path = grid_dir / f"mg_{idx:02d}_f{f}.png"
        page.locator("#stage").screenshot(path=str(png_path))
        items.append((png_path, label))

    sheet_path = out_dir / "motion_grid.jpg"
    make_contact_sheet(items, sheet_path, cols=3)
    print(f"[render_video] Motion flipbook grid saved: {sheet_path} ({len(items)} frames)")


def _safe_export_stem(raw: str) -> str:
    clean = re.sub(r"[^A-Za-z0-9._-]+", "-", (raw or "video").strip()).strip("-.")
    return clean[:64] or "video"


def convert_video_format(mp4_path: Path, fmt: str, out_dir: Path, name_stem: str) -> Path:
    """Transcode finished H.264/AAC MP4 master cleanly into requested container format."""
    fmt = fmt.lower().lstrip(".")
    target = out_dir / f"{name_stem}.{fmt}"
    if fmt == "mp4":
        return target
    if fmt == "mov":
        cmd = ["ffmpeg", "-y", "-loglevel", "error", "-i", str(mp4_path), "-c:v", "copy", "-c:a", "aac", "-movflags", "+faststart", str(target)]
    elif fmt == "mkv":
        cmd = ["ffmpeg", "-y", "-loglevel", "error", "-i", str(mp4_path), "-c:v", "copy", "-c:a", "copy", str(target)]
    elif fmt == "webm":
        cmd = ["ffmpeg", "-y", "-loglevel", "error", "-i", str(mp4_path), "-c:v", "libvpx-vp9", "-crf", "30", "-b:v", "0", "-c:a", "libopus", str(target)]
    elif fmt == "gif":
        cmd = [
            "ffmpeg", "-y", "-loglevel", "error", "-i", str(mp4_path),
            "-vf", "fps=15,scale=min(720\\,iw):-1:flags=lanczos,split[s0][s1];[s0]palettegen[p];[s1][p]paletteuse",
            str(target),
        ]
    else:
        raise ValueError(f"Unsupported output format: {fmt}")
    subprocess.run(cmd, check=True)
    return target


def run_full_render(page: Any, project_dir: Path, timeline: dict[str, Any], out_dir: Path, fmt: str | None = None, output_name: str | None = None) -> Path:
    fps = int(timeline["fps"])
    w, h = int(timeline["width"]), int(timeline["height"])
    total_frames = int(timeline["total_frames"])
    stem = _safe_export_stem(output_name or timeline.get("output_name") or timeline.get("slug", "video"))
    export_fmt = (fmt or timeline.get("output_format") or "mp4").lower().lstrip(".")
    silent_mp4 = out_dir / f"{stem}_silent.mp4"
    final_mp4 = out_dir / f"{stem}.mp4"

    # Capture deterministic PNG stream piped directly to ffmpeg (zero 100GB temp bundles!)
    ff_cmd = [
        "ffmpeg", "-y", "-loglevel", "error",
        "-f", "image2pipe", "-vcodec", "png", "-r", str(fps),
        "-i", "-",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "16", "-preset", "medium",
        str(silent_mp4),
    ]
    proc = subprocess.Popen(ff_cmd, stdin=subprocess.PIPE)
    assert proc.stdin is not None

    canvas_loc = page.locator("#stage")
    for f in range(total_frames):
        page.evaluate(f"window.__RENDER_FRAME({f})")
        png_bytes = canvas_loc.screenshot(type="png")
        proc.stdin.write(png_bytes)
        if f % fps == 0 or f == total_frames - 1:
            print(f"[render_video] Rendered frame {f + 1}/{total_frames}", flush=True)

    proc.stdin.close()
    ret = proc.wait()
    if ret != 0:
        raise RuntimeError(f"FFmpeg video encode failed with exit code {ret}")

    audio_path = project_dir / "master_audio.wav"
    if not audio_path.is_file():
        audio_path = project_dir / "voice.wav"

    if audio_path.is_file():
        subprocess.run(
            [
                "ffmpeg", "-y", "-loglevel", "error",
                "-i", str(silent_mp4),
                "-i", str(audio_path),
                "-map", "0:v:0", "-map", "1:a:0",
                "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
                "-shortest",
                str(final_mp4),
            ],
            check=True,
        )
    else:
        silent_mp4.replace(final_mp4)

    qa = run_technical_qa(final_mp4, w, h, float(timeline["duration_sec"]), out_dir)
    exported = convert_video_format(final_mp4, export_fmt, out_dir, stem)
    print(f"[render_video] Exported: {exported} | QA passed: {qa['passed']}")
    return exported


def run_technical_qa(mp4_path: Path, expected_w: int, expected_h: int, expected_dur: float, out_dir: Path) -> dict[str, Any]:
    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "stream=width,height,codec_type,duration", "-of", "json", str(mp4_path)],
        capture_output=True, text=True, check=True,
    )
    streams = json.loads(probe.stdout).get("streams", [])
    v_stream = next((s for s in streams if s.get("codec_type") == "video"), {})
    a_stream = next((s for s in streams if s.get("codec_type") == "audio"), {})

    # Freeze detection (>0.45s exact frozen frame span flags robotic/dead frame!)
    freeze_res = subprocess.run(
        ["ffmpeg", "-i", str(mp4_path), "-vf", "freezedetect=n=0.001:d=0.45", "-f", "null", "-"],
        capture_output=True, text=True,
    )
    freezes = re.findall(r"freeze_duration:\s*([0-9.]+)", freeze_res.stderr)

    # Black detection
    black_res = subprocess.run(
        ["ffmpeg", "-i", str(mp4_path), "-vf", "blackdetect=d=0.25:pic_th=0.98", "-f", "null", "-"],
        capture_output=True, text=True,
    )
    blacks = re.findall(r"black_duration:\s*([0-9.]+)", black_res.stderr)

    actual_dur = float(v_stream.get("duration", 0))
    issues: list[str] = []
    if int(v_stream.get("width", 0)) != expected_w or int(v_stream.get("height", 0)) != expected_h:
        issues.append(f"Resolution mismatch: got {v_stream.get('width')}x{v_stream.get('height')}, expected {expected_w}x{expected_h}")
    if not a_stream:
        issues.append("Missing audio stream in final MP4.")
    if abs(actual_dur - expected_dur) > 0.5:
        issues.append(f"Duration mismatch: video {actual_dur:.2f}s vs audio {expected_dur:.2f}s")
    if freezes:
        issues.append(f"Detected frozen span(s) >=0.45s: {freezes}")
    if blacks:
        issues.append(f"Detected black span(s) >=0.25s: {blacks}")

    qa = {
        "passed": len(issues) == 0,
        "video": v_stream,
        "has_audio": bool(a_stream),
        "freezes": freezes,
        "blacks": blacks,
        "issues": issues,
    }
    (out_dir / "render_qa.json").write_text(json.dumps(qa, indent=2), encoding="utf-8")
    return qa


def main() -> None:
    parser = argparse.ArgumentParser(description="Preview, storyboard, motion-grid, or render MP4.")
    parser.add_argument("project_dir", help="Project directory containing timeline.json and scenes.js")
    parser.add_argument("--mode", choices=["serve", "stills", "motion-grid", "render"], default="stills")
    parser.add_argument("--format", choices=["mp4", "mov", "webm", "mkv", "gif"], help="Output container/format override")
    parser.add_argument("--output-name", help="Output video filename stem override")
    parser.add_argument("--no-history", action="store_true", help="Do not record completed render into history DB")
    parser.add_argument("--db", help="Optional custom SQLite history DB path")
    args = parser.parse_args()

    project_dir = Path(args.project_dir).resolve()
    timeline = json.loads((project_dir / "timeline.json").read_text(encoding="utf-8"))
    out_dir = project_dir / "out"
    out_dir.mkdir(exist_ok=True)

    httpd, port = start_server(project_dir)
    try:
        if args.mode == "serve":
            url = f"http://127.0.0.1:{port}/engine/studio.html?project=/project/"
            print(f"[studio] Interactive preview running at: {url}")
            print("Press Ctrl+C to stop server.")
            webbrowser.open(url)
            threading.Event().wait()
            return

        w, h = int(timeline["width"]), int(timeline["height"])
        url = f"http://127.0.0.1:{port}/engine/studio.html?project=/project/&render=1"
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            page = browser.new_page(viewport={"width": w, "height": h}, device_scale_factor=1)
            page.goto(url, wait_until="networkidle")
            page.wait_for_function("window.__STUDIO_READY === true", timeout=15000)

            if args.mode == "stills":
                run_stills(page, timeline, out_dir)
            elif args.mode == "motion-grid":
                run_motion_grid(page, timeline, out_dir)
            elif args.mode == "render":
                run_stills(page, timeline, out_dir)
                run_motion_grid(page, timeline, out_dir)
                run_full_render(page, project_dir, timeline, out_dir, fmt=args.format, output_name=args.output_name)
                qa_path = out_dir / "render_qa.json"
                if not args.no_history and qa_path.is_file() and json.loads(qa_path.read_text(encoding="utf-8")).get("passed"):
                    db_path = Path(args.db).resolve() if args.db else None
                    rec = history_db.record_video(project_dir, db_path=db_path)
                    print(f"[history_db] Cached video #{rec['id']} ({rec['template_id']} / opener={rec['opener_style']}) for future variety.")

            browser.close()
    finally:
        httpd.shutdown()


if __name__ == "__main__":
    main()
