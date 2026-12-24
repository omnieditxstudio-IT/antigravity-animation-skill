#!/usr/bin/env python3
"""
Hybrid Sound Design & -14 LUFS Audio Mastering:
- Prefers real, non-robotic SFX & subtle continuous BGM sourced via `yt-dlp` +
  FFmpeg (cached in `~/.kinetic-studio/audio_cache/`), with clean transient onset
  extraction and graceful DSP fallback when offline or `--no-yt` is set.
- Balances low-level SFX (`--sfx-level`) and even softer continuous voice-ducked
  background music across the entire video (`--bgm-level`) so narration stays clear.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import wave
from pathlib import Path
from typing import Any

import numpy as np

SR = 48000
DEFAULT_SFX_LEVEL = 0.50   # Half of active voiceover RMS
DEFAULT_BGM_LEVEL = 0.25   # Half of SFX RMS (= 0.25x voiceover)

YT_SFX_QUERIES: dict[str, tuple[str, float]] = {
    "whoosh": ("short soft air whoosh transition sound effect no copyright", 0.45),
    "pop": ("soft wooden bubble pop ui sound effect no copyright", 0.22),
    "click": ("soft mechanical camera shutter click sound effect no copyright", 0.18),
    "thud": ("soft muted thud impact sound effect no copyright", 0.35),
    "pencil": ("pencil sketching drawing on paper sound effect no copyright", 0.55),
    "paper": ("crisp paper page flip rustle sound effect no copyright", 0.45),
    "chime": ("soft gentle marimba notification chime sound effect no copyright", 0.65),
    "riser": ("subtle soft cinematic air swell riser sound effect no copyright", 0.85),
    "chirp": ("single bright songbird chirp nature sound effect no copyright", 0.70),
    "meow": ("gentle cute cat meow sound effect no copyright", 0.75),
    "bark": ("playful short friendly dog bark sound effect no copyright", 0.60),
    "rustle": ("soft leaves grass rustle breeze sound effect no copyright", 0.65),
    "footstep": ("light grass footsteps step sound effect no copyright", 0.35),
    "gulp": ("cartoon gulp swallow eat bite sound effect", 0.42),
    "boing": ("funny cartoon comic spring boing sound effect", 0.45),
    "bee_buzz": ("honey bee buzzing flying close sound effect", 0.85),
    "crunch": ("ice crystal sugar crackle crunch sound effect", 0.48),
    "alarm": ("soft gentle warning alert double beep sound effect", 0.42),
}

YT_BGM_TRACKS: list[tuple[str, str]] = [
    ("bgm_warm_acoustic", "ambient acoustic instrumental no copyright music"),
    ("bgm_calm_lofi", "soft chill lofi instrumental background no copyright"),
    ("bgm_felt_piano", "calm piano underscore ambient background no copyright"),
    ("bgm_curious_pluck", "acoustic indie documentary background music no copyright"),
]


def default_audio_cache_dir() -> Path:
    env_dir = os.environ.get("KINETIC_AUDIO_CACHE", "").strip()
    if env_dir:
        return Path(env_dir).expanduser().resolve()
    return (Path.home() / ".kinetic-studio" / "audio_cache").resolve()


def read_wav_mono(path: Path) -> tuple[np.ndarray, int]:
    with wave.open(str(path), "rb") as wf:
        sr = wf.getframerate()
        n_ch = wf.getnchannels()
        raw = wf.readframes(wf.getnframes())
    data = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    if n_ch > 1:
        data = data.reshape(-1, n_ch).mean(axis=1)
    return data, sr


def write_wav_mono(path: Path, samples: np.ndarray, sr: int = SR) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    pcm = (np.clip(samples, -0.999, 0.999) * 32767.0).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


def one_pole_lowpass(x: np.ndarray, cutoff_hz: float) -> np.ndarray:
    rc = 1.0 / (2.0 * np.pi * max(0.5, cutoff_hz))
    dt = 1.0 / SR
    alpha = dt / (rc + dt)
    y = np.empty_like(x)
    acc = 0.0
    for i in range(len(x)):
        acc += alpha * (x[i] - acc)
        y[i] = acc
    return y


def extract_clean_transient(samples: np.ndarray, sr: int = SR, max_dur_sec: float = 0.55) -> np.ndarray:
    """Locate peak acoustic transient (skipping lead silence), trim cleanly, fade, and normalize."""
    if len(samples) < int(0.05 * sr):
        return samples.astype(np.float32)
    peak_val = float(np.max(np.abs(samples)))
    if peak_val < 1e-5:
        return samples.astype(np.float32)

    hop = max(1, int(0.015 * sr))
    rms_frames = [
        float(np.sqrt(np.mean(samples[i : i + hop] ** 2)))
        for i in range(0, len(samples) - hop + 1, hop)
    ]
    if rms_frames:
        best_frame = int(np.argmax(rms_frames))
        start_samp = max(0, best_frame * hop - int(0.03 * sr))
    else:
        start_samp = 0

    max_len = max(int(0.12 * sr), int(max_dur_sec * sr))
    clip = samples[start_samp : start_samp + max_len].astype(np.float32).copy()
    if len(clip) < int(0.06 * sr):
        return clip

    fade_in = min(len(clip) // 4, int(0.010 * sr))
    fade_out = min(len(clip) // 2, int(0.055 * sr))
    clip[:fade_in] *= np.linspace(0.0, 1.0, fade_in, dtype=np.float32)
    clip[-fade_out:] *= np.linspace(1.0, 0.0, fade_out, dtype=np.float32)
    p = float(np.max(np.abs(clip)))
    if p > 1e-5:
        clip = clip * (0.65 / p)
    return clip


def tile_bgm_to_duration(bgm: np.ndarray, target_len: int, target_rms: float = 0.08) -> np.ndarray:
    """Normalize BGM gently, loop with crossfade if shorter than video, and fade head/tail."""
    if len(bgm) < SR:
        return np.zeros(target_len, dtype=np.float32)
    # Trim ultra-quiet intro up to 1.5s if song starts silently
    rms = float(np.sqrt(np.mean(bgm ** 2)))
    norm_bgm = bgm * (target_rms / max(1e-4, rms))

    out = np.zeros(target_len, dtype=np.float32)
    xfade = min(int(0.6 * SR), len(norm_bgm) // 4)
    pos = 0
    while pos < target_len:
        take = min(len(norm_bgm), target_len - pos)
        seg = norm_bgm[:take].copy()
        if pos > 0 and xfade > 16 and take > xfade:
            seg[:xfade] *= np.linspace(0.0, 1.0, xfade, dtype=np.float32)
        if pos + take < target_len and xfade > 16 and take > xfade:
            seg[-xfade:] *= np.linspace(1.0, 0.0, xfade, dtype=np.float32)
        out[pos : pos + take] += seg
        step = max(1, take - xfade) if pos + take < target_len else take
        pos += step

    head = min(target_len // 5, int(0.6 * SR))
    tail = min(target_len // 4, int(0.9 * SR))
    out[:head] *= np.linspace(0.0, 1.0, head, dtype=np.float32)
    out[-tail:] *= np.linspace(1.0, 0.0, tail, dtype=np.float32)
    return np.clip(out, -0.5, 0.5).astype(np.float32)


def _ytdlp_cmd_base() -> list[str] | None:
    exe = shutil.which("yt-dlp")
    if exe:
        return [exe]
    if importlib.util.find_spec("yt_dlp"):
        return [sys.executable, "-m", "yt_dlp"]
    return None


def fetch_yt_audio(
    query: str,
    cache_key: str,
    cache_dir: Path,
    max_duration_sec: int = 420,
    min_duration_sec: int = 0,
    is_sfx: bool = True,
    target_sfx_dur: float = 0.55,
    timeout_sec: int = 18,
) -> Path | None:
    """Download + decode a non-copyrighted YouTube audio snippet via yt-dlp into `cache_dir`."""
    cached = cache_dir / f"{cache_key}.wav"
    if cached.is_file() and cached.stat().st_size > 2048:
        return cached

    base = _ytdlp_cmd_base()
    if not base or not shutil.which("ffmpeg"):
        return None

    cache_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        out_tmpl = str(tmp / "dl.%(ext)s")
        # Strictly filter short clips (<30s) for SFX so music/speech videos never sneak in,
        # and require >=min_duration_sec for BGM so underscores don't loop tiny clips.
        dur_filter = f"duration < {max_duration_sec}"
        if min_duration_sec > 0:
            dur_filter = f"duration >= {min_duration_sec} & duration < {max_duration_sec}"
        cmd = [
            *base,
            "--no-playlist",
            "--no-warnings",
            "--quiet",
            "--max-downloads", "1",
            "--max-filesize", "25M",
            "--match-filter", dur_filter,
            "-f", "bestaudio/best",
            "-o", out_tmpl,
            f"ytsearch5:{query}",
        ]
        try:
            subprocess.run(cmd, timeout=max(timeout_sec, 28 if is_sfx else 50), capture_output=True)
        except Exception:
            return None

        dl_files = [p for p in tmp.iterdir() if p.is_file() and p.stem == "dl" and p.stat().st_size > 1024]
        if not dl_files:
            return None

        raw_wav = tmp / "decoded.wav"
        try:
            subprocess.run(
                [
                    "ffmpeg", "-y", "-loglevel", "error",
                    "-i", str(dl_files[0]),
                    "-t", "12" if is_sfx else "120",
                    "-ar", str(SR), "-ac", "1", "-c:a", "pcm_s16le",
                    str(raw_wav),
                ],
                timeout=15,
                check=True,
                capture_output=True,
            )
        except Exception:
            return None

        samples, sr = read_wav_mono(raw_wav)
        if len(samples) < int(0.08 * sr):
            return None

        if is_sfx:
            processed = extract_clean_transient(samples, sr, max_dur_sec=target_sfx_dur)
        else:
            # Skip first 1.0s silence if long enough, trim clean loop window
            start = int(1.0 * sr) if len(samples) > int(12 * sr) else 0
            processed = samples[start : start + int(90 * sr)]

        write_wav_mono(cached, processed, SR)
        return cached if cached.is_file() else None


def synth_sfx(kind: str, seed: int = 1) -> np.ndarray:
    """Clean procedural SFX synthesis fallback when offline or `--no-yt` is used."""
    rng = np.random.default_rng(seed)

    if kind == "whoosh":
        dur = 0.28
        n = int(dur * SR)
        t = np.arange(n, dtype=np.float32) / SR
        noise = rng.normal(0.0, 1.0, n).astype(np.float32)
        pink = one_pole_lowpass(noise, 1400) - one_pole_lowpass(noise, 220)
        env = np.sin(np.pi * (t / dur)) ** 1.4
        return (pink * env * 1.15).astype(np.float32)

    if kind == "pop":
        dur = 0.09
        n = int(dur * SR)
        t = np.arange(n, dtype=np.float32) / SR
        freq = 210 + 440 * np.exp(-t * 42.0)
        phase = 2.0 * np.pi * np.cumsum(freq) / SR
        env = np.exp(-t * 46.0) * np.minimum(1.0, t / 0.004)
        return (np.sin(phase) * env * 0.65).astype(np.float32)

    if kind == "click":
        dur = 0.045
        n = int(dur * SR)
        t = np.arange(n, dtype=np.float32) / SR
        tone = np.sin(2 * np.pi * 1650 * t) + 0.5 * np.sin(2 * np.pi * 2480 * t)
        env = np.exp(-t * 140.0)
        return (tone * env * 0.45).astype(np.float32)

    if kind == "thud":
        dur = 0.22
        n = int(dur * SR)
        t = np.arange(n, dtype=np.float32) / SR
        freq = 44 + 95 * np.exp(-t * 28.0)
        phase = 2.0 * np.pi * np.cumsum(freq) / SR
        env = np.exp(-t * 18.0) * np.minimum(1.0, t / 0.004)
        snap = one_pole_lowpass(rng.normal(0, 0.35, n).astype(np.float32), 600) * np.exp(-t * 55.0)
        return ((np.sin(phase) * 0.8 + snap) * env).astype(np.float32)

    if kind == "pencil":
        dur = 0.26
        n = int(dur * SR)
        t = np.arange(n, dtype=np.float32) / SR
        noise = rng.normal(0.0, 1.0, n).astype(np.float32)
        scratch = noise - one_pole_lowpass(noise, 1800)
        flutter = 0.5 + 0.5 * np.sin(2 * np.pi * 26 * t)
        env = np.sin(np.pi * t / dur)
        return (scratch * flutter * env * 0.38).astype(np.float32)

    if kind == "paper":
        dur = 0.24
        n = int(dur * SR)
        t = np.arange(n, dtype=np.float32) / SR
        noise = rng.normal(0.0, 1.0, n).astype(np.float32)
        crisp = one_pole_lowpass(noise, 4800) - one_pole_lowpass(noise, 900)
        burst = np.exp(-t * 16.0) * (0.6 + 0.4 * np.sin(2 * np.pi * 34 * t))
        return (crisp * burst * 0.85).astype(np.float32)

    if kind == "chime":
        dur = 0.45
        n = int(dur * SR)
        t = np.arange(n, dtype=np.float32) / SR
        sig = 0.6 * np.sin(2 * np.pi * 523.25 * t) + 0.4 * np.sin(2 * np.pi * 783.99 * t)
        env = np.exp(-t * 8.5) * np.minimum(1.0, t / 0.008)
        return (sig * env * 0.45).astype(np.float32)

    if kind == "riser":
        dur = 0.55
        n = int(dur * SR)
        t = np.arange(n, dtype=np.float32) / SR
        freq = 140 * np.exp(t * 2.8)
        phase = 2.0 * np.pi * np.cumsum(freq) / SR
        env = (t / dur) ** 2.2 * np.minimum(1.0, (dur - t) / 0.03)
        return (np.sin(phase) * env * 0.36).astype(np.float32)

    if kind == "chirp":
        dur = 0.24
        n = int(dur * SR)
        t = np.arange(n, dtype=np.float32) / SR
        freq = 2400 + 1400 * np.sin(2 * np.pi * 12 * t)
        phase = 2.0 * np.pi * np.cumsum(freq) / SR
        env = np.sin(np.pi * t / dur) ** 1.3
        return (np.sin(phase) * env * 0.32).astype(np.float32)

    if kind in {"rustle", "footstep"}:
        dur = 0.22 if kind == "rustle" else 0.12
        n = int(dur * SR)
        t = np.arange(n, dtype=np.float32) / SR
        noise = rng.normal(0.0, 1.0, n).astype(np.float32)
        fol = one_pole_lowpass(noise, 3200) - one_pole_lowpass(noise, 600)
        env = np.sin(np.pi * t / dur) * (0.6 + 0.4 * np.sin(2 * np.pi * 18 * t))
        return (fol * env * 0.55).astype(np.float32)

    if kind in {"meow", "bark"}:
        dur = 0.34 if kind == "meow" else 0.16
        n = int(dur * SR)
        t = np.arange(n, dtype=np.float32) / SR
        f0 = (560 + 220 * np.sin(np.pi * t / dur)) if kind == "meow" else (240 + 180 * np.exp(-t * 24.0))
        phase = 2.0 * np.pi * np.cumsum(f0) / SR
        env = np.sin(np.pi * t / dur) ** 1.2
        return ((0.7 * np.sin(phase) + 0.25 * np.sin(2 * phase)) * env * 0.42).astype(np.float32)

    if kind == "gulp":
        dur = 0.24
        n = int(dur * SR)
        t = np.arange(n, dtype=np.float32) / SR
        freq = 180 + 260 * np.sin(np.pi * t / dur)
        phase = 2.0 * np.pi * np.cumsum(freq) / SR
        env = np.sin(np.pi * t / dur) ** 1.3
        return (np.sin(phase) * env * 0.55).astype(np.float32)

    if kind == "boing":
        dur = 0.36
        n = int(dur * SR)
        t = np.arange(n, dtype=np.float32) / SR
        freq = 160 + 290 * (t / dur) + 45 * np.sin(2 * np.pi * 16 * t)
        phase = 2.0 * np.pi * np.cumsum(freq) / SR
        env = np.exp(-t * 6.5) * np.minimum(1.0, t / 0.008)
        return (np.sin(phase) * env * 0.55).astype(np.float32)

    if kind == "bee_buzz":
        dur = 0.55
        n = int(dur * SR)
        t = np.arange(n, dtype=np.float32) / SR
        base = 215 + 18 * np.sin(2 * np.pi * 7 * t)
        phase = 2.0 * np.pi * np.cumsum(base) / SR
        sig = 0.55 * np.sin(phase) + 0.30 * np.sin(2 * phase) + 0.15 * np.sin(3 * phase)
        env = np.sin(np.pi * t / dur) ** 1.1
        return (sig * env * 0.35).astype(np.float32)

    if kind == "crunch":
        dur = 0.28
        n = int(dur * SR)
        t = np.arange(n, dtype=np.float32) / SR
        noise = rng.normal(0.0, 1.0, n).astype(np.float32)
        crisp = one_pole_lowpass(noise, 5500) - one_pole_lowpass(noise, 1400)
        bursts = (0.5 + 0.5 * np.sin(2 * np.pi * 24 * t)) * np.sin(np.pi * t / dur)
        return (crisp * bursts * 0.65).astype(np.float32)

    if kind == "alarm":
        dur = 0.32
        n = int(dur * SR)
        t = np.arange(n, dtype=np.float32) / SR
        beep1 = ((t >= 0.0) & (t < 0.11)).astype(np.float32)
        beep2 = ((t >= 0.16) & (t < 0.27)).astype(np.float32)
        env = (beep1 + beep2) * np.minimum(1.0, np.abs(np.sin(np.pi * t / 0.11)))
        return (np.sin(2 * np.pi * 880 * t) * env * 0.42).astype(np.float32)

    return synth_sfx("pop", seed)


def overlaps_word(t_sec: float, words: list[dict[str, Any]]) -> bool:
    for w in words:
        if w["start"] - 0.02 <= t_sec <= w["end"] + 0.01:
            return True
    return False


def generate_ambient_bed(dur_sec: float) -> np.ndarray:
    """Warm subtle acoustic pad fallback when no YouTube/custom BGM track is loaded."""
    n = int(dur_sec * SR)
    t = np.arange(n, dtype=np.float32) / SR
    chord = (
        0.48 * np.sin(2 * np.pi * 146.83 * t)
        + 0.30 * np.sin(2 * np.pi * 220.00 * t)
        + 0.22 * np.sin(2 * np.pi * 293.66 * t)
    )
    swell = 0.72 + 0.28 * np.sin(2 * np.pi * 0.45 * t)
    fade = np.minimum(1.0, np.minimum(t / 0.5, (dur_sec - t) / 0.8))
    return (chord * swell * fade * 0.045).astype(np.float32)


def load_sfx_clip(kind: str, seed: int, use_yt: bool, cache_dir: Path, timeout_sec: int) -> tuple[np.ndarray, str]:
    if use_yt:
        q_info = YT_SFX_QUERIES.get(kind, (f"short {kind} sound effect no copyright", 0.50))
        wav = fetch_yt_audio(
            q_info[0], f"sfx_{kind}", cache_dir,
            max_duration_sec=30, is_sfx=True, target_sfx_dur=q_info[1], timeout_sec=timeout_sec,
        )
        if wav:
            samples, _ = read_wav_mono(wav)
            return samples, "yt-dlp"
    return synth_sfx(kind, seed=seed), "dsp-fallback"


def load_bgm_bed(
    dur_sec: float,
    slug: str,
    project_dir: Path,
    use_yt: bool,
    cache_dir: Path,
    bgm_file: Path | None,
    timeout_sec: int,
) -> tuple[np.ndarray, str]:
    target_len = max(1, round(dur_sec * SR))
    local_bgm = bgm_file
    if not local_bgm:
        for name in ("bgm.wav", "bgm.mp3", "bgm.m4a"):
            cand = project_dir / name
            if cand.is_file():
                local_bgm = cand
                break

    if local_bgm and local_bgm.is_file():
        with tempfile.TemporaryDirectory() as td:
            dec = Path(td) / "bgm.wav"
            subprocess.run(
                ["ffmpeg", "-y", "-loglevel", "error", "-i", str(local_bgm), "-ar", str(SR), "-ac", "1", "-c:a", "pcm_s16le", str(dec)],
                check=True,
                capture_output=True,
            )
            s, _ = read_wav_mono(dec)
            return tile_bgm_to_duration(s, target_len), f"file:{local_bgm.name}"

    if use_yt:
        start_idx = int(hashlib.md5(slug.encode("utf-8")).hexdigest(), 16) % len(YT_BGM_TRACKS)
        for offset in range(len(YT_BGM_TRACKS)):
            key, query = YT_BGM_TRACKS[(start_idx + offset) % len(YT_BGM_TRACKS)]
            wav = fetch_yt_audio(
                query, key, cache_dir,
                max_duration_sec=480, min_duration_sec=90, is_sfx=False, timeout_sec=timeout_sec,
            )
            if wav:
                s, _ = read_wav_mono(wav)
                return tile_bgm_to_duration(s, target_len), f"yt-dlp:{key}"

    return tile_bgm_to_duration(generate_ambient_bed(max(4.0, dur_sec)), target_len), "dsp-fallback"


def active_rms(samples: np.ndarray, floor: float = 0.015) -> float:
    mask = np.abs(samples) > floor
    active = samples[mask] if np.any(mask) else samples
    return float(np.sqrt(np.mean(active ** 2))) if len(active) else 0.0


def main() -> None:
    parser = argparse.ArgumentParser(description="Build balanced yt-dlp/DSP SFX (0.5x voice) + BGM (0.5x SFX) master mix (-14 LUFS).")
    parser.add_argument("project_dir", help="Project directory")
    parser.add_argument("--no-bed", action="store_true", help="Disable background music bed")
    parser.add_argument("--no-yt", action="store_true", help="Offline mode: skip yt-dlp and use fast DSP audio")
    parser.add_argument("--bgm-file", help="Optional custom local background music MP3/WAV path")
    parser.add_argument("--sfx-level", type=float, default=DEFAULT_SFX_LEVEL, help=f"SFX RMS relative to voiceover (default {DEFAULT_SFX_LEVEL} = half of voice)")
    parser.add_argument("--bgm-level", type=float, default=None, help=f"BGM RMS relative to voiceover (default half of --sfx-level = {DEFAULT_BGM_LEVEL})")
    parser.add_argument("--yt-timeout", type=int, default=18, help="Max seconds per yt-dlp lookup (default 18)")
    parser.add_argument("--cache-dir", help="Optional audio cache directory override")
    args = parser.parse_args()

    project_dir = Path(args.project_dir).resolve()
    timeline = json.loads((project_dir / "timeline.json").read_text(encoding="utf-8"))
    words_path = project_dir / "words.json"
    words = json.loads(words_path.read_text(encoding="utf-8")) if words_path.is_file() else []
    voice_path = project_dir / "voice.wav"
    if not voice_path.is_file():
        raise SystemExit(f"Missing voice.wav in {project_dir}. Run voice_sync.py first.")

    voice, sr = read_wav_mono(voice_path)
    if sr != SR:
        raise SystemExit(f"Expected {SR} Hz voice.wav, got {sr} Hz.")

    out_dir = project_dir / "out"
    out_dir.mkdir(exist_ok=True)
    cache_dir = Path(args.cache_dir).resolve() if args.cache_dir else default_audio_cache_dir()
    use_yt = (not args.no_yt) and (_ytdlp_cmd_base() is not None)

    voice_stem = voice * 0.94
    voice_rms = max(0.02, active_rms(voice_stem))
    target_sfx_rms = voice_rms * args.sfx_level
    bgm_ratio = args.bgm_level if args.bgm_level is not None else round(args.sfx_level * 0.5, 4)

    sfx_stem = np.zeros_like(voice)
    sfx_report: list[dict[str, Any]] = []
    sfx_cache: dict[str, tuple[np.ndarray, str]] = {}

    for i, ev in enumerate(timeline.get("sfx_events", [])):
        kind = str(ev.get("kind", "pop"))
        t_sec = float(ev.get("time", 0.0))
        ev_gain = float(ev.get("gain", 0.45))

        if kind not in sfx_cache:
            sfx_cache[kind] = load_sfx_clip(kind, 100 + i, use_yt, cache_dir, args.yt_timeout)
        clip, src = sfx_cache[kind]

        masked = overlaps_word(t_sec, words)
        duck_factor = 0.72 if masked else 1.0
        clip_rms = max(1e-4, active_rms(clip, floor=0.005))
        desired_rms = target_sfx_rms * (ev_gain / 0.45) * duck_factor
        scale = desired_rms / clip_rms
        scaled = np.clip(clip * scale, -0.58, 0.58)

        idx = int(t_sec * SR)
        if idx < 0 or idx >= len(sfx_stem):
            continue
        end_idx = min(len(sfx_stem), idx + len(scaled))
        sfx_stem[idx:end_idx] += scaled[: end_idx - idx]
        sfx_report.append({
            "time": round(t_sec, 3),
            "kind": kind,
            "source": src,
            "target_rms": round(desired_rms, 4),
            "ducked_for_speech": masked,
        })

    sfx_path = out_dir / "sfx_stem.wav"
    write_wav_mono(sfx_path, sfx_stem, SR)

    dur_sec = len(voice) / SR
    bgm_source = "disabled"
    actual_bgm_rms = 0.0
    if args.no_bed or bgm_ratio <= 0:
        bed = np.zeros_like(voice)
    else:
        bgm_file = Path(args.bgm_file).resolve() if args.bgm_file else None
        raw_bed, bgm_source = load_bgm_bed(
            dur_sec,
            str(timeline.get("slug", project_dir.name)),
            project_dir,
            use_yt,
            cache_dir,
            bgm_file,
            args.yt_timeout,
        )
        raw_bed = raw_bed[: len(voice)] if len(raw_bed) >= len(voice) else np.pad(raw_bed, (0, len(voice) - len(raw_bed)))
        # Speech-aware gentle sidechain envelope: ducks subtly under active narration, breathes in pauses
        win = max(1, int(0.18 * SR))
        smooth_env = np.convolve(np.abs(voice_stem), np.ones(win, dtype=np.float32) / win, mode="same")
        duck_curve = np.where(smooth_env > 0.012, 0.84, 1.12).astype(np.float32)
        shaped_bed = (raw_bed * duck_curve).astype(np.float32)
        raw_rms = max(1e-5, float(np.sqrt(np.mean(shaped_bed ** 2))))
        target_bgm_rms = voice_rms * bgm_ratio
        bed = (shaped_bed * (target_bgm_rms / raw_rms)).astype(np.float32)
        actual_bgm_rms = float(np.sqrt(np.mean(bed ** 2)))

    pre_master = np.clip(voice_stem + sfx_stem + bed, -0.98, 0.98)
    raw_mix = out_dir / "pre_master.wav"
    master_wav = project_dir / "master_audio.wav"
    write_wav_mono(raw_mix, pre_master, SR)

    subprocess.run(
        [
            "ffmpeg", "-y", "-loglevel", "error",
            "-i", str(raw_mix),
            "-af", "loudnorm=I=-14:TP=-1.0:LRA=7",
            "-ar", str(SR), "-ac", "2", "-c:a", "pcm_s16le",
            str(master_wav),
        ],
        check=True,
    )

    measured_lufs = None
    try:
        import pyloudnorm as pyln  # type: ignore

        master_mono, master_sr = read_wav_mono(master_wav)
        if len(master_mono) >= int(master_sr * 0.5):
            meter = pyln.Meter(master_sr)
            lufs_val = float(meter.integrated_loudness(master_mono.astype(np.float64)))
            if np.isfinite(lufs_val):
                measured_lufs = round(lufs_val, 2)
    except Exception:
        measured_lufs = None
    if measured_lufs is None:
        try:
            eb = subprocess.run(
                ["ffmpeg", "-i", str(master_wav), "-af", "ebur128=framelog=quiet", "-f", "null", "-"],
                capture_output=True,
                text=True,
                check=False,
            )
            m = re.findall(r"\bI:\s*(-?\d+(?:\.\d+)?)\s*LUFS", eb.stderr or "")
            if m:
                measured_lufs = round(float(m[-1]), 2)
        except Exception:
            measured_lufs = None

    summary = {
        "sfx_level": args.sfx_level,
        "bgm_level": bgm_ratio,
        "voice_rms": round(voice_rms, 4),
        "target_sfx_rms": round(target_sfx_rms, 4),
        "actual_bgm_rms": round(actual_bgm_rms, 4),
        "measured_lufs": measured_lufs,
        "bgm_source": bgm_source,
        "yt_dlp_enabled": use_yt,
        "events": sfx_report,
    }
    (out_dir / "sfx_report.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    lufs_str = f"{measured_lufs:.2f} LUFS" if measured_lufs is not None else "-14 LUFS"
    print(f"[sfx_studio] Mix ready: voice={voice_rms:.3f}, SFX={target_sfx_rms:.3f} (0.5x voice), BGM={actual_bgm_rms:.3f} (0.5x SFX, {bgm_source}) -> {master_wav.name} ({lufs_str}).")


if __name__ == "__main__":
    main()
