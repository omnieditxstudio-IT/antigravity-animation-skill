#!/usr/bin/env python3
"""
SQLite History & Variety Database for Kinetic Story Director.
Caches past videos' templates, styles, transitions, camera moves, and palettes,
and temporarily cools down recently used combinations so consecutive videos feel unique
without permanently banning any style or template.
"""

import argparse
import contextlib
import json
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

SKILL_ROOT = Path(__file__).resolve().parent.parent
CATALOG_PATH = SKILL_ROOT / "templates" / "catalog.json"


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
                duration_sec REAL,
                qa_passed INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL
            )
            """
        )
        conn.commit()
        yield conn
    finally:
        conn.close()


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
                styles_json, transitions_json, cameras_json, duration_sec, qa_passed, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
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
                sig["duration_sec"],
                1 if sig["qa_passed"] else 0,
                now,
            ),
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
            "duration_sec": r["duration_sec"],
            "qa_passed": bool(r["qa_passed"]),
            "created_at": r["created_at"],
        })
    return out


def suggest_variety(cooldown_window: int = 2, db_path: Path | None = None) -> dict[str, Any]:
    """
    Recommend a fresh template, palette, opener style, and transition priority
    by temporarily skipping entries used in the last `cooldown_window` videos.
    Nothing is permanently banned — once older videos fall outside the window, they return.
    """
    catalog = load_catalog()
    templates = catalog["templates"]
    palettes = catalog["palettes"]
    recent = get_recent_history(limit=max(1, cooldown_window), db_path=db_path)

    recent_templates = [r["template_id"] for r in recent if r.get("template_id")]
    recent_openers = [r["opener_style"] for r in recent if r.get("opener_style")]
    recent_palettes = [r["palette_id"] for r in recent if r.get("palette_id")]
    recent_first_trans = [r["transitions"][0] for r in recent if r.get("transitions")]

    # Score templates: temporary heavy penalty for recently used template/opener/palette,
    # zero penalty once outside `cooldown_window`!
    scored_templates: list[tuple[int, str]] = []
    for tid, tcfg in templates.items():
        penalty = 0
        if tid in recent_templates:
            # Most recent gets higher temporary cooldown penalty than 2nd most recent
            penalty += 100 if recent_templates[0] == tid else 55
        if tcfg["opener_style"] in recent_openers:
            penalty += 80 if recent_openers[0] == tcfg["opener_style"] else 40
        if tcfg["default_palette"] in recent_palettes:
            penalty += 25
        scored_templates.append((penalty, tid))

    scored_templates.sort(key=lambda x: x[0])
    chosen_tid = scored_templates[0][1]
    chosen_tpl = templates[chosen_tid]

    # Pick fresh palette not in cooldown window
    fresh_palettes = [pid for pid in palettes if pid not in recent_palettes]
    chosen_palette_id = fresh_palettes[0] if fresh_palettes else (
        chosen_tpl["default_palette"] if chosen_tpl["default_palette"] != (recent_palettes[0] if recent_palettes else None)
        else next(iter(palettes))
    )

    # Rotate transitions so first transition avoids most recent first transition
    all_trans = ["paper_tear", "shutter_split", "zoom_through", "whip_pan", "iris_wipe", "flash_cut"]
    fresh_transitions = [t for t in all_trans if t not in recent_first_trans]
    cooled_transitions = [t for t in all_trans if t in recent_first_trans]

    return {
        "recommended_template": chosen_tid,
        "template_name": chosen_tpl["name"],
        "recommended_palette": chosen_palette_id,
        "recommended_opener_style": chosen_tpl["opener_style"],
        "recommended_character_look": chosen_tpl["character_look"],
        "recommended_style_arc": chosen_tpl["style_arc"],
        "priority_transitions": fresh_transitions + cooled_transitions,
        "cooldown_window": cooldown_window,
        "temporarily_skipped": {
            "templates": recent_templates,
            "openers": recent_openers,
            "palettes": recent_palettes,
            "lead_transitions": recent_first_trans,
        },
        "recent_count": len(recent),
    }


def check_project_repetition(timeline: dict[str, Any], cooldown_window: int = 2, db_path: Path | None = None) -> list[str]:
    """Return soft variety warnings if a plan clones the immediately previous video too closely."""
    recent = get_recent_history(limit=max(1, cooldown_window), db_path=db_path)
    if not recent:
        return []

    warnings: list[str] = []
    beats = timeline.get("beats", [])
    cur_opener = beats[0].get("style") if beats else None
    cur_tpl = timeline.get("template_id")
    cur_pal = timeline.get("palette_id")
    cur_trans = [
        (b.get("transition") or {}).get("kind", "cut")
        for b in beats[1:]
        if (b.get("transition") or {}).get("kind", "cut") != "cut"
    ]

    last = recent[0]
    if cur_opener and cur_opener == last.get("opener_style"):
        warnings.append(
            f"Opener style '{cur_opener}' matches your previous video '{last['slug']}' (temporarily on cooldown). "
            f"Consider starting with another style or palette for stronger variety."
        )
    if cur_tpl and cur_tpl != "custom" and cur_tpl == last.get("template_id"):
        warnings.append(
            f"Template '{cur_tpl}' matches your previous video '{last['slug']}'. "
            f"Use `history_db.py suggest` to rotate templates automatically."
        )
    if cur_pal and cur_pal != "custom" and cur_pal == last.get("palette_id"):
        warnings.append(
            f"Palette '{cur_pal}' matches your previous video '{last['slug']}'."
        )
    if cur_trans and last.get("transitions") and cur_trans[:2] == last["transitions"][:2]:
        warnings.append(
            f"Opening transition pair {cur_trans[:2]} matches your previous video '{last['slug']}'."
        )
    return warnings


def main() -> None:
    parser = argparse.ArgumentParser(description="Manage animation history DB and variety recommendations.")
    parser.add_argument("--db", help="Optional custom SQLite DB path")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_sug = sub.add_parser("suggest", help="Suggest fresh template, palette, and effect order avoiding recent videos")
    p_sug.add_argument("--window", type=int, default=2, help="Number of recent videos in temporary cooldown")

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
    elif args.cmd == "record":
        rec = record_video(Path(args.project_dir).resolve(), db_path=db_path, template_id=args.template, palette_id=args.palette)
        print(json.dumps(rec, indent=2))
    elif args.cmd == "list":
        print(json.dumps(get_recent_history(limit=args.limit, db_path=db_path), indent=2))


if __name__ == "__main__":
    main()
