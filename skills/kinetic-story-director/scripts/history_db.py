#!/usr/bin/env python3
"""
SQLite History & Visual Plan Analyzer for Kinetic Story Director.
Caches full visual plans (worlds, palettes, styles, shot sizes, transitions,
camera moves, and visual motifs), analyzes prior plans before new planning,
and scores/replans drafts so consecutive videos feel genuinely unique.
"""

import argparse
import contextlib
import json
import os
import re
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

SKILL_ROOT = Path(__file__).resolve().parent.parent
CATALOG_PATH = SKILL_ROOT / "templates" / "catalog.json"

ALL_WORLDS = [
    "studio-clean",
    "outdoor-city",
    "dusk-room",
    "storybook-twilight",
    "cinema-archive",
    "evidence-wall",
    "product-stage",
    "cosmos-lab",
    "map-theater",
]
ALL_SHOT_SIZES = ["medium", "macro_insert", "close_up", "wide"]
ALL_TRANSITIONS = ["paper_tear", "shutter_split", "zoom_through", "whip_pan", "iris_wipe", "flash_cut"]
MOTIF_STOPWORDS = {
    "with", "from", "into", "that", "this", "while", "your", "their", "across",
    "showing", "shows", "animated", "clean", "bright", "dark", "crisp", "style",
    "character", "behind", "beside", "around", "against", "onto", "then", "over",
}


def default_db_path() -> Path:
    env_path = os.environ.get("KINETIC_HISTORY_DB", "").strip()
    if env_path:
        return Path(env_path).expanduser().resolve()
    return (Path.home() / ".kinetic-studio" / "history.db").resolve()


def load_catalog() -> dict[str, Any]:
    return json.loads(CATALOG_PATH.read_text(encoding="utf-8"))


@contextlib.contextmanager
def open_db(db_path: Path | None = None) -> Iterator[sqlite3.Connection]:
    path = db_path or default_db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path))
    conn.row_factory = sqlite3.Row
    try:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS video_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                slug TEXT NOT NULL,
                title TEXT NOT NULL,
                aspect_ratio TEXT NOT NULL,
                template_id TEXT,
                palette_id TEXT,
                opener_style TEXT,
                styles_json TEXT NOT NULL,
                transitions_json TEXT NOT NULL,
                cameras_json TEXT NOT NULL,
                visual_plan_json TEXT,
                duration_sec REAL,
                qa_passed INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL
            )
            """
        )
        cols = {r["name"] for r in conn.execute("PRAGMA table_info(video_history)").fetchall()}
        if "visual_plan_json" not in cols:
            conn.execute("ALTER TABLE video_history ADD COLUMN visual_plan_json TEXT")
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS build_timings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                agent_id TEXT NOT NULL,
                ratio TEXT NOT NULL,
                video_format TEXT NOT NULL,
                voice_mode TEXT NOT NULL,
                audio_sec REAL NOT NULL,
                total_frames INTEGER NOT NULL,
                stage_secs_json TEXT NOT NULL,
                render_sec_per_frame REAL,
                total_sec REAL NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        conn.commit()
        yield conn
    finally:
        conn.close()


def _extract_motifs(beats: list[dict[str, Any]], assets: dict[str, Any]) -> list[str]:
    counts: dict[str, int] = {}
    for b in beats:
        text = f"{b.get('visual_metaphor', '')} {b.get('comprehension_goal', '')}".lower()
        for tok in re.findall(r"[a-z]{4,}", text):
            if tok in MOTIF_STOPWORDS:
                continue
            counts[tok] = counts.get(tok, 0) + 1
    for k in assets.keys():
        tok = re.sub(r"[^a-z]", "", k.lower())
        if len(tok) >= 4:
            counts[tok] = counts.get(tok, 0) + 2
    ranked = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))
    return [k for k, _ in ranked[:12]]


def _infer_polarity(data: dict[str, Any], stage_worlds: list[str]) -> str:
    pal_id = str(data.get("palette_id") or "").lower()
    if "daylight" in pal_id or "emerald" in pal_id or any(w in ("studio-clean", "outdoor-city") for w in stage_worlds):
        return "light"
    if any(
        w in ("dusk-room", "storybook-twilight", "cinema-archive", "evidence-wall", "product-stage", "cosmos-lab", "map-theater")
        for w in stage_worlds
    ) or any(k in pal_id for k in ("midnight", "obsidian", "cinema", "newsroom", "cosmos", "copper", "atlas")):
        return "dark"
    bg_dark = str((data.get("palette") or {}).get("bgDark", "")).lower()
    return "dark" if bg_dark.startswith("#0") or bg_dark.startswith("#1") else "light"


def _extract_visual_plan(data: dict[str, Any]) -> dict[str, Any]:
    beats = data.get("beats", [])
    root_world = data.get("stage_world")
    stage_worlds = [
        b.get("stage_world") or root_world or "dusk-room"
        for b in beats
        if b.get("style") == "character-acting" or b.get("stage_world")
    ]
    if not stage_worlds and root_world:
        stage_worlds = [root_world]
    shot_sizes = [b.get("shot_size") for b in beats if b.get("shot_size")]
    metaphors = [str(b.get("visual_metaphor", "")).strip() for b in beats if b.get("visual_metaphor")]
    motifs = _extract_motifs(beats, data.get("assets") or {})
    return {
        "stage_worlds": stage_worlds,
        "shot_sizes": shot_sizes,
        "polarity": _infer_polarity(data, stage_worlds),
        "motifs": motifs,
        "metaphors": metaphors[:12],
    }


def _extract_video_signature(project_dir: Path, template_id: str | None = None, palette_id: str | None = None) -> dict[str, Any]:
    tl_path = project_dir / "timeline.json"
    beats_path = project_dir / "beats.json"
    data = json.loads((tl_path if tl_path.is_file() else beats_path).read_text(encoding="utf-8"))
    beats = data.get("beats", [])
    qa_path = project_dir / "out" / "render_qa.json"
    qa_passed = True
    if qa_path.is_file():
        qa_passed = bool(json.loads(qa_path.read_text(encoding="utf-8")).get("passed", True))

    styles = [b.get("style") for b in beats if b.get("style")]
    transitions = [
        (b.get("transition") or {}).get("kind", "cut")
        for b in beats[1:]
        if (b.get("transition") or {}).get("kind", "cut") != "cut"
    ]
    cameras = [(b.get("camera") or {}).get("move") for b in beats if (b.get("camera") or {}).get("move")]
    visual_plan = _extract_visual_plan(data)

    return {
        "slug": data.get("slug", project_dir.name),
        "title": data.get("title", project_dir.name),
        "aspect_ratio": data.get("aspect_ratio", "9:16"),
        "template_id": template_id or data.get("template_id") or "custom",
        "palette_id": palette_id or data.get("palette_id") or "custom",
        "opener_style": styles[0] if styles else None,
        "styles": styles,
        "transitions": transitions,
        "cameras": cameras,
        "visual_plan": visual_plan,
        "duration_sec": float(data.get("duration_sec", 0.0)),
        "qa_passed": qa_passed,
    }


def record_video(
    project_dir: Path,
    db_path: Path | None = None,
    template_id: str | None = None,
    palette_id: str | None = None,
) -> dict[str, Any]:
    sig = _extract_video_signature(project_dir, template_id=template_id, palette_id=palette_id)
    now = datetime.now(timezone.utc).isoformat()
    with open_db(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO video_history (
                slug, title, aspect_ratio, template_id, palette_id, opener_style,
                styles_json, transitions_json, cameras_json, visual_plan_json,
                duration_sec, qa_passed, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                sig["slug"],
                sig["title"],
                sig["aspect_ratio"],
                sig["template_id"],
                sig["palette_id"],
                sig["opener_style"],
                json.dumps(sig["styles"]),
                json.dumps(sig["transitions"]),
                json.dumps(sig["cameras"]),
                json.dumps(sig["visual_plan"]),
                sig["duration_sec"],
                1 if sig["qa_passed"] else 0,
                now,
            ),
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS build_timings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                agent_id TEXT NOT NULL,
                ratio TEXT NOT NULL,
                video_format TEXT NOT NULL,
                voice_mode TEXT NOT NULL,
                audio_sec REAL NOT NULL,
                total_frames INTEGER NOT NULL,
                stage_secs_json TEXT NOT NULL,
                render_sec_per_frame REAL,
                total_sec REAL NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        conn.commit()
        sig["id"] = cur.lastrowid
        sig["created_at"] = now
    return sig


def get_recent_history(limit: int = 5, db_path: Path | None = None) -> list[dict[str, Any]]:
    with open_db(db_path) as conn:
        rows = conn.execute(
            "SELECT * FROM video_history ORDER BY id DESC LIMIT ?",
            (limit,),
        ).fetchall()
    out: list[dict[str, Any]] = []
    for r in rows:
        vp = json.loads(r["visual_plan_json"]) if r["visual_plan_json"] else {}
        out.append({
            "id": r["id"],
            "slug": r["slug"],
            "title": r["title"],
            "aspect_ratio": r["aspect_ratio"],
            "template_id": r["template_id"],
            "palette_id": r["palette_id"],
            "opener_style": r["opener_style"],
            "styles": json.loads(r["styles_json"]),
            "transitions": json.loads(r["transitions_json"]),
            "cameras": json.loads(r["cameras_json"]),
            "visual_plan": vp,
            "duration_sec": r["duration_sec"],
            "qa_passed": bool(r["qa_passed"]),
            "created_at": r["created_at"],
        })
    return out


def suggest_variety(cooldown_window: int = 2, db_path: Path | None = None) -> dict[str, Any]:
    """
    Recommend a fresh template, palette, stage world, opener style, and transition order
    by temporarily skipping entries used in the last `cooldown_window` videos.
    """
    catalog = load_catalog()
    templates = catalog["templates"]
    palettes = catalog["palettes"]
    recent = get_recent_history(limit=max(1, cooldown_window), db_path=db_path)

    recent_templates = [r["template_id"] for r in recent if r.get("template_id")]
    recent_openers = [r["opener_style"] for r in recent if r.get("opener_style")]
    recent_palettes = [r["palette_id"] for r in recent if r.get("palette_id")]
    recent_first_trans = [r["transitions"][0] for r in recent if r.get("transitions")]
    recent_worlds = [w for r in recent for w in (r.get("visual_plan") or {}).get("stage_worlds", [])]
    recent_polarities = [(r.get("visual_plan") or {}).get("polarity") for r in recent if (r.get("visual_plan") or {}).get("polarity")]

    scored_templates: list[tuple[int, str]] = []
    for tid, tcfg in templates.items():
        penalty = 0
        if tid in recent_templates:
            penalty += 100 if recent_templates[0] == tid else 55
        if tcfg["opener_style"] in recent_openers:
            penalty += 80 if recent_openers[0] == tcfg["opener_style"] else 40
        if tcfg["default_palette"] in recent_palettes:
            penalty += 25
        if tcfg.get("stage_world") and tcfg["stage_world"] in recent_worlds[:2]:
            penalty += 35
        scored_templates.append((penalty, tid))

    scored_templates.sort(key=lambda x: x[0])
    chosen_tid = scored_templates[0][1]
    chosen_tpl = templates[chosen_tid]

    fresh_palettes = [pid for pid in palettes if pid not in recent_palettes]
    chosen_palette_id = fresh_palettes[0] if fresh_palettes else (
        chosen_tpl["default_palette"] if chosen_tpl["default_palette"] != (recent_palettes[0] if recent_palettes else None)
        else next(iter(palettes))
    )

    fresh_worlds = [w for w in ALL_WORLDS if w not in recent_worlds]
    chosen_world = fresh_worlds[0] if fresh_worlds else (
        chosen_tpl.get("stage_world") if chosen_tpl.get("stage_world") != (recent_worlds[0] if recent_worlds else None)
        else ALL_WORLDS[0]
    )

    fresh_transitions = [t for t in ALL_TRANSITIONS if t not in recent_first_trans]
    cooled_transitions = [t for t in ALL_TRANSITIONS if t in recent_first_trans]
    recommended_polarity = "light" if (recent_polarities and recent_polarities[0] == "dark") else "dark"

    return {
        "recommended_template": chosen_tid,
        "template_name": chosen_tpl["name"],
        "recommended_palette": chosen_palette_id,
        "recommended_stage_world": chosen_world,
        "recommended_polarity": recommended_polarity,
        "recommended_opener_style": chosen_tpl["opener_style"],
        "recommended_character_look": chosen_tpl["character_look"],
        "recommended_style_arc": chosen_tpl["style_arc"],
        "priority_transitions": fresh_transitions + cooled_transitions,
        "cooldown_window": cooldown_window,
        "temporarily_skipped": {
            "templates": recent_templates,
            "openers": recent_openers,
            "palettes": recent_palettes,
            "stage_worlds": list(dict.fromkeys(recent_worlds)),
            "lead_transitions": recent_first_trans,
        },
        "recent_count": len(recent),
    }


def analyze_visual_plans(
    candidate_data: dict[str, Any] | None = None,
    cooldown_window: int = 2,
    db_path: Path | None = None,
) -> dict[str, Any]:
    """
    Analyze cached old visual plans first, score any candidate plan's visual novelty (0-100),
    and output concrete replan upgrades so consecutive videos never feel cloned.
    """
    recent = get_recent_history(limit=max(1, cooldown_window), db_path=db_path)
    suggestion = suggest_variety(cooldown_window=cooldown_window, db_path=db_path)

    old_summaries = []
    avoid_motifs: list[str] = []
    recent_opening_shots: list[str] = []
    for r in recent:
        vp = r.get("visual_plan") or {}
        motifs = vp.get("motifs", [])
        shots = vp.get("shot_sizes", [])
        if shots:
            recent_opening_shots.append(shots[0])
        avoid_motifs.extend(motifs[:6])
        old_summaries.append({
            "slug": r["slug"],
            "template_id": r["template_id"],
            "palette_id": r["palette_id"],
            "opener_style": r["opener_style"],
            "stage_worlds": vp.get("stage_worlds", []),
            "polarity": vp.get("polarity"),
            "opening_shot": shots[0] if shots else None,
            "top_motifs": motifs[:6],
        })

    avoid_motifs = list(dict.fromkeys(avoid_motifs))
    fresh_opening_shots = [s for s in ALL_SHOT_SIZES if s not in recent_opening_shots] or ALL_SHOT_SIZES

    result: dict[str, Any] = {
        "history_analyzed": len(recent),
        "old_plans": old_summaries,
        "avoid_from_recent": {
            **suggestion["temporarily_skipped"],
            "opening_shots": recent_opening_shots,
            "motifs": avoid_motifs[:10],
        },
        "replan_blueprint": {
            "template_id": suggestion["recommended_template"],
            "palette_id": suggestion["recommended_palette"],
            "stage_world": suggestion["recommended_stage_world"],
            "polarity": suggestion["recommended_polarity"],
            "opening_style": suggestion["recommended_opener_style"],
            "opening_shot": fresh_opening_shots[0],
            "style_arc": suggestion["recommended_style_arc"],
            "transitions": suggestion["priority_transitions"],
        },
        "novelty_score": 100,
        "replan_actions": [],
    }

    if not candidate_data or not recent:
        return result

    # Score candidate visual plan against most recent cached plan(s)
    cand_vp = _extract_visual_plan(candidate_data)
    cand_beats = candidate_data.get("beats", [])
    cand_opener = cand_beats[0].get("style") if cand_beats else None
    cand_shot0 = cand_beats[0].get("shot_size") if cand_beats else None
    cand_tpl = candidate_data.get("template_id")
    cand_pal = candidate_data.get("palette_id")
    cand_trans = [
        (b.get("transition") or {}).get("kind", "cut")
        for b in cand_beats[1:]
        if (b.get("transition") or {}).get("kind", "cut") != "cut"
    ]

    last = recent[0]
    last_vp = last.get("visual_plan") or {}
    deductions = 0
    actions: list[str] = []

    if cand_opener and cand_opener == last.get("opener_style"):
        deductions += 22
        actions.append(
            f"Opener style '{cand_opener}' repeats '{last['slug']}'. Replan B1 to '{suggestion['recommended_opener_style']}'."
        )
    if cand_tpl and cand_tpl != "custom" and cand_tpl == last.get("template_id"):
        deductions += 20
        actions.append(
            f"Template '{cand_tpl}' matches '{last['slug']}'. Switch to '{suggestion['recommended_template']}'."
        )
    if cand_pal and cand_pal != "custom" and cand_pal == last.get("palette_id"):
        deductions += 15
        actions.append(
            f"Palette '{cand_pal}' matches '{last['slug']}'. Switch to '{suggestion['recommended_palette']}'."
        )
    last_worlds = last_vp.get("stage_worlds", [])
    if cand_vp["stage_worlds"] and last_worlds and cand_vp["stage_worlds"][0] == last_worlds[0]:
        deductions += 18
        actions.append(
            f"Opening stage world '{cand_vp['stage_worlds'][0]}' repeats '{last['slug']}'. Switch to '{suggestion['recommended_stage_world']}'."
        )
    if cand_shot0 and recent_opening_shots and cand_shot0 == recent_opening_shots[0]:
        deductions += 10
        actions.append(
            f"Opening shot '{cand_shot0}' repeats '{last['slug']}'. Start with '{fresh_opening_shots[0]}'."
        )
    if cand_trans and last.get("transitions") and cand_trans[:2] == last["transitions"][:2]:
        deductions += 10
        actions.append(
            f"Opening transitions {cand_trans[:2]} clone '{last['slug']}'. Use {suggestion['priority_transitions'][:2]}."
        )

    overlap_motifs = sorted(set(cand_vp["motifs"]) & set(last_vp.get("motifs", [])))
    if len(overlap_motifs) >= 2:
        deductions += min(15, len(overlap_motifs) * 4)
        actions.append(
            f"Visual metaphors overlap recent motifs {overlap_motifs[:5]} from '{last['slug']}'. Replace with fresh props/metaphors."
        )

    result["novelty_score"] = max(0, 100 - deductions)
    result["replan_actions"] = actions
    return result


def check_project_repetition(timeline: dict[str, Any], cooldown_window: int = 2, db_path: Path | None = None) -> list[str]:
    """Return soft variety/replan warnings comparing candidate plan to cached old plans."""
    analysis = analyze_visual_plans(timeline, cooldown_window=cooldown_window, db_path=db_path)
    return analysis["replan_actions"]


def replan_beats_config(beats_cfg: dict[str, Any], cooldown_window: int = 2, db_path: Path | None = None) -> tuple[dict[str, Any], dict[str, Any]]:
    """
    Mutate a repetitive `beats.json` structure into a higher-novelty multi-style plan
    informed by `analyze_visual_plans`, keeping narration & comprehension goals intact.
    """
    analysis = analyze_visual_plans(beats_cfg, cooldown_window=cooldown_window, db_path=db_path)
    if analysis["novelty_score"] >= 75 and not analysis["replan_actions"]:
        return beats_cfg, analysis

    catalog = load_catalog()
    bp = analysis["replan_blueprint"]
    tpl = catalog["templates"][bp["template_id"]]
    pal = catalog["palettes"][bp["palette_id"]]

    updated = json.loads(json.dumps(beats_cfg))
    updated["template_id"] = bp["template_id"]
    updated["palette_id"] = bp["palette_id"]
    updated["palette"] = pal
    updated["stage_world"] = bp["stage_world"]

    arc = tpl["style_arc"]
    trans_pool = bp["transitions"]
    cam_sig = tpl["camera_signature"]
    shots = [bp["opening_shot"]] + [s for s in ALL_SHOT_SIZES if s != bp["opening_shot"]]

    for i, b in enumerate(updated.get("beats", [])):
        b["style"] = arc[i % len(arc)]
        b["shot_size"] = shots[i % len(shots)]
        b["camera"] = {**(b.get("camera") or {}), "move": cam_sig[i % len(cam_sig)]}
        b.pop("stage_world", None)
        if b["style"] == "character-acting":
            b["stage_world"] = bp["stage_world"] if i == 0 else (
                "outdoor-city" if bp["stage_world"] != "outdoor-city" else "studio-clean"
            )
        b["transition"] = {"kind": "cut"} if i == 0 else {"kind": trans_pool[(i - 1) % len(trans_pool)], "duration_frames": 9}

    post_analysis = analyze_visual_plans(updated, cooldown_window=cooldown_window, db_path=db_path)
    return updated, post_analysis


def record_build_timing(
    agent_id: str,
    ratio: str,
    video_format: str,
    voice_mode: str,
    audio_sec: float,
    total_frames: int,
    stage_secs: dict[str, float],
    total_sec: float,
    render_sec_per_frame: float | None = None,
    db_path: Path | None = None,
) -> dict[str, Any]:
    """Persist observed stage wall-clock timings to calibrate future ETA predictions."""
    now = datetime.now(timezone.utc).isoformat()
    with open_db(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO build_timings (
                agent_id, ratio, video_format, voice_mode, audio_sec,
                total_frames, stage_secs_json, render_sec_per_frame, total_sec, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                agent_id,
                ratio,
                video_format,
                voice_mode,
                round(float(audio_sec), 2),
                int(total_frames),
                json.dumps({k: round(float(v), 2) for k, v in stage_secs.items()}),
                round(float(render_sec_per_frame), 4) if render_sec_per_frame else None,
                round(float(total_sec), 2),
                now,
            ),
        )
        conn.commit()
        return {"id": cur.lastrowid, "created_at": now}


def get_timing_calibration(agent_id: str | None = None, db_path: Path | None = None) -> dict[str, Any]:
    """Summarize recent completed build timings (per-frame render rate & stage multipliers)."""
    with open_db(db_path) as conn:
        rows = conn.execute(
            "SELECT * FROM build_timings ORDER BY id DESC LIMIT 20"
        ).fetchall()

    if not rows:
        return {"sample_count": 0, "render_sec_per_frame": None, "agent_speed_scale": 1.0}

    spf_vals = [float(r["render_sec_per_frame"]) for r in rows if r["render_sec_per_frame"] and 0.02 <= float(r["render_sec_per_frame"]) <= 3.0]
    agent_rows = [r for r in rows if not agent_id or r["agent_id"] == agent_id] or rows

    agent_ratios: list[float] = []
    for r in agent_rows:
        stages = json.loads(r["stage_secs_json"] or "{}")
        obs_author = float(stages.get("author", 0) or 0)
        aud = max(8.0, float(r["audio_sec"] or 15.0))
        expected_base = 42.0 + aud * 1.15
        if obs_author > 3.0:
            agent_ratios.append(max(0.45, min(2.5, obs_author / expected_base)))

    def _median(vals: list[float], default: float | None) -> float | None:
        if not vals:
            return default
        s = sorted(vals)
        mid = len(s) // 2
        return round((s[mid] if len(s) % 2 else (s[mid - 1] + s[mid]) / 2.0), 4)

    return {
        "sample_count": len(rows),
        "render_sec_per_frame": _median(spf_vals, None),
        "agent_speed_scale": _median(agent_ratios, 1.0) or 1.0,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Manage animation history DB, old-plan analysis, and variety recommendations.")
    parser.add_argument("--db", help="Optional custom SQLite DB path")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_sug = sub.add_parser("suggest", help="Suggest fresh template, palette, and effect order avoiding recent videos")
    p_sug.add_argument("--window", type=int, default=2, help="Number of recent videos in temporary cooldown")

    p_ana = sub.add_parser("analyze", help="Analyze cached old visual plans and output novelty score + replan blueprint")
    p_ana.add_argument("project_dir", nargs="?", help="Optional project folder with beats.json/timeline.json to score")
    p_ana.add_argument("--window", type=int, default=2, help="Number of recent videos to inspect")

    p_rec = sub.add_parser("record", help="Record a finished video project into the history DB")
    p_rec.add_argument("project_dir", help="Project folder containing timeline.json or beats.json")
    p_rec.add_argument("--template", help="Override template ID")
    p_rec.add_argument("--palette", help="Override palette ID")

    p_list = sub.add_parser("list", help="List recently cached videos")
    p_list.add_argument("--limit", type=int, default=10)

    args = parser.parse_args()
    db_path = Path(args.db).resolve() if args.db else None

    if args.cmd == "suggest":
        print(json.dumps(suggest_variety(cooldown_window=args.window, db_path=db_path), indent=2))
    elif args.cmd == "analyze":
        cand = None
        if args.project_dir:
            pdir = Path(args.project_dir).resolve()
            f = pdir / "beats.json" if (pdir / "beats.json").is_file() else pdir / "timeline.json"
            if f.is_file():
                cand = json.loads(f.read_text(encoding="utf-8"))
        print(json.dumps(analyze_visual_plans(cand, cooldown_window=args.window, db_path=db_path), indent=2))
    elif args.cmd == "record":
        rec = record_video(Path(args.project_dir).resolve(), db_path=db_path, template_id=args.template, palette_id=args.palette)
        print(json.dumps(rec, indent=2))
    elif args.cmd == "list":
        print(json.dumps(get_recent_history(limit=args.limit, db_path=db_path), indent=2))


if __name__ == "__main__":
    main()
