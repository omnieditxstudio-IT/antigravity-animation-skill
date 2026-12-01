# Antigravity Multi-Style Animation Skill Suite

A composable, MIT-licensed multi-skill studio by **Omniedit X Studio** for **Antigravity (`agy`)**, **Gemini CLI**, **Claude Code**, and **Codex**—turning scripts and ElevenLabs voiceovers into non-robotic animated explainers that blend **5 visual styles** (including expressive IK stick figures) inside one video.

---

## Showcase Outputs

### 1. *Why Your Brain Ambushes You at 2 AM* (`52.8s`, `1080x1920`, ElevenLabs Voice + Cutout Art)

<p align="center">
  <img src="docs/showcase/demo2_preview.gif" alt="2 AM Cringe 60s Preview" width="260" />
</p>

<video src="docs/showcase/midnight_cringe_60s.mp4" controls width="280"></video>

> **[Watch / Download Full MP4 with ElevenLabs Audio & SFX (20.4 MB)](docs/showcase/midnight_cringe_60s.mp4)** · [Project Source (`examples/midnight-cringe-60s`)](examples/midnight-cringe-60s/beats.json)

| Flashback (`collage-25d`) | Data (`editorial-motion`) | IK Push (`character-acting`) | Separation (`spatial-3d`) |
| :---: | :---: | :---: | :---: |
| <img src="docs/showcase/frames/demo2_b2_polaroid.jpg" width="160" /> | <img src="docs/showcase/frames/demo2_b8_chart.jpg" width="160" /> | <img src="docs/showcase/frames/demo2_b10_push.jpg" width="160" /> | <img src="docs/showcase/frames/demo2_b11_3d.jpg" width="160" /> |

---

### 2. *The 2-Minute Rule* (`11.9s`, `1080x1920`, Daylight Stick Figure + Props + SVG Assets)

<p align="center">
  <img src="docs/showcase/demo3_preview.gif" alt="Stick Figure Demo Preview" width="260" />
</p>

<video src="docs/showcase/stick_figure_demo.mp4" controls width="280"></video>

> **[Watch / Download Full MP4 with Audio & SFX](docs/showcase/stick_figure_demo.mp4)** · [Project Source (`examples/stick-figure-demo`)](examples/stick-figure-demo/beats.json)

| Studio (`stick-expressive`) | Chalkboard (`sketch-notebook`) | Daylight Chart (`editorial-motion`) | Outdoor Sky (`drawOutdoorStage`) |
| :---: | :---: | :---: | :---: |
| <img src="docs/showcase/frames/demo3_b1_pip_studio.jpg" width="160" /> | <img src="docs/showcase/frames/demo3_b2_stopwatch.jpg" width="160" /> | <img src="docs/showcase/frames/demo3_b3_rocket.jpg" width="160" /> | <img src="docs/showcase/frames/demo3_b5_lightbulb.jpg" width="160" /> |

---

### 3. *The Attention Trap* (`14.3s`, `1080x1920`, Pure Code Multi-Style Benchmark)

<p align="center">
  <img src="docs/showcase/demo1_preview.gif" alt="Attention Trap 14s Preview" width="260" />
</p>

<video src="docs/showcase/attention_trap_demo.mp4" controls width="280"></video>

> **[Watch / Download Full MP4 with Audio & SFX (6.4 MB)](docs/showcase/attention_trap_demo.mp4)** · [Project Source (`examples/attention-trap-demo`)](examples/attention-trap-demo/beats.json)

| Phone Hook (`editorial` Rig) | Split Cards (`collage-25d`) |
| :---: | :---: |
| <img src="docs/showcase/frames/demo1_b1_character.jpg" width="165" /> | <img src="docs/showcase/frames/demo1_b4_collage.jpg" width="165" /> |

---

## Included Composable Skills & Assets

| Skill / Resource | Role |
| :--- | :--- |
| [`kinetic-story-director`](skills/kinetic-story-director/SKILL.md) | Orchestrator, multi-style beat planner, MIT physics/camera engine & pipeline scripts |
| [`elevenlabs-sound-director`](skills/elevenlabs-sound-director/SKILL.md) | ElevenLabs `with-timestamps` or `--input-audio` sync, pause trimming, DSP SFX, `-14 LUFS` mix |
| [`character-acting-2d`](skills/character-acting-2d/SKILL.md) | Grounded 2-bone IK limbs, `yaw` turns, squash/anticipation, `stick-expressive` & prop grips |
| [`multi-style-motion-gfx`](skills/multi-style-motion-gfx/SKILL.md) | `editorial-motion`, `sketch-notebook`, `collage-25d` (with AI cutouts), and `spatial-3d` |
| [`visual-motion-critic`](skills/visual-motion-critic/SKILL.md) | Storyboard + motion-flipbook contact sheets and FFmpeg freeze/black QA gates |
| [`props.js`](skills/kinetic-story-director/engine/core/props.js) + [`assets/props/`](skills/kinetic-story-director/assets/props/rocket.svg) | Animated lightbulb, laptop, mug, stopwatch, hourglass, speech bubbles & shared SVG props |

---

## Requirements & Install

- **Windows One-Click Setup:** Run [`requirement.bat`](requirement.bat) — it checks what is already installed (`Node.js 20+`, `Python 3.10+`, `FFmpeg/FFprobe`, pip packages, Playwright Chromium, and `agy`/`claude`/`codex`/`opencode` CLIs), installs **only** what is missing, runs self-tests, and can launch the Web Studio UI directly.
- **Manual Requirements:** **Node.js 20+**, **Python 3.10+** (`pip install numpy pillow requests playwright faster-whisper torch yt-dlp` + `playwright install chromium`), **FFmpeg & FFprobe** on `PATH`, plus **ElevenLabs** / **Google AI Studio** API keys or an attached `.mp3`/`.wav` voiceover.

Open this repo directly in Antigravity (auto-discovered via [`.agents/skills.json`](.agents/skills.json)), or install globally into Antigravity / Claude Code / Codex / OpenCode:
```bash
npx skills add omnieditxstudio-IT/antigravity-animation-skill -y
```

Launch the **Web Studio Workbench** (template & ratio picker, **Attach File / From Script** voiceover mode selector, **ElevenLabs & Google AI Studio API Settings**, integrated **Studio Chat** for script planning & direct voiceover generation, video name/format + Explorer output dir picker, agent selector for `agy`/`claude`/`codex`/`opencode`, live time estimator, streaming terminal, and video viewer):
```bash
python skills/kinetic-story-director/scripts/studio_server.py
```

---

## Video Templates & Auto-Variety History DB

Every completed render is cached in a local SQLite database (`~/.kinetic-studio/history.db` via [`history_db.py`](skills/kinetic-story-director/scripts/history_db.py)). Before planning a new video, the pipeline analyzes recent visual plans (worlds, light/dark polarity, openers, transitions, and motifs), scores novelty, and rotates off recent choices on a soft cooldown (`cooldown_window = 2`) so consecutive videos feel genuinely unique.

| Template ID | Opener Style | Best For |
| :--- | :--- | :--- |
| `character-story` | `character-acting` (`leo`) | Personal hooks, psychology, habits, comedy & callbacks |
| `stick-figure-acting` | `character-acting` (`pip`) | Expressive stick-figure comedy, What-If & habit explainers |
| `animal-story` | `character-acting` (`fox`) | Nature & wildlife fables, habit stories & fox/cat mascot explainers |
| `what-if-scenario` | `editorial-motion` (`pip`) | What-If thought experiments, counterfactual science & split-reality escalation |
| `editorial-explainer` | `collage-25d` (`aria`) | History, business breakdowns, viral essays & comparisons |
| `blueprint-breakdown` | `sketch-notebook` (`sketch`) | Science, engineering, mechanisms & AI/code explainers |
| `kinetic-3d-hook` | `spatial-3d` (`aria`) | High-retention curiosity hooks & architecture/scale reveals |

---

## How It's Used

### 1. Analyze Old Plans & Pick a Template
```bash
# Inspect cached old visual plans + fresh replan blueprint (or list all 7 templates)
python skills/kinetic-story-director/scripts/history_db.py analyze
python skills/kinetic-story-director/scripts/init_project.py --list-templates

# Scaffold with automatic variety rotation (or pass --template stick-figure-acting)
python skills/kinetic-story-director/scripts/init_project.py my-video --template auto --ratio 9:16
```
Edit `my-video/beats.json` (script + beat styles) and `my-video/scenes.js` (per-beat visuals using `/engine/core/*` and `/shared-assets/props/*.svg`).

### 2. Sync Voiceover & Build Timeline
Choose **one** audio source:
```bash
# Option A: ElevenLabs API with word timestamps (default) or Google AI Studio TTS
python skills/kinetic-story-director/scripts/voice_sync.py my-video
python skills/kinetic-story-director/scripts/voice_sync.py my-video --tts-provider aistudio

# Option B: Bring your own ElevenLabs web export (.mp3/.wav)
python skills/kinetic-story-director/scripts/voice_sync.py my-video --input-audio voiceover.mp3 --max-pause-ms 420

# Option C: Zero-key local draft voice
python skills/kinetic-story-director/scripts/voice_sync.py my-video --fallback-tts
```
Lock cuts (`2` frames before cue words), verify novelty (`--auto-replan` rotates repeated worlds/styles automatically), and synthesize SFX:
```bash
python skills/kinetic-story-director/scripts/plan_and_audit.py my-video --auto-replan
python skills/kinetic-story-director/scripts/sfx_studio.py my-video
```

### 3. Visual QA, Live Preview & Render MP4
```bash
python skills/kinetic-story-director/scripts/render_video.py my-video --mode stills       # Gate 1: out/storyboard.jpg
python skills/kinetic-story-director/scripts/render_video.py my-video --mode motion-grid  # Gate 2: out/motion_grid.jpg
python skills/kinetic-story-director/scripts/render_video.py my-video --mode serve        # Interactive Chrome scrubber
python skills/kinetic-story-director/scripts/render_video.py my-video --mode render       # Final H.264/AAC MP4 + QA
```

### Run Tests
```bash
python -m unittest discover -s tests -v
```

---

## License
[MIT](LICENSE) — Built by **Omniedit X Studio**
