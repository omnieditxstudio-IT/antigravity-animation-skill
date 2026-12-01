#!/usr/bin/env python3
"""Scaffold a new multi-style animated explainer project from the starter template."""

import argparse
import shutil
from pathlib import Path

SKILL_ROOT = Path(__file__).resolve().parent.parent
TEMPLATE_DIR = SKILL_ROOT / "templates" / "starter-project"


def main() -> None:
    parser = argparse.ArgumentParser(description="Initialize a new multi-style animation project.")
    parser.add_argument("target_dir", help="Destination project directory path")
    parser.add_argument("--force", action="store_true", help="Overwrite existing files if target exists")
    args = parser.parse_args()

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

    (target / "assets").mkdir(exist_ok=True)
    (target / "out").mkdir(exist_ok=True)
    print(f"Initialized project at: {target}")


if __name__ == "__main__":
    main()
