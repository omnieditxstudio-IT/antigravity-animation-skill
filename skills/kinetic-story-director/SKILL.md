---
name: kinetic-story-director
description: >-
  Direct and render humanlike, non-robotic animated explainer videos in a dynamic
  multi-style timeline (mixing 2D articulated character acting, editorial motion
  graphics, hand-drawn sketch/notebook diagrams, 2.5D parallax cutouts, and spatial
  3D) synced to ElevenLabs word timestamps. Use when the user asks to create an
  animated explainer video, viral YouTube Short/Reel/TikTok animation, motion-graphics
  explainer, or multi-style narrative video without repetitive single-theme templates.
---

# Kinetic Story Director

Orchestrate a **multi-skill, anti-robotic animation pipeline** using free MIT web rendering (`engine/`) + FFmpeg + **ElevenLabs** word-timestamp voiceover. Never lock a full video into one static style or linear keyframe loops.

## Companion Skills (Activate Together)

Combine this orchestrator with its specialist skills as needed per project:

- **`elevenlabs-sound-director`** — ElevenLabs `with-timestamps` voice synthesis, pause trimming, tactile DSP SFX, and `-14 LUFS` anti-masking mix.
- **`character-acting-2d`** — 2-bone IK grounded poses, anticipation/overshoot acting, blink-masked expressions, and `toWorld` prop grips.
- **`multi-style-motion-gfx`** — Switching and blending `editorial-motion`, `sketch-notebook`, `collage-25d`, and `spatial-3d` scenes cleanly on one timeline (including optional `image-generator` / `flow-generate` cutouts).
- **`visual-motion-critic`** — Mandatory Gate 1 (`storyboard.jpg`), Gate 2 (`motion_grid.jpg`), and FFmpeg freeze/black/LUFS verification before delivery.

Read [references/viral-story-formulas.md](references/viral-story-formulas.md), [references/multi-style-grammar.md](references/multi-style-grammar.md), and [references/anti-robotic-laws.md](references/anti-robotic-laws.md) before authoring `beats.json` or `scenes.js`.

## End-to-End Pipeline

All scripts live in `scripts/` inside this skill directory (`<SKILL_DIR>/scripts/`).

### 0. Intake & Aspect Ratio Gate
When the skill is invoked with a topic, script, or voiceover file:
- **Ask for aspect ratio once if missing:** If the user has not already specified **`9:16`** (1080x1920 for Reels/Shorts/TikTok) or **`16:9`** (1920x1080 for YouTube), ask once upfront before storyboarding or rendering, then proceed cleanly according to the user's intent without re-asking during revisions.
- **Preserve supplied voiceover:** If a user-supplied `.mp3`/`.wav` voiceover exists in the project folder, align it with `--input-audio "<file>"` rather than regenerating narration.

### 1. Scaffold Project
```bash
python "<SKILL_DIR>/scripts/init_project.py" "<project_dir>"
```
Set `"aspect_ratio": "9:16"` or `"16:9"` in `beats.json`.

### 2. Retention Script & Multi-Style Beat Plan (`beats.json`)
Write `beats.json` using curiosity-loop pacing and **dynamic multi-style switching**:
- **Hook (`B1`):** `<= 3.0s`, opens a visual + narrative tension gap immediately.
- **Style diversity:** Use **at least 3 distinct styles** (`character-acting`, `editorial-motion`, `sketch-notebook`, `collage-25d`, `spatial-3d`) across any video `>= 12s`. Never repeat the same style on consecutive beats unless changing shot scale drastically with `allow_same_style_reason`.
- **Comprehension first:** Every beat declares `comprehension_goal`, `visual_metaphor`, `shot_size`, `camera`, `transition`, and `sub_events` (visual state changes at least every `<= 2.2s`).
- Share the script & beat plan with the user before spending ElevenLabs credits if they are in the loop.

### 3. ElevenLabs Voice + Exact Word Sync
```bash
python "<SKILL_DIR>/scripts/voice_sync.py" "<project_dir>"
```
Requires `ELEVENLABS_API_KEY` (env or `.env`). Outputs `voice.wav` (dead air trimmed cleanly) and exact `words.json`. For offline/credit-free prototype testing, pass `--fallback-tts`.

### 4. Timeline Lock & Anti-Robotic Audit Gate
```bash
python "<SKILL_DIR>/scripts/plan_and_audit.py" "<project_dir>"
```
Anchors every beat cut **2 frames before its cue word** and rejects single-style, static, or repetitive camera plans. Fix every reported violation before writing scene animations.

### 5. Author Multi-Style `scenes.js` & Sound Mix
Write `<project_dir>/scenes.js` importing shared deterministic primitives from `/engine/core/`:
- `math.js`: `spring`, `EASING`, `anticipateAndGo`, `squashScale`, `stagger`, `seededRnd`
- `rig2d.js`: `drawCharacter`, `ACTED_POSES`, `faceAt`, `computeRigGeometry`
- `styles.js`: `drawRoomStage`, `drawAnimatedSplineChart`, `drawHighlightedHeadline`, `drawSketchNode`, `drawTornPaperCard`, `drawBox3D`
- `lighting.js`: `drawLightVeil`, `drawDustMotes`, `drawVignette`

Then build tactile SFX and `-14 LUFS` master audio:
```bash
python "<SKILL_DIR>/scripts/sfx_studio.py" "<project_dir>"
```

### 6. Visual QA Gates (Before Final Render)
1. **Gate 1 — Storyboard Stills:**
   ```bash
   python "<SKILL_DIR>/scripts/render_video.py" "<project_dir>" --mode stills
   ```
   Inspect `<project_dir>/out/storyboard.jpg` and individual PNGs in `out/board/` via `read_file`. Fix composition, lighting contrast, grounded anatomy, or text overlaps.
2. **Gate 2 — Motion Flipbook Grid:**
   ```bash
   python "<SKILL_DIR>/scripts/render_video.py" "<project_dir>" --mode motion-grid
   ```
   Inspect `<project_dir>/out/motion_grid.jpg` via `read_file` to verify anticipation, overshoot/settle, transition seams, and zero static frames.
3. **Final Render + Technical Audit:**
   ```bash
   python "<SKILL_DIR>/scripts/render_video.py" "<project_dir>" --mode render
   ```
   Check `<project_dir>/out/render_qa.json` (`passed: true`, zero `freezes`, zero `blacks`) and confirm the final `.mp4` path + ElevenLabs credit usage from `out/costs.json`.
