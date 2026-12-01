#!/usr/bin/env python3
"""
Procedural DSP Sound Design + Anti-Word-Masking Placement + FFmpeg -14 LUFS Mastering.
Zero paid SFX APIs needed: synthesizes clean tactile whooshes, pops, clicks, thuds,
pencil strokes, paper tears, risers, and chimes from NumPy + optional BGM ducking.
"""

import argparse
import json
import subprocess
import wave
from pathlib import Path
from typing import Any

import numpy as np

SR = 48000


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
    pcm = (np.clip(samples, -0.999, 0.999) * 32767.0).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


def one_pole_lowpass(x: np.ndarray, cutoff_hz: float) -> np.ndarray:
    rc = 1.0 / (2.0 * np.pi * max(20.0, cutoff_hz))
    dt = 1.0 / SR
    alpha = dt / (rc + dt)
    y = np.empty_like(x)
    acc = 0.0
    for i in range(len(x)):
        acc += alpha * (x[i] - acc)
        y[i] = acc
    return y


def synth_sfx(kind: str, seed: int = 1) -> np.ndarray:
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

    return synth_sfx("pop", seed)


def overlaps_word(t_sec: float, words: list[dict[str, Any]]) -> bool:
    for w in words:
        if w["start"] - 0.02 <= t_sec <= w["end"] + 0.01:
            return True
    return False


def generate_ambient_bed(dur_sec: float) -> np.ndarray:
    """Subtle warm harmonic low-level underscore bed (royalty-free, zero copyright risk)."""
    n = int(dur_sec * SR)
    t = np.arange(n, dtype=np.float32) / SR
    # Soft warm fifth drone + gentle 120bpm muted pulse
    drone = (
        0.55 * np.sin(2 * np.pi * 110.0 * t)
        + 0.30 * np.sin(2 * np.pi * 164.81 * t)
        + 0.15 * np.sin(2 * np.pi * 220.0 * t)
    )
    pulse = 0.65 + 0.35 * np.sin(2 * np.pi * 2.0 * t)
    fade = np.minimum(1.0, np.minimum(t / 0.4, (dur_sec - t) / 0.6))
    return (drone * pulse * fade * 0.045).astype(np.float32)


def main() -> None:
    parser = argparse.ArgumentParser(description="Synthesize tactile SFX and master audio to -14 LUFS.")
    parser.add_argument("project_dir", help="Project directory")
    parser.add_argument("--no-bed", action="store_true", help="Disable subtle ambient underscore bed")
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

    sfx_stem = np.zeros_like(voice)
    sfx_report: list[dict[str, Any]] = []

    for i, ev in enumerate(timeline.get("sfx_events", [])):
        kind = ev.get("kind", "pop")
        t_sec = float(ev.get("time", 0.0))
        gain = float(ev.get("gain", 0.45))

        # Anti-masking guard: duck crisp hits slightly if overlapping spoken vowel/consonant.
        masked = overlaps_word(t_sec, words) and kind in {"pop", "click", "chime"}
        eff_gain = gain * (0.58 if masked else 1.0)
        clip = synth_sfx(kind, seed=100 + i) * eff_gain

        idx = int(t_sec * SR)
        if idx < 0 or idx >= len(sfx_stem):
            continue
        end_idx = min(len(sfx_stem), idx + len(clip))
        sfx_stem[idx:end_idx] += clip[: end_idx - idx]
        sfx_report.append({"time": round(t_sec, 3), "kind": kind, "gain": round(eff_gain, 3), "ducked_for_speech": masked})

    sfx_path = project_dir / "out" / "sfx_stem.wav"
    write_wav_mono(sfx_path, sfx_stem, SR)

    # Voice-ducked ambient underscore bed
    if args.no_bed:
        bed = np.zeros_like(voice)
    else:
        raw_bed = generate_ambient_bed(len(voice) / SR)
        # Compute simple RMS speech envelope to duck bed cleanly under narration.
        win = int(0.08 * SR)
        abs_v = np.abs(voice)
        kernel = np.ones(win, dtype=np.float32) / win
        env = np.convolve(abs_v, kernel, mode="same")
        duck = np.where(env > 0.02, 0.35, 1.0).astype(np.float32)
        bed = raw_bed * duck

    pre_master = np.clip(voice * 0.92 + sfx_stem * 0.72 + bed, -0.98, 0.98)
    raw_mix = project_dir / "out" / "pre_master.wav"
    master_wav = project_dir / "master_audio.wav"
    write_wav_mono(raw_mix, pre_master, SR)

    # Loudness normalize to -14 LUFS / -1.0 dBTP via FFmpeg loudnorm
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

    (project_dir / "out" / "sfx_report.json").write_text(json.dumps(sfx_report, indent=2), encoding="utf-8")
    print(f"[sfx_studio] Synthesized {len(sfx_report)} SFX events and mastered {master_wav.name} (-14 LUFS).")


if __name__ == "__main__":
    main()
