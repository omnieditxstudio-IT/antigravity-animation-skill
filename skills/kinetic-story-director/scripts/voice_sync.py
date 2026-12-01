#!/usr/bin/env python3
"""
ElevenLabs `with-timestamps` voice synthesis + smart retention pause trimming
+ word-to-beat alignment (`words.json`). Includes zero-key fallback TTS for testing.
"""

import argparse
import base64
import difflib
import hashlib
import json
import os
import re
import subprocess
import sys
import wave
from pathlib import Path
from typing import Any

import numpy as np
import requests

SAMPLE_RATE = 48000
DEFAULT_VOICE_ID = "JBFqnCBsd6RMkjVDRZzb"  # George (clear warm narrator)
DEFAULT_MODEL_ID = "eleven_multilingual_v2"


def load_api_key(project_dir: Path) -> str | None:
    key = os.environ.get("ELEVENLABS_API_KEY", "").strip()
    if key:
        return key
    for candidate in [
        project_dir / ".env",
        project_dir.parent / ".env",
        Path.cwd() / ".env",
        Path.home() / ".env",
    ]:
        if candidate.is_file():
            for line in candidate.read_text(encoding="utf-8", errors="ignore").splitlines():
                line = line.strip()
                if line.startswith("ELEVENLABS_API_KEY="):
                    val = line.split("=", 1)[1].strip().strip('"').strip("'")
                    if val:
                        return val
    return None


def chars_to_words(alignment: dict[str, Any]) -> list[dict[str, Any]]:
    """Group ElevenLabs character-level timestamps into word tokens."""
    chars = alignment.get("characters", [])
    starts = alignment.get("character_start_times_seconds", [])
    ends = alignment.get("character_end_times_seconds", [])
    words: list[dict[str, Any]] = []
    cur_chars: list[str] = []
    w_start: float | None = None
    w_end: float = 0.0

    for ch, st, en in zip(chars, starts, ends):
        if ch.isspace():
            if cur_chars and w_start is not None:
                words.append({"word": "".join(cur_chars), "start": round(w_start, 4), "end": round(w_end, 4)})
                cur_chars = []
                w_start = None
        else:
            if w_start is None:
                w_start = float(st)
            cur_chars.append(ch)
            w_end = float(en)

    if cur_chars and w_start is not None:
        words.append({"word": "".join(cur_chars), "start": round(w_start, 4), "end": round(w_end, 4)})
    return words


def assign_words_to_beats(words: list[dict[str, Any]], beats: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Map word entries sequentially onto the beats they belong to using token counts."""
    idx = 0
    assigned: list[dict[str, Any]] = []
    for beat in beats:
        beat_id = beat["id"]
        tokens = [t for t in re.split(r"\s+", beat.get("narration", "").strip()) if t]
        count = len(tokens)
        for _ in range(count):
            if idx >= len(words):
                break
            item = dict(words[idx])
            item["beat_id"] = beat_id
            assigned.append(item)
            idx += 1
    while idx < len(words):
        item = dict(words[idx])
        item["beat_id"] = beats[-1]["id"] if beats else "B1"
        assigned.append(item)
        idx += 1
    return assigned


def read_wav_mono(path: Path) -> tuple[np.ndarray, int]:
    with wave.open(str(path), "rb") as wf:
        sr = wf.getframerate()
        n_ch = wf.getnchannels()
        samp_w = wf.getsampwidth()
        raw = wf.readframes(wf.getnframes())
    if samp_w != 2:
        raise ValueError(f"Expected 16-bit PCM WAV, got sample width {samp_w}")
    data = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    if n_ch > 1:
        data = data.reshape(-1, n_ch).mean(axis=1)
    return data, sr


def write_wav_mono(path: Path, samples: np.ndarray, sr: int = SAMPLE_RATE) -> None:
    clipped = np.clip(samples, -0.999, 0.999)
    pcm = (clipped * 32767.0).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


def trim_pauses(
    samples: np.ndarray,
    sr: int,
    words: list[dict[str, Any]],
    max_pause_ms: int = 240,
    min_lead_tail_ms: int = 60,
) -> tuple[np.ndarray, list[dict[str, Any]]]:
    """
    Collapse long silent gaps between words to `max_pause_ms` while updating word
    timestamps sample-accurately. Eliminates sluggish robotic pacing.
    """
    if not words:
        return samples, words

    max_pause = max_pause_ms / 1000.0
    pad_samples = int((min_lead_tail_ms / 1000.0) * sr)
    xfade = int(0.010 * sr)

    chunks: list[np.ndarray] = []
    updated_words: list[dict[str, Any]] = []

    cursor_sample = 0
    out_cursor_sec = 0.0

    # Trim leading silence before first word down to min_lead_tail_ms.
    first_start_samp = max(0, int(words[0]["start"] * sr) - pad_samples)
    if first_start_samp > 0:
        cursor_sample = first_start_samp

    for i, w in enumerate(words):
        next_start_samp = int(words[i + 1]["start"] * sr) if i + 1 < len(words) else min(len(samples), int((w["end"] + 0.14) * sr))

        gap_sec = (words[i + 1]["start"] - w["end"]) if i + 1 < len(words) else 0.0
        keep_until = min(len(samples), next_start_samp)

        if i + 1 < len(words) and gap_sec > max_pause:
            keep_until = min(len(samples), int((w["end"] + max_pause) * sr))

        seg = samples[cursor_sample:max(cursor_sample, keep_until)]
        seg_start_in_orig_sec = cursor_sample / sr
        can_xfade = bool(chunks) and xfade > 4 and len(chunks[-1]) > xfade and len(seg) > xfade

        shift = (out_cursor_sec - (xfade / sr if can_xfade else 0.0)) - seg_start_in_orig_sec
        new_w = dict(w)
        new_w["start"] = round(max(0.0, w["start"] + shift), 4)
        new_w["end"] = round(max(new_w["start"] + 0.04, w["end"] + shift), 4)
        updated_words.append(new_w)

        if can_xfade:
            fade_out = np.linspace(1.0, 0.0, xfade, dtype=np.float32)
            fade_in = np.linspace(0.0, 1.0, xfade, dtype=np.float32)
            chunks[-1][-xfade:] = chunks[-1][-xfade:] * fade_out + seg[:xfade] * fade_in
            seg = seg[xfade:]

        if len(seg) > 0:
            chunks.append(seg)
            out_cursor_sec += len(seg) / sr

        if i + 1 < len(words) and gap_sec > max_pause:
            cursor_sample = max(keep_until, int((words[i + 1]["start"] - 0.03) * sr))
        else:
            cursor_sample = keep_until

    tail = np.zeros(int(0.12 * sr), dtype=np.float32)
    out = np.concatenate(chunks + [tail]) if chunks else samples
    return out, updated_words


def synthesize_elevenlabs(project_dir: Path, beats_cfg: dict[str, Any], api_key: str) -> tuple[Path, list[dict[str, Any]], dict[str, Any]]:
    beats = beats_cfg["beats"]
    full_text = " ".join(b["narration"].strip() for b in beats)
    voice_id = beats_cfg.get("voice_id") or DEFAULT_VOICE_ID
    model_id = beats_cfg.get("model_id") or DEFAULT_MODEL_ID
    voice_settings = beats_cfg.get("voice_settings") or {
        "stability": 0.42,
        "similarity_boost": 0.78,
        "style": 0.32,
        "use_speaker_boost": True,
    }

    cache_key = hashlib.sha256(
        json.dumps({"text": full_text, "voice_id": voice_id, "model_id": model_id, "vs": voice_settings}, sort_keys=True).encode()
    ).hexdigest()[:16]
    cache_dir = project_dir / ".cache"
    cache_dir.mkdir(parents=True, exist_ok=True)
    cache_file = cache_dir / f"elevenlabs_{cache_key}.json"

    if cache_file.is_file():
        payload = json.loads(cache_file.read_text(encoding="utf-8"))
        cached = True
    else:
        url = f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}/with-timestamps"
        resp = requests.post(
            url,
            headers={"xi-api-key": api_key, "Content-Type": "application/json"},
            params={"output_format": "mp3_44100_128"},
            json={"text": full_text, "model_id": model_id, "voice_settings": voice_settings},
            timeout=90,
        )
        if resp.status_code != 200:
            raise RuntimeError(f"ElevenLabs API error {resp.status_code}: {resp.text[:400]}")
        payload = resp.json()
        cache_file.write_text(json.dumps(payload), encoding="utf-8")
        cached = False

    audio_bytes = base64.b64decode(payload["audio_base64"])
    raw_mp3 = cache_dir / f"raw_{cache_key}.mp3"
    raw_wav = cache_dir / f"raw_{cache_key}.wav"
    raw_mp3.write_bytes(audio_bytes)
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-i", str(raw_mp3), "-ar", str(SAMPLE_RATE), "-ac", "1", "-c:a", "pcm_s16le", str(raw_wav)],
        check=True,
    )

    alignment = payload.get("normalized_alignment") or payload.get("alignment") or {}
    words = chars_to_words(alignment)
    words = assign_words_to_beats(words, beats)
    cost = {
        "provider": "elevenlabs",
        "voice_id": voice_id,
        "model_id": model_id,
        "characters_billed": 0 if cached else len(full_text),
        "characters_total": len(full_text),
        "cached_take": cached,
    }
    return raw_wav, words, cost


def synthesize_local_fallback(project_dir: Path, beats_cfg: dict[str, Any]) -> tuple[Path, list[dict[str, Any]], dict[str, Any]]:
    """
    Free zero-API fallback voiceover using Windows System.Speech (or clean tone/silence pacing
    on headless OS without local TTS) so anyone can test the full pipeline before adding an ElevenLabs key.
    """
    cache_dir = project_dir / ".cache"
    cache_dir.mkdir(parents=True, exist_ok=True)
    beats = beats_cfg["beats"]
    segments: list[np.ndarray] = []
    words: list[dict[str, Any]] = []
    cursor_sec = 0.08
    segments.append(np.zeros(int(cursor_sec * SAMPLE_RATE), dtype=np.float32))

    can_sapi = sys.platform.startswith("win")
    for idx, beat in enumerate(beats):
        text = beat["narration"].strip()
        tokens = [t for t in re.split(r"\s+", text) if t]
        beat_wav = cache_dir / f"fallback_{beat['id']}.wav"

        if can_sapi:
            ps_text = text.replace("'", "''")
            ps_script = (
                "Add-Type -AssemblyName System.Speech; "
                "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
                "$s.Rate = 2; "
                f"$s.SetOutputToWaveFile('{str(beat_wav)}'); "
                f"$s.Speak('{ps_text}'); "
                "$s.Dispose()"
            )
            res = subprocess.run(["powershell", "-NoProfile", "-Command", ps_script], capture_output=True, text=True)
            if res.returncode == 0 and beat_wav.is_file():
                # Resample to 48k mono cleanly via ffmpeg.
                norm_wav = cache_dir / f"fallback_{beat['id']}_48k.wav"
                subprocess.run(
                    ["ffmpeg", "-y", "-loglevel", "error", "-i", str(beat_wav), "-ar", str(SAMPLE_RATE), "-ac", "1", "-c:a", "pcm_s16le", str(norm_wav)],
                    check=True,
                )
                seg, _ = read_wav_mono(norm_wav)
            else:
                seg = synth_placeholder_cadence(tokens)
        else:
            seg = synth_placeholder_cadence(tokens)

        seg_dur = len(seg) / SAMPLE_RATE
        # Trim outer trailing silence inside beat segment before estimating token windows.
        total_chars = max(1, sum(len(t) for t in tokens))
        active_dur = max(0.25, seg_dur - 0.14)
        w_cursor = cursor_sec + 0.04
        for tok in tokens:
            w_dur = active_dur * (max(2, len(tok)) / (total_chars + len(tokens) * 1.1))
            words.append({
                "word": tok,
                "start": round(w_cursor, 4),
                "end": round(w_cursor + max(0.08, w_dur * 0.88), 4),
                "beat_id": beat["id"],
            })
            w_cursor += w_dur

        segments.append(seg)
        pause = np.zeros(int(0.14 * SAMPLE_RATE), dtype=np.float32)
        segments.append(pause)
        cursor_sec += seg_dur + 0.14

    raw_wav = cache_dir / "fallback_raw.wav"
    write_wav_mono(raw_wav, np.concatenate(segments))
    cost = {"provider": "local-fallback", "characters_billed": 0, "note": "Use ELEVENLABS_API_KEY for production voice."}
    return raw_wav, words, cost


def refine_word_onsets(words: list[dict[str, Any]], samples: np.ndarray, sr: int) -> list[dict[str, Any]]:
    """Trim leading and trailing silence swallowed by ASR on bloated word spans."""
    win = max(1, int(0.015 * sr))
    step = max(1, win // 2)
    peak = float(np.max(np.abs(samples))) if len(samples) else 1.0
    thresh = max(0.008, peak * 0.032)
    refined: list[dict[str, Any]] = []
    for w in words:
        st = float(w["start"])
        en = max(st + 0.08, float(w["end"]))
        if en - st > 0.50:
            s_idx = max(0, int(st * sr))
            e_idx = min(len(samples), int(en * sr))
            # Snap start forward onto actual speech onset
            for pos in range(s_idx, max(s_idx, e_idx - win), step):
                rms = float(np.sqrt(np.mean(samples[pos : pos + win] ** 2)))
                if rms >= thresh:
                    st = max(st, pos / sr - 0.02)
                    break
            # Snap end backward onto actual speech offset
            for pos in range(max(s_idx, e_idx - win), s_idx, -step):
                rms = float(np.sqrt(np.mean(samples[pos : pos + win] ** 2)))
                if rms >= thresh:
                    en = min(en, (pos + win) / sr + 0.03)
                    break
        refined.append({"word": w["word"], "start": round(st, 4), "end": round(max(st + 0.06, en), 4)})
    return refined


def reconcile_words_with_script(asr_words: list[dict[str, Any]], beats: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Align ASR timings onto authoritative script tokens from beats.json to fix mishears/splits."""
    script_tokens: list[tuple[str, str]] = []
    for b in beats:
        for tok in re.split(r"\s+", b.get("narration", "").strip()):
            if tok:
                script_tokens.append((tok, b["id"]))

    if not asr_words or not script_tokens:
        return assign_words_to_beats(asr_words, beats)

    # Merge split "a" + ".m." / "p" + ".m." tokens emitted by Whisper before diffing
    merged_asr: list[dict[str, Any]] = []
    i = 0
    norm = lambda s: re.sub(r"[^a-z0-9]", "", s.lower())
    num_map = {"0": "zero", "1": "one", "2": "two", "3": "three", "4": "four", "5": "five", "6": "six", "7": "seven", "8": "eight", "9": "nine", "10": "ten"}
    while i < len(asr_words):
        cur = dict(asr_words[i])
        if i + 1 < len(asr_words) and norm(cur["word"]) in ("a", "p") and norm(asr_words[i + 1]["word"]) == "m":
            cur["word"] = f"{norm(cur['word'])}m"
            cur["end"] = asr_words[i + 1]["end"]
            i += 2
        else:
            merged_asr.append(cur)
            i += 1
            continue
        merged_asr.append(cur)

    asr_norm = [num_map.get(norm(w["word"]), norm(w["word"])) for w in merged_asr]
    scr_norm = [num_map.get(norm(t[0]), norm(t[0])) for t in script_tokens]

    sm = difflib.SequenceMatcher(None, asr_norm, scr_norm, autojunk=False)
    aligned: list[dict[str, Any]] = []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            for ai, sj in zip(range(i1, i2), range(j1, j2)):
                aligned.append({
                    "word": script_tokens[sj][0],
                    "start": merged_asr[ai]["start"],
                    "end": merged_asr[ai]["end"],
                    "beat_id": script_tokens[sj][1],
                })
        elif tag in ("replace", "insert"):
            if i2 > i1:
                span_start = merged_asr[i1]["start"]
                span_end = merged_asr[i2 - 1]["end"]
            else:
                prev_end = aligned[-1]["end"] if aligned else 0.0
                next_st = merged_asr[i1]["start"] if i1 < len(merged_asr) else prev_end + 0.25
                span_start, span_end = prev_end, max(prev_end + 0.08, next_st)

            count = max(1, j2 - j1)
            total_chars = max(1, sum(max(2, len(script_tokens[k][0])) for k in range(j1, j2)))
            cur = span_start
            span = max(0.08 * count, span_end - span_start)
            for k in range(j1, j2):
                tok, bid = script_tokens[k]
                frac = max(2, len(tok)) / total_chars
                dur = span * frac
                aligned.append({
                    "word": tok,
                    "start": round(cur, 4),
                    "end": round(cur + max(0.06, dur * 0.94), 4),
                    "beat_id": bid,
                })
                cur += dur
    return aligned


def import_and_align_audio(project_dir: Path, audio_path: Path, beats_cfg: dict[str, Any]) -> tuple[Path, list[dict[str, Any]], dict[str, Any]]:
    """Import a user-supplied ElevenLabs MP3/WAV and extract script-reconciled word timestamps."""
    from faster_whisper import WhisperModel
    import torch

    cache_dir = project_dir / ".cache"
    cache_dir.mkdir(parents=True, exist_ok=True)
    raw_wav = cache_dir / f"imported_{audio_path.stem}.wav"
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-i", str(audio_path), "-ar", str(SAMPLE_RATE), "-ac", "1", "-c:a", "pcm_s16le", str(raw_wav)],
        check=True,
    )
    samples, sr = read_wav_mono(raw_wav)

    beats = beats_cfg["beats"]
    device = "cuda" if torch.cuda.is_available() else "cpu"
    compute_type = "float16" if device == "cuda" else "int8"
    model = WhisperModel("base.en", device=device, compute_type=compute_type)
    # Keep prompt tiny (domain words only) so Whisper does not hallucinate/compress early pauses
    segs, _ = model.transcribe(str(raw_wav), word_timestamps=True, initial_prompt="2 AM, amygdala")

    asr_words = [
        {"word": w.word.strip(), "start": float(w.start), "end": float(w.end)}
        for s in segs
        for w in (s.words or [])
        if w.word.strip()
    ]
    asr_words = refine_word_onsets(asr_words, samples, sr)
    words = reconcile_words_with_script(asr_words, beats)
    cost = {
        "provider": "imported-audio+faster-whisper",
        "source_file": audio_path.name,
        "characters_billed": 0,
    }
    return raw_wav, words, cost


def synth_placeholder_cadence(tokens: list[str]) -> np.ndarray:
    """Gentle warm cadence tone fallback if no OS speech engine exists."""
    dur = max(0.8, len(tokens) * 0.28)
    n = int(dur * SAMPLE_RATE)
    t = np.arange(n, dtype=np.float32) / SAMPLE_RATE
    env = np.minimum(1.0, np.minimum(t / 0.03, (dur - t) / 0.05))
    return (0.04 * np.sin(2 * np.pi * 210 * t) * env).astype(np.float32)


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate ElevenLabs timestamp-aligned voiceover + words.json.")
    parser.add_argument("project_dir", help="Project directory containing beats.json")
    parser.add_argument("--input-audio", help="Path to user-supplied voiceover MP3/WAV (uses faster-whisper + script alignment)")
    parser.add_argument("--fallback-tts", action="store_true", help="Allow free local TTS fallback when ELEVENLABS_API_KEY is absent")
    parser.add_argument("--force-fallback", action="store_true", help="Force local fallback TTS even if ELEVENLABS_API_KEY is set")
    parser.add_argument("--max-pause-ms", type=int, default=240, help="Trim silent pauses longer than this (ms)")
    parser.add_argument("--no-trim", action="store_true", help="Keep original pauses without collapsing gaps")
    args = parser.parse_args()

    project_dir = Path(args.project_dir).resolve()
    beats_path = project_dir / "beats.json"
    if not beats_path.is_file():
        raise SystemExit(f"Missing beats.json in {project_dir}")

    beats_cfg = json.loads(beats_path.read_text(encoding="utf-8"))
    api_key = load_api_key(project_dir)

    if args.input_audio:
        audio_file = Path(args.input_audio)
        if not audio_file.is_absolute():
            audio_file = (project_dir / audio_file).resolve()
        if not audio_file.is_file():
            raise SystemExit(f"Input audio file not found: {audio_file}")
        raw_wav, words, cost = import_and_align_audio(project_dir, audio_file, beats_cfg)
    elif api_key and not args.force_fallback:
        raw_wav, words, cost = synthesize_elevenlabs(project_dir, beats_cfg, api_key)
    elif args.fallback_tts or args.force_fallback:
        print("[voice_sync] Using free local fallback voice for draft timing.")
        raw_wav, words, cost = synthesize_local_fallback(project_dir, beats_cfg)
    else:
        raise SystemExit(
            "ELEVENLABS_API_KEY is not set. Set ELEVENLABS_API_KEY, pass --input-audio <file>, "
            "or re-run with --fallback-tts to test locally without API credits."
        )

    samples, sr = read_wav_mono(raw_wav)
    if args.no_trim:
        trimmed, final_words = samples, words
    else:
        trimmed, final_words = trim_pauses(samples, sr, words, max_pause_ms=args.max_pause_ms)

    voice_out = project_dir / "voice.wav"
    words_out = project_dir / "words.json"
    out_dir = project_dir / "out"
    out_dir.mkdir(exist_ok=True)
    write_wav_mono(voice_out, trimmed, sr)
    words_out.write_text(json.dumps(final_words, indent=2), encoding="utf-8")
    (out_dir / "costs.json").write_text(json.dumps(cost, indent=2), encoding="utf-8")

    duration = len(trimmed) / sr
    print(f"[voice_sync] Wrote {voice_out.name} ({duration:.2f}s) and {len(final_words)} word timestamps.")
    print(f"[voice_sync] Provider: {cost['provider']} | Billed chars: {cost.get('characters_billed', 0)}")


if __name__ == "__main__":
    main()
