#!/usr/bin/env python3
"""
Scaffold a new multi-style animated explainer project from a curated template,
automatically picking non-recent templates and palettes via history_db (`--template auto`).
"""

import argparse
import json
import shutil
import sys
from pathlib import Path

SKILL_ROOT = Path(__file__).resolve().parent.parent
TEMPLATE_DIR = SKILL_ROOT / "templates" / "starter-project"
SCRIPTS_DIR = Path(__file__).resolve().parent

sys.path.insert(0, str(SCRIPTS_DIR))
import history_db  # noqa: E402
import map_tools  # noqa: E402
import script_comprehension  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description="Initialize a new multi-style animation project.")
    parser.add_argument("target_dir", nargs="?", help="Destination project directory path")
    parser.add_argument("--template", default="auto", help="Template ID or 'auto' to pick a fresh non-recent template")
    parser.add_argument("--palette", help="Optional palette ID override from catalog.json")
    parser.add_argument("--ratio", choices=["9:16", "16:9", "4:5", "1:1"], default="9:16", help="Native aspect ratio")
    parser.add_argument("--script", help="Optional narration script to synthesize comprehension-driven beats.json")
    parser.add_argument("--script-file", help="Optional path to narration script text file")
    parser.add_argument("--guidance", default="", help="Optional creative guidance for template/beat comprehension")
    parser.add_argument("--db", help="Optional custom SQLite history DB path")
    parser.add_argument("--list-templates", action="store_true", help="Print available video templates and exit")
    parser.add_argument("--force", action="store_true", help="Overwrite existing files if target exists")
    args = parser.parse_args()

    catalog = history_db.load_catalog()
    templates = catalog["templates"]
    palettes = catalog["palettes"]

    if args.list_templates:
        for tid, cfg in templates.items():
            print(f"{tid:20s} | opener={cfg['opener_style']:17s} | palette={cfg['default_palette']:16s} | {cfg['best_for']}")
        return

    if not args.target_dir:
        raise SystemExit("Provide target_dir or pass --list-templates.")

    db_path = Path(args.db).resolve() if args.db else None
    suggestion = history_db.suggest_variety(db_path=db_path)
    variety_analysis = history_db.analyze_visual_plans(db_path=db_path)

    script_text = (args.script or "").strip()
    if not script_text and args.script_file:
        script_text = Path(args.script_file).read_text(encoding="utf-8").strip()

    if args.template == "auto":
        if script_text:
            rec = script_comprehension.recommend_template_for_script(
                script_text, guidance=args.guidance, catalog=catalog, variety_analysis=variety_analysis
            )
            tpl_id = rec["recommended_template"]
        else:
            tpl_id = suggestion["recommended_template"]
    elif args.template in templates:
        tpl_id = args.template
    else:
        raise SystemExit(f"Unknown template '{args.template}'. Valid options: {sorted(templates.keys())} or 'auto'.")

    tpl = templates[tpl_id]
    pal_id = args.palette if args.palette in palettes else (
        suggestion["recommended_palette"] if args.template == "auto" else tpl["default_palette"]
    )
    palette = palettes[pal_id]

    target = Path(args.target_dir).resolve()
    if target.exists() and any(target.iterdir()) and not args.force:
        raise SystemExit(f"Target directory already exists and is non-empty: {target}. Pass --force to overwrite.")

    target.mkdir(parents=True, exist_ok=True)
    for item in TEMPLATE_DIR.iterdir():
        dest = target / item.name
        if item.is_dir():
            shutil.copytree(item, dest, dirs_exist_ok=True)
        else:
            shutil.copy2(item, dest)

    # Apply chosen template arc, palette, ratio, and character look cleanly
    beats_path = target / "beats.json"
    beats_cfg = json.loads(beats_path.read_text(encoding="utf-8"))
    beats_cfg["aspect_ratio"] = args.ratio
    beats_cfg["template_id"] = tpl_id
    beats_cfg["palette_id"] = pal_id
    beats_cfg["palette"] = palette
    if tpl.get("stage_world"):
        beats_cfg["stage_world"] = tpl["stage_world"]
    if tpl.get("story_beats"):
        beats_cfg["story_beats"] = tpl["story_beats"]

    if script_text:
        comp = script_comprehension.analyze_script(
            script_text,
            guidance=args.guidance,
            template_id=tpl_id,
            catalog=catalog,
            variety_analysis=variety_analysis,
        )
        beats_cfg["beats"] = comp["beats"]
        beats_cfg["comprehension_score"] = comp["comprehension_score"]
        beats_cfg["fallback_duration_sec"] = comp["estimated_duration_sec"]
    else:
        arc = tpl["style_arc"]
        trans_sig = tpl["transition_signature"]
        cam_sig = tpl["camera_signature"]
        shots = ["medium", "macro_insert", "close_up", "wide"]
        default_theaters = [
            "Suez Canal maritime shipping chokepoint through Egypt toward Singapore.",
            "Strait of Hormuz energy corridor from Persian Gulf to Mumbai.",
            "Transatlantic trade route linking Rotterdam to New York.",
        ]
        for i, b in enumerate(beats_cfg.get("beats", [])):
            b["style"] = arc[i % len(arc)]
            b["shot_size"] = shots[i % len(shots)]
            b["camera"] = {"move": cam_sig[i % len(cam_sig)], "zoom_start": 1.04, "zoom_end": 1.12}
            if tpl.get("stage_world") and b["style"] == "character-acting":
                b["stage_world"] = tpl["stage_world"]
            if b["style"] == "documentary-map":
                b["map"] = map_tools.resolve_geo_spec(default_theaters[i % len(default_theaters)], beat_index=i)
            if i == 0:
                b["transition"] = {"kind": "cut"}
            else:
                b["transition"] = {"kind": trans_sig[(i - 1) % len(trans_sig)], "duration_frames": 9}

    beats_path.write_text(json.dumps(beats_cfg, indent=2), encoding="utf-8")

    scenes_path = target / "scenes.js"
    scenes_txt = scenes_path.read_text(encoding="utf-8")
    scenes_path.write_text(
        scenes_txt.replace("CHARACTER_LOOKS.aria", f"CHARACTER_LOOKS.{tpl['character_look']}"),
        encoding="utf-8",
    )

    (target / "assets").mkdir(exist_ok=True)
    (target / "out").mkdir(exist_ok=True)
    print(f"Initialized project at: {target}")
    print(f"[init_project] Template: {tpl_id} ({tpl['name']}) | Palette: {pal_id} | Ratio: {args.ratio}")


if __name__ == "__main__":
    main()
