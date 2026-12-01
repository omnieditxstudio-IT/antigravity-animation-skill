#!/usr/bin/env python3
"""
Local Web Studio Server for Kinetic Story Director:
- Serves a designer editorial workbench UI for template selection, voiceover upload,
  script + creative guidance intake, agent CLI selection, live time estimation,
  real-time SSE terminal streaming, and final MP4 / QA inspection.
- Uses Python standard library only so no extra web framework install is required.
"""

from __future__ import annotations

import argparse
import http.server
import json
import mimetypes
import os
import queue
import re
import shutil
import socketserver
import subprocess
import sys
import threading
import time
import urllib.parse
import uuid
import wave
import webbrowser
from pathlib import Path
from typing import Any

SCRIPTS_DIR = Path(__file__).resolve().parent
SKILL_ROOT = SCRIPTS_DIR.parent
REPO_ROOT = SKILL_ROOT.parent.parent
WEB_DIR = SKILL_ROOT / "web"
DEFAULT_PROJECTS_DIR = REPO_ROOT / "Projects"

sys.path.insert(0, str(SCRIPTS_DIR))
import history_db  # noqa: E402

ALLOWED_AUDIO_EXTS = {".mp3", ".wav", ".m4a", ".ogg", ".aac", ".flac"}
ALLOWED_VIDEO_FORMATS = ["mp4", "mov", "webm", "mkv", "gif"]
MAX_UPLOAD_BYTES = 120 * 1024 * 1024  # 120 MB
SAFE_RATIOS = {"9:16", "16:9"}

AGENT_SPECS: dict[str, dict[str, str]] = {
    "agy": {
        "id": "agy",
        "name": "Antigravity",
        "bin": "agy",
        "tagline": "Native Antigravity autonomous director",
        "speed_factor": "1.0",
    },
    "claude": {
        "id": "claude",
        "name": "Claude Code",
        "bin": "claude",
        "tagline": "Anthropic Claude Code CLI",
        "speed_factor": "1.05",
    },
    "codex": {
        "id": "codex",
        "name": "Codex",
        "bin": "codex",
        "tagline": "OpenAI Codex CLI",
        "speed_factor": "0.95",
    },
    "opencode": {
        "id": "opencode",
        "name": "OpenCode",
        "bin": "opencode",
        "tagline": "OpenCode autonomous CLI",
        "speed_factor": "1.0",
    },
}


def resolve_agent_exe(bin_name: str) -> str | None:
    """Resolve an agent executable on PATH, handling Windows opencode npm shim stubs."""
    exe = shutil.which(bin_name)
    if bin_name != "opencode":
        return exe

    # On Windows, npm sometimes leaves a 479-byte postinstall stub in opencode-ai/bin/opencode.exe
    candidates: list[Path] = []
    if exe:
        p = Path(exe)
        if p.suffix.lower() == ".exe" and p.stat().st_size > 10_000:
            return exe
        npm_root = p.parent / "node_modules" / "opencode-ai"
        candidates.extend([
            npm_root / "node_modules" / "opencode-windows-x64" / "bin" / "opencode.exe",
            npm_root / "node_modules" / "opencode-windows-x64-baseline" / "bin" / "opencode.exe",
        ])
    appdata = os.environ.get("APPDATA")
    if appdata:
        oc_root = Path(appdata) / "npm" / "node_modules" / "opencode-ai" / "node_modules"
        candidates.extend([
            oc_root / "opencode-windows-x64" / "bin" / "opencode.exe",
            oc_root / "opencode-windows-x64-baseline" / "bin" / "opencode.exe",
        ])
    for cand in candidates:
        if cand.is_file() and cand.stat().st_size > 100_000:
            return str(cand)
    return None if (exe and os.name == "nt") else exe


def detect_available_agents() -> list[dict[str, Any]]:
    """Probe PATH for supported AI CLI runtimes."""
    out: list[dict[str, Any]] = []
    for key, spec in AGENT_SPECS.items():
        exe = resolve_agent_exe(spec["bin"])
        out.append({
            "id": key,
            "name": spec["name"],
            "tagline": spec["tagline"],
            "available": exe is not None,
            "path": exe or "",
        })
    return out


def probe_audio_duration(audio_path: Path) -> float | None:
    """Determine audio duration via ffprobe or native wave header fallback."""
    if shutil.which("ffprobe"):
        try:
            res = subprocess.run(
                [
                    "ffprobe", "-v", "error",
                    "-show_entries", "format=duration",
                    "-of", "default=noprint_wrappers=1:nokey=1",
                    str(audio_path),
                ],
                capture_output=True, text=True, timeout=10,
            )
            val = float(res.stdout.strip())
            if val > 0:
                return round(val, 2)
        except Exception:
            pass
    if audio_path.suffix.lower() == ".wav":
        try:
            with wave.open(str(audio_path), "rb") as wf:
                sr = wf.getframerate()
                if sr > 0:
                    return round(wf.getnframes() / sr, 2)
        except Exception:
            pass
    return None


def estimate_production_time(
    duration_sec: float,
    word_count: int,
    agent_id: str = "agy",
    ratio: str = "9:16",
) -> dict[str, Any]:
    """Compute transparent stage-by-stage wall-clock ETA in seconds."""
    eff_dur = duration_sec if duration_sec > 0 else max(8.0, (max(12, word_count) / 145.0) * 60.0)
    fps = 30
    frames = max(120, int(round(eff_dur * fps)))
    speed = float(AGENT_SPECS.get(agent_id, {}).get("speed_factor", "1.0"))

    brief_sec = 4
    agent_sec = int(round((42 + eff_dur * 1.15) * speed))
    audio_sec = int(round(8 + eff_dur * 0.42))
    # 16:9 and 9:16 share 1920x1080 pixel count; capture+pipe averages ~0.16s/frame + FFmpeg QA
    render_sec = int(round(frames * 0.16 + 10))
    total_sec = brief_sec + agent_sec + audio_sec + render_sec

    return {
        "effective_audio_sec": round(eff_dur, 1),
        "estimated_frames": frames,
        "fps": fps,
        "resolution": "1080x1920" if ratio == "9:16" else "1920x1080",
        "stages": {
            "scaffold_brief": brief_sec,
            "agent_choreography": agent_sec,
            "voice_sfx_sync": audio_sec,
            "chromium_render_qa": render_sec,
        },
        "total_sec": total_sec,
    }


def _safe_video_name(raw: str) -> str:
    clean = re.sub(r"[^A-Za-z0-9._-]+", "-", (raw or "").strip()).strip("-.")
    return clean[:64]


def browse_output_directory(initial_dir: Path | None = None) -> str | None:
    """Open native Windows/desktop Explorer folder picker in an isolated subprocess."""
    start_dir = str(initial_dir if (initial_dir and initial_dir.is_dir()) else Path.home())
    py_code = (
        "import tkinter as tk; from tkinter import filedialog; "
        "r = tk.Tk(); r.withdraw(); r.attributes('-topmost', True); "
        f"p = filedialog.askdirectory(initialdir={start_dir!r}, title='Select Video Output Folder'); "
        "r.destroy(); print(p or '')"
    )
    try:
        res = subprocess.run([sys.executable, "-c", py_code], capture_output=True, text=True, timeout=120)
        picked = res.stdout.strip()
        return str(Path(picked).resolve()) if picked else None
    except Exception:
        return None


def validate_job_payload(payload: dict[str, Any], staged_audio: Path | None) -> list[str]:
    """Strict validation requiring every production field to be present and non-empty."""
    errors: list[str] = []
    catalog = history_db.load_catalog()
    valid_templates = set(catalog["templates"].keys()) | {"auto"}

    template_id = str(payload.get("template_id") or "").strip()
    ratio = str(payload.get("ratio") or "").strip()
    agent = str(payload.get("agent") or "").strip()
    guidance = str(payload.get("guidance") or "").strip()
    script = str(payload.get("script") or "").strip()
    video_name = _safe_video_name(str(payload.get("video_name") or ""))
    video_format = str(payload.get("video_format") or "").strip().lower().lstrip(".")
    output_dir = str(payload.get("output_dir") or "").strip()

    if template_id not in valid_templates:
        errors.append("Select a visual template (or Auto-Rotate).")
    if ratio not in SAFE_RATIOS:
        errors.append("Select an aspect ratio (9:16 or 16:9).")
    if agent not in AGENT_SPECS:
        errors.append("Select an AI production agent (agy, claude, codex, or opencode).")
    if not video_name:
        errors.append("Enter an output video name.")
    if video_format not in ALLOWED_VIDEO_FORMATS:
        errors.append(f"Select an output format ({', '.join(ALLOWED_VIDEO_FORMATS)}).")
    if not output_dir:
        errors.append("Select or browse an output folder.")
    if not guidance:
        errors.append("Enter creative guidance so the agent can plan scene direction.")
    if len(script.split()) < 3:
        errors.append("Paste the narration script (at least 3 words).")
    if not staged_audio or not staged_audio.is_file():
        errors.append("Attach a voiceover audio file (.mp3, .wav, .m4a, .ogg, .aac, .flac).")

    return errors


def _slugify(text: str) -> str:
    clean = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return (clean[:36] or "explainer").strip("-")


def build_agent_command(agent_id: str, brief_path: Path, repo_root: Path) -> list[str]:
    """Build headless autonomous CLI invocation for the selected agent."""
    prompt = (
        f"Execute the autonomous video production brief at '{brief_path}'. "
        "All inputs (aspect ratio, template, uploaded voiceover path, narration script, creative guidance, "
        "output name/format, and recent visual-plan avoidance rules) are already locked inside that file—do NOT ask interactive questions. "
        "Follow skills/kinetic-story-director/SKILL.md completely, author genuinely non-robotic multi-style "
        "beats.json and custom scenes.js, inspect Gate 1 (stills) and Gate 2 (motion-grid) contact sheets, "
        "and finish with render_video.py --mode render so render_qa.json passes cleanly."
    )
    exe = resolve_agent_exe(AGENT_SPECS[agent_id]["bin"]) or AGENT_SPECS[agent_id]["bin"]
    if agent_id == "agy":
        return [exe, "-p", prompt, "--dangerously-skip-permissions"]
    if agent_id == "claude":
        return [exe, "-p", prompt, "--dangerously-skip-permissions"]
    if agent_id == "codex":
        return [exe, "exec", "--dangerously-bypass-approvals-and-sandbox", "-C", str(repo_root), prompt]
    if agent_id == "opencode":
        return [exe, "run", "--dir", str(repo_root), "--auto", prompt]
    raise ValueError(f"Unsupported agent: {agent_id}")


def build_production_brief(
    project_dir: Path,
    slug: str,
    template_id: str,
    ratio: str,
    voice_file: Path,
    audio_duration: float | None,
    guidance: str,
    script: str,
    analysis: dict[str, Any],
    video_name: str = "explainer",
    video_format: str = "mp4",
    output_dir: Path | None = None,
) -> Path:
    """Write a complete Markdown brief containing all inputs + novelty guardrails."""
    brief_path = project_dir / "PRODUCTION_BRIEF.md"
    avoid = analysis.get("avoid_from_recent", {})
    blueprint = analysis.get("replan_blueprint", {})
    dur_str = f"{audio_duration:.2f}s" if audio_duration else "auto-detect via faster-whisper"
    dest_file = (output_dir or (project_dir / "out")) / f"{video_name}.{video_format}"

    content = f"""# Autonomous Video Production Brief

- **Project Folder:** `{project_dir}`
- **Slug:** `{slug}`
- **Output Video Name & Format:** `{video_name}.{video_format}` (`--output-name {video_name} --format {video_format}`)
- **Final Export Folder:** `{dest_file.parent}`
- **Aspect Ratio:** `{ratio}` (locked — do not ask user again)
- **Selected Template:** `{template_id}` (resolved starter applied in `beats.json`)
- **Attached Voiceover:** `{voice_file}` (`{dur_str}`)

## 1. Visual Plan Diversity & Novelty Constraints (Analyzed from History DB)
- **Cached Plans Analyzed:** {analysis.get('history_analyzed', 0)}
- **Avoid Recent Templates:** {json.dumps(avoid.get('templates', []))}
- **Avoid Recent Openers:** {json.dumps(avoid.get('openers', []))}
- **Avoid Recent Palettes:** {json.dumps(avoid.get('palettes', []))}
- **Avoid Recent Stage Worlds:** {json.dumps(avoid.get('stage_worlds', []))}
- **Avoid Recent Overused Motifs:** {json.dumps(avoid.get('motifs', []))}
- **Recommended Fresh Blueprint:**
```json
{json.dumps(blueprint, indent=2)}
```

## 2. User Creative Guidance
{guidance.strip()}

## 3. Exact Narration Script
{script.strip()}

## 4. Required Execution Pipeline (Non-Interactive)
1. Rewrite `{project_dir / 'beats.json'}` so the narration beats preserve every word of the **Exact Narration Script**, honor **User Creative Guidance**, showcase distinct `visual_metaphor`s away from the avoided motifs, vary `stage_world`/`shot_size`, and include `sub_events` (`<= 2.2s` visual cadence) plus >= 3 styles. Keep `"output_name": "{video_name}"` and `"output_format": "{video_format}"`.
2. Run voice alignment on the attached audio:
   `python "{SCRIPTS_DIR / 'voice_sync.py'}" "{project_dir}" --input-audio "{voice_file}"`
3. Lock timeline cuts and verify novelty:
   `python "{SCRIPTS_DIR / 'plan_and_audit.py'}" "{project_dir}" --auto-replan`
4. Upgrade `{project_dir / 'scenes.js'}` using `/engine/core/*` (`math.js`, `rig2d.js`, `styles.js`, `lighting.js`, `props.js`) and `/shared-assets/props/*.svg` with genuine secondary motion, anticipation/overshoot, eye tracking, and human design craft (zero robotic slides or static placeholders).
5. Build SFX + `-14 LUFS` master audio:
   `python "{SCRIPTS_DIR / 'sfx_studio.py'}" "{project_dir}"`
6. Run QA Gate 1 & Gate 2, visually inspect the contact sheets, fix any defects, then render in the requested format:
   `python "{SCRIPTS_DIR / 'render_video.py'}" "{project_dir}" --mode stills`
   `python "{SCRIPTS_DIR / 'render_video.py'}" "{project_dir}" --mode motion-grid`
   `python "{SCRIPTS_DIR / 'render_video.py'}" "{project_dir}" --mode render --output-name "{video_name}" --format {video_format}`
"""
    brief_path.write_text(content, encoding="utf-8")
    return brief_path


class StudioJob:
    """State container for a running or finished studio production job."""

    def __init__(self, job_id: str, project_dir: Path, slug: str, estimate: dict[str, Any], payload: dict[str, Any]) -> None:
        self.id = job_id
        self.project_dir = project_dir
        self.slug = slug
        self.estimate = estimate
        self.payload = payload
        self.status = "queued"  # queued | running | completed | failed | cancelled
        self.phase = "scaffold"
        self.started_at = time.time()
        self.finished_at: float | None = None
        self.exit_code: int | None = None
        self.logs: list[dict[str, Any]] = []
        self.artifacts: dict[str, Any] = {}
        self.proc: subprocess.Popen[str] | None = None
        self._lock = threading.Lock()
        self._subscribers: list[queue.Queue[dict[str, Any]]] = []

    def subscribe(self) -> queue.Queue[dict[str, Any]]:
        q: queue.Queue[dict[str, Any]] = queue.Queue()
        with self._lock:
            for entry in self.logs:
                q.put({"event": "log", "data": entry})
            q.put({"event": "state", "data": self.snapshot()})
            self._subscribers.append(q)
        return q

    def unsubscribe(self, q: queue.Queue[dict[str, Any]]) -> None:
        with self._lock:
            if q in self._subscribers:
                self._subscribers.remove(q)

    def _emit(self, event: str, data: dict[str, Any]) -> None:
        with self._lock:
            for q in list(self._subscribers):
                q.put({"event": event, "data": data})

    def append_log(self, line: str, stream: str = "stdout") -> None:
        entry = {
            "ts": round(time.time() - self.started_at, 1),
            "stream": stream,
            "text": line.rstrip("\r\n"),
        }
        with self._lock:
            self.logs.append(entry)
            if len(self.logs) > 2000:
                self.logs = self.logs[-1500:]
        self._emit("log", entry)

    def update_state(self, **kwargs: Any) -> None:
        with self._lock:
            for k, v in kwargs.items():
                setattr(self, k, v)
            snap = self._snapshot_unlocked()
        self._emit("state", snap)

    def _snapshot_unlocked(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "slug": self.slug,
            "project_rel": str(self.project_dir.name),
            "status": self.status,
            "phase": self.phase,
            "started_at": self.started_at,
            "finished_at": self.finished_at,
            "elapsed_sec": round((self.finished_at or time.time()) - self.started_at, 1),
            "estimate": self.estimate,
            "exit_code": self.exit_code,
            "artifacts": self.artifacts,
        }

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            return self._snapshot_unlocked()


class JobManager:
    """Manages audio uploads, active production jobs, subprocess streaming, and artifact discovery."""

    def __init__(self, projects_dir: Path = DEFAULT_PROJECTS_DIR) -> None:
        self.projects_dir = projects_dir.resolve()
        self.staging_dir = self.projects_dir / ".staging"
        self.projects_dir.mkdir(parents=True, exist_ok=True)
        self.staging_dir.mkdir(parents=True, exist_ok=True)
        self.uploads: dict[str, dict[str, Any]] = {}
        self.jobs: dict[str, StudioJob] = {}
        self._lock = threading.Lock()

    def save_upload(self, filename: str, raw_bytes: bytes) -> dict[str, Any]:
        safe_name = Path(filename or "voiceover.mp3").name
        ext = Path(safe_name).suffix.lower()
        if ext not in ALLOWED_AUDIO_EXTS:
            raise ValueError(f"Unsupported audio format '{ext}'. Allowed: {sorted(ALLOWED_AUDIO_EXTS)}")
        if not raw_bytes or len(raw_bytes) > MAX_UPLOAD_BYTES:
            raise ValueError("Audio upload must be between 1 byte and 120 MB.")

        upload_id = uuid.uuid4().hex[:12]
        folder = self.staging_dir / upload_id
        folder.mkdir(parents=True, exist_ok=True)
        dest = folder / safe_name
        dest.write_bytes(raw_bytes)
        dur = probe_audio_duration(dest)
        meta = {
            "upload_id": upload_id,
            "filename": safe_name,
            "size_bytes": len(raw_bytes),
            "duration_sec": dur,
            "path": dest,
        }
        with self._lock:
            self.uploads[upload_id] = meta
        return {k: v for k, v in meta.items() if k != "path"}

    def default_output_dirs(self) -> list[dict[str, str]]:
        cands = [
            ("Default Workspace (Projects/)", str(self.projects_dir)),
            ("User Videos", str(Path.home() / "Videos")),
            ("Desktop", str(Path.home() / "Desktop")),
        ]
        seen: set[str] = set()
        out: list[dict[str, str]] = []
        for lbl, p in cands:
            norm = str(Path(p).resolve())
            if norm not in seen:
                seen.add(norm)
                out.append({"label": lbl, "path": norm})
        return out

    def start_job(self, payload: dict[str, Any]) -> StudioJob:
        upload_id = str(payload.get("upload_id") or "").strip()
        with self._lock:
            up_meta = self.uploads.get(upload_id)
        staged_path = up_meta["path"] if up_meta else None

        errors = validate_job_payload(payload, staged_path)
        if errors:
            raise ValueError(" ".join(errors))

        assert staged_path is not None and up_meta is not None
        script = str(payload["script"]).strip()
        guidance = str(payload["guidance"]).strip()
        template_id = str(payload["template_id"]).strip()
        ratio = str(payload["ratio"]).strip()
        agent = str(payload["agent"]).strip()
        video_name = _safe_video_name(str(payload["video_name"]))
        video_format = str(payload["video_format"]).strip().lower().lstrip(".")
        output_dir = Path(str(payload["output_dir"]).strip()).expanduser().resolve()

        agent_info = next((a for a in detect_available_agents() if a["id"] == agent), None)
        if not agent_info or not agent_info["available"]:
            raise ValueError(f"Selected agent CLI '{agent}' is not installed on PATH.")

        slug = _slugify(video_name or " ".join(script.split()[:5]))
        stamp = time.strftime("%Y%m%d-%H%M%S")
        job_id = uuid.uuid4().hex[:10]
        project_dir = self.projects_dir / f"{stamp}-{slug}"
        project_dir.mkdir(parents=True, exist_ok=True)

        voice_dest = project_dir / f"source_voice{staged_path.suffix.lower()}"
        shutil.copy2(staged_path, voice_dest)

        dur = float(up_meta["duration_sec"] or 0.0)
        estimate = estimate_production_time(dur, len(script.split()), agent_id=agent, ratio=ratio)
        job = StudioJob(job_id, project_dir, slug, estimate, payload)
        with self._lock:
            self.jobs[job_id] = job

        thread = threading.Thread(
            target=self._run_worker,
            args=(job, template_id, ratio, agent, voice_dest, up_meta.get("duration_sec"), guidance, script, video_name, video_format, output_dir),
            daemon=True,
        )
        thread.start()
        return job

    def cancel_job(self, job_id: str) -> bool:
        with self._lock:
            job = self.jobs.get(job_id)
        if not job:
            return False
        proc = job.proc
        if proc and proc.poll() is None:
            job.append_log("[studio] Cancellation requested by user — terminating process...", "stderr")
            if os.name == "nt":
                subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], capture_output=True)
            else:
                proc.terminate()
        job.update_state(status="cancelled", finished_at=time.time())
        return True

    def _run_step(self, job: StudioJob, cmd: list[str], cwd: Path, label: str) -> int:
        job.append_log(f"$ {' '.join(cmd)}", "cmd")
        env = {**os.environ, "PYTHONUNBUFFERED": "1", "PYTHONIOENCODING": "utf-8"}
        proc = subprocess.Popen(
            cmd,
            cwd=str(cwd),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            bufsize=1,
            env=env,
        )
        job.proc = proc
        assert proc.stdout is not None
        for line in proc.stdout:
            job.append_log(line, "stdout")
        rc = proc.wait()
        job.proc = None
        if rc != 0:
            job.append_log(f"[{label}] exited with code {rc}", "stderr")
        return rc

    def _poll_artifacts(self, job: StudioJob, stop_event: threading.Event) -> None:
        seen: set[str] = set()
        proj_rel = urllib.parse.quote(job.project_dir.name)
        while not stop_event.is_set():
            arts: dict[str, Any] = {}
            out_dir = job.project_dir / "out"
            phase = job.phase

            if (job.project_dir / "PRODUCTION_BRIEF.md").is_file() and "brief" not in seen:
                seen.add("brief")
                phase = "agent"
            if (job.project_dir / "voice.wav").is_file():
                if "voice" not in seen:
                    seen.add("voice")
                    job.append_log("[studio_watch] Detected aligned voice.wav & words.json", "info")
                phase = "voice"
            if (out_dir / "audit_report.json").is_file():
                try:
                    audit = json.loads((out_dir / "audit_report.json").read_text(encoding="utf-8"))
                    arts["novelty_score"] = audit.get("novelty_score")
                    arts["audit_passed"] = audit.get("passed")
                except Exception:
                    pass
                phase = "audit"
            if (job.project_dir / "scenes.js").is_file() and "scenes" not in seen:
                seen.add("scenes")
                job.append_log("[studio_watch] Detected authored scenes.js", "info")
            if (out_dir / "storyboard.jpg").is_file():
                arts["storyboard_url"] = f"/projects/{proj_rel}/out/storyboard.jpg"
                if "stills" not in seen:
                    seen.add("stills")
                    job.append_log("[studio_watch] Gate 1 storyboard ready: out/storyboard.jpg", "info")
                phase = "qa"
            if (out_dir / "motion_grid.jpg").is_file():
                arts["motion_grid_url"] = f"/projects/{proj_rel}/out/motion_grid.jpg"
                if "motion" not in seen:
                    seen.add("motion")
                    job.append_log("[studio_watch] Gate 2 motion grid ready: out/motion_grid.jpg", "info")
                phase = "qa"
            if (out_dir / "render_qa.json").is_file():
                try:
                    qa = json.loads((out_dir / "render_qa.json").read_text(encoding="utf-8"))
                    arts["qa_passed"] = qa.get("passed")
                except Exception:
                    pass
            exports = (
                [
                    p for p in out_dir.iterdir()
                    if p.is_file() and p.suffix.lower().lstrip(".") in ALLOWED_VIDEO_FORMATS and not p.stem.endswith("_silent")
                ]
                if out_dir.is_dir() else []
            )
            if exports:
                req_fmt = str(job.payload.get("video_format") or "mp4").lower()
                matching = [p for p in exports if p.suffix.lower().lstrip(".") == req_fmt]
                chosen = max(matching or exports, key=lambda p: p.stat().st_mtime)
                arts["video_url"] = f"/projects/{proj_rel}/out/{urllib.parse.quote(chosen.name)}"
                arts["video_name"] = chosen.name
                arts["output_format"] = chosen.suffix.lower().lstrip(".")
                phase = "render"

            if arts != job.artifacts or phase != job.phase:
                job.update_state(artifacts=arts, phase=phase)
            stop_event.wait(0.8)

    def _run_worker(
        self,
        job: StudioJob,
        template_id: str,
        ratio: str,
        agent: str,
        voice_file: Path,
        audio_dur: float | None,
        guidance: str,
        script: str,
        video_name: str,
        video_format: str,
        output_dir: Path,
    ) -> None:
        job.update_state(status="running", phase="scaffold")
        stop_watch = threading.Event()
        watcher = threading.Thread(target=self._poll_artifacts, args=(job, stop_watch), daemon=True)
        watcher.start()
        try:
            job.append_log("[studio] Step 1/3 — Analyzing old visual plans in History DB...", "info")
            analysis = history_db.analyze_visual_plans()
            job.append_log(
                f"[history_db] Analyzed {analysis['history_analyzed']} prior plan(s) -> fresh template={analysis['replan_blueprint']['template_id']}, world={analysis['replan_blueprint']['stage_world']}, palette={analysis['replan_blueprint']['palette_id']}",
                "info",
            )

            init_cmd = [
                sys.executable,
                str(SCRIPTS_DIR / "init_project.py"),
                str(job.project_dir),
                "--template", template_id,
                "--ratio", ratio,
                "--force",
            ]
            rc = self._run_step(job, init_cmd, REPO_ROOT, "init_project")
            if rc != 0:
                job.update_state(status="failed", exit_code=rc, finished_at=time.time())
                return

            beats_file = job.project_dir / "beats.json"
            if beats_file.is_file():
                bdata = json.loads(beats_file.read_text(encoding="utf-8"))
                bdata["slug"] = job.slug
                bdata["title"] = video_name
                bdata["output_name"] = video_name
                bdata["output_format"] = video_format
                beats_file.write_text(json.dumps(bdata, indent=2), encoding="utf-8")

            brief_path = build_production_brief(
                job.project_dir, job.slug, template_id, ratio, voice_file, audio_dur, guidance, script, analysis,
                video_name=video_name, video_format=video_format, output_dir=output_dir,
            )
            job.append_log(f"[studio] Wrote {brief_path.name} — dispatching autonomous director ({agent})...", "info")
            job.update_state(phase="agent")

            agent_cmd = build_agent_command(agent, brief_path, REPO_ROOT)
            rc = self._run_step(job, agent_cmd, REPO_ROOT, agent)
            if job.status == "cancelled":
                return

            # Final artifact flush before closing watcher
            time.sleep(0.9)
            stop_watch.set()
            watcher.join(timeout=2.0)

            out_dir = job.project_dir / "out"
            exports = (
                [
                    p for p in out_dir.iterdir()
                    if p.is_file() and p.suffix.lower().lstrip(".") in ALLOWED_VIDEO_FORMATS and not p.stem.endswith("_silent")
                ]
                if out_dir.is_dir() else []
            )
            if rc == 0 and exports:
                matching = [p for p in exports if p.suffix.lower().lstrip(".") == video_format]
                src_export = max(matching or exports, key=lambda p: p.stat().st_mtime)
                output_dir.mkdir(parents=True, exist_ok=True)
                dest_export = output_dir / f"{video_name}{src_export.suffix.lower()}"
                if dest_export.resolve() != src_export.resolve():
                    shutil.copy2(src_export, dest_export)
                final_arts = dict(job.artifacts)
                final_arts["saved_path"] = str(dest_export)
                job.append_log(f"[studio] Export saved -> {dest_export}", "info")
                job.update_state(status="completed", phase="done", exit_code=0, artifacts=final_arts, finished_at=time.time())
            elif rc == 0:
                job.append_log("[studio] Agent exited 0, but no final video export was found in out/.", "stderr")
                job.update_state(status="failed", exit_code=1, finished_at=time.time())
            else:
                job.update_state(status="failed", exit_code=rc, finished_at=time.time())
        except Exception as exc:
            job.append_log(f"[studio] Unexpected worker error: {exc}", "stderr")
            job.update_state(status="failed", exit_code=1, finished_at=time.time())
        finally:
            stop_watch.set()


class ReuseThreadingHTTPServer(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    allow_reuse_address = True


def _make_handler(manager: JobManager):
    class StudioHandler(http.server.BaseHTTPRequestHandler):
        def log_message(self, fmt: str, *args: Any) -> None:
            return

        def _send_json(self, code: int, data: Any) -> None:
            raw = json.dumps(data).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def _serve_file(self, file_path: Path, support_range: bool = False) -> None:
            if not file_path.is_file():
                self._send_json(404, {"error": "File not found"})
                return
            mime, _ = mimetypes.guess_type(str(file_path))
            ctype = mime or "application/octet-stream"
            size = file_path.stat().st_size

            range_hdr = self.headers.get("Range") if support_range else None
            if range_hdr and range_hdr.startswith("bytes="):
                spec = range_hdr[6:].split(",")[0].strip()
                start_s, end_s = spec.split("-", 1)
                start = int(start_s) if start_s else 0
                end = int(end_s) if end_s else size - 1
                end = min(end, size - 1)
                length = max(0, end - start + 1)
                self.send_response(206)
                self.send_header("Content-Type", ctype)
                self.send_header("Accept-Ranges", "bytes")
                self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
                self.send_header("Content-Length", str(length))
                self.end_headers()
                with file_path.open("rb") as fh:
                    fh.seek(start)
                    remaining = length
                    while remaining > 0:
                        chunk = fh.read(min(65536, remaining))
                        if not chunk:
                            break
                        self.wfile.write(chunk)
                        remaining -= len(chunk)
                return

            self.send_response(200)
            self.send_header("Content-Type", ctype)
            self.send_header("Accept-Ranges", "bytes")
            self.send_header("Content-Length", str(size))
            self.end_headers()
            with file_path.open("rb") as fh:
                shutil.copyfileobj(fh, self.wfile)

        def do_GET(self) -> None:
            parsed = urllib.parse.urlparse(self.path)
            path = parsed.path

            if path == "/" or path == "/index.html":
                self._serve_file(WEB_DIR / "index.html")
                return
            if path in ("/styles.css", "/app.js"):
                self._serve_file(WEB_DIR / path.lstrip("/"))
                return

            if path == "/api/bootstrap":
                catalog = history_db.load_catalog()
                analysis = history_db.analyze_visual_plans()
                recent = history_db.get_recent_history(limit=4)
                self._send_json(200, {
                    "templates": catalog["templates"],
                    "palettes": catalog["palettes"],
                    "agents": detect_available_agents(),
                    "output_dirs": manager.default_output_dirs(),
                    "video_formats": ALLOWED_VIDEO_FORMATS,
                    "variety_analysis": analysis,
                    "recent_videos": recent,
                    "estimate_default": estimate_production_time(0.0, 45, "agy", "9:16"),
                })
                return

            if path.startswith("/api/jobs/") and path.endswith("/events"):
                job_id = path.split("/")[3]
                job = manager.jobs.get(job_id)
                if not job:
                    self._send_json(404, {"error": "Job not found"})
                    return
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Cache-Control", "no-cache")
                self.send_header("Connection", "keep-alive")
                self.end_headers()
                q = job.subscribe()
                try:
                    while True:
                        try:
                            msg = q.get(timeout=1.5)
                            payload = f"event: {msg['event']}\ndata: {json.dumps(msg['data'])}\n\n"
                            self.wfile.write(payload.encode("utf-8"))
                            self.wfile.flush()
                            if msg["event"] == "state" and msg["data"]["status"] in ("completed", "failed", "cancelled"):
                                # Keep open briefly only if final flush pending, then close cleanly
                                if q.empty():
                                    break
                        except queue.Empty:
                            self.wfile.write(b": ping\n\n")
                            self.wfile.flush()
                            if job.status in ("completed", "failed", "cancelled") and q.empty():
                                break
                except (BrokenPipeError, ConnectionResetError, OSError):
                    pass
                finally:
                    job.unsubscribe(q)
                return

            if path.startswith("/projects/"):
                rel = urllib.parse.unquote(path[len("/projects/"):]).lstrip("/")
                target = (manager.projects_dir / rel).resolve()
                if not target.is_relative_to(manager.projects_dir):
                    self._send_json(403, {"error": "Forbidden path"})
                    return
                self._serve_file(target, support_range=True)
                return

            self._send_json(404, {"error": "Not found"})

        def do_POST(self) -> None:
            parsed = urllib.parse.urlparse(self.path)
            path = parsed.path
            length = int(self.headers.get("Content-Length", "0") or 0)
            if length > MAX_UPLOAD_BYTES:
                self._send_json(413, {"error": "Payload too large"})
                return

            if path == "/api/voiceover":
                raw_name = urllib.parse.unquote(self.headers.get("X-Filename", "voiceover.mp3"))
                body = self.rfile.read(length)
                try:
                    meta = manager.save_upload(raw_name, body)
                except ValueError as exc:
                    self._send_json(400, {"error": str(exc)})
                    return
                self._send_json(200, meta)
                return

            if path == "/api/browse-dir":
                try:
                    req_data = json.loads(self.rfile.read(length).decode("utf-8")) if length > 0 else {}
                except Exception:
                    req_data = {}
                cur = str(req_data.get("current_dir") or "").strip()
                picked = browse_output_directory(Path(cur).expanduser() if cur else manager.projects_dir)
                self._send_json(200, {"selected": picked})
                return

            if path == "/api/jobs":
                try:
                    body = json.loads(self.rfile.read(length).decode("utf-8"))
                    job = manager.start_job(body)
                except ValueError as exc:
                    self._send_json(400, {"error": str(exc)})
                    return
                except Exception as exc:
                    self._send_json(400, {"error": f"Invalid request: {exc}"})
                    return
                self._send_json(201, job.snapshot())
                return

            if path.startswith("/api/jobs/") and path.endswith("/cancel"):
                job_id = path.split("/")[3]
                if not manager.cancel_job(job_id):
                    self._send_json(404, {"error": "Job not found"})
                    return
                self._send_json(200, {"cancelled": True})
                return

            self._send_json(404, {"error": "Not found"})

    return StudioHandler


def start_studio_server(port: int = 8765, projects_dir: Path = DEFAULT_PROJECTS_DIR) -> tuple[ReuseThreadingHTTPServer, int, JobManager]:
    manager = JobManager(projects_dir=projects_dir)
    handler = _make_handler(manager)
    httpd = ReuseThreadingHTTPServer(("127.0.0.1", port), handler)
    actual_port = httpd.server_address[1]
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    return httpd, actual_port, manager


def main() -> None:
    parser = argparse.ArgumentParser(description="Launch the Kinetic Story Director Web Studio UI.")
    parser.add_argument("--port", type=int, default=8765, help="Local port to bind (default 8765)")
    parser.add_argument("--no-open", action="store_true", help="Do not open browser automatically")
    args = parser.parse_args()

    httpd, actual_port, _ = start_studio_server(port=args.port)
    url = f"http://127.0.0.1:{actual_port}/"
    print(f"[web_studio] Kinetic Story Director UI running at: {url}", flush=True)
    print("Press Ctrl+C to stop server.", flush=True)
    if not args.no_open:
        webbrowser.open(url)
    try:
        threading.Event().wait()
    except KeyboardInterrupt:
        print("\n[web_studio] Shutting down...")
    finally:
        httpd.shutdown()


if __name__ == "__main__":
    main()
