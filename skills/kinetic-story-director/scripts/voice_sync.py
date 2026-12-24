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
import unicodedata
import wave
from pathlib import Path
from typing import Any

import numpy as np
import requests

SAMPLE_RATE = 48000
DEFAULT_VOICE_ID = "JBFqnCBsd6RMkjVDRZzb"  # George (clear warm narrator)
DEFAULT_MODEL_ID = "eleven_multilingual_v2"
DEFAULT_AISTUDIO_TTS_MODEL = "gemini-2.5-flash-preview-tts"
DEFAULT_AISTUDIO_TTS_VOICE = "Kore"
DEFAULT_AISTUDIO_CHAT_MODEL = "gemini-2.5-flash"
DEFAULT_POCKET_TTS_VOICE = "george"

POCKET_TTS_VOICES: list[dict[str, str]] = [
    {"id": "george", "name": "George", "tone": "Warm British narrator", "category": "preset"},
    {"id": "alba", "name": "Alba", "tone": "Natural conversational", "category": "preset"},
    {"id": "marius", "name": "Marius", "tone": "Crisp documentary", "category": "preset"},
    {"id": "michael", "name": "Michael", "tone": "Deep steady narrator", "category": "preset"},
    {"id": "jane", "name": "Jane", "tone": "Clear authoritative", "category": "preset"},
    {"id": "jean", "name": "Jean", "tone": "Calm storytelling", "category": "preset"},
    {"id": "cosette", "name": "Cosette", "tone": "Expressive warm", "category": "preset"},
    {"id": "eve", "name": "Eve", "tone": "Bright & articulate", "category": "preset"},
]

_POCKET_TTS_MODEL_CACHE: dict[str, Any] = {"model": None, "has_hf": None}

AISTUDIO_VOICES: list[dict[str, str]] = [
    {"id": "Kore", "name": "Kore", "tone": "Firm & clear"},
    {"id": "Puck", "name": "Puck", "tone": "Upbeat & energetic"},
    {"id": "Charon", "name": "Charon", "tone": "Informative & deep"},
    {"id": "Fenrir", "name": "Fenrir", "tone": "Excitable & warm"},
    {"id": "Aoede", "name": "Aoede", "tone": "Breezy & conversational"},
    {"id": "Leda", "name": "Leda", "tone": "Youthful & crisp"},
    {"id": "Orus", "name": "Orus", "tone": "Steady & grounded"},
    {"id": "Zephyr", "name": "Zephyr", "tone": "Bright & friendly"},
]

ELEVENLABS_DEFAULT_VOICES: list[dict[str, str]] = [
    {"id": "JBFqnCBsd6RMkjVDRZzb", "name": "George", "category": "premade", "accent": "British"},
    {"id": "21m00Tcm4TlvDq8ikWAM", "name": "Rachel", "category": "premade", "accent": "American"},
    {"id": "pNInz6obpgDQGcFmaJgB", "name": "Adam", "category": "premade", "accent": "American"},
    {"id": "EXAVITQu4vr4xnSDxMaL", "name": "Sarah", "category": "premade", "accent": "American"},
    {"id": "IKne3meq5aSn9XLyUdCD", "name": "Charlie", "category": "premade", "accent": "Australian"},
    {"id": "TX3LPaxmHKxFdv7VOQHJ", "name": "Liam", "category": "premade", "accent": "American"},
]


def default_settings_path() -> Path:
    override = os.environ.get("KINETIC_STUDIO_SETTINGS", "").strip()
    if override:
        return Path(override).expanduser().resolve()
    return (Path.home() / ".kinetic-studio" / "settings.json").resolve()


def default_cloned_voices_dir() -> Path:
    override = os.environ.get("KINETIC_CLONED_VOICES_DIR", "").strip()
    if override:
        return Path(override).expanduser().resolve()
    return (Path.home() / ".kinetic-studio" / "cloned_voices").resolve()


def load_studio_settings(settings_path: Path | None = None) -> dict[str, Any]:
    path = settings_path or default_settings_path()
    defaults: dict[str, Any] = {
        "elevenlabs_api_key": "",
        "elevenlabs_voice_id": DEFAULT_VOICE_ID,
        "elevenlabs_model_id": DEFAULT_MODEL_ID,
        "gemini_api_key": "",
        "gemini_tts_voice": DEFAULT_AISTUDIO_TTS_VOICE,
        "gemini_tts_model": DEFAULT_AISTUDIO_TTS_MODEL,
        "gemini_chat_model": DEFAULT_AISTUDIO_CHAT_MODEL,
        "hf_token": "",
        "pocket_tts_voice": DEFAULT_POCKET_TTS_VOICE,
        "default_tts_provider": "elevenlabs",
    }
    if path.is_file():
        try:
            loaded = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                for k in defaults:
                    if k in loaded and isinstance(loaded[k], str):
                        defaults[k] = loaded[k].strip()
        except Exception:
            pass
    if defaults["default_tts_provider"] not in ("elevenlabs", "aistudio", "pockettts"):
        defaults["default_tts_provider"] = "elevenlabs"
    return defaults


def save_studio_settings(updates: dict[str, Any], settings_path: Path | None = None) -> dict[str, Any]:
    path = settings_path or default_settings_path()
    cur = load_studio_settings(path)

    for field in (
        "elevenlabs_voice_id",
        "elevenlabs_model_id",
        "gemini_tts_voice",
        "gemini_tts_model",
        "gemini_chat_model",
        "pocket_tts_voice",
        "default_tts_provider",
    ):
        if field in updates and isinstance(updates[field], str) and updates[field].strip():
            cur[field] = updates[field].strip()

    if cur["default_tts_provider"] not in ("elevenlabs", "aistudio", "pockettts"):
        cur["default_tts_provider"] = "elevenlabs"

    if updates.get("clear_elevenlabs_key"):
        cur["elevenlabs_api_key"] = ""
    elif isinstance(updates.get("elevenlabs_api_key"), str) and updates["elevenlabs_api_key"].strip():
        cur["elevenlabs_api_key"] = updates["elevenlabs_api_key"].strip()

    if updates.get("clear_gemini_key"):
        cur["gemini_api_key"] = ""
    elif isinstance(updates.get("gemini_api_key"), str) and updates["gemini_api_key"].strip():
        cur["gemini_api_key"] = updates["gemini_api_key"].strip()

    if updates.get("clear_hf_token"):
        cur["hf_token"] = ""
    elif isinstance(updates.get("hf_token"), str) and updates["hf_token"].strip():
        cur["hf_token"] = updates["hf_token"].strip()

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(cur, indent=2), encoding="utf-8")
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass
    return cur


def _mask_secret(val: str) -> str:
    if not val:
        return ""
    if len(val) <= 6:
        return "*" * len(val)
    return f"{val[:3]}…{val[-4:]}"


def _read_env_vars(project_dir: Path | None = None) -> dict[str, str]:
    found: dict[str, str] = {}
    cands = []
    if project_dir is not None:
        cands.extend([project_dir / ".env", project_dir.parent / ".env"])
    cands.extend([Path.cwd() / ".env", Path.home() / ".env"])
    for candidate in cands:
        if candidate.is_file():
            for line in candidate.read_text(encoding="utf-8", errors="ignore").splitlines():
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                k = k.strip()
                v = v.strip().strip('"').strip("'")
                if k and v and k not in found:
                    found[k] = v
    return found


def resolve_provider_api_key(
    provider: str,
    project_dir: Path | None = None,
    prefer_settings: bool = False,
    settings_path: Path | None = None,
) -> str | None:
    settings = load_studio_settings(settings_path)
    if provider == "elevenlabs":
        setting_key = settings.get("elevenlabs_api_key", "").strip()
        env_names = ("ELEVENLABS_API_KEY",)
    elif provider == "aistudio":
        setting_key = settings.get("gemini_api_key", "").strip()
        env_names = ("GEMINI_API_KEY", "GOOGLE_API_KEY")
    elif provider in ("huggingface", "pockettts", "hf"):
        setting_key = settings.get("hf_token", "").strip()
        env_names = ("HF_TOKEN", "HUGGING_FACE_HUB_TOKEN")
    else:
        return None

    env_val = next((os.environ.get(n, "").strip() for n in env_names if os.environ.get(n, "").strip()), "")
    dotenv = _read_env_vars(project_dir)
    dotenv_val = next((dotenv.get(n, "").strip() for n in env_names if dotenv.get(n, "").strip()), "")
    hf_cache_tok = ""
    if provider in ("huggingface", "pockettts", "hf"):
        tok_file = Path.home() / ".cache" / "huggingface" / "token"
        if tok_file.is_file():
            hf_cache_tok = tok_file.read_text(encoding="utf-8", errors="ignore").strip()

    order = [setting_key, env_val, dotenv_val, hf_cache_tok] if prefer_settings else [env_val, dotenv_val, hf_cache_tok, setting_key]
    for item in order:
        if item:
            return item
    return None


def pocket_tts_installed() -> bool:
    import importlib.util
    return importlib.util.find_spec("pocket_tts") is not None


def list_cloned_voices(voices_dir: Path | None = None) -> list[dict[str, str]]:
    vdir = voices_dir or default_cloned_voices_dir()
    if not vdir.is_dir():
        return []
    out: list[dict[str, str]] = []
    for p in sorted(vdir.iterdir()):
        if p.is_file() and p.suffix.lower() in (".wav", ".mp3", ".flac", ".ogg", ".m4a", ".safetensors"):
            label = p.stem.replace("-", " ").replace("_", " ").strip().title() or p.stem
            out.append({
                "id": f"cloned:{p.name}",
                "name": label,
                "tone": "Cloned channel voice",
                "category": "cloned",
                "path": str(p),
            })
    return out


def list_pocket_tts_voices(voices_dir: Path | None = None) -> list[dict[str, str]]:
    return list_cloned_voices(voices_dir=voices_dir) + list(POCKET_TTS_VOICES)


def public_settings_summary(settings_path: Path | None = None) -> dict[str, Any]:
    s = load_studio_settings(settings_path)
    el_key = resolve_provider_api_key("elevenlabs", prefer_settings=True, settings_path=settings_path) or ""
    gm_key = resolve_provider_api_key("aistudio", prefer_settings=True, settings_path=settings_path) or ""
    hf_tok = resolve_provider_api_key("huggingface", prefer_settings=True, settings_path=settings_path) or ""
    return {
        "elevenlabs_configured": bool(el_key),
        "elevenlabs_masked": _mask_secret(el_key),
        "elevenlabs_source": "settings" if s.get("elevenlabs_api_key") else ("env" if el_key else "none"),
        "elevenlabs_voice_id": s["elevenlabs_voice_id"],
        "elevenlabs_model_id": s["elevenlabs_model_id"],
        "gemini_configured": bool(gm_key),
        "gemini_masked": _mask_secret(gm_key),
        "gemini_source": "settings" if s.get("gemini_api_key") else ("env" if gm_key else "none"),
        "gemini_tts_voice": s["gemini_tts_voice"],
        "gemini_tts_model": s["gemini_tts_model"],
        "gemini_chat_model": s["gemini_chat_model"],
        "hf_configured": bool(hf_tok),
        "hf_masked": _mask_secret(hf_tok),
        "hf_source": "settings" if s.get("hf_token") else ("cache" if hf_tok else "none"),
        "pocket_tts_installed": pocket_tts_installed(),
        "pocket_tts_voice": s["pocket_tts_voice"],
        "default_tts_provider": s["default_tts_provider"],
    }


def load_api_key(project_dir: Path) -> str | None:
    return resolve_provider_api_key("elevenlabs", project_dir=project_dir, prefer_settings=False)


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


def list_elevenlabs_voices(api_key: str) -> list[dict[str, str]]:
    """Fetch available voices from the user's ElevenLabs account."""
    resp = requests.get(
        "https://api.elevenlabs.io/v1/voices",
        headers={"xi-api-key": api_key},
        timeout=15,
    )
    if resp.status_code != 200:
        raise RuntimeError(f"ElevenLabs voices API error {resp.status_code}: {resp.text[:300]}")
    data = resp.json()
    voices: list[dict[str, str]] = []
    for v in data.get("voices", []):
        vid = str(v.get("voice_id") or "").strip()
        name = str(v.get("name") or vid).strip()
        if not vid:
            continue
        labels = v.get("labels") or {}
        voices.append({
            "id": vid,
            "name": name,
            "category": str(v.get("category") or ""),
            "accent": str(labels.get("accent") or labels.get("description") or ""),
        })
    return voices


def synthesize_elevenlabs_text(
    text: str,
    api_key: str,
    cache_dir: Path,
    voice_id: str = DEFAULT_VOICE_ID,
    model_id: str = DEFAULT_MODEL_ID,
    voice_settings: dict[str, Any] | None = None,
) -> tuple[Path, dict[str, Any], bool]:
    """Synthesize plain text via ElevenLabs `with-timestamps`, returning `(mp3_path, payload, cached)`."""
    vs = voice_settings or {
        "stability": 0.42,
        "similarity_boost": 0.78,
        "style": 0.32,
        "use_speaker_boost": True,
    }
    clean_text = text.strip()
    cache_key = hashlib.sha256(
        json.dumps({"text": clean_text, "voice_id": voice_id, "model_id": model_id, "vs": vs}, sort_keys=True).encode()
    ).hexdigest()[:16]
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
            json={"text": clean_text, "model_id": model_id, "voice_settings": vs},
            timeout=90,
        )
        if resp.status_code != 200:
            raise RuntimeError(f"ElevenLabs API error {resp.status_code}: {resp.text[:400]}")
        payload = resp.json()
        cache_file.write_text(json.dumps(payload), encoding="utf-8")
        cached = False

    audio_bytes = base64.b64decode(payload["audio_base64"])
    raw_mp3 = cache_dir / f"raw_{cache_key}.mp3"
    if not raw_mp3.is_file():
        raw_mp3.write_bytes(audio_bytes)
    return raw_mp3, payload, cached


def decode_aistudio_inline_audio(inline_data: dict[str, Any], out_wav: Path) -> Path:
    """Decode Gemini `inlineData` audio (PCM L16 or encoded container) into a playable WAV."""
    b64_data = inline_data.get("data") or ""
    if not b64_data:
        raise RuntimeError("Google AI Studio response contained empty audio data.")
    mime = str(inline_data.get("mimeType") or inline_data.get("mime_type") or "audio/L16;codec=pcm;rate=24000")
    raw = base64.b64decode(b64_data)
    mime_l = mime.lower()

    out_wav.parent.mkdir(parents=True, exist_ok=True)
    if "l16" in mime_l or "pcm" in mime_l:
        m = re.search(r"rate=(\d+)", mime_l)
        sr = int(m.group(1)) if m else 24000
        with wave.open(str(out_wav), "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(sr)
            wf.writeframes(raw)
        return out_wav
    if "wav" in mime_l:
        out_wav.write_bytes(raw)
        return out_wav

    ext = ".mp3" if "mpeg" in mime_l or "mp3" in mime_l else ".ogg" if "ogg" in mime_l else ".bin"
    tmp_src = out_wav.with_suffix(ext)
    tmp_src.write_bytes(raw)
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-i", str(tmp_src), "-ar", "24000", "-ac", "1", "-c:a", "pcm_s16le", str(out_wav)],
        check=True,
    )
    return out_wav


def synthesize_aistudio_text(
    text: str,
    api_key: str,
    cache_dir: Path,
    voice_name: str = DEFAULT_AISTUDIO_TTS_VOICE,
    model_id: str = DEFAULT_AISTUDIO_TTS_MODEL,
    style_prompt: str = "",
) -> tuple[Path, bool]:
    """Synthesize plain text via Google AI Studio Gemini TTS REST API -> WAV file."""
    clean_text = text.strip()
    prompt_text = f"{style_prompt.strip()}: {clean_text}" if style_prompt.strip() else clean_text
    cache_key = hashlib.sha256(
        json.dumps({"text": prompt_text, "voice": voice_name, "model": model_id}, sort_keys=True).encode()
    ).hexdigest()[:16]
    cache_dir.mkdir(parents=True, exist_ok=True)
    out_wav = cache_dir / f"aistudio_{cache_key}.wav"
    if out_wav.is_file() and out_wav.stat().st_size > 44:
        return out_wav, True

    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_id}:generateContent"
    body = {
        "contents": [{"parts": [{"text": prompt_text}]}],
        "generationConfig": {
            "responseModalities": ["AUDIO"],
            "speechConfig": {
                "voiceConfig": {
                    "prebuiltVoiceConfig": {
                        "voiceName": voice_name or DEFAULT_AISTUDIO_TTS_VOICE,
                    }
                }
            },
        },
    }
    resp = requests.post(
        url,
        headers={"x-goog-api-key": api_key, "Content-Type": "application/json"},
        json=body,
        timeout=90,
    )
    if resp.status_code != 200:
        raise RuntimeError(f"Google AI Studio TTS error {resp.status_code}: {resp.text[:400]}")

    payload = resp.json()
    inline_data = None
    for cand in payload.get("candidates", []):
        for part in (cand.get("content") or {}).get("parts", []):
            inl = part.get("inlineData") or part.get("inline_data")
            if inl and inl.get("data"):
                inline_data = inl
                break
        if inline_data:
            break
    if not inline_data:
        raise RuntimeError("Google AI Studio TTS did not return an audio part.")

    decode_aistudio_inline_audio(inline_data, out_wav)
    return out_wav, False


def synthesize_elevenlabs(project_dir: Path, beats_cfg: dict[str, Any], api_key: str) -> tuple[Path, list[dict[str, Any]], dict[str, Any]]:
    beats = beats_cfg["beats"]
    full_text = " ".join(b["narration"].strip() for b in beats)
    settings = load_studio_settings()
    voice_id = beats_cfg.get("voice_id") or settings["elevenlabs_voice_id"] or DEFAULT_VOICE_ID
    model_id = beats_cfg.get("model_id") or settings["elevenlabs_model_id"] or DEFAULT_MODEL_ID
    voice_settings = beats_cfg.get("voice_settings")

    cache_dir = project_dir / ".cache"
    raw_mp3, payload, cached = synthesize_elevenlabs_text(
        full_text, api_key, cache_dir, voice_id=voice_id, model_id=model_id, voice_settings=voice_settings
    )
    raw_wav = cache_dir / f"{raw_mp3.stem}.wav"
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


def synthesize_aistudio(project_dir: Path, beats_cfg: dict[str, Any], api_key: str) -> tuple[Path, list[dict[str, Any]], dict[str, Any]]:
    beats = beats_cfg["beats"]
    full_text = " ".join(b["narration"].strip() for b in beats)
    settings = load_studio_settings()
    voice_name = beats_cfg.get("aistudio_voice") or settings["gemini_tts_voice"] or DEFAULT_AISTUDIO_TTS_VOICE
    model_id = beats_cfg.get("aistudio_tts_model") or settings["gemini_tts_model"] or DEFAULT_AISTUDIO_TTS_MODEL
    raw_wav_24k, cached = synthesize_aistudio_text(
        full_text, api_key, project_dir / ".cache", voice_name=voice_name, model_id=model_id
    )
    raw_wav, words, cost = import_and_align_audio(project_dir, raw_wav_24k, beats_cfg)
    cost.update({
        "provider": "aistudio+faster-whisper",
        "voice_name": voice_name,
        "model_id": model_id,
        "cached_take": cached,
    })
    return raw_wav, words, cost


def _resolve_pocket_voice_prompt(voice_id: str, ref_audio: str | Path | None = None, voices_dir: Path | None = None) -> tuple[str | Path, bool]:
    """Resolve either an explicit reference audio file / `cloned:<name>` or a built-in Pocket-TTS preset."""
    if ref_audio:
        p = Path(ref_audio).expanduser().resolve()
        if not p.is_file():
            raise ValueError(f"Reference voice audio not found: {p}")
        return p, True
    vid = (voice_id or DEFAULT_POCKET_TTS_VOICE).strip()
    if vid.startswith("cloned:"):
        fname = Path(vid.split(":", 1)[1]).name
        p = (voices_dir or default_cloned_voices_dir()) / fname
        if not p.is_file():
            raise ValueError(f"Saved cloned voice not found: {p}")
        return p, True
    return vid.lower(), False


def get_pocket_tts_model(hf_token: str | None = None):
    """Load and cache Kyutai Pocket-TTS model in memory, upgrading weights if an HF token becomes available."""
    tok = (hf_token or resolve_provider_api_key("huggingface", prefer_settings=True) or "").strip()
    if tok:
        os.environ["HF_TOKEN"] = tok
        os.environ["HUGGING_FACE_HUB_TOKEN"] = tok
    has_tok = bool(tok)
    cached = _POCKET_TTS_MODEL_CACHE.get("model")
    if cached is not None and (_POCKET_TTS_MODEL_CACHE.get("has_hf") == has_tok or getattr(cached, "has_voice_cloning", False)):
        return cached
    try:
        from pocket_tts import TTSModel
    except ImportError as exc:
        raise RuntimeError("pocket-tts is not installed. Install with: pip install pocket-tts") from exc

    model = TTSModel.load_model()
    _POCKET_TTS_MODEL_CACHE["model"] = model
    _POCKET_TTS_MODEL_CACHE["has_hf"] = has_tok
    return model


def synthesize_pocket_tts_text(
    text: str,
    cache_dir: Path,
    voice_id: str = DEFAULT_POCKET_TTS_VOICE,
    ref_audio: str | Path | None = None,
    hf_token: str | None = None,
    voices_dir: Path | None = None,
) -> tuple[Path, bool, bool]:
    """Synthesize realistic local CPU speech via Kyutai Pocket-TTS (with optional zero-shot voice cloning)."""
    cache_dir.mkdir(parents=True, exist_ok=True)
    prompt_target, is_cloned = _resolve_pocket_voice_prompt(voice_id, ref_audio=ref_audio, voices_dir=voices_dir)
    ref_sig = ""
    if is_cloned:
        ref_sig = hashlib.sha256(Path(prompt_target).read_bytes()).hexdigest()[:16]
    key_src = f"pockettts|v1|{prompt_target}|{ref_sig}|{text}"
    key = hashlib.sha256(key_src.encode("utf-8")).hexdigest()[:16]
    out_wav = cache_dir / f"pocket_{key}.wav"
    if out_wav.is_file() and out_wav.stat().st_size > 1000:
        return out_wav, True, is_cloned

    model = get_pocket_tts_model(hf_token=hf_token)
    if is_cloned and not getattr(model, "has_voice_cloning", False):
        raise ValueError(
            "Voice cloning weights require accepting Kyutai Pocket-TTS terms at "
            "https://huggingface.co/kyutai/pocket-tts and adding a free Hugging Face Read token in API Settings "
            "(preset voices like 'george' or 'alba' work without a token)."
        )

    voice_arg = Path(prompt_target) if is_cloned else str(prompt_target)
    voice_state = model.get_state_for_audio_prompt(voice_arg)
    audio_tensor = model.generate_audio(voice_state, text)
    samples = audio_tensor.detach().cpu().numpy().astype(np.float32).reshape(-1)
    src_sr = int(getattr(model, "sample_rate", 24000) or 24000)
    if src_sr != SAMPLE_RATE and len(samples) > 1:
        n_out = max(1, int(round(len(samples) * SAMPLE_RATE / src_sr)))
        samples = np.interp(np.linspace(0.0, len(samples) - 1, n_out), np.arange(len(samples)), samples).astype(np.float32)
    write_wav_mono(out_wav, samples, SAMPLE_RATE)
    return out_wav, False, is_cloned


def synthesize_pocket_tts(
    project_dir: Path,
    beats_cfg: dict[str, Any],
    ref_audio: str | Path | None = None,
    voice_id: str | None = None,
) -> tuple[Path, list[dict[str, Any]], dict[str, Any]]:
    beats = beats_cfg["beats"]
    full_text = " ".join(b["narration"].strip() for b in beats)
    settings = load_studio_settings()
    chosen_voice = voice_id or beats_cfg.get("pocket_tts_voice") or settings["pocket_tts_voice"] or DEFAULT_POCKET_TTS_VOICE
    chosen_ref = ref_audio or beats_cfg.get("ref_audio")
    raw_wav_local, cached, is_cloned = synthesize_pocket_tts_text(
        full_text,
        project_dir / ".cache",
        voice_id=chosen_voice,
        ref_audio=chosen_ref,
    )
    raw_wav, words, cost = import_and_align_audio(project_dir, raw_wav_local, beats_cfg)
    cost.update({
        "provider": "pocket-tts+faster-whisper",
        "voice_id": str(chosen_ref or chosen_voice),
        "cloned": is_cloned,
        "cached_take": cached,
    })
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
    norm = lambda s: "".join(c for c in s.lower() if unicodedata.category(c)[0] in ("L", "N", "M"))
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


def import_and_align_audio(
    project_dir: Path,
    audio_path: Path,
    beats_cfg: dict[str, Any],
    alignment_json: Path | None = None,
    language: str | None = None,
    whisper_model: str | None = None,
) -> tuple[Path, list[dict[str, Any]], dict[str, Any]]:
    """Import a user-supplied or studio-generated MP3/WAV and extract script-reconciled word timestamps."""
    cache_dir = project_dir / ".cache"
    cache_dir.mkdir(parents=True, exist_ok=True)
    raw_wav = cache_dir / f"imported_{audio_path.stem}.wav"
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-i", str(audio_path), "-ar", str(SAMPLE_RATE), "-ac", "1", "-c:a", "pcm_s16le", str(raw_wav)],
        check=True,
    )
    samples, sr = read_wav_mono(raw_wav)
    beats = beats_cfg["beats"]

    sidecar = alignment_json or audio_path.with_suffix(".alignment.json")
    if sidecar.is_file():
        try:
            meta = json.loads(sidecar.read_text(encoding="utf-8"))
            alignment = meta.get("alignment") or meta
            if alignment.get("characters"):
                el_words = chars_to_words(alignment)
                words = reconcile_words_with_script(el_words, beats)
                cost = {
                    "provider": str(meta.get("provider") or "elevenlabs-staged"),
                    "source_file": audio_path.name,
                    "voice_id": meta.get("voice_id", ""),
                    "model_id": meta.get("model_id", ""),
                    "characters_billed": 0,
                    "cached_take": True,
                }
                return raw_wav, words, cost
        except Exception:
            pass

    from faster_whisper import WhisperModel
    import torch

    lang = (language or beats_cfg.get("language") or "").strip() or None
    model_name = (whisper_model or beats_cfg.get("whisper_model") or ("small" if lang and lang != "en" else "base.en")).strip()
    device = "cuda" if torch.cuda.is_available() else "cpu"
    compute_type = "float16" if device == "cuda" else "int8"
    model = WhisperModel(model_name, device=device, compute_type=compute_type)
    # Keep prompt tiny (domain words only) so Whisper does not hallucinate/compress early pauses
    transcribe_kwargs: dict[str, Any] = {"word_timestamps": True}
    if lang:
        transcribe_kwargs["language"] = lang
    elif model_name.endswith(".en"):
        transcribe_kwargs["initial_prompt"] = "2 AM, amygdala"
    segs, _ = model.transcribe(str(raw_wav), **transcribe_kwargs)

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
    parser = argparse.ArgumentParser(description="Generate timestamp-aligned voiceover (ElevenLabs / Google AI Studio) + words.json.")
    parser.add_argument("project_dir", help="Project directory containing beats.json")
    parser.add_argument("--input-audio", help="Path to user-supplied or staged voiceover MP3/WAV (reuses sidecar .alignment.json if present)")
    parser.add_argument("--alignment-json", help="Optional ElevenLabs alignment JSON sidecar matching --input-audio")
    parser.add_argument("--language", help="Optional Whisper language code (e.g. 'bn', 'en') for --input-audio alignment")
    parser.add_argument("--whisper-model", help="Optional faster-whisper model name (default: base.en for English, small for non-English)")
    parser.add_argument("--tts-provider", choices=["elevenlabs", "aistudio", "pockettts"], default="elevenlabs", help="TTS provider when synthesizing from beats.json")
    parser.add_argument("--voice", help="Optional voice ID or 'cloned:<file>' override")
    parser.add_argument("--ref-audio", help="Optional 5-30s reference audio file for local Pocket-TTS voice cloning")
    parser.add_argument("--fallback-tts", action="store_true", help="Allow free local TTS fallback when API key is absent")
    parser.add_argument("--force-fallback", action="store_true", help="Force local fallback TTS even if API key is set")
    parser.add_argument("--max-pause-ms", type=int, default=240, help="Trim silent pauses longer than this (ms)")
    parser.add_argument("--no-trim", action="store_true", help="Keep original pauses without collapsing gaps")
    args = parser.parse_args()

    project_dir = Path(args.project_dir).resolve()
    beats_path = project_dir / "beats.json"
    if not beats_path.is_file():
        raise SystemExit(f"Missing beats.json in {project_dir}")

    beats_cfg = json.loads(beats_path.read_text(encoding="utf-8"))
    el_key = resolve_provider_api_key("elevenlabs", project_dir=project_dir, prefer_settings=False)
    ai_key = resolve_provider_api_key("aistudio", project_dir=project_dir, prefer_settings=False)

    if args.input_audio:
        audio_file = Path(args.input_audio)
        if not audio_file.is_absolute():
            audio_file = (project_dir / audio_file).resolve()
        if not audio_file.is_file():
            raise SystemExit(f"Input audio file not found: {audio_file}")
        align_path = Path(args.alignment_json).resolve() if args.alignment_json else None
        raw_wav, words, cost = import_and_align_audio(
            project_dir,
            audio_file,
            beats_cfg,
            alignment_json=align_path,
            language=args.language,
            whisper_model=args.whisper_model,
        )
    elif args.force_fallback:
        print("[voice_sync] Using free local fallback voice for draft timing.")
        raw_wav, words, cost = synthesize_local_fallback(project_dir, beats_cfg)
    elif args.tts_provider == "pockettts":
        raw_wav, words, cost = synthesize_pocket_tts(
            project_dir, beats_cfg, ref_audio=args.ref_audio, voice_id=args.voice
        )
    elif args.tts_provider == "aistudio" and ai_key:
        raw_wav, words, cost = synthesize_aistudio(project_dir, beats_cfg, ai_key)
    elif args.tts_provider == "elevenlabs" and el_key:
        raw_wav, words, cost = synthesize_elevenlabs(project_dir, beats_cfg, el_key)
    elif args.fallback_tts:
        print("[voice_sync] Using free local fallback voice for draft timing.")
        raw_wav, words, cost = synthesize_local_fallback(project_dir, beats_cfg)
    else:
        key_name = "GEMINI_API_KEY" if args.tts_provider == "aistudio" else "ELEVENLABS_API_KEY"
        raise SystemExit(
            f"{key_name} is not set. Configure it in Web Studio Settings or env, pass --input-audio <file>, "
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
