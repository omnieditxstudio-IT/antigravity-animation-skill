#!/usr/bin/env python3
"""
Local Web Studio Server for Omni Animate Studio:
- Serves a designer editorial workbench UI for template selection, voiceover upload,
  script + creative guidance intake, agent CLI selection, live time estimation,
  real-time SSE terminal streaming, and final MP4 / QA inspection.
- Uses Python standard library only so no extra web framework install is required.
"""

from __future__ import annotations

import argparse
import codecs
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
from typing import Any, Callable

SCRIPTS_DIR = Path(__file__).resolve().parent
SKILL_ROOT = SCRIPTS_DIR.parent
REPO_ROOT = SKILL_ROOT.parent.parent
WEB_DIR = SKILL_ROOT / "web"
DEFAULT_PROJECTS_DIR = REPO_ROOT / "Projects"

sys.path.insert(0, str(SCRIPTS_DIR))
import history_db  # noqa: E402
import script_comprehension  # noqa: E402
import voice_sync  # noqa: E402

import requests  # noqa: E402

ALLOWED_AUDIO_EXTS = {".mp3", ".wav", ".m4a", ".ogg", ".aac", ".flac"}
ALLOWED_VIDEO_FORMATS = ["mp4", "mov", "webm", "mkv", "gif"]
ALLOWED_VOICE_MODES = {"file", "script"}
ALLOWED_TTS_PROVIDERS = {"elevenlabs", "aistudio", "pockettts"}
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


PIPELINE_STAGES: list[tuple[str, str]] = [
    ("scaffold", "Brief & Init"),
    ("voice", "Voice & Align"),
    ("author", "Beats, Audit & Code"),
    ("audio", "SFX & Master"),
    ("qa", "QA Gates"),
    ("render", "Frame Render"),
    ("export", "Save & Verify"),
]
STAGE_ORDER = {sid: idx for idx, (sid, _) in enumerate(PIPELINE_STAGES)}

FORMAT_TRANSCODE_FACTOR: dict[str, float] = {
    "mp4": 0.0,
    "mov": 0.05,
    "mkv": 0.02,
    "webm": 0.75,
    "gif": 0.35,
}


def estimate_production_time(
    duration_sec: float,
    word_count: int,
    agent_id: str = "agy",
    ratio: str = "9:16",
    video_format: str = "mp4",
    voice_mode: str = "file",
    has_alignment: bool = False,
    calibration: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Compute calibrated stage-by-stage wall-clock ETA in seconds."""
    eff_dur = duration_sec if duration_sec > 0 else max(8.0, (max(12, word_count) / 145.0) * 60.0)
    fps = 30
    frames = max(120, int(round(eff_dur * fps)))
    speed = float(AGENT_SPECS.get(agent_id, {}).get("speed_factor", "1.0"))
    cal = calibration or {}
    cal_samples = int(cal.get("sample_count") or 0)
    agent_scale = float(cal.get("agent_speed_scale") or 1.0)
    sec_per_frame = float(cal.get("render_sec_per_frame") or 0.16)
    fmt = (video_format or "mp4").lower().lstrip(".")
    fmt_overhead = int(round(eff_dur * FORMAT_TRANSCODE_FACTOR.get(fmt, 0.0)))

    scaffold_sec = 4
    if voice_mode == "script" and not has_alignment:
        voice_sec = int(round(6 + eff_dur * 0.25))
    elif has_alignment:
        voice_sec = int(round(3 + eff_dur * 0.08))
    else:
        voice_sec = int(round(6 + eff_dur * 0.30))

    author_sec = max(18, int(round((42 + eff_dur * 1.15) * speed * agent_scale)))
    audio_sec = int(round(5 + eff_dur * 0.16))
    qa_sec = int(round(8 + max(4.0, eff_dur * 0.22)))
    render_sec = int(round(frames * sec_per_frame + 10 + fmt_overhead))
    export_sec = 2

    pipeline_stages = [
        {"id": "scaffold", "label": "Brief & Init", "est_sec": scaffold_sec},
        {"id": "voice", "label": "Voice & Align", "est_sec": voice_sec},
        {"id": "author", "label": "Beats, Audit & Code", "est_sec": author_sec},
        {"id": "audio", "label": "SFX & Master", "est_sec": audio_sec},
        {"id": "qa", "label": "QA Gates", "est_sec": qa_sec},
        {"id": "render", "label": "Frame Render", "est_sec": render_sec},
        {"id": "export", "label": "Save & Verify", "est_sec": export_sec},
    ]
    total_sec = sum(s["est_sec"] for s in pipeline_stages)

    return {
        "effective_audio_sec": round(eff_dur, 1),
        "estimated_frames": frames,
        "fps": fps,
        "resolution": "1080x1920" if ratio == "9:16" else "1920x1080",
        "sec_per_frame": round(sec_per_frame, 3),
        "format_overhead_sec": fmt_overhead,
        "calibration_samples": cal_samples,
        "basis": f"calibrated ({cal_samples} prior run{'s' if cal_samples != 1 else ''})" if cal_samples > 0 else "stage model",
        "stages": {
            "scaffold_brief": scaffold_sec,
            "agent_choreography": author_sec,
            "voice_sfx_sync": voice_sec + audio_sec,
            "chromium_render_qa": qa_sec + render_sec + export_sec,
        },
        "pipeline_stages": pipeline_stages,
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
    voice_mode = str(payload.get("voice_mode") or "file").strip().lower()
    tts_provider = str(payload.get("tts_provider") or "elevenlabs").strip().lower()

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

    has_audio = bool(staged_audio and staged_audio.is_file())
    if voice_mode not in ALLOWED_VOICE_MODES:
        errors.append("Select a voiceover mode (file or script).")
    elif voice_mode == "file":
        if not has_audio:
            errors.append("Attach a voiceover audio file (.mp3, .wav, .m4a, .ogg, .aac, .flac).")
    else:
        if tts_provider not in ALLOWED_TTS_PROVIDERS:
            errors.append("Select a voiceover generator (elevenlabs or aistudio).")
        elif not has_audio and not voice_sync.resolve_provider_api_key(tts_provider, prefer_settings=True):
            label = "ElevenLabs" if tts_provider == "elevenlabs" else "Google AI Studio"
            errors.append(f"Configure your {label} API key in Settings (or generate voiceover first).")

    return errors


def _slugify(text: str) -> str:
    clean = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return (clean[:36] or "explainer").strip("-")


def build_agent_command(
    agent_id: str,
    brief_path: Path | None,
    repo_root: Path,
    custom_prompt: str | None = None,
    stream_json: bool = False,
    disable_slash_commands: bool = False,
) -> list[str]:
    """Build headless autonomous CLI invocation for the selected agent."""
    prompt = custom_prompt or (
        f"Execute the autonomous video production brief at '{brief_path}'. "
        "All inputs (aspect ratio, template, uploaded voiceover path, narration script, creative guidance, "
        "output name/format, and recent visual-plan avoidance rules) are already locked inside that file—do NOT ask interactive questions. "
        "Follow skills/kinetic-story-director/SKILL.md completely, author genuinely non-robotic multi-style "
        "beats.json and custom scenes.js, inspect Gate 1 (stills) and Gate 2 (motion-grid) contact sheets, "
        "and finish with render_video.py --mode render so render_qa.json passes cleanly."
    )
    exe = resolve_agent_exe(AGENT_SPECS[agent_id]["bin"]) or AGENT_SPECS[agent_id]["bin"]
    if agent_id == "agy":
        cmd = [exe, "-p", prompt, "--dangerously-skip-permissions"]
        if disable_slash_commands:
            cmd.append("--disable-slash-commands")
        if stream_json:
            cmd.extend(["--output-format", "stream-json"])
        return cmd
    if agent_id == "claude":
        cmd = [exe, "-p", prompt, "--dangerously-skip-permissions"]
        if stream_json:
            cmd.extend(["--output-format", "stream-json", "--verbose", "--include-partial-messages"])
        return cmd
    if agent_id == "codex":
        cmd = [exe, "exec", "--dangerously-bypass-approvals-and-sandbox", "-C", str(repo_root)]
        if stream_json:
            cmd.append("--json")
        cmd.append(prompt)
        return cmd
    if agent_id == "opencode":
        cmd = [exe, "run", "--dir", str(repo_root), "--auto"]
        if stream_json:
            cmd.extend(["--format", "json"])
        cmd.append(prompt)
        return cmd
    raise ValueError(f"Unsupported agent: {agent_id}")


_IMPORTANT_LOG_RE = re.compile(
    r"(\[render_video\]|\[voice_sync\]|\[plan_and_audit\]|\[sfx_studio\]|\[init_project\]|"
    r"\[auto_replan\]|\[history_db\]|Rendered frame|PASSED|FAILED|Error|Exception|Traceback)",
    re.IGNORECASE,
)


def _format_tool_call(name: str, tool_input: Any) -> tuple[str, str, str]:
    """Summarize a tool invocation into (stream, log_line, action_label)."""
    tname = (name or "tool").strip()
    inp = tool_input if isinstance(tool_input, dict) else {}
    low = tname.lower()
    if any(k in low for k in ("bash", "command", "shell", "exec", "terminal")):
        cmd_s = str(inp.get("command") or inp.get("CommandLine") or inp.get("cmd") or "").strip()
        short = cmd_s.replace("\n", " ")[:140]
        return ("cmd", f"$ {short or tname}", f"Running: {short[:64] or tname}")
    path_s = str(
        inp.get("file_path")
        or inp.get("path")
        or inp.get("TargetFile")
        or inp.get("Path")
        or inp.get("AbsolutePath")
        or inp.get("DirectoryPath")
        or inp.get("SearchPath")
        or ""
    ).strip()
    base = Path(path_s).name if path_s else ""
    if any(k in low for k in ("write", "edit", "replace", "create")):
        lbl = base or path_s or tname
        return ("tool", f"[{tname}] {path_s or lbl}", f"Editing {lbl}")
    if any(k in low for k in ("read", "view", "list", "grep", "find", "search", "glob")):
        lbl = base or str(inp.get("pattern") or inp.get("query") or inp.get("Query") or "")[:40] or tname
        return ("tool", f"[{tname}] {path_s or lbl}", f"Inspecting {lbl}")
    return ("tool", f"[{tname}] {json.dumps(inp)[:120] if inp else ''}".strip(), f"Tool: {tname}")


def _summarize_tool_output(text: str, is_error: bool = False) -> list[tuple[str, str]]:
    """Keep salient pipeline lines and trim verbose tool dumps so Live Terminal stays legible."""
    lines = [ln.rstrip() for ln in text.splitlines() if ln.strip()]
    if not lines:
        return []
    stream = "stderr" if is_error else "stdout"
    if len(lines) <= 12:
        return [(stream, ln) for ln in lines]
    important = [ln for ln in lines if _IMPORTANT_LOG_RE.search(ln)]
    if important:
        kept = important[:8] + ([f"... ({len(lines) - len(important)} other lines)"] if len(lines) > len(important) else [])
        return [(stream, ln) for ln in kept]
    return [(stream, ln) for ln in lines[:4]] + [(stream, f"... ({len(lines) - 6} lines omitted) ...")] + [(stream, ln) for ln in lines[-2:]]


def parse_agent_stream_line(raw_line: str) -> dict[str, Any]:
    """
    Parse one line from an agent CLI (--output-format stream-json / --json / --format json).
    Returns dict with keys: is_json, logs=[(stream, text)], text_delta, final_response, action, error.
    """
    s = raw_line.strip()
    if not s:
        return {"is_json": False, "logs": [], "text_delta": "", "final_response": "", "action": None, "error": False}
    if not s.startswith("{"):
        return {"is_json": False, "logs": [("stdout", raw_line)], "text_delta": "", "final_response": "", "action": None, "error": False}

    try:
        ev = json.loads(s)
    except Exception:
        return {"is_json": False, "logs": [("stdout", raw_line)], "text_delta": "", "final_response": "", "action": None, "error": False}

    if not isinstance(ev, dict):
        return {"is_json": False, "logs": [("stdout", raw_line)], "text_delta": "", "final_response": "", "action": None, "error": False}

    logs: list[tuple[str, str]] = []
    text_delta = ""
    final_response = ""
    action: str | None = None
    is_err = False

    # 0. Antigravity (agy) NDJSON envelope: {"event": "init" | "step_update" | "result", ...}
    ev_kind = str(ev.get("event") or "")
    if ev_kind:
        if ev_kind == "init":
            init_obj = ev.get("init") or {}
            tools = init_obj.get("tools") or []
            logs.append(("info", f"[agy] Session initialized ({len(tools)} tools ready)"))
            return {"is_json": True, "logs": logs, "text_delta": "", "final_response": "", "action": "Agent initialized", "error": False}
        if ev_kind == "step_update":
            su = ev.get("step_update") or {}
            stype = str(su.get("step_type") or "")
            sstate = str(su.get("state") or "")
            delta = str(su.get("text_delta") or "")
            if delta:
                text_delta = delta
            if "thinking" in stype or "reason" in stype:
                action = "Agent reasoning..."
            elif stype == "user_input":
                action = "Processing prompt..."
            elif stype == "agent_response":
                action = "Streaming agent reply..."
            elif stype:
                # Real `agy --output-format stream-json` nests tool args & stdout inside step_update.tool_info
                tool_info = su.get("tool_info") if isinstance(su.get("tool_info"), dict) else {}
                tool_name = str(su.get("tool_name") or tool_info.get("name") or su.get("name") or stype)
                cmd_hint = (
                    tool_info.get("parameters")
                    or su.get("command")
                    or su.get("tool_input")
                    or su.get("input")
                    or {}
                )
                if isinstance(cmd_hint, str):
                    cmd_hint = {"command": cmd_hint}
                tool_out = (
                    tool_info.get("output")
                    or tool_info.get("error")
                    or su.get("output")
                    or su.get("error")
                )
                if sstate == "ACTIVE":
                    st, msg, act = _format_tool_call(tool_name, cmd_hint)
                    logs.append((st, msg))
                    action = act
                elif tool_out:
                    is_tool_err = sstate == "ERROR" or bool(tool_info.get("error") or su.get("error"))
                    logs.extend(_summarize_tool_output(str(tool_out), is_error=is_tool_err))
                    action = f"Tool error: {tool_name}" if is_tool_err else f"Finished: {tool_name}"
                else:
                    action = f"Step: {tool_name}"
            return {"is_json": True, "logs": logs, "text_delta": text_delta, "final_response": "", "action": action, "error": False}
        if ev_kind == "result":
            res_obj = ev.get("result") or {}
            status_s = str(res_obj.get("status") or "").upper()
            is_err = status_s not in ("", "SUCCESS", "OK", "COMPLETED") or bool(res_obj.get("error"))
            resp_txt = str(res_obj.get("response") or res_obj.get("error") or "").strip()
            dur_s = res_obj.get("duration_seconds")
            dur_note = f" in {float(dur_s):.1f}s" if dur_s is not None else ""
            if is_err:
                logs.append(("stderr", f"[agy] Failed{dur_note}: {resp_txt[:220]}"))
            else:
                logs.append(("info", f"[agy] Completed{dur_note} ({len(resp_txt)} chars)"))
                final_response = resp_txt
            return {
                "is_json": True,
                "logs": logs,
                "text_delta": "",
                "final_response": final_response,
                "action": "Agent error" if is_err else "Agent finished",
                "error": is_err,
            }

    ev_type = str(ev.get("type") or "")

    # 1. Claude / Agy streaming text delta
    if ev_type == "content_block_delta":
        delta = ev.get("delta") or {}
        if delta.get("type") == "text_delta" and delta.get("text"):
            text_delta = str(delta["text"])
        elif delta.get("type") == "thinking_delta":
            action = "Agent reasoning..."
        return {"is_json": True, "logs": logs, "text_delta": text_delta, "final_response": "", "action": action, "error": False}

    if ev_type == "content_block_start":
        cb = ev.get("content_block") or {}
        if cb.get("type") == "tool_use":
            st, msg, act = _format_tool_call(str(cb.get("name") or "tool"), cb.get("input"))
            logs.append((st, msg))
            action = act
        elif cb.get("type") == "thinking":
            action = "Agent planning..."
        return {"is_json": True, "logs": logs, "text_delta": "", "final_response": "", "action": action, "error": False}

    # 2. Claude / Agy assistant or user(tool_result) message envelopes
    if ev_type in ("assistant", "user"):
        msg_obj = ev.get("message") or {}
        content = msg_obj.get("content") if isinstance(msg_obj, dict) else ev.get("content")
        if isinstance(content, list):
            for blk in content:
                if not isinstance(blk, dict):
                    continue
                btype = blk.get("type")
                if btype == "text" and blk.get("text"):
                    for ln in str(blk["text"]).splitlines():
                        if ln.strip():
                            logs.append(("agent", f"[agent] {ln.strip()}"))
                elif btype == "tool_use":
                    st, msg, act = _format_tool_call(str(blk.get("name") or "tool"), blk.get("input"))
                    logs.append((st, msg))
                    action = act
                elif btype == "tool_result":
                    err_flag = bool(blk.get("is_error"))
                    raw_c = blk.get("content")
                    if isinstance(raw_c, list):
                        txt = "\n".join(str(p.get("text") or "") for p in raw_c if isinstance(p, dict))
                    else:
                        txt = str(raw_c or "")
                    logs.extend(_summarize_tool_output(txt, is_error=err_flag))
                    is_err = is_err or err_flag
        elif isinstance(content, str) and content.strip():
            logs.append(("agent" if ev_type == "assistant" else "stdout", content.strip()))
        return {"is_json": True, "logs": logs, "text_delta": "", "final_response": "", "action": action, "error": is_err}

    # 3. OpenCode / generic tool_use or text event
    if ev_type in ("tool_use", "text", "step_start", "step_finish"):
        part = ev.get("part") or ev
        if ev_type == "tool_use" or part.get("type") == "tool":
            state_obj = part.get("state") or {}
            tname = str(part.get("tool") or part.get("name") or "tool")
            st, msg, act = _format_tool_call(tname, state_obj.get("input") or part.get("input"))
            logs.append((st, msg))
            action = act
            if state_obj.get("output"):
                logs.extend(_summarize_tool_output(str(state_obj["output"]), is_error=state_obj.get("status") == "error"))
        elif part.get("text"):
            for ln in str(part["text"]).splitlines():
                if ln.strip():
                    logs.append(("agent", f"[agent] {ln.strip()}"))
        return {"is_json": True, "logs": logs, "text_delta": "", "final_response": "", "action": action, "error": False}

    # 4. Codex JSONL events (item.started / item.completed)
    if ev_type in ("item.started", "item.completed"):
        item = ev.get("item") or {}
        itype = str(item.get("type") or "")
        if itype == "command_execution":
            cmd_s = str(item.get("command") or "").strip()
            if ev_type == "item.started" and cmd_s:
                logs.append(("cmd", f"$ {cmd_s}"))
                action = f"Running: {cmd_s[:64]}"
            elif ev_type == "item.completed":
                out_s = str(item.get("aggregated_output") or "")
                rc = item.get("exit_code")
                logs.extend(_summarize_tool_output(out_s, is_error=bool(rc and rc != 0)))
        elif itype == "agent_message" and item.get("text"):
            for ln in str(item["text"]).splitlines():
                if ln.strip():
                    logs.append(("agent", f"[agent] {ln.strip()}"))
        elif itype == "file_change" and item.get("changes"):
            for ch in item["changes"]:
                logs.append(("tool", f"[edit] {ch.get('path', '')}"))
                action = f"Updated {Path(str(ch.get('path', ''))).name}"
        elif itype == "reasoning" and item.get("text"):
            action = f"Thinking: {str(item['text']).strip()[:60]}"
        return {"is_json": True, "logs": logs, "text_delta": "", "final_response": "", "action": action, "error": False}

    # 5. Final result / error envelopes
    if ev_type in ("result", "error"):
        is_err = bool(ev.get("is_error")) or ev_type == "error"
        res_txt = str(ev.get("result") or ev.get("error") or ev.get("message") or "").strip()
        if res_txt:
            logs.extend(_summarize_tool_output(res_txt, is_error=is_err))
            if not is_err:
                final_response = res_txt
        return {"is_json": True, "logs": logs, "text_delta": "", "final_response": final_response, "action": None, "error": is_err}

    if ev_type == "system" and ev.get("subtype") == "init":
        model = ev.get("model") or ""
        logs.append(("info", f"[agent] Session initialized{f' ({model})' if model else ''}"))
        action = "Agent initialized"
    return {"is_json": True, "logs": logs, "text_delta": "", "final_response": "", "action": action, "error": False}


def extract_chat_blocks(reply_text: str) -> tuple[str | None, str | None]:
    """Extract fenced ```script``` and ```guidance``` blocks from assistant chat replies."""
    script_m = re.search(r"```script\s*\r?\n(.*?)```", reply_text, re.DOTALL | re.IGNORECASE)
    guidance_m = re.search(r"```guidance\s*\r?\n(.*?)```", reply_text, re.DOTALL | re.IGNORECASE)
    extracted_script = script_m.group(1).strip() if script_m else None
    extracted_guidance = guidance_m.group(1).strip() if guidance_m else None
    return (extracted_script or None), (extracted_guidance or None)


def list_voices_for_provider(provider: str) -> dict[str, Any]:
    """Return available voices for ElevenLabs, Google AI Studio, or local Pocket-TTS."""
    prov = (provider or "elevenlabs").strip().lower()
    if prov == "aistudio":
        return {"provider": "aistudio", "voices": voice_sync.AISTUDIO_VOICES, "source": "builtin"}
    if prov == "pockettts":
        return {"provider": "pockettts", "voices": voice_sync.list_pocket_tts_voices(), "source": "local"}
    if prov != "elevenlabs":
        raise ValueError(f"Unsupported TTS provider: {provider}")

    api_key = voice_sync.resolve_provider_api_key("elevenlabs", prefer_settings=True)
    if not api_key:
        return {"provider": "elevenlabs", "voices": voice_sync.ELEVENLABS_DEFAULT_VOICES, "source": "builtin"}
    try:
        voices = voice_sync.list_elevenlabs_voices(api_key)
        return {"provider": "elevenlabs", "voices": voices or voice_sync.ELEVENLABS_DEFAULT_VOICES, "source": "api"}
    except Exception as exc:
        return {
            "provider": "elevenlabs",
            "voices": voice_sync.ELEVENLABS_DEFAULT_VOICES,
            "source": "builtin",
            "warning": str(exc),
        }


def run_studio_chat(
    messages: list[dict[str, Any]],
    context: dict[str, Any] | None = None,
    backend: str = "auto",
    agent_id: str | None = None,
    hub: Any | None = None,
) -> dict[str, Any]:
    """Plan scripts and creative visual guidance via Google AI Studio (primary) or local CLI fallback."""
    cleaned_msgs: list[dict[str, str]] = []
    for m in messages or []:
        role = str(m.get("role") or "user").strip().lower()
        text = str(m.get("content") or "").strip()
        if text:
            cleaned_msgs.append({"role": "assistant" if role in ("assistant", "model") else "user", "content": text})
    if not cleaned_msgs:
        raise ValueError("Enter a message to start planning.")

    ctx = context or {}
    tpl = str(ctx.get("template_id") or "auto")
    ratio = str(ctx.get("ratio") or "9:16")
    cur_script = str(ctx.get("script") or "").strip()
    cur_guidance = str(ctx.get("guidance") or "").strip()
    tpl_cfg = history_db.load_catalog().get("templates", {}).get(tpl, {})
    tpl_hint = f" ({tpl_cfg['name']} — {tpl_cfg['best_for']})" if tpl_cfg else ""
    arc_hint = ("\nRecommended template arc:\n" + "\n".join(tpl_cfg["story_beats"])) if tpl_cfg.get("story_beats") else ""

    system_prompt = (
        "You are Omni Animate Studio's Script & Creative Director assistant. "
        "Help the user plan crisp, human-sounding explainer/short-form scripts and visual direction. "
        f"Current project settings: aspect_ratio={ratio}, template={tpl}{tpl_hint}."
        + arc_hint
        + (f"\nCurrent script draft:\n{cur_script}\n" if cur_script else "")
        + (f"Current visual guidance:\n{cur_guidance}\n" if cur_guidance else "")
        + "\nRules:\n"
        "- Whenever you write or revise a narration script, put ONLY the exact spoken words "
        "(no stage brackets like [cut] and no speaker labels) inside a fenced ```script block.\n"
        "- Whenever you suggest visual style, camera pacing, or metaphor notes, put them in a fenced ```guidance block.\n"
        "- Keep explanations concise so the user can immediately apply the script and generate voiceover."
    )

    settings = voice_sync.load_studio_settings()
    gemini_key = voice_sync.resolve_provider_api_key("aistudio", prefer_settings=True)
    use_gemini = bool(gemini_key) and backend in ("auto", "gemini", "aistudio")

    if use_gemini:
        contents = []
        for m in cleaned_msgs:
            role = "model" if m["role"] == "assistant" else "user"
            if not contents and role == "model":
                continue
            contents.append({"role": role, "parts": [{"text": m["content"]}]})
        if not contents:
            contents = [{"role": "user", "parts": [{"text": cleaned_msgs[-1]["content"]}]}]

        chat_model = settings["gemini_chat_model"] or voice_sync.DEFAULT_AISTUDIO_CHAT_MODEL
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{chat_model}:generateContent"
        if hub is not None:
            hub.begin_op("chat", f"Studio Chat · {chat_model}", f"Asking {chat_model}...", est_sec=6.0)
            hub.append_log(f"[chat] POST Google AI Studio ({chat_model}, {len(contents)} turns)", "cmd")
        try:
            resp = requests.post(
                url,
                headers={"x-goog-api-key": gemini_key, "Content-Type": "application/json"},
                json={
                    "systemInstruction": {"parts": [{"text": system_prompt}]},
                    "contents": contents,
                    "generationConfig": {"temperature": 0.7},
                },
                timeout=60,
            )
            if resp.status_code != 200:
                raise ValueError(f"Google AI Studio chat error {resp.status_code}: {resp.text[:300]}")
            data = resp.json()
            parts: list[str] = []
            for cand in data.get("candidates", []):
                for part in (cand.get("content") or {}).get("parts", []):
                    if part.get("text"):
                        parts.append(part["text"])
            reply = "\n".join(parts).strip()
            if not reply:
                raise ValueError("Google AI Studio returned an empty reply.")
            if hub is not None:
                hub.append_log(f"[chat] {chat_model} replied ({len(reply)} chars)", "agent")
                hub.end_op(f"Ready — Studio Chat reply ({chat_model})")
        except Exception as exc:
            if hub is not None:
                hub.append_log(f"[chat] Error: {exc}", "stderr")
                hub.end_op(f"Chat error: {str(exc)[:64]}")
            raise
        ext_script, ext_guidance = extract_chat_blocks(reply)
        return {
            "reply": reply,
            "backend": "aistudio",
            "model": chat_model,
            "extracted_script": ext_script,
            "extracted_guidance": ext_guidance,
        }

    # Fallback to installed local CLI agent when Gemini API key is not configured.
    avail = [a["id"] for a in detect_available_agents() if a["available"]]
    chosen_agent = agent_id if (agent_id in avail) else (avail[0] if avail else None)
    if not chosen_agent:
        raise ValueError("Configure your Google AI Studio API key in Settings (or install a local CLI agent) to use Studio Chat.")

    convo = "\n\n".join(f"{m['role'].upper()}: {m['content']}" for m in cleaned_msgs[-8:])
    cli_prompt = (
        f"{system_prompt}\n\n"
        "IMPORTANT: Reply in plain Markdown text ONLY. Do NOT read/edit repository files or run commands.\n\n"
        f"Conversation:\n{convo}\n\nASSISTANT:"
    )
    cmd = build_agent_command(
        chosen_agent,
        None,
        REPO_ROOT,
        custom_prompt=cli_prompt,
        stream_json=True,
        disable_slash_commands=(chosen_agent == "agy"),
    )
    if hub is not None:
        hub.begin_op("chat", f"Studio Chat · {chosen_agent}", f"Launching {chosen_agent} CLI...", est_sec=18.0)
        safe_flags = " ".join(tok for tok in cmd[1:] if tok != cli_prompt)
        hub.append_log(
            f"$ {Path(cmd[0]).name} -p <studio-chat {len(cleaned_msgs)} turns> {safe_flags}".strip(),
            "cmd",
            action_hint=f"Waiting for {chosen_agent}...",
        )
    try:
        rc, raw_lines, reply = _stream_process(
            cmd,
            REPO_ROOT,
            parse_stream_json=True,
            on_log=(lambda msg, st, hint: hub.append_log(msg, st, action_hint=hint)) if hub is not None else None,
            on_action=(lambda act: hub.update_state(current_action=act)) if hub is not None else None,
            on_proc=(lambda p: hub.update_state(active_pid=p.pid if p else None, active_cmd=f"chat:{chosen_agent}" if p else "")) if hub is not None else None,
            timeout_sec=120.0,
        )
        if rc != 0:
            err_tail = "\n".join(raw_lines[-6:]) if raw_lines else reply
            raise ValueError(f"CLI chat ({chosen_agent}) failed (exit {rc}): {err_tail[:300]}")
        reply = (reply or "").strip()
        if not reply:
            raise ValueError(f"CLI chat ({chosen_agent}) returned an empty response.")
        if hub is not None:
            hub.end_op(f"Ready — Studio Chat ({chosen_agent})")
    except Exception as exc:
        if hub is not None:
            hub.append_log(f"[chat] {exc}", "stderr")
            hub.end_op(f"Chat error: {str(exc)[:64]}")
        raise
    ext_script, ext_guidance = extract_chat_blocks(reply)
    return {
        "reply": reply,
        "backend": chosen_agent,
        "model": AGENT_SPECS[chosen_agent]["name"],
        "extracted_script": ext_script,
        "extracted_guidance": ext_guidance,
    }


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
    tpl_cfg = history_db.load_catalog().get("templates", {}).get(template_id, {})
    comp_plan = script_comprehension.analyze_script(
        script,
        guidance=guidance,
        template_id=template_id,
        audio_duration_sec=audio_duration,
        variety_analysis=analysis,
    )
    resolved_tpl = comp_plan.get("resolved_template") or template_id
    if not tpl_cfg:
        tpl_cfg = history_db.load_catalog().get("templates", {}).get(resolved_tpl, {})
    arc_block = (
        "\n## Template Narrative Arc\n" + "\n".join(f"- {s}" for s in tpl_cfg["story_beats"]) + "\n"
        if tpl_cfg.get("story_beats")
        else ""
    )
    beat_summary_lines = [
        f"- **{b['id']}** (`{b['style']}` · `{b['visual_layout']}` · `{b['camera']['move']}`) — Headline: `{b['headline_text']}` (spotlight `{b['emphasis_word']}`) — {b['visual_metaphor']}"
        for b in comp_plan.get("beats", [])
    ]
    comp_block = "\n".join(beat_summary_lines) or "- (Single-beat script)"

    content = f"""# Autonomous Video Production Brief

- **Project Folder:** `{project_dir}`
- **Slug:** `{slug}`
- **Output Video Name & Format:** `{video_name}.{video_format}` (`--output-name {video_name} --format {video_format}`)
- **Final Export Folder:** `{dest_file.parent}`
- **Aspect Ratio:** `{ratio}` (locked — do not ask user again)
- **Selected Template:** `{template_id}` (resolved starter applied in `beats.json`)
- **Attached Voiceover:** `{voice_file}` (`{dur_str}`)
{arc_block}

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

## 3B. Script-to-Visual Comprehension Blueprint (Pre-Analyzed Score: {comp_plan.get('comprehension_score', 80)}/100)
- **Resolved Best-Fit Template:** `{resolved_tpl}` ({comp_plan.get('template_reason', '')})
- **Target Visual Cadence:** {comp_plan.get('distinct_styles', 1)} styles · {comp_plan.get('distinct_layouts', 1)} cognitive layouts · {comp_plan.get('words_per_sec', 2.4)} words/s
{comp_block}

## 4. Required Execution Pipeline (Non-Interactive)
1. Rewrite `{project_dir / 'beats.json'}` so the narration beats preserve every word of the **Exact Narration Script**, honor **User Creative Guidance**, showcase distinct `visual_metaphor`s away from the avoided motifs, vary `stage_world`/`shot_size`, and include `sub_events` (`<= 2.2s` visual cadence) plus >= 3 styles. Keep `"output_name": "{video_name}"` and `"output_format": "{video_format}"`.
2. Run voice alignment on the attached audio:
   `python "{SCRIPTS_DIR / 'voice_sync.py'}" "{project_dir}" --input-audio "{voice_file}"`
3. Lock timeline cuts and verify novelty:
   `python "{SCRIPTS_DIR / 'plan_and_audit.py'}" "{project_dir}" --auto-replan`
4. Upgrade `{project_dir / 'scenes.js'}` using `/engine/core/*` (`math.js` incl. `cutTheCurveOffset`/`holdMoveHold`/`cameraTrajectory`/`nudgeCurve`, `rig2d.js` incl. `resolveCharacterBlocking`, `styles.js` incl. `drawSafeTopBanner`/`drawAppWindowCard`/`drawRadialGaugeCard`/`drawChalkboardBackdrop`/`drawPinnedCollageGrid`, `transitions.js` incl. `inverse_zoom`/`cut_the_curve`/`card_wipe`, `maps.js` incl. `drawDocumentaryMap` + `MAP_THEMES` backed by `/shared-assets/maps/world_110m.json` and `scripts/map_tools.py`, `lighting.js`, `props.js` incl. `drawOversizedCursor`) and `/shared-assets/props/*.svg` (plus local Three.js / WebGL2 `depthshot.js` / Canvas procedural graphics if helpful — NEVER call paid video or image generation model APIs) with genuine secondary motion, varied character sides/scales, anticipation/overshoot, eye tracking, seam vector continuity, and human design craft (robotic visuals, plain spinning 3D cubes, uniform character sides, linear slides, static maps, idle wobble loops, or static placeholders are forbidden).
5. Build SFX + `-14 LUFS` master audio:
   `python "{SCRIPTS_DIR / 'sfx_studio.py'}" "{project_dir}"`
6. Run QA Gate 1 & Gate 2, visually inspect the contact sheets, fix any defects, then render in the requested format:
   `python "{SCRIPTS_DIR / 'render_video.py'}" "{project_dir}" --mode stills`
   `python "{SCRIPTS_DIR / 'render_video.py'}" "{project_dir}" --mode motion-grid`
   `python "{SCRIPTS_DIR / 'render_video.py'}" "{project_dir}" --mode render --workers max --output-name "{video_name}" --format {video_format}`
"""
    brief_path.write_text(content, encoding="utf-8")
    return brief_path


_FRAME_RE = re.compile(r"Rendered frame\s+(\d+)\s*/\s*(\d+)")
_VOICE_RE = re.compile(r"\[voice_sync\]\s+Wrote\s+\S+\s+\(([0-9.]+)s\)\s+and\s+(\d+)\s+words")
_AUDIT_RE = re.compile(r"\[(?:plan_and_audit|auto_replan)\].*?novelty=(\d+)|\[plan_and_audit\]\s+(PASSED|FAILED)")
_SFX_RE = re.compile(r"\[sfx_studio\]\s+Mix ready")


def _build_subprocess_env() -> dict[str, str]:
    env = {**os.environ, "PYTHONUNBUFFERED": "1", "PYTHONIOENCODING": "utf-8", "FORCE_COLOR": "0"}
    settings = voice_sync.load_studio_settings()
    if settings.get("elevenlabs_api_key"):
        env["ELEVENLABS_API_KEY"] = settings["elevenlabs_api_key"]
    if settings.get("gemini_api_key"):
        env["GEMINI_API_KEY"] = settings["gemini_api_key"]
    return env


def _stream_process(
    cmd: list[str],
    cwd: Path,
    *,
    parse_stream_json: bool = False,
    on_log: Callable[[str, str, str | None], Any] | None = None,
    on_action: Callable[[str], Any] | None = None,
    on_proc: Callable[[subprocess.Popen[bytes] | None], Any] | None = None,
    timeout_sec: float | None = None,
) -> tuple[int, list[str], str]:
    """Run a child process unbuffered, streaming stdout/stderr + stream-json events incrementally."""
    proc = subprocess.Popen(
        cmd,
        cwd=str(cwd),
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        bufsize=0,
        env=_build_subprocess_env(),
    )
    if on_proc is not None:
        on_proc(proc)

    timed_out = False

    def _kill_timed_out() -> None:
        nonlocal timed_out
        timed_out = True
        if proc.poll() is None:
            if os.name == "nt":
                subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], capture_output=True)
            else:
                proc.terminate()

    timer = threading.Timer(timeout_sec, _kill_timed_out) if timeout_sec else None
    if timer is not None:
        timer.daemon = True
        timer.start()

    assert proc.stdout is not None
    fd = proc.stdout.fileno()
    decoder = codecs.getincrementaldecoder("utf-8")(errors="replace")
    line_buf = ""
    delta_buf = ""
    raw_lines: list[str] = []
    all_deltas: list[str] = []
    fallback_agent_lines: list[str] = []
    final_response = ""

    def _flush_delta() -> None:
        nonlocal delta_buf
        txt = delta_buf.strip()
        delta_buf = ""
        if txt and on_log is not None:
            on_log(f"[agent] {txt}", "agent", None)

    def _handle_line(raw_ln: str) -> None:
        nonlocal delta_buf, final_response
        if not parse_stream_json:
            if raw_ln.strip():
                raw_lines.append(raw_ln)
                if on_log is not None:
                    on_log(raw_ln, "stdout", None)
            return

        parsed = parse_agent_stream_line(raw_ln)
        if not parsed["is_json"] and raw_ln.strip():
            raw_lines.append(raw_ln)
        if parsed.get("final_response"):
            final_response = str(parsed["final_response"])
        if parsed["text_delta"]:
            d = str(parsed["text_delta"])
            all_deltas.append(d)
            delta_buf += d
            if parsed["action"] and on_action is not None:
                on_action(parsed["action"])
            if "\n" in delta_buf or len(delta_buf) >= 90:
                parts = delta_buf.split("\n")
                for p in parts[:-1]:
                    if p.strip() and on_log is not None:
                        on_log(f"[agent] {p.strip()}", "agent", parsed["action"])
                delta_buf = parts[-1]
                if len(delta_buf) >= 90:
                    _flush_delta()
            return

        if parsed["logs"] or parsed["action"] or parsed.get("final_response"):
            _flush_delta()
        for st, msg in parsed["logs"]:
            if st == "agent" and msg.startswith("[agent] "):
                fallback_agent_lines.append(msg[len("[agent] "):])
            if on_log is not None:
                on_log(msg, st, parsed["action"])
        if not parsed["logs"] and parsed["action"] and on_action is not None:
            on_action(parsed["action"])

    try:
        while True:
            chunk = os.read(fd, 4096)
            if not chunk:
                tail = decoder.decode(b"", final=True)
                line_buf += tail
                if line_buf.strip():
                    _handle_line(line_buf)
                _flush_delta()
                break
            line_buf += decoder.decode(chunk, final=False)
            while "\n" in line_buf or "\r" in line_buf:
                idx_n = line_buf.find("\n")
                idx_r = line_buf.find("\r")
                cuts = [i for i in (idx_n, idx_r) if i >= 0]
                cut = min(cuts)
                ln = line_buf[:cut]
                skip = 2 if (line_buf[cut:cut + 2] == "\r\n") else 1
                line_buf = line_buf[cut + skip:]
                _handle_line(ln)
        rc = proc.wait()
    finally:
        if timer is not None:
            timer.cancel()
        if proc.stdout is not None:
            try:
                proc.stdout.close()
            except Exception:
                pass
        if on_proc is not None:
            on_proc(None)

    if timed_out and rc == 0:
        rc = 124
    reply_text = (
        final_response
        or "".join(all_deltas).strip()
        or "\n".join(fallback_agent_lines).strip()
        or "\n".join(ln for ln in raw_lines if not ln.lstrip().startswith("{")).strip()
    )
    return rc, raw_lines, reply_text


def _default_stage_states() -> dict[str, dict[str, Any]]:
    stages: dict[str, dict[str, Any]] = {}
    for sid, label in PIPELINE_STAGES:
        stages[sid] = {
            "id": sid,
            "label": label,
            "status": "pending",
            "est_sec": 0,
            "started_at": None,
            "finished_at": None,
            "actual_sec": None,
            "detail": "",
        }
    return stages


def _job_headline(snap: dict[str, Any]) -> str:
    slug = snap.get("slug") or "video"
    labels = {
        "queued": f"Queued · {slug}",
        "running": f"Running · {slug}",
        "completed": f"Completed · {slug}",
        "failed": f"Failed · {slug}",
        "cancelled": f"Cancelled · {slug}",
    }
    return labels.get(str(snap.get("status") or ""), slug)


class StudioTelemetryHub:
    """Global real-time telemetry and log hub across Server, Chat, TTS, Uploads, and Production Jobs."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._subscribers: list[queue.Queue[dict[str, Any]]] = []
        self._boot_at = time.time()
        self._logs: list[dict[str, Any]] = []
        self._next_seq = 1
        self._op_est_sec = 0.0
        self._state: dict[str, Any] = {
            "id": None,
            "mode": "idle",
            "status": "idle",
            "headline": "Idle",
            "phase": "idle",
            "current_stage": "scaffold",
            "current_action": "Server ready — waiting for input",
            "active_pid": None,
            "active_cmd": "",
            "started_at": None,
            "last_activity_at": self._boot_at,
            "idle_sec": 0.0,
            "finished_at": None,
            "elapsed_sec": 0.0,
            "progress_pct": 0.0,
            "eta_remaining_sec": None,
            "eta_total_sec": None,
            "eta_basis": "Ready",
            "eta_confidence": "high",
            "stages": list(_default_stage_states().values()),
            "telemetry": {
                "beat_count": 0,
                "words_count": 0,
                "board_count": 0,
                "motion_count": 0,
                "render_frame": 0,
                "render_total_frames": 0,
                "render_fps": 0.0,
                "render_sec_per_frame": None,
                "silent_bytes": 0,
                "files": [],
            },
            "artifacts": {},
        }

    def _emit_unlocked(self, event: str, data: dict[str, Any]) -> None:
        for q in list(self._subscribers):
            q.put({"event": event, "data": data})

    def _snapshot_unlocked(self) -> dict[str, Any]:
        now = time.time()
        snap = dict(self._state)
        snap["stages"] = [dict(s) for s in self._state.get("stages", [])]
        snap["telemetry"] = dict(self._state.get("telemetry") or {})
        snap["idle_sec"] = round(max(0.0, now - float(snap.get("last_activity_at") or now)), 1)
        if snap.get("mode") != "job" and snap.get("status") == "running" and snap.get("started_at"):
            elapsed = max(0.0, now - float(snap["started_at"]))
            est = max(2.0, float(self._op_est_sec or 12.0))
            if elapsed > est * 0.85:
                est = elapsed * 1.2 + 3.0
            rem = max(1.0, est - elapsed)
            snap["elapsed_sec"] = round(elapsed, 1)
            snap["eta_remaining_sec"] = round(rem, 1)
            snap["eta_total_sec"] = round(elapsed + rem, 1)
            snap["progress_pct"] = round(min(92.0, max(6.0, (elapsed / est) * 100.0)), 1)
        return snap

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            return self._snapshot_unlocked()

    def recent_logs(self, limit: int = 120) -> list[dict[str, Any]]:
        with self._lock:
            return list(self._logs[-limit:])

    def subscribe(self, replay_limit: int = 150) -> queue.Queue[dict[str, Any]]:
        q: queue.Queue[dict[str, Any]] = queue.Queue()
        with self._lock:
            q.put({"event": "state", "data": self._snapshot_unlocked()})
            for entry in self._logs[-replay_limit:]:
                q.put({"event": "log", "data": entry})
            self._subscribers.append(q)
        return q

    def unsubscribe(self, q: queue.Queue[dict[str, Any]]) -> None:
        with self._lock:
            if q in self._subscribers:
                self._subscribers.remove(q)

    def begin_op(self, mode: str, headline: str, action: str, est_sec: float = 12.0) -> None:
        now = time.time()
        with self._lock:
            if self._state.get("mode") == "job" and self._state.get("status") == "running":
                self._state["current_action"] = action
                self._state["last_activity_at"] = now
                snap = self._snapshot_unlocked()
                self._emit_unlocked("state", snap)
                return
            self._op_est_sec = max(1.0, float(est_sec))
            self._state.update({
                "id": None,
                "mode": mode,
                "status": "running",
                "headline": headline,
                "phase": mode,
                "current_action": action,
                "active_pid": None,
                "active_cmd": mode,
                "started_at": now,
                "last_activity_at": now,
                "finished_at": None,
                "elapsed_sec": 0.0,
                "progress_pct": 8.0,
                "eta_remaining_sec": round(self._op_est_sec, 1),
                "eta_total_sec": round(self._op_est_sec, 1),
                "eta_basis": f"{mode.upper()} stream",
                "eta_confidence": "medium",
            })
            snap = self._snapshot_unlocked()
            self._emit_unlocked("state", snap)

    def update_state(self, **kwargs: Any) -> None:
        now = time.time()
        with self._lock:
            if self._state.get("mode") == "job" and self._state.get("status") == "running" and "current_action" in kwargs:
                self._state["last_activity_at"] = now
                return
            tel_patch = kwargs.pop("telemetry_patch", None)
            if isinstance(tel_patch, dict):
                self._state["telemetry"].update(tel_patch)
            self._state.update(kwargs)
            self._state["last_activity_at"] = now
            snap = self._snapshot_unlocked()
            self._emit_unlocked("state", snap)

    def end_op(self, action: str = "Server ready — waiting for input") -> None:
        now = time.time()
        with self._lock:
            if self._state.get("mode") == "job" and self._state.get("status") == "running":
                return
            started = self._state.get("started_at")
            elapsed = round(max(0.0, now - float(started)), 1) if started else 0.0
            self._op_est_sec = 0.0
            self._state.update({
                "mode": "idle",
                "status": "idle",
                "headline": "Idle",
                "phase": "idle",
                "current_action": action,
                "active_pid": None,
                "active_cmd": "",
                "started_at": None,
                "last_activity_at": now,
                "finished_at": now,
                "elapsed_sec": elapsed,
                "progress_pct": 0.0,
                "eta_remaining_sec": None,
                "eta_total_sec": None,
                "eta_basis": "Ready",
                "eta_confidence": "high",
            })
            snap = self._snapshot_unlocked()
            self._emit_unlocked("state", snap)

    def append_log(self, line: str, stream: str = "stdout", action_hint: str | None = None) -> None:
        now = time.time()
        clean = line.rstrip("\r\n")
        with self._lock:
            self._state["last_activity_at"] = now
            if clean:
                entry = {
                    "seq": self._next_seq,
                    "ts": round(now - self._boot_at, 1),
                    "stream": stream,
                    "text": clean,
                }
                self._next_seq += 1
                self._logs.append(entry)
                if len(self._logs) > 2000:
                    self._logs = self._logs[-1500:]
                self._emit_unlocked("log", entry)
            if action_hint:
                self._state["current_action"] = action_hint
                self._emit_unlocked("state", self._snapshot_unlocked())

    def publish_job_log(self, entry: dict[str, Any], state_snap: dict[str, Any] | None = None) -> None:
        now = time.time()
        with self._lock:
            self._state["last_activity_at"] = now
            hub_entry = {
                "seq": self._next_seq,
                "ts": entry["ts"],
                "stream": entry["stream"],
                "text": entry["text"],
            }
            self._next_seq += 1
            self._logs.append(hub_entry)
            if len(self._logs) > 2000:
                self._logs = self._logs[-1500:]
            self._emit_unlocked("log", hub_entry)
            if state_snap is not None:
                self._state = {
                    **state_snap,
                    "mode": "job",
                    "headline": _job_headline(state_snap),
                }
                self._emit_unlocked("state", self._snapshot_unlocked())

    def sync_job_state(self, state_snap: dict[str, Any]) -> None:
        with self._lock:
            self._state = {
                **state_snap,
                "mode": "job",
                "headline": _job_headline(state_snap),
            }
            self._emit_unlocked("state", self._snapshot_unlocked())


class StudioJob:
    """State container for a running or finished studio production job."""

    def __init__(
        self,
        job_id: str,
        project_dir: Path,
        slug: str,
        estimate: dict[str, Any],
        payload: dict[str, Any],
        hub: StudioTelemetryHub | None = None,
    ) -> None:
        self.id = job_id
        self.project_dir = project_dir
        self.slug = slug
        self.estimate = estimate
        self.payload = payload
        self._hub = hub
        self.status = "queued"  # queued | running | completed | failed | cancelled
        self.phase = "scaffold"
        self.current_stage = "scaffold"
        self.current_action = "Preparing workspace"
        self.active_pid: int | None = None
        self.active_cmd = ""
        self.started_at = time.time()
        self.last_activity_at = self.started_at
        self.finished_at: float | None = None
        self.exit_code: int | None = None
        self.logs: list[dict[str, Any]] = []
        self.artifacts: dict[str, Any] = {}
        self.telemetry: dict[str, Any] = {
            "beat_count": 0,
            "words_count": 0,
            "board_count": 0,
            "motion_count": 0,
            "render_frame": 0,
            "render_total_frames": int(estimate.get("estimated_frames") or 0),
            "render_fps": 0.0,
            "render_sec_per_frame": None,
            "silent_bytes": 0,
            "files": [],
        }
        self.stage_states: dict[str, dict[str, Any]] = {}
        est_map = {s["id"]: int(s["est_sec"]) for s in estimate.get("pipeline_stages", [])}
        for sid, label in PIPELINE_STAGES:
            self.stage_states[sid] = {
                "id": sid,
                "label": label,
                "status": "pending",
                "est_sec": est_map.get(sid, 5),
                "started_at": None,
                "finished_at": None,
                "actual_sec": None,
                "detail": "",
            }
        self._render_started_at: float | None = None
        self._author_milestones: set[str] = set()
        self.proc: subprocess.Popen[bytes] | None = None
        self._lock = threading.Lock()
        self._subscribers: list[queue.Queue[dict[str, Any]]] = []

    def subscribe(self) -> queue.Queue[dict[str, Any]]:
        q: queue.Queue[dict[str, Any]] = queue.Queue()
        with self._lock:
            for entry in self.logs:
                q.put({"event": "log", "data": entry})
            q.put({"event": "state", "data": self._snapshot_unlocked()})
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

    def _scan_line_signals_unlocked(self, line: str, now: float) -> bool:
        """Inspect a log line for live frame/stage progress; returns True if state changed."""
        changed = False
        m_f = _FRAME_RE.search(line)
        if m_f:
            cur_f = int(m_f.group(1))
            tot_f = max(1, int(m_f.group(2)))
            self._advance_stage_unlocked("render", now, detail=f"{cur_f}/{tot_f} frames")
            if self._render_started_at is None:
                seed_spf = float(self.estimate.get("sec_per_frame") or 0.16)
                self._render_started_at = now - max(0.15, cur_f * seed_spf)
            dt = max(0.15, now - self._render_started_at)
            fps = cur_f / dt if cur_f >= 2 else 0.0
            spf = dt / cur_f if cur_f >= 2 else None
            self.telemetry["render_frame"] = cur_f
            self.telemetry["render_total_frames"] = tot_f
            self.telemetry["render_fps"] = round(fps, 2)
            self.telemetry["render_sec_per_frame"] = round(spf, 3) if spf else None
            rate_str = f" · {fps:.1f} fps ({spf:.2f}s/frame)" if fps > 0 else ""
            self.current_action = f"Rendering frame {cur_f}/{tot_f}{rate_str}"
            return True

        m_v = _VOICE_RE.search(line)
        if m_v:
            dur = float(m_v.group(1))
            wcnt = int(m_v.group(2))
            self.telemetry["words_count"] = wcnt
            self._advance_stage_unlocked("voice", now, detail=f"{dur:.1f}s · {wcnt} words")
            self.current_action = f"Aligned voiceover ({dur:.1f}s, {wcnt} words)"
            changed = True

        m_a = _AUDIT_RE.search(line)
        if m_a:
            if m_a.group(1):
                self._author_milestones.add("audit")
                self._advance_stage_unlocked("author", now, detail=f"novelty {m_a.group(1)}/100")
            elif m_a.group(2):
                self._author_milestones.add("audit")
                self._advance_stage_unlocked("author", now, detail=f"audit {m_a.group(2).lower()}")
            changed = True

        if _SFX_RE.search(line):
            self._advance_stage_unlocked("audio", now, detail="-14 LUFS master")
            self.current_action = "Master audio mixed (-14 LUFS)"
            changed = True

        if "[render_video] Storyboard saved" in line:
            self._advance_stage_unlocked("qa", now, detail="Gate 1 stills ready")
            self.current_action = "Gate 1 storyboard captured"
            changed = True
        elif "[render_video] Motion flipbook grid saved" in line:
            self._advance_stage_unlocked("qa", now, detail="Gate 2 motion grid ready")
            self.current_action = "Gate 2 motion grid captured"
            changed = True
        return changed

    def append_log(self, line: str, stream: str = "stdout", action_hint: str | None = None) -> None:
        now = time.time()
        clean = line.rstrip("\r\n")
        entry = {
            "ts": round(now - self.started_at, 1),
            "stream": stream,
            "text": clean,
        }
        state_snap: dict[str, Any] | None = None
        with self._lock:
            self.last_activity_at = now
            if clean:
                self.logs.append(entry)
                if len(self.logs) > 2000:
                    self.logs = self.logs[-1500:]
            changed = self._scan_line_signals_unlocked(clean, now)
            if action_hint and not _FRAME_RE.search(clean):
                self.current_action = action_hint
                changed = True
            if changed:
                state_snap = self._snapshot_unlocked()
        if clean:
            self._emit("log", entry)
            if self._hub is not None:
                self._hub.publish_job_log(entry, state_snap)
        elif state_snap is not None and self._hub is not None:
            self._hub.sync_job_state(state_snap)
        if state_snap is not None:
            self._emit("state", state_snap)

    def _advance_stage_unlocked(self, stage_id: str, now: float, detail: str | None = None) -> bool:
        if stage_id not in STAGE_ORDER:
            return False
        target_idx = STAGE_ORDER[stage_id]
        cur_idx = STAGE_ORDER.get(self.current_stage, 0)
        changed = False
        if target_idx > cur_idx:
            for sid, _ in PIPELINE_STAGES:
                st = self.stage_states[sid]
                sidx = STAGE_ORDER[sid]
                if sidx < target_idx and st["status"] != "done":
                    st["status"] = "done"
                    st["finished_at"] = st["finished_at"] or now
                    st["actual_sec"] = round(now - (st["started_at"] or now), 1)
                    changed = True
                elif sidx == target_idx:
                    st["status"] = "active"
                    st["started_at"] = st["started_at"] or now
                    changed = True
            self.current_stage = stage_id
            self.phase = stage_id
            changed = True
        elif self.stage_states[stage_id]["status"] == "pending":
            self.stage_states[stage_id]["status"] = "active"
            self.stage_states[stage_id]["started_at"] = self.stage_states[stage_id]["started_at"] or now
            changed = True

        if detail is not None and self.stage_states[stage_id]["detail"] != detail:
            self.stage_states[stage_id]["detail"] = detail
            changed = True
        return changed

    def advance_stage(self, stage_id: str, detail: str | None = None, action: str | None = None) -> None:
        now = time.time()
        with self._lock:
            changed = self._advance_stage_unlocked(stage_id, now, detail=detail)
            if action and self.current_action != action:
                self.current_action = action
                changed = True
            snap = self._snapshot_unlocked() if changed else None
        if snap is not None:
            self._emit("state", snap)
            if self._hub is not None:
                self._hub.sync_job_state(snap)

    def update_state(self, **kwargs: Any) -> None:
        now = time.time()
        with self._lock:
            for k, v in kwargs.items():
                setattr(self, k, v)
            if kwargs.get("status") == "completed":
                for sid, _ in PIPELINE_STAGES:
                    st = self.stage_states[sid]
                    if st["status"] != "done":
                        st["status"] = "done"
                        st["finished_at"] = st["finished_at"] or now
                        st["actual_sec"] = round(now - (st["started_at"] or now), 1)
                self.current_stage = "export"
                self.phase = "done"
                self.current_action = "Production complete"
            elif kwargs.get("status") in ("failed", "cancelled"):
                cur = self.stage_states.get(self.current_stage)
                if cur and cur["status"] == "active":
                    cur["status"] = "failed"
                    cur["finished_at"] = now
                    cur["actual_sec"] = round(now - (cur["started_at"] or now), 1)
            snap = self._snapshot_unlocked()
        self._emit("state", snap)
        if self._hub is not None:
            self._hub.sync_job_state(snap)

    def _compute_live_eta_unlocked(self, now: float) -> dict[str, Any]:
        """Dynamic ETA predicting engine using completed stages, live render FPS, and stage sub-milestones."""
        elapsed = max(0.0, (self.finished_at or now) - self.started_at)
        if self.status == "completed":
            return {
                "progress_pct": 100.0,
                "active_stage_pct": 100.0,
                "eta_remaining_sec": 0.0,
                "eta_total_sec": round(elapsed, 1),
                "eta_basis": "Completed",
                "eta_confidence": "high",
            }
        if self.status in ("failed", "cancelled"):
            return {
                "progress_pct": round(self._stage_weight_pct_unlocked(0.0), 1),
                "active_stage_pct": 0.0,
                "eta_remaining_sec": 0.0,
                "eta_total_sec": round(elapsed, 1),
                "eta_basis": self.status.capitalize(),
                "eta_confidence": "low",
            }

        cur_id = self.current_stage
        cur_st = self.stage_states.get(cur_id, {})
        cur_est = max(2.0, float(cur_st.get("est_sec") or 10.0))
        stage_elapsed = max(0.0, now - float(cur_st.get("started_at") or self.started_at))

        frac = min(0.88, stage_elapsed / cur_est)
        basis = self.estimate.get("basis", "stage model")
        confidence = "medium"
        rem_active: float | None = None

        if cur_id == "author":
            milestones = len(self._author_milestones)
            milestone_frac = min(0.82, milestones * 0.22)
            frac = max(milestone_frac, min(0.92, stage_elapsed / max(cur_est, stage_elapsed * 1.25 + 6.0)))
            basis = f"Stage milestones ({milestones}/4)" if milestones else "Agent authoring"
            confidence = "medium" if milestones else "low"
        elif cur_id == "qa":
            beats = max(1, int(self.telemetry.get("beat_count") or 6))
            bc = int(self.telemetry.get("board_count") or 0)
            mc = int(self.telemetry.get("motion_count") or 0)
            qa_frac = 0.5 * min(1.0, bc / beats) + 0.5 * min(1.0, mc / 18.0)
            if qa_frac > 0:
                frac = max(frac * 0.4, min(0.95, qa_frac))
                basis = f"QA frames ({bc}/{beats} stills, {mc}/18 motion)"
                confidence = "high"
        elif cur_id == "render":
            rf = int(self.telemetry.get("render_frame") or 0)
            rtf = max(1, int(self.telemetry.get("render_total_frames") or self.estimate.get("estimated_frames") or 1))
            spf = self.telemetry.get("render_sec_per_frame")
            fps = self.telemetry.get("render_fps") or 0.0
            if rf >= 3 and spf:
                frac = min(0.96, rf / rtf)
                fmt_oh = float(self.estimate.get("format_overhead_sec") or 0.0)
                rem_active = max(2.0, (rtf - rf) * float(spf) + 4.0 + fmt_oh)
                basis = f"Live frame rate ({fps:.1f} fps)"
                confidence = "high"
            else:
                frac = min(0.85, stage_elapsed / max(cur_est, stage_elapsed * 1.2 + 5.0))
                basis = "Starting Chromium render"

        if rem_active is None:
            effective_stage_est = max(cur_est, stage_elapsed * 1.25 + 6.0)
            rem_active = max(1.0, effective_stage_est - stage_elapsed)

        cur_idx = STAGE_ORDER.get(cur_id, 0)
        rem_future = sum(
            float(self.stage_states[sid]["est_sec"])
            for sid, _ in PIPELINE_STAGES
            if STAGE_ORDER[sid] > cur_idx
        )
        eta_remaining = max(0.0, rem_active + rem_future)
        pct = self._stage_weight_pct_unlocked(frac)
        return {
            "progress_pct": round(min(99.0, max(3.0, pct)), 1),
            "active_stage_pct": round(min(99.0, max(4.0, frac * 100.0)), 1),
            "eta_remaining_sec": round(eta_remaining, 1),
            "eta_total_sec": round(elapsed + eta_remaining, 1),
            "eta_basis": basis,
            "eta_confidence": confidence,
        }

    def _stage_weight_pct_unlocked(self, active_frac: float) -> float:
        total_budget = sum(max(1.0, float(self.stage_states[sid]["est_sec"])) for sid, _ in PIPELINE_STAGES)
        done_weight = 0.0
        for sid, _ in PIPELINE_STAGES:
            st = self.stage_states[sid]
            w = max(1.0, float(st["est_sec"]))
            if st["status"] == "done":
                done_weight += w
            elif st["status"] == "active":
                done_weight += w * max(0.0, min(1.0, active_frac))
        return (done_weight / max(1.0, total_budget)) * 100.0

    def _snapshot_unlocked(self) -> dict[str, Any]:
        now = time.time()
        eta = self._compute_live_eta_unlocked(now)
        stages_list = []
        for sid, _ in PIPELINE_STAGES:
            st = dict(self.stage_states[sid])
            if st["status"] == "active" and st["started_at"]:
                st["elapsed_sec"] = round(now - st["started_at"], 1)
            else:
                st["elapsed_sec"] = st["actual_sec"]
            stages_list.append(st)
        return {
            "id": self.id,
            "slug": self.slug,
            "project_rel": str(self.project_dir.name),
            "status": self.status,
            "phase": self.phase,
            "current_stage": self.current_stage,
            "current_action": self.current_action,
            "active_pid": self.active_pid,
            "active_cmd": self.active_cmd,
            "started_at": self.started_at,
            "last_activity_at": self.last_activity_at,
            "idle_sec": round(max(0.0, now - self.last_activity_at), 1),
            "finished_at": self.finished_at,
            "elapsed_sec": round((self.finished_at or now) - self.started_at, 1),
            "estimate": self.estimate,
            **eta,
            "stages": stages_list,
            "telemetry": dict(self.telemetry),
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
        self.latest_job_id: str | None = None
        self.hub = StudioTelemetryHub()
        self._lock = threading.Lock()
        self.hub.append_log(
            f"[studio] Live telemetry ready — Projects dir: {self.projects_dir}",
            "info",
        )

    def latest_job_snapshot(self) -> dict[str, Any] | None:
        with self._lock:
            jid = self.latest_job_id
            job = self.jobs.get(jid) if jid else None
        return job.snapshot() if job else None

    def save_upload(
        self,
        filename: str,
        raw_bytes: bytes,
        alignment_data: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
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
        align_path: Path | None = None
        if alignment_data:
            align_path = dest.with_suffix(".alignment.json")
            align_path.write_text(json.dumps(alignment_data), encoding="utf-8")
        dur = probe_audio_duration(dest)
        audio_url = f"/staging/{upload_id}/{urllib.parse.quote(safe_name)}"
        meta = {
            "upload_id": upload_id,
            "filename": safe_name,
            "size_bytes": len(raw_bytes),
            "duration_sec": dur,
            "audio_url": audio_url,
            "path": dest,
            "alignment_path": align_path,
        }
        with self._lock:
            self.uploads[upload_id] = meta
        kb = max(1, len(raw_bytes) // 1024)
        dur_note = f", {dur:.1f}s" if dur else ""
        self.hub.append_log(
            f"[voice] Staged {safe_name} ({kb} KB{dur_note}) -> upload_id={upload_id}",
            "info",
            action_hint=f"Voiceover ready: {safe_name}{dur_note}",
        )
        return {k: v for k, v in meta.items() if k not in ("path", "alignment_path")}

    def save_cloned_voice(self, raw_name: str, raw_bytes: bytes, voice_label: str = "") -> dict[str, Any]:
        """Save a 5-30s clean reference voice clip in `~/.kinetic-studio/cloned_voices/` for local voice cloning."""
        if not raw_bytes:
            raise ValueError("Empty voice sample file.")
        ext = Path(raw_name or "voice.wav").suffix.lower()
        if ext not in ALLOWED_AUDIO_EXTS:
            raise ValueError(f"Unsupported voice sample format '{ext}'. Allowed: {sorted(ALLOWED_AUDIO_EXTS)}")
        stem = _slugify(voice_label or Path(raw_name).stem or "channel-voice")
        vdir = voice_sync.default_cloned_voices_dir()
        vdir.mkdir(parents=True, exist_ok=True)
        raw_tmp = vdir / f"_tmp_{uuid.uuid4().hex[:8]}{ext}"
        dest_wav = vdir / f"{stem}.wav"
        raw_tmp.write_bytes(raw_bytes)
        try:
            if shutil.which("ffmpeg"):
                subprocess.run(
                    [
                        "ffmpeg", "-y", "-loglevel", "error",
                        "-i", str(raw_tmp),
                        "-t", "30",
                        "-ar", "24000", "-ac", "1", "-c:a", "pcm_s16le",
                        str(dest_wav),
                    ],
                    check=True,
                )
            else:
                dest_wav = vdir / f"{stem}{ext}"
                shutil.copy2(raw_tmp, dest_wav)
        finally:
            raw_tmp.unlink(missing_ok=True)
        self.hub.append_log(f"[tts] Saved cloned voice sample -> {dest_wav.name}", "info")
        voices = voice_sync.list_pocket_tts_voices()
        return {"voice_id": f"cloned:{dest_wav.name}", "filename": dest_wav.name, "voices": voices}

    def generate_tts(
        self,
        text: str,
        provider: str = "elevenlabs",
        voice_id: str = "",
        model_id: str = "",
        style_prompt: str = "",
    ) -> dict[str, Any]:
        """Generate voiceover directly via ElevenLabs, Google AI Studio, or local Pocket-TTS and stage it."""
        clean_text = (text or "").strip()
        if len(clean_text.split()) < 1:
            raise ValueError("Enter narration script text before generating voiceover.")
        prov = (provider or "elevenlabs").strip().lower()
        if prov not in ALLOWED_TTS_PROVIDERS:
            raise ValueError(f"Unsupported voiceover generator '{provider}'. Choose elevenlabs, aistudio, or pockettts.")

        settings = voice_sync.load_studio_settings()
        cache_dir = self.staging_dir / "_tts_cache"
        word_cnt = len(clean_text.split())

        if prov == "pockettts":
            v_name = (voice_id or settings["pocket_tts_voice"] or voice_sync.DEFAULT_POCKET_TTS_VOICE).strip()
            self.hub.begin_op("tts", "Voiceover · Local Pocket-TTS", f"Synthesizing local CPU voiceover ({word_cnt} words)...", est_sec=10.0)
            try:
                self.hub.append_log(f"[tts] Pocket-TTS local synthesize ({word_cnt} words, voice={v_name})", "cmd")
                wav_path, cached, is_cloned = voice_sync.synthesize_pocket_tts_text(
                    clean_text, cache_dir, voice_id=v_name
                )
                meta = self.save_upload(f"pockettts_{_slugify(v_name)}.wav", wav_path.read_bytes())
                self.hub.append_log(
                    f"[tts] Local Pocket-TTS ready ({'cloned' if is_cloned else 'preset'}, {'cache hit' if cached else 'fresh synth'})",
                    "info",
                )
                self.hub.end_op(f"Voiceover ready ({meta.get('duration_sec') or 0:.1f}s)")
                return {
                    **meta,
                    "provider": "pockettts",
                    "voice_id": v_name,
                    "model_id": "kyutai/pocket-tts",
                    "cloned": is_cloned,
                    "cached": cached,
                    "alignment_available": False,
                }
            except Exception as exc:
                self.hub.append_log(f"[tts] Error: {exc}", "stderr")
                self.hub.end_op(f"Voiceover error: {str(exc)[:64]}")
                raise

        api_key = voice_sync.resolve_provider_api_key(prov, prefer_settings=True)
        if not api_key:
            label = "ElevenLabs" if prov == "elevenlabs" else "Google AI Studio"
            raise ValueError(f"{label} API key is not configured. Add it in API Settings first.")

        self.hub.begin_op("tts", f"Voiceover · {prov}", f"Generating {prov} voiceover ({word_cnt} words)...", est_sec=7.0)
        try:
            if prov == "elevenlabs":
                v_id = (voice_id or settings["elevenlabs_voice_id"] or voice_sync.DEFAULT_VOICE_ID).strip()
                m_id = (model_id or settings["elevenlabs_model_id"] or voice_sync.DEFAULT_MODEL_ID).strip()
                self.hub.append_log(f"[tts] ElevenLabs synthesize ({word_cnt} words, voice={v_id}, model={m_id})", "cmd")
                mp3_path, payload, cached = voice_sync.synthesize_elevenlabs_text(
                    clean_text, api_key, cache_dir, voice_id=v_id, model_id=m_id
                )
                alignment = payload.get("normalized_alignment") or payload.get("alignment") or {}
                meta = self.save_upload(
                    f"elevenlabs_{v_id[:8]}.mp3",
                    mp3_path.read_bytes(),
                    alignment_data={
                        "provider": "elevenlabs",
                        "voice_id": v_id,
                        "model_id": m_id,
                        "text": clean_text,
                        "alignment": alignment,
                    },
                )
                self.hub.append_log(f"[tts] ElevenLabs ready ({'cache hit' if cached else 'fresh synth'})", "info")
                self.hub.end_op(f"Voiceover ready ({meta.get('duration_sec') or 0:.1f}s)")
                return {
                    **meta,
                    "provider": "elevenlabs",
                    "voice_id": v_id,
                    "model_id": m_id,
                    "cached": cached,
                    "alignment_available": bool(alignment.get("characters")),
                }

            v_name = (voice_id or settings["gemini_tts_voice"] or voice_sync.DEFAULT_AISTUDIO_TTS_VOICE).strip()
            m_id = (model_id or settings["gemini_tts_model"] or voice_sync.DEFAULT_AISTUDIO_TTS_MODEL).strip()
            self.hub.append_log(f"[tts] Google AI Studio synthesize ({word_cnt} words, voice={v_name}, model={m_id})", "cmd")
            wav_path, cached = voice_sync.synthesize_aistudio_text(
                clean_text, api_key, cache_dir, voice_name=v_name, model_id=m_id, style_prompt=style_prompt
            )
            meta = self.save_upload(f"aistudio_{v_name.lower()}.wav", wav_path.read_bytes())
            self.hub.append_log(f"[tts] Google AI Studio ready ({'cache hit' if cached else 'fresh synth'})", "info")
            self.hub.end_op(f"Voiceover ready ({meta.get('duration_sec') or 0:.1f}s)")
            return {
                **meta,
                "provider": "aistudio",
                "voice_id": v_name,
                "model_id": m_id,
                "cached": cached,
                "alignment_available": False,
            }
        except Exception as exc:
            self.hub.append_log(f"[tts] Error: {exc}", "stderr")
            self.hub.end_op(f"Voiceover error: {str(exc)[:64]}")
            raise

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

    def _copy_staged_to_project(self, up_meta: dict[str, Any], project_dir: Path) -> tuple[Path, float | None]:
        src = Path(up_meta["path"])
        dest = project_dir / f"source_voice{src.suffix.lower()}"
        shutil.copy2(src, dest)
        align_src = up_meta.get("alignment_path")
        if align_src and Path(align_src).is_file():
            shutil.copy2(Path(align_src), project_dir / "source_voice.alignment.json")
        return dest, up_meta.get("duration_sec")

    def start_job(self, payload: dict[str, Any]) -> StudioJob:
        upload_id = str(payload.get("upload_id") or "").strip()
        with self._lock:
            up_meta = self.uploads.get(upload_id)
        staged_path = up_meta["path"] if up_meta else None

        errors = validate_job_payload(payload, staged_path)
        if errors:
            raise ValueError(" ".join(errors))

        script = str(payload["script"]).strip()
        guidance = str(payload["guidance"]).strip()
        template_id = str(payload["template_id"]).strip()
        ratio = str(payload["ratio"]).strip()
        agent = str(payload["agent"]).strip()
        video_name = _safe_video_name(str(payload["video_name"]))
        video_format = str(payload["video_format"]).strip().lower().lstrip(".")
        output_dir = Path(str(payload["output_dir"]).strip()).expanduser().resolve()
        voice_mode = str(payload.get("voice_mode") or "file").strip().lower() or "file"
        tts_provider = str(payload.get("tts_provider") or "elevenlabs").strip().lower() or "elevenlabs"
        tts_voice_id = str(payload.get("tts_voice_id") or "").strip()

        agent_info = next((a for a in detect_available_agents() if a["id"] == agent), None)
        if not agent_info or not agent_info["available"]:
            raise ValueError(f"Selected agent CLI '{agent}' is not installed on PATH.")

        slug = _slugify(video_name or " ".join(script.split()[:5]))
        stamp = time.strftime("%Y%m%d-%H%M%S")
        job_id = uuid.uuid4().hex[:10]
        project_dir = self.projects_dir / f"{stamp}-{slug}"
        project_dir.mkdir(parents=True, exist_ok=True)

        voice_dest: Path | None = None
        audio_dur: float | None = None
        if up_meta and staged_path and staged_path.is_file():
            voice_dest, audio_dur = self._copy_staged_to_project(up_meta, project_dir)

        dur = float(audio_dur or 0.0)
        has_alignment = bool(up_meta and up_meta.get("alignment_path") and Path(up_meta["alignment_path"]).is_file())
        cal = history_db.get_timing_calibration(agent_id=agent)
        estimate = estimate_production_time(
            dur,
            len(script.split()),
            agent_id=agent,
            ratio=ratio,
            video_format=video_format,
            voice_mode=voice_mode,
            has_alignment=has_alignment,
            calibration=cal,
        )
        job = StudioJob(job_id, project_dir, slug, estimate, payload, hub=self.hub)
        with self._lock:
            self.jobs[job_id] = job
            self.latest_job_id = job_id
        self.hub.sync_job_state(job.snapshot())

        thread = threading.Thread(
            target=self._run_worker,
            args=(
                job, template_id, ratio, agent, voice_dest, audio_dur, guidance, script,
                video_name, video_format, output_dir, voice_mode, tts_provider, tts_voice_id,
            ),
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

    def _run_step(self, job: StudioJob, cmd: list[str], cwd: Path, label: str, parse_stream_json: bool = False) -> int:
        job.append_log(f"$ {' '.join(cmd)}", "cmd", action_hint=f"Running {label}...")
        job.update_state(active_cmd=label)

        def _set_job_proc(p: subprocess.Popen[bytes] | None) -> None:
            job.proc = p
            job.update_state(active_pid=p.pid if p else None, active_cmd=label if p else "")

        rc, _, _ = _stream_process(
            cmd,
            cwd,
            parse_stream_json=parse_stream_json,
            on_log=job.append_log,
            on_action=lambda act: job.update_state(current_action=act, last_activity_at=time.time()),
            on_proc=_set_job_proc,
        )
        if rc != 0:
            job.append_log(f"[{label}] exited with code {rc}", "stderr")
        return rc

    def _poll_artifacts(self, job: StudioJob, stop_event: threading.Event) -> None:
        seen: set[str] = set()
        mtimes: dict[str, float] = {}
        last_heartbeat = time.time()
        proj_rel = urllib.parse.quote(job.project_dir.name)
        while not stop_event.is_set():
            now = time.time()
            arts: dict[str, Any] = {}
            out_dir = job.project_dir / "out"
            board_dir = out_dir / "board"
            motion_dir = out_dir / "motion_frames"

            brief_p = job.project_dir / "PRODUCTION_BRIEF.md"
            beats_p = job.project_dir / "beats.json"
            voice_p = job.project_dir / "voice.wav"
            words_p = job.project_dir / "words.json"
            tl_p = job.project_dir / "timeline.json"
            audit_p = out_dir / "audit_report.json"
            scenes_p = job.project_dir / "scenes.js"
            master_p = job.project_dir / "master_audio.wav"
            stills_p = out_dir / "storyboard.jpg"
            motion_p = out_dir / "motion_grid.jpg"
            qa_p = out_dir / "render_qa.json"

            # Detect file creation/modification timestamps
            beats_mtime = beats_p.stat().st_mtime if beats_p.is_file() else 0.0
            scenes_mtime = scenes_p.stat().st_mtime if scenes_p.is_file() else 0.0
            if brief_p.is_file() and "brief" not in seen:
                seen.add("brief")
                if beats_mtime:
                    mtimes["beats_init"] = beats_mtime
                if scenes_mtime:
                    mtimes["scenes_init"] = scenes_mtime

            if words_p.is_file() and "words" not in seen:
                try:
                    wcnt = len(json.loads(words_p.read_text(encoding="utf-8")))
                    if wcnt > 0:
                        seen.add("words")
                        job.telemetry["words_count"] = wcnt
                        job.append_log(f"[watch] Word timestamps ready: words.json ({wcnt} words)", "info")
                except Exception:
                    pass

            if voice_p.is_file():
                if "voice" not in seen:
                    seen.add("voice")
                    wcnt = int(job.telemetry.get("words_count") or 0)
                    job.append_log(f"[watch] Voice file staged: voice.wav" + (f" ({wcnt} words)" if wcnt else ""), "info")
                wcnt = int(job.telemetry.get("words_count") or 0)
                job.advance_stage("voice", detail=f"{wcnt} words" if wcnt else "audio staged")

            # Consolidate author milestones into one detail update per tick to avoid SSE chatter
            author_detail: str | None = None
            if beats_mtime and "beats_init" in mtimes and beats_mtime > mtimes["beats_init"] + 0.2:
                if "beats_edited" not in seen:
                    seen.add("beats_edited")
                    job.append_log("[watch] Agent updated beats.json", "info")
                with job._lock:
                    job._author_milestones.add("beats")
                try:
                    bdata = json.loads(beats_p.read_text(encoding="utf-8"))
                    job.telemetry["beat_count"] = len(bdata.get("beats") or [])
                except Exception:
                    pass
                author_detail = f"{job.telemetry.get('beat_count') or '?'} beats"

            if tl_p.is_file():
                try:
                    tl = json.loads(tl_p.read_text(encoding="utf-8"))
                    job.telemetry["beat_count"] = len(tl.get("beats") or [])
                    if tl.get("total_frames"):
                        job.telemetry["render_total_frames"] = int(tl["total_frames"])
                except Exception:
                    pass
                if "timeline" not in seen:
                    seen.add("timeline")
                    job.append_log(f"[watch] Timeline locked ({job.telemetry['beat_count']} beats, {job.telemetry['render_total_frames']} frames)", "info")
                with job._lock:
                    job._author_milestones.add("timeline")
                author_detail = f"timeline locked ({job.telemetry['beat_count']} beats)"

            if audit_p.is_file():
                try:
                    audit = json.loads(audit_p.read_text(encoding="utf-8"))
                    arts["novelty_score"] = audit.get("novelty_score")
                    arts["audit_passed"] = audit.get("passed")
                except Exception:
                    pass
                if "audit" not in seen:
                    seen.add("audit")
                    job.append_log(f"[watch] Novelty audit complete: {arts.get('novelty_score', '?')}/100", "info")
                with job._lock:
                    job._author_milestones.add("audit")
                author_detail = f"novelty {arts.get('novelty_score', '?')}/100"

            if scenes_mtime and "scenes_init" in mtimes and scenes_mtime > mtimes["scenes_init"] + 0.2:
                if "scenes" not in seen:
                    seen.add("scenes")
                    lines_n = len(scenes_p.read_text(encoding="utf-8", errors="replace").splitlines())
                    job.append_log(f"[watch] Agent authored scenes.js ({lines_n} lines)", "info")
                with job._lock:
                    job._author_milestones.add("scenes")
                author_detail = (
                    f"scenes.js · novelty {arts['novelty_score']}/100"
                    if arts.get("novelty_score") is not None
                    else "scenes.js authored"
                )

            if author_detail is not None:
                job.advance_stage("author", detail=author_detail)

            if master_p.is_file():
                if "master" not in seen:
                    seen.add("master")
                    job.append_log("[watch] Master audio ready: master_audio.wav", "info")
                job.advance_stage("audio", detail="-14 LUFS master")

            board_count = len(list(board_dir.glob("*.png"))) if board_dir.is_dir() else 0
            motion_count = len(list(motion_dir.glob("*.png"))) if motion_dir.is_dir() else 0
            job.telemetry["board_count"] = board_count
            job.telemetry["motion_count"] = motion_count

            qa_detail: str | None = None
            if board_count > 0 or stills_p.is_file():
                qa_detail = f"{board_count} stills" if not stills_p.is_file() else "Gate 1 ready"
            if stills_p.is_file():
                arts["storyboard_url"] = f"/projects/{proj_rel}/out/storyboard.jpg"
                if "stills" not in seen:
                    seen.add("stills")
                    job.append_log("[watch] Gate 1 storyboard ready: out/storyboard.jpg", "info")
            if motion_count > 0 or motion_p.is_file():
                qa_detail = f"motion {motion_count}/18" if not motion_p.is_file() else "Gate 1+2 ready"
            if motion_p.is_file():
                arts["motion_grid_url"] = f"/projects/{proj_rel}/out/motion_grid.jpg"
                if "motion" not in seen:
                    seen.add("motion")
                    job.append_log("[watch] Gate 2 motion grid ready: out/motion_grid.jpg", "info")
            if qa_detail is not None:
                job.advance_stage("qa", detail=qa_detail)

            silent_files = list(out_dir.glob("*_silent.mp4")) if out_dir.is_dir() else []
            if silent_files:
                sz = max(p.stat().st_size for p in silent_files)
                job.telemetry["silent_bytes"] = sz
                rf = int(job.telemetry.get("render_frame") or 0)
                rtf = int(job.telemetry.get("render_total_frames") or 0)
                det = f"{rf}/{rtf} frames" if rf else f"{sz / (1024 * 1024):.1f} MB encoded"
                job.advance_stage("render", detail=det)

            if qa_p.is_file():
                try:
                    qa = json.loads(qa_p.read_text(encoding="utf-8"))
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
                job.advance_stage("render", detail=f"{chosen.name} ready")

            beats_total = max(1, int(job.telemetry.get("beat_count") or 0))
            rf = int(job.telemetry.get("render_frame") or 0)
            rtf = int(job.telemetry.get("render_total_frames") or 0)
            job.telemetry["files"] = [
                {"name": "Brief", "ready": brief_p.is_file()},
                {"name": "Beats", "ready": "beats_edited" in seen or tl_p.is_file()},
                {"name": "Voice", "ready": voice_p.is_file()},
                {"name": "Words", "ready": words_p.is_file(), "detail": f"{job.telemetry['words_count']}" if job.telemetry["words_count"] else ""},
                {"name": "Timeline", "ready": tl_p.is_file()},
                {"name": "Audit", "ready": audit_p.is_file(), "detail": f"{arts.get('novelty_score')}" if arts.get("novelty_score") is not None else ""},
                {"name": "Scenes", "ready": "scenes" in seen},
                {"name": "Audio", "ready": master_p.is_file()},
                {"name": "Stills", "ready": stills_p.is_file(), "detail": f"{board_count}/{beats_total}" if board_count else ""},
                {"name": "Motion", "ready": motion_p.is_file(), "detail": f"{motion_count}/18" if motion_count else ""},
                {"name": "Render", "ready": bool(exports), "detail": f"{rf}/{rtf}" if rf and rtf else ""},
                {"name": "QA", "ready": qa_p.is_file(), "detail": "pass" if arts.get("qa_passed") else ("fail" if arts.get("qa_passed") is False else "")},
            ]

            heartbeat_due = (now - last_heartbeat) >= 1.5
            if arts != job.artifacts or heartbeat_due:
                last_heartbeat = now
                job.update_state(artifacts=arts)
            stop_event.wait(0.5)

    def _run_worker(
        self,
        job: StudioJob,
        template_id: str,
        ratio: str,
        agent: str,
        voice_file: Path | None,
        audio_dur: float | None,
        guidance: str,
        script: str,
        video_name: str,
        video_format: str,
        output_dir: Path,
        voice_mode: str = "file",
        tts_provider: str = "elevenlabs",
        tts_voice_id: str = "",
    ) -> None:
        job.update_state(status="running", phase="scaffold")
        stop_watch = threading.Event()
        watcher = threading.Thread(target=self._poll_artifacts, args=(job, stop_watch), daemon=True)
        watcher.start()
        try:
            if voice_file is None and voice_mode == "script":
                prov_label = (
                    "Local Pocket-TTS" if tts_provider == "pockettts"
                    else ("ElevenLabs" if tts_provider == "elevenlabs" else "Google AI Studio")
                )
                job.advance_stage("voice", detail=f"Generating via {prov_label}", action=f"Synthesizing voiceover ({prov_label})...")
                job.append_log(f"[studio] Generating voiceover from script via {prov_label}...", "info")
                tts_meta = self.generate_tts(script, provider=tts_provider, voice_id=tts_voice_id)
                with self._lock:
                    up_meta = self.uploads[tts_meta["upload_id"]]
                voice_file, audio_dur = self._copy_staged_to_project(up_meta, job.project_dir)
                job.append_log(
                    f"[studio] Voiceover ready: {voice_file.name} ({audio_dur or 0:.1f}s via {prov_label})",
                    "info",
                )
            assert voice_file is not None

            job.advance_stage("scaffold", detail="Analyzing history & scaffolding", action="Analyzing visual plan history...")
            job.append_log("[studio] Step 1/3 — Analyzing old visual plans in History DB...", "info")
            analysis = history_db.analyze_visual_plans()
            job.append_log(
                f"[history_db] Analyzed {analysis['history_analyzed']} prior plan(s) -> fresh template={analysis['replan_blueprint']['template_id']}, world={analysis['replan_blueprint']['stage_world']}, palette={analysis['replan_blueprint']['palette_id']}",
                "info",
            )

            script_tmp = job.project_dir / "_narration_input.txt"
            script_tmp.write_text(script, encoding="utf-8")
            init_cmd = [
                sys.executable,
                str(SCRIPTS_DIR / "init_project.py"),
                str(job.project_dir),
                "--template", template_id,
                "--ratio", ratio,
                "--script-file", str(script_tmp),
                "--guidance", guidance,
                "--force",
            ]
            rc = self._run_step(job, init_cmd, REPO_ROOT, "init_project")
            script_tmp.unlink(missing_ok=True)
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
            job.advance_stage("voice", detail="Starting autonomous director", action=f"Launching {agent} director...")

            agent_cmd = build_agent_command(agent, brief_path, REPO_ROOT, stream_json=True)
            rc = self._run_step(job, agent_cmd, REPO_ROOT, agent, parse_stream_json=True)
            if job.status == "cancelled":
                return

            # Final artifact flush before closing watcher
            time.sleep(0.6)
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
                job.advance_stage("export", detail="Copying final file", action=f"Saving {video_name}.{video_format}...")
                matching = [p for p in exports if p.suffix.lower().lstrip(".") == video_format]
                src_export = max(matching or exports, key=lambda p: p.stat().st_mtime)
                output_dir.mkdir(parents=True, exist_ok=True)
                dest_export = output_dir / f"{video_name}{src_export.suffix.lower()}"
                if dest_export.resolve() != src_export.resolve():
                    shutil.copy2(src_export, dest_export)
                final_arts = dict(job.artifacts)
                final_arts["saved_path"] = str(dest_export)
                job.append_log(f"[studio] Export saved -> {dest_export}", "info")
                now_fin = time.time()
                job.update_state(status="completed", phase="done", exit_code=0, artifacts=final_arts, finished_at=now_fin)
                try:
                    snap = job.snapshot()
                    stage_secs = {s["id"]: float(s.get("actual_sec") or 0.0) for s in snap["stages"]}
                    history_db.record_build_timing(
                        agent_id=agent,
                        ratio=ratio,
                        video_format=video_format,
                        voice_mode=voice_mode,
                        audio_sec=float(audio_dur or snap["estimate"].get("effective_audio_sec") or 15.0),
                        total_frames=int(snap["telemetry"].get("render_total_frames") or snap["estimate"].get("estimated_frames") or 300),
                        stage_secs=stage_secs,
                        total_sec=float(snap["elapsed_sec"]),
                        render_sec_per_frame=snap["telemetry"].get("render_sec_per_frame"),
                    )
                except Exception:
                    pass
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
                settings_summary = voice_sync.public_settings_summary()
                cal = history_db.get_timing_calibration()
                self._send_json(200, {
                    "templates": catalog["templates"],
                    "palettes": catalog["palettes"],
                    "agents": detect_available_agents(),
                    "output_dirs": manager.default_output_dirs(),
                    "video_formats": ALLOWED_VIDEO_FORMATS,
                    "variety_analysis": analysis,
                    "recent_videos": recent,
                    "timing_calibration": cal,
                    "active_job": manager.latest_job_snapshot(),
                    "hub_state": manager.hub.snapshot(),
                    "recent_logs": manager.hub.recent_logs(limit=120),
                    "estimate_default": estimate_production_time(0.0, 45, "agy", "9:16", calibration=cal),
                    "settings": settings_summary,
                    "tts_providers": [
                        {"id": "elevenlabs", "name": "ElevenLabs", "configured": settings_summary["elevenlabs_configured"]},
                        {"id": "aistudio", "name": "Google AI Studio", "configured": settings_summary["gemini_configured"]},
                        {"id": "pockettts", "name": "Local Pocket-TTS (CPU)", "configured": settings_summary["pocket_tts_installed"]},
                    ],
                    "aistudio_voices": voice_sync.AISTUDIO_VOICES,
                    "elevenlabs_voices": voice_sync.ELEVENLABS_DEFAULT_VOICES,
                    "pockettts_voices": voice_sync.list_pocket_tts_voices(),
                })
                return

            if path == "/api/cloned-voices":
                self._send_json(200, {"voices": voice_sync.list_cloned_voices(), "all_pockettts": voice_sync.list_pocket_tts_voices()})
                return

            if path == "/api/settings":
                self._send_json(200, voice_sync.public_settings_summary())
                return

            if path == "/api/voices":
                qs = urllib.parse.parse_qs(parsed.query)
                provider = (qs.get("provider", ["elevenlabs"])[0] or "elevenlabs").strip().lower()
                try:
                    self._send_json(200, list_voices_for_provider(provider))
                except ValueError as exc:
                    self._send_json(400, {"error": str(exc)})
                return

            if path == "/api/events":
                self.close_connection = True
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Cache-Control", "no-cache")
                self.send_header("Connection", "close")
                self.end_headers()
                q = manager.hub.subscribe()
                try:
                    while True:
                        try:
                            msg = q.get(timeout=1.5)
                            payload = f"event: {msg['event']}\ndata: {json.dumps(msg['data'])}\n\n"
                            self.wfile.write(payload.encode("utf-8"))
                            self.wfile.flush()
                        except queue.Empty:
                            self.wfile.write(b": ping\n\n")
                            self.wfile.flush()
                except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, OSError):
                    pass
                finally:
                    manager.hub.unsubscribe(q)
                return

            if path == "/api/events":
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Cache-Control", "no-cache")
                self.send_header("Connection", "close")
                self.end_headers()
                q = manager.hub.subscribe()
                try:
                    while True:
                        try:
                            msg = q.get(timeout=1.5)
                            payload = f"event: {msg['event']}\ndata: {json.dumps(msg['data'])}\n\n"
                            self.wfile.write(payload.encode("utf-8"))
                            self.wfile.flush()
                        except queue.Empty:
                            self.wfile.write(b": ping\n\n")
                            self.wfile.flush()
                except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, OSError):
                    pass
                finally:
                    manager.hub.unsubscribe(q)
                return

            if path == "/api/jobs":
                with manager._lock:
                    snaps = [j.snapshot() for j in list(manager.jobs.values())[-10:]]
                self._send_json(200, {"jobs": snaps})
                return

            if path.startswith("/api/jobs/") and path.endswith("/events"):
                job_id = path.split("/")[3]
                job = manager.jobs.get(job_id)
                if not job:
                    self._send_json(404, {"error": "Job not found"})
                    return
                self.close_connection = True
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Cache-Control", "no-cache")
                self.send_header("Connection", "close")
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
                except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, OSError):
                    pass
                finally:
                    job.unsubscribe(q)
                return

            if path.startswith("/api/jobs/") and len(path.split("/")) == 4:
                job_id = path.split("/")[3]
                job = manager.jobs.get(job_id)
                if not job:
                    self._send_json(404, {"error": "Job not found"})
                    return
                snap = job.snapshot()
                snap["logs"] = job.logs[-400:]
                self._send_json(200, snap)
                return

            if path.startswith("/staging/"):
                rel = urllib.parse.unquote(path[len("/staging/"):]).lstrip("/")
                target = (manager.staging_dir / rel).resolve()
                if not target.is_relative_to(manager.staging_dir):
                    self._send_json(403, {"error": "Forbidden path"})
                    return
                self._serve_file(target, support_range=True)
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

            if path == "/api/settings":
                try:
                    body = json.loads(self.rfile.read(length).decode("utf-8")) if length > 0 else {}
                    if not isinstance(body, dict):
                        raise ValueError("JSON object expected.")
                    voice_sync.save_studio_settings(body)
                except ValueError as exc:
                    self._send_json(400, {"error": str(exc)})
                    return
                except Exception as exc:
                    self._send_json(400, {"error": f"Invalid settings payload: {exc}"})
                    return
                self._send_json(200, voice_sync.public_settings_summary())
                manager.hub.append_log("[studio] API settings updated", "info", action_hint="API settings saved")
                return

            if path == "/api/cloned-voices":
                raw_name = urllib.parse.unquote(self.headers.get("X-Filename", "channel_voice.wav"))
                voice_lbl = urllib.parse.unquote(self.headers.get("X-Voice-Name", ""))
                body = self.rfile.read(length)
                try:
                    out = manager.save_cloned_voice(raw_name, body, voice_label=voice_lbl)
                except ValueError as exc:
                    self._send_json(400, {"error": str(exc)})
                    return
                self._send_json(200, out)
                return

            if path == "/api/tts":
                try:
                    body = json.loads(self.rfile.read(length).decode("utf-8")) if length > 0 else {}
                    meta = manager.generate_tts(
                        text=str(body.get("text") or ""),
                        provider=str(body.get("provider") or "elevenlabs"),
                        voice_id=str(body.get("voice_id") or ""),
                        model_id=str(body.get("model_id") or ""),
                        style_prompt=str(body.get("style_prompt") or ""),
                    )
                except (ValueError, RuntimeError) as exc:
                    self._send_json(400, {"error": str(exc)})
                    return
                except Exception as exc:
                    self._send_json(500, {"error": f"Voice synthesis failed: {exc}"})
                    return
                self._send_json(200, meta)
                return

            if path == "/api/chat":
                try:
                    body = json.loads(self.rfile.read(length).decode("utf-8")) if length > 0 else {}
                    result = run_studio_chat(
                        messages=body.get("messages") or [],
                        context=body.get("context") or {},
                        backend=str(body.get("backend") or "auto"),
                        agent_id=body.get("agent"),
                        hub=manager.hub,
                    )
                except ValueError as exc:
                    self._send_json(400, {"error": str(exc)})
                    return
                except Exception as exc:
                    self._send_json(500, {"error": f"Studio chat failed: {exc}"})
                    return
                self._send_json(200, result)
                return

            if path == "/api/analyze-script":
                try:
                    body = json.loads(self.rfile.read(length).decode("utf-8")) if length > 0 else {}
                    script_txt = str(body.get("script") or "").strip()
                    if len(script_txt.split()) < 3:
                        raise ValueError("Enter at least 3 words to preview visual comprehension.")
                    res = script_comprehension.analyze_script(
                        script_txt,
                        guidance=str(body.get("guidance") or ""),
                        template_id=str(body.get("template_id") or "auto"),
                        audio_duration_sec=body.get("duration_sec"),
                        variety_analysis=history_db.analyze_visual_plans(),
                    )
                    beat_cnt = int(res.get("beat_count") or len(res.get("beats") or []))
                    word_cnt = int(res.get("word_count") or 0)
                    manager.hub.append_log(
                        f"[comprehension] {word_cnt} words -> {beat_cnt} beats, template={res.get('recommended_template')}",
                        "info",
                    )
                    manager.hub.update_state(
                        telemetry_patch={
                            "beat_count": beat_cnt,
                            "words_count": word_cnt,
                        }
                    )
                except ValueError as exc:
                    self._send_json(400, {"error": str(exc)})
                    return
                except Exception as exc:
                    self._send_json(500, {"error": f"Script comprehension analysis failed: {exc}"})
                    return
                self._send_json(200, res)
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

            if path == "/api/events":
                self.close_connection = True
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Cache-Control", "no-cache")
                self.send_header("Connection", "close")
                self.end_headers()
                q = manager.hub.subscribe()
                try:
                    while True:
                        try:
                            msg = q.get(timeout=1.5)
                            payload = f"event: {msg['event']}\ndata: {json.dumps(msg['data'])}\n\n"
                            self.wfile.write(payload.encode("utf-8"))
                            self.wfile.flush()
                        except queue.Empty:
                            self.wfile.write(b": ping\n\n")
                            self.wfile.flush()
                except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, OSError):
                    pass
                finally:
                    manager.hub.unsubscribe(q)
                return

            if path == "/api/events":
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Cache-Control", "no-cache")
                self.send_header("Connection", "close")
                self.end_headers()
                q = manager.hub.subscribe()
                try:
                    while True:
                        try:
                            msg = q.get(timeout=1.5)
                            payload = f"event: {msg['event']}\ndata: {json.dumps(msg['data'])}\n\n"
                            self.wfile.write(payload.encode("utf-8"))
                            self.wfile.flush()
                        except queue.Empty:
                            self.wfile.write(b": ping\n\n")
                            self.wfile.flush()
                except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, OSError):
                    pass
                finally:
                    manager.hub.unsubscribe(q)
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
    parser = argparse.ArgumentParser(description="Launch Omni Animate Studio Web UI.")
    parser.add_argument("--port", type=int, default=8765, help="Local port to bind (default 8765)")
    parser.add_argument("--no-open", action="store_true", help="Do not open browser automatically")
    args = parser.parse_args()

    httpd, actual_port, _ = start_studio_server(port=args.port)
    url = f"http://127.0.0.1:{actual_port}/"
    print(f"[web_studio] Omni Animate Studio UI running at: {url}", flush=True)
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
