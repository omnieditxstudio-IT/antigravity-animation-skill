#!/usr/bin/env python3
"""
Timeline builder + strict Anti-Robotic & Multi-Style Audit Gate.
Reads beats.json + words.json, anchors every beat 2 frames before its opening word,
and rejects flat/single-style/static plans before rendering begins.
"""

import argparse
import json
import sys
import unicodedata
import wave
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
import history_db  # noqa: E402
import script_comprehension  # noqa: E402

VALID_STYLES = {
    "character-acting",
    "editorial-motion",
    "sketch-notebook",
    "collage-25d",
    "spatial-3d",
    "documentary-map",
}

FORMAT_DIMS = {
    "9:16": (1080, 1920),
    "16:9": (1920, 1080),
    "4:5": (1080, 1350),
    "1:1": (1080, 1080),
}


def wav_duration(path: Path) -> float:
    with wave.open(str(path), "rb") as wf:
        return wf.getnframes() / float(wf.getframerate())


def build_timeline(beats_cfg: dict[str, Any], words: list[dict[str, Any]], audio_dur: float) -> dict[str, Any]:
    fps = int(beats_cfg.get("fps", 30))
    ratio = beats_cfg.get("aspect_ratio", "9:16")
    width, height = FORMAT_DIMS.get(ratio, (1080, 1920))
    total_frames = max(1, round(audio_dur * fps))

    # Group words by beat_id
    by_beat: dict[str, list[dict[str, Any]]] = {}
    for w in words:
        by_beat.setdefault(w.get("beat_id", ""), []).append(w)

    beats_in = beats_cfg["beats"]
    built_beats: list[dict[str, Any]] = []

    for i, b in enumerate(beats_in):
        bid = b["id"]
        b_words = by_beat.get(bid, [])
        if i == 0:
            start_frame = 0
        elif b_words:
            # Anchor cut 2 frames BEFORE the first spoken word of the beat!
            start_frame = max(0, round(b_words[0]["start"] * fps) - 2)
        else:
            prev_end = built_beats[-1]["end_frame"] if built_beats else 0
            start_frame = prev_end

        if built_beats:
            if start_frame <= built_beats[-1]["start_frame"]:
                start_frame = built_beats[-1]["start_frame"] + max(6, round(fps * 0.4))
            built_beats[-1]["end_frame"] = start_frame
            built_beats[-1]["end_sec"] = round(start_frame / fps, 4)

        entry = dict(b)
        entry["start_frame"] = start_frame
        entry["start_sec"] = round(start_frame / fps, 4)
        entry["end_frame"] = total_frames
        entry["end_sec"] = round(total_frames / fps, 4)

        # Smartness #6: Snap sub_events to real spoken emphasis words or natural pause boundaries
        if b_words and entry.get("sub_events"):
            emp = str(entry.get("emphasis_word") or "").strip()
            emp_match = find_word_in_beat(b_words, emp) if emp else None
            pause_times = [
                round(b_words[k]["start"] - entry["start_sec"], 2)
                for k in range(1, len(b_words))
                if (b_words[k]["start"] - b_words[k - 1]["end"]) >= 0.24
            ]
            aligned_subs = []
            for s_idx, sev in enumerate(entry["sub_events"]):
                new_ev = dict(sev)
                if s_idx == 1 and emp_match:
                    new_ev["at_sec"] = round(max(0.15, float(emp_match["start"]) - entry["start_sec"]), 2)
                elif s_idx > 0 and pause_times:
                    cand = pause_times.pop(0)
                    if cand > 0.25:
                        new_ev["at_sec"] = cand
                aligned_subs.append(new_ev)
            entry["sub_events"] = aligned_subs

        built_beats.append(entry)

    if built_beats:
        built_beats[-1]["end_frame"] = total_frames
        built_beats[-1]["end_sec"] = round(total_frames / fps, 4)

    # Build unified SFX event schedule anchored to beats + sub_events + words
    sfx_events: list[dict[str, Any]] = []
    for i, b in enumerate(built_beats):
        trans = b.get("transition") or {}
        if i > 0 and trans.get("kind", "cut") != "cut":
            sfx_kind = trans.get("sfx") or default_transition_sfx(trans.get("kind", "whip_pan"))
            sfx_events.append({
                "time": max(0.0, b["start_sec"] - 0.04),
                "kind": sfx_kind,
                "gain": trans.get("sfx_gain", 0.52),
                "source": f"{b['id']}:transition",
            })
        for ev in b.get("sfx_cues", []):
            t_sec = b["start_sec"] + float(ev.get("offset_sec", 0.0))
            if ev.get("at_word"):
                match = find_word_in_beat(by_beat.get(b["id"], []), ev["at_word"])
                if match:
                    t_sec = float(match["end"]) + float(ev.get("after_word_sec", 0.04))
            sfx_events.append({
                "time": max(0.0, t_sec),
                "kind": ev.get("kind", "pop"),
                "gain": float(ev.get("gain", 0.45)),
                "source": f"{b['id']}:cue",
            })

    return {
        "title": beats_cfg.get("title", "Untitled Explainer"),
        "slug": beats_cfg.get("slug", "explainer"),
        "output_name": beats_cfg.get("output_name", beats_cfg.get("slug", "explainer")),
        "output_format": beats_cfg.get("output_format", "mp4"),
        "template_id": beats_cfg.get("template_id", "custom"),
        "palette_id": beats_cfg.get("palette_id", "custom"),
        "stage_world": beats_cfg.get("stage_world", "custom"),
        "aspect_ratio": ratio,
        "width": width,
        "height": height,
        "fps": fps,
        "duration_sec": round(audio_dur, 4),
        "total_frames": total_frames,
        "captions": beats_cfg.get("captions", True),
        "caption_max_words": beats_cfg.get("caption_max_words", 3),
        "palette": beats_cfg.get("palette", {}),
        "assets": beats_cfg.get("assets", {}),
        "beats": built_beats,
        "sfx_events": sfx_events,
    }


def default_transition_sfx(trans_kind: str) -> str:
    return {
        "whip_pan": "whoosh",
        "paper_tear": "paper",
        "zoom_through": "whoosh",
        "inverse_zoom": "whoosh",
        "cut_the_curve": "whoosh",
        "card_wipe": "paper",
        "flash_cut": "thud",
        "iris_wipe": "pop",
        "shutter_split": "click",
    }.get(trans_kind, "whoosh")


def _norm_token(s: str) -> str:
    return "".join(c for c in s.lower() if unicodedata.category(c)[0] in ("L", "N", "M"))


def find_word_in_beat(words: list[dict[str, Any]], query: str) -> dict[str, Any] | None:
    q = _norm_token(query)
    if not q:
        return None
    for w in words:
        if _norm_token(w.get("word", "")) == q:
            return w
    return None


def audit_timeline(timeline: dict[str, Any]) -> list[str]:
    """Return a list of anti-robotic or single-style violations. Empty list = PASS."""
    errors: list[str] = []
    beats = timeline.get("beats", [])
    if not beats:
        return ["No beats defined."]

    total_sec = timeline.get("duration_sec", 0)
    styles = [b.get("style") for b in beats]

    for b in beats:
        bid = b.get("id", "?")
        st = b.get("style")
        if st not in VALID_STYLES:
            errors.append(f"{bid}: unknown style '{st}'. Must be one of {sorted(VALID_STYLES)}.")
        if not str(b.get("comprehension_goal", "")).strip():
            errors.append(f"{bid}: missing comprehension_goal (visuals must clarify meaning, not decorate).")
        if not str(b.get("visual_metaphor", "")).strip():
            errors.append(f"{bid}: missing visual_metaphor (explain what the viewer sees happening).")

        dur = b["end_sec"] - b["start_sec"]
        sub_events = b.get("sub_events", [])
        if dur > 2.4 and len(sub_events) < 1:
            errors.append(f"{bid}: beat lasts {dur:.2f}s (>2.4s) with no sub_events — risks static slide feel.")

        map_cfg = b.get("map")
        if isinstance(map_cfg, dict):
            if map_cfg.get("robotic") is True or str(map_cfg.get("cameraMode", "")).lower() == "static":
                errors.append(f"{bid}: documentary-map cannot use static/robotic cameraMode; use fly-to cameraKeyframes.")
            for pt in map_cfg.get("points") or []:
                lat, lon = pt.get("lat"), pt.get("lon")
                if not isinstance(lat, (int, float)) or not isinstance(lon, (int, float)) or not (-90 <= lat <= 90 and -180 <= lon <= 180):
                    errors.append(f"{bid}: map point '{pt.get('name', '?')}' has invalid lat/lon ({lat}, {lon}).")

    # Multi-style diversity check: never repeat same style across the full video!
    distinct = set(s for s in styles if s in VALID_STYLES)
    if len(beats) >= 4 and total_sec >= 12.0 and len(distinct) < 3:
        errors.append(
            f"Style variety too low: used only {len(distinct)} style(s) {sorted(distinct)}. "
            "Multi-style videos >=12s must blend at least 3 distinct visual styles."
        )

    for i in range(1, len(beats)):
        prev_b, cur_b = beats[i - 1], beats[i]
        if cur_b.get("style") == prev_b.get("style") and not cur_b.get("allow_same_style_reason"):
            errors.append(
                f"{cur_b['id']} repeats style '{cur_b['style']}' immediately after {prev_b['id']}. "
                "Switch visual styles across adjacent beats or set explicit allow_same_style_reason + shot-size jump."
            )
        prev_cam = (prev_b.get("shot_size"), (prev_b.get("camera") or {}).get("move"))
        cur_cam = (cur_b.get("shot_size"), (cur_b.get("camera") or {}).get("move"))
        if prev_cam == cur_cam and prev_cam != (None, None):
            errors.append(
                f"{cur_b['id']} repeats both shot_size and camera.move {cur_cam} from {prev_b['id']}."
            )

    # Anti-robotic character blocking check: when explicit character_side is declared on consecutive
    # character-acting beats, require varying either stage side or shot framing.
    char_beats = [b for b in beats if b.get("style") == "character-acting" and b.get("character_side")]
    for i in range(1, len(char_beats)):
        prev_c, cur_c = char_beats[i - 1], char_beats[i]
        if (prev_c.get("character_side"), prev_c.get("shot_size")) == (cur_c.get("character_side"), cur_c.get("shot_size")):
            errors.append(
                f"{cur_c['id']} repeats character_side '{cur_c.get('character_side')}' and shot_size "
                f"'{cur_c.get('shot_size')}' from {prev_c['id']}. Vary character side or shot scale."
            )

    # Hook urgency rule
    b0 = beats[0]
    b0_dur = b0["end_sec"] - b0["start_sec"]
    if b0_dur > 3.5:
        errors.append(f"Hook beat {b0['id']} is {b0_dur:.2f}s (>3.5s). Tighten opening hook for scroll-stopping retention.")

    return errors


def main() -> None:
    parser = argparse.ArgumentParser(description="Build timeline.json and run anti-robotic multi-style audit.")
    parser.add_argument("project_dir", help="Project directory")
    parser.add_argument("--force", action="store_true", help="Write timeline even if audit flags warnings/errors")
    parser.add_argument("--strict-variety", action="store_true", help="Fail if plan repeats previous video template/opener/palette")
    parser.add_argument("--auto-replan", action="store_true", help="Analyze cached visual plans and automatically replan repeated choices")
    parser.add_argument("--no-history", action="store_true", help="Skip checking the local history DB cooldown")
    parser.add_argument("--db", help="Optional custom SQLite history DB path")
    args = parser.parse_args()

    project_dir = Path(args.project_dir).resolve()
    beats_cfg = json.loads((project_dir / "beats.json").read_text(encoding="utf-8"))
    words_path = project_dir / "words.json"
    words = json.loads(words_path.read_text(encoding="utf-8")) if words_path.is_file() else []
    voice_path = project_dir / "voice.wav"
    audio_dur = wav_duration(voice_path) if voice_path.is_file() else float(beats_cfg.get("fallback_duration_sec", 18.0))

    timeline = build_timeline(beats_cfg, words, audio_dur)
    errors = audit_timeline(timeline)
    db_path = Path(args.db).resolve() if args.db else None
    analysis = None if args.no_history else history_db.analyze_visual_plans(timeline, db_path=db_path)
    replanned = False
    if args.auto_replan and analysis and analysis["replan_actions"]:
        beats_cfg, _ = history_db.replan_beats_config(beats_cfg, db_path=db_path)
        (project_dir / "beats.json").write_text(json.dumps(beats_cfg, indent=2), encoding="utf-8")
        timeline = build_timeline(beats_cfg, words, audio_dur)
        errors = audit_timeline(timeline)
        analysis = history_db.analyze_visual_plans(timeline, db_path=db_path)
        replanned = True

    variety_warnings = analysis["replan_actions"] if analysis else []
    if args.strict_variety:
        errors.extend(variety_warnings)

    out_dir = project_dir / "out"
    out_dir.mkdir(exist_ok=True)
    comp_check = script_comprehension.score_plan_comprehension(timeline)
    report = {
        "passed": len(errors) == 0,
        "styles_used": sorted({b.get("style") for b in timeline["beats"]}),
        "beat_count": len(timeline["beats"]),
        "duration_sec": timeline["duration_sec"],
        "old_plans_analyzed": analysis["history_analyzed"] if analysis else 0,
        "novelty_score": analysis["novelty_score"] if analysis else 100,
        "comprehension_score": comp_check["comprehension_score"],
        "comprehension_issues": comp_check["issues"],
        "replanned": replanned,
        "errors": errors,
        "variety_warnings": variety_warnings,
        "replan_suggestions": variety_warnings,
    }
    (out_dir / "audit_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")

    if analysis and analysis["history_analyzed"]:
        tag = "[auto_replan]" if replanned else "[plan_analysis]"
        print(f"{tag} Analyzed {analysis['history_analyzed']} old plan(s) -> novelty={analysis['novelty_score']}/100")

    if variety_warnings:
        print("[variety_cooldown] Notes vs recent cached videos:")
        for w in variety_warnings:
            print(f"  * {w}")

    if errors and not args.force:
        print("[audit] FAILED anti-robotic / multi-style check:")
        for e in errors:
            print(f"  - {e}")
        sys.exit(1)

    (project_dir / "timeline.json").write_text(json.dumps(timeline, indent=2), encoding="utf-8")
    print(f"[plan_and_audit] PASSED ({len(timeline['beats'])} beats, styles={report['styles_used']}, {timeline['duration_sec']:.2f}s)")


if __name__ == "__main__":
    main()
