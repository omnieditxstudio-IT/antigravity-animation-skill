#!/usr/bin/env python3
"""
Deterministic Playwright + Chromium Frame Renderer, Storyboard & Motion-Grid Visual QA,
FFmpeg H.264/AAC Muxer, and Technical Video Audit.
"""

import argparse
import concurrent.futures
import ctypes
import functools
import http.server
import json
import os
import re
import socketserver
import subprocess
import sys
import threading
import time
import webbrowser
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from playwright.sync_api import sync_playwright

SKILL_ROOT = Path(__file__).resolve().parent.parent
ENGINE_DIR = SKILL_ROOT / "engine"
SHARED_ASSETS_DIR = SKILL_ROOT / "assets"

sys.path.insert(0, str(Path(__file__).resolve().parent))
import history_db  # noqa: E402


class FrameBuffer:
    """Thread-safe out-of-order PNG receiver that streams ordered frames to FFmpeg."""

    def __init__(self, max_buffered: int = 48):
        self._cond = threading.Condition()
        self._frames: dict[int, bytes] = {}
        self._next_needed = 0
        self._max_buffered = max(8, max_buffered)
        self._aborted = False
        self._error: str | None = None

    def put(self, frame_idx: int, data: bytes) -> bool:
        with self._cond:
            # Never block the immediate head window [next_needed, next_needed + max_buffered)
            # so out-of-order workers cannot deadlock behind ahead-of-head frames.
            while frame_idx >= self._next_needed + self._max_buffered and not self._aborted:
                self._cond.wait(timeout=0.05)
            if self._aborted:
                return False
            self._frames[frame_idx] = data
            self._cond.notify_all()
            return True

    def take_ordered(self, frame_idx: int) -> bytes:
        with self._cond:
            self._next_needed = frame_idx
            self._cond.notify_all()
            while frame_idx not in self._frames:
                if self._error:
                    raise RuntimeError(self._error)
                if self._aborted:
                    raise RuntimeError("Frame render aborted")
                self._cond.wait(timeout=0.1)
            data = self._frames.pop(frame_idx)
            self._next_needed = frame_idx + 1
            self._cond.notify_all()
            return data

    def abort(self, error: str | None = None) -> None:
        with self._cond:
            if error and not self._error:
                self._error = error
            self._aborted = True
            self._cond.notify_all()


class _ReusableThreadingHTTPServer(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True
    request_queue_size = 128


class DualRootHandler(http.server.SimpleHTTPRequestHandler):
    """Serve `/engine/*`, `/shared-assets/*`, and `/project/*` plus frame upload POSTs."""

    def __init__(self, *args, engine_dir: Path, project_dir: Path, frame_buffer: FrameBuffer | None = None, **kwargs):
        self.engine_dir = engine_dir
        self.project_dir = project_dir
        self.frame_buffer = frame_buffer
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

    def do_POST(self) -> None:
        length = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(length) if length > 0 else b""
        if self.path.startswith("/_render_frame/") and self.frame_buffer is not None:
            try:
                frame_idx = int(self.path.rsplit("/", 1)[-1])
            except ValueError:
                self.send_response(400)
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            ok = self.frame_buffer.put(frame_idx, body)
            code = 200 if ok else 499
            self.send_response(code)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        self.send_response(404)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def log_message(self, format: str, *args: Any) -> None:
        return  # Keep stdout clean


def start_server(project_dir: Path, frame_buffer: FrameBuffer | None = None) -> tuple[_ReusableThreadingHTTPServer, int]:
    handler = functools.partial(
        DualRootHandler,
        engine_dir=ENGINE_DIR,
        project_dir=project_dir,
        frame_buffer=frame_buffer,
    )
    httpd = _ReusableThreadingHTTPServer(("127.0.0.1", 0), handler)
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

    # Sample up to 6 representative beats evenly across the FULL timeline (start, middle, and finale)
    total = max(1, timeline["total_frames"])
    beats = timeline["beats"]
    if len(beats) <= 6:
        sampled_beats = beats
    else:
        idxs = sorted({round(i * (len(beats) - 1) / 5) for i in range(6)})
        sampled_beats = [beats[i] for i in idxs]
    sample_frames: list[tuple[int, str]] = []
    for b in sampled_beats:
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


_CAPTURE_BATCH_JS = """async (indices) => {
  const stage = document.getElementById('stage');
  for (const f of indices) {
    window.__RENDER_FRAME(f);
    const blob = await new Promise((resolve, reject) => {
      stage.toBlob((b) => (b ? resolve(b) : reject(new Error('toBlob returned null at frame ' + f))), 'image/png');
    });
    const resp = await fetch('/_render_frame/' + f, { method: 'POST', body: blob });
    if (!resp.ok) {
      throw new Error('Frame upload rejected (' + resp.status + ') at frame ' + f);
    }
  }
}"""


def _available_ram_mb() -> int | None:
    """Read free physical RAM in MB without requiring external dependencies."""
    try:
        import psutil  # type: ignore

        return int(psutil.virtual_memory().available // (1024 * 1024))
    except Exception:
        pass
    if os.name == "nt":
        class _MEMORYSTATUSEX(ctypes.Structure):
            _fields_ = [
                ("dwLength", ctypes.c_ulong),
                ("dwMemoryLoad", ctypes.c_ulong),
                ("ullTotalPhys", ctypes.c_ulonglong),
                ("ullAvailPhys", ctypes.c_ulonglong),
                ("ullTotalPageFile", ctypes.c_ulonglong),
                ("ullAvailPageFile", ctypes.c_ulonglong),
                ("ullTotalVirtual", ctypes.c_ulonglong),
                ("ullAvailVirtual", ctypes.c_ulonglong),
                ("sullAvailExtendedVirtual", ctypes.c_ulonglong),
            ]

        stat = _MEMORYSTATUSEX()
        stat.dwLength = ctypes.sizeof(_MEMORYSTATUSEX)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat)):
            return int(stat.ullAvailPhys // (1024 * 1024))
    return None


def resolve_render_workers(requested: int, total_frames: int) -> int:
    """Choose safe parallel Chromium count from CPU cores and currently free RAM.
    requested > 0: explicit cap; requested == -1: max safe CPU/RAM concurrency; 0: balanced default (<=4).
    """
    cpu = os.cpu_count() or 4
    avail_mb = _available_ram_mb()
    if requested == -1:
        by_ram = cpu if avail_mb is None else max(1, (avail_mb - 950) // 430)
        return max(1, min(cpu, by_ram, max(1, total_frames)))
    if requested > 0:
        return max(1, min(requested, max(1, total_frames)))
    # Keep headroom for FFmpeg x264 + coordinator + Chromium processes (~480 MB/worker).
    by_cpu = max(1, min(4, cpu - 2 if cpu >= 6 else max(1, cpu - 1)))
    by_ram = by_cpu if avail_mb is None else max(1, (avail_mb - 900) // 480)
    workers = max(1, min(by_cpu, by_ram))
    if total_frames < 36:
        workers = min(workers, 2)
    return workers


def _worker_render_frames(args: tuple[str, int, int, list[int]]) -> int:
    """Spawn an isolated headless Chromium renderer for one strided frame subset."""
    url, w, h, frame_indices = args
    if not frame_indices:
        return 0
    batch_size = 4
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        try:
            page = browser.new_page(viewport={"width": w, "height": h}, device_scale_factor=1)
            page.goto(url, wait_until="networkidle")
            page.wait_for_function("window.__STUDIO_READY === true", timeout=20000)
            for i in range(0, len(frame_indices), batch_size):
                page.evaluate(_CAPTURE_BATCH_JS, frame_indices[i : i + batch_size])
        finally:
            browser.close()
    return len(frame_indices)


def run_full_render(
    page: Any,
    project_dir: Path,
    timeline: dict[str, Any],
    out_dir: Path,
    fmt: str | None = None,
    output_name: str | None = None,
    *,
    frame_buffer: FrameBuffer | None = None,
    render_url: str | None = None,
    workers: int = 0,
) -> Path:
    fps = int(timeline["fps"])
    w, h = int(timeline["width"]), int(timeline["height"])
    total_frames = int(timeline["total_frames"])
    stem = _safe_export_stem(output_name or timeline.get("output_name") or timeline.get("slug", "video"))
    export_fmt = (fmt or timeline.get("output_format") or "mp4").lower().lstrip(".")
    silent_mp4 = out_dir / f"{stem}_silent.mp4"
    final_mp4 = out_dir / f"{stem}.mp4"

    worker_count = resolve_render_workers(workers, total_frames)
    use_parallel = worker_count > 1 and frame_buffer is not None and render_url is not None
    print(f"[render_video] Rendering {total_frames} frames ({w}x{h} @ {fps}fps) using {worker_count if use_parallel else 1} worker(s)...", flush=True)

    # Capture deterministic PNG stream piped directly to ffmpeg (zero 100GB temp bundles!)
    ff_cmd = [
        "ffmpeg", "-y", "-loglevel", "error",
        "-f", "image2pipe", "-vcodec", "png", "-r", str(fps),
        "-i", "-",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "16", "-preset", "medium", "-threads", "0",
        str(silent_mp4),
    ]
    proc = subprocess.Popen(ff_cmd, stdin=subprocess.PIPE)
    assert proc.stdin is not None
    t_start = time.perf_counter()

    if use_parallel:
        assert frame_buffer is not None and render_url is not None
        feed_error: list[BaseException] = []

        def _feed_ffmpeg() -> None:
            try:
                for f in range(total_frames):
                    png_bytes = frame_buffer.take_ordered(f)
                    proc.stdin.write(png_bytes)
                    if f % fps == 0 or f == total_frames - 1:
                        elapsed = time.perf_counter() - t_start
                        print(f"[render_video] Rendered frame {f + 1}/{total_frames} ({elapsed:.1f}s)", flush=True)
            except BaseException as exc:
                feed_error.append(exc)
                frame_buffer.abort(str(exc))

        feeder = threading.Thread(target=_feed_ffmpeg, daemon=True)
        feeder.start()
        try:
            strided_lists = [list(range(idx, total_frames, worker_count)) for idx in range(worker_count)]
            with concurrent.futures.ProcessPoolExecutor(max_workers=worker_count) as pool:
                pending: set[concurrent.futures.Future[int]] = {
                    pool.submit(_worker_render_frames, (render_url, w, h, idxs))
                    for idxs in strided_lists
                    if idxs
                }
                while pending:
                    done, pending = concurrent.futures.wait(
                        pending, timeout=0.4, return_when=concurrent.futures.FIRST_EXCEPTION
                    )
                    for fut in done:
                        fut.result()
                    if feed_error:
                        raise feed_error[0]
        except BaseException as exc:
            frame_buffer.abort(str(exc))
            proc.stdin.close()
            proc.wait()
            raise
        feeder.join()
        if feed_error:
            proc.stdin.close()
            proc.wait()
            raise feed_error[0]
    else:
        canvas_loc = page.locator("#stage")
        for f in range(total_frames):
            if frame_buffer is not None:
                page.evaluate(_CAPTURE_BATCH_JS, [f])
                png_bytes = frame_buffer.take_ordered(f)
            else:
                page.evaluate(f"window.__RENDER_FRAME({f})")
                png_bytes = canvas_loc.screenshot(type="png")
            proc.stdin.write(png_bytes)
            if f % fps == 0 or f == total_frames - 1:
                elapsed = time.perf_counter() - t_start
                print(f"[render_video] Rendered frame {f + 1}/{total_frames} ({elapsed:.1f}s)", flush=True)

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
    print(f"[render_video] Exported: {exported} | QA passed: {qa['passed']} | Elapsed: {time.perf_counter() - t_start:.1f}s")
    return exported


def detect_flashes(mp4_path: Path, jump_thresh: float = 52.0, window: int = 9) -> list[dict[str, Any]]:
    """Detect unintended transient white-flash or sudden luma spikes across frames (MIT, still-to-film)."""
    raw = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(mp4_path), "-vf", "scale=64:64", "-f", "rawvideo", "-pix_fmt", "gray", "-"],
        capture_output=True, check=True,
    ).stdout
    if len(raw) < 64 * 64 * 3:
        return []
    frames = np.frombuffer(raw[: (len(raw) // (64 * 64)) * (64 * 64)], np.uint8).reshape(-1, 64, 64).astype(np.float32)
    luma = frames.mean((1, 2))
    peak = np.percentile(frames.reshape(len(frames), -1), 95, axis=1)
    pad = window // 2
    padded = np.pad(luma, pad, mode="edge")
    med = np.array([float(np.median(padded[i : i + window])) for i in range(len(luma))])
    # Flag brief transient spikes above local median (ignores sustained bright daylight scenes)
    flag = (luma - med > jump_thresh) | ((peak > 248) & (luma - med > jump_thresh * 0.72))
    if not flag.any():
        return []
    idx = np.nonzero(flag)[0]
    runs = np.split(idx, np.nonzero(np.diff(idx) > 1)[0] + 1)
    return [
        {
            "start_frame": int(r[0]),
            "end_frame": int(r[-1]),
            "max_luma": round(float(luma[r].max()), 1),
            "local_median": round(float(med[r].min()), 1),
        }
        for r in runs
        if len(r) <= 8
    ]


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
    flashes = detect_flashes(mp4_path)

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
    if flashes:
        issues.append(f"Detected unintended white flash / luma spike(s): {flashes}")

    qa = {
        "passed": len(issues) == 0,
        "video": v_stream,
        "has_audio": bool(a_stream),
        "freezes": freezes,
        "blacks": blacks,
        "flashes": flashes,
        "issues": issues,
    }
    (out_dir / "render_qa.json").write_text(json.dumps(qa, indent=2), encoding="utf-8")
    return qa


def _parse_workers_arg(val: str) -> int:
    if str(val).strip().lower() == "max":
        return -1
    return int(val)


def main() -> None:
    parser = argparse.ArgumentParser(description="Preview, storyboard, motion-grid, or render MP4.")
    parser.add_argument("project_dir", help="Project directory containing timeline.json and scenes.js")
    parser.add_argument("--mode", choices=["serve", "stills", "motion-grid", "render"], default="stills")
    parser.add_argument("--format", choices=["mp4", "mov", "webm", "mkv", "gif"], help="Output container/format override")
    parser.add_argument("--output-name", help="Output video filename stem override")
    parser.add_argument("--no-history", action="store_true", help="Do not record completed render into history DB")
    parser.add_argument("--db", help="Optional custom SQLite history DB path")
    parser.add_argument("--workers", type=_parse_workers_arg, default=0, help="Parallel headless Chromium workers (0 = balanced auto, 'max' = max safe CPU/RAM)")
    args = parser.parse_args()

    project_dir = Path(args.project_dir).resolve()
    timeline = json.loads((project_dir / "timeline.json").read_text(encoding="utf-8"))
    out_dir = project_dir / "out"
    out_dir.mkdir(exist_ok=True)

    frame_buffer = FrameBuffer(max_buffered=max(32, (os.cpu_count() or 4) * 4))
    httpd, port = start_server(project_dir, frame_buffer=frame_buffer)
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
        run_parallel = args.mode == "render" and resolve_render_workers(args.workers, int(timeline["total_frames"])) > 1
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
                if not run_parallel:
                    run_full_render(
                        page,
                        project_dir,
                        timeline,
                        out_dir,
                        fmt=args.format,
                        output_name=args.output_name,
                        frame_buffer=frame_buffer,
                        render_url=url,
                        workers=args.workers,
                    )
            browser.close()

        if run_parallel:
            run_full_render(
                None,
                project_dir,
                timeline,
                out_dir,
                fmt=args.format,
                output_name=args.output_name,
                frame_buffer=frame_buffer,
                render_url=url,
                workers=args.workers,
            )

        if args.mode == "render":
            qa_path = out_dir / "render_qa.json"
            if not args.no_history and qa_path.is_file() and json.loads(qa_path.read_text(encoding="utf-8")).get("passed"):
                db_path = Path(args.db).resolve() if args.db else None
                rec = history_db.record_video(project_dir, db_path=db_path)
                print(f"[history_db] Cached video #{rec['id']} ({rec['template_id']} / opener={rec['opener_style']}) for future variety.")
    finally:
        httpd.shutdown()


if __name__ == "__main__":
    main()
