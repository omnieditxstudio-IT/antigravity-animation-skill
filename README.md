# Antigravity Multi-Style Animation Skill Suite

Turn a plain script or voiceover into a non-robotic animated explainer video that blends **5 visual styles** (including expressive 2-bone IK characters and stick figures) inside a single timeline—powered by **Omniedit X Studio** for **Antigravity (`agy`)**, **Gemini CLI**, **Claude Code**, **Codex**, and **OpenCode**.

![Kinetic Story Studio Web UI](docs/showcase/web_studio_preview.png)

> **Live Web Studio UI** — Launch locally with [`start.bat`](start.bat) (Windows) or `python skills/kinetic-story-director/scripts/studio_server.py`.

---

## How It Works

Instead of generating repetitive slides or static talking heads, the studio pairs an AI director agent with a deterministic Canvas2D physics/IK engine and automated audio/visual QA:

```mermaid
flowchart LR
    A["1. Script & Voiceover<br/>Attach audio, Studio Chat,<br/>ElevenLabs or AI Studio TTS"] --> B["2. Novelty & Choreography<br/>history_db.py rotates styles;<br/>agent authors beats.json + scenes.js"]
    B --> C["3. Word Sync & SFX Mix<br/>Trim dead air, snap cuts -2 frames,<br/>mix DSP SFX + BGM (-14 LUFS)"]
    C --> D["4. 2-Gate Visual QA & Export<br/>Gate 1 Storyboard + Gate 2 Motion Grid<br/>-> MP4 / MOV / WebM / MKV / GIF"]
```

1. **Script & Voiceover:** Attach an `.mp3`/`.wav` recording or generate narration from text with **ElevenLabs** or **Google AI Studio** inside the Studio UI.
2. **Novelty & Direction:** [`history_db.py`](skills/kinetic-story-director/scripts/history_db.py) checks prior videos in `~/.kinetic-studio/history.db` (`cooldown_window = 2`) so consecutive videos rotate worlds, palettes, and openers while your chosen AI CLI writes `beats.json` and custom `scenes.js`.
3. **Word-Level Sync & Audio Master:** [`voice_sync.py`](skills/kinetic-story-director/scripts/voice_sync.py) locks transitions 2 frames before cue words, and [`sfx_studio.py`](skills/kinetic-story-director/scripts/sfx_studio.py) synthesizes tactile SFX + BGM mastered to `-14 LUFS`.
4. **2-Gate QA & Render:** [`render_video.py`](skills/kinetic-story-director/scripts/render_video.py) captures Gate 1 (`storyboard.jpg`) and Gate 2 (`motion_grid.jpg`) contact sheets and runs FFmpeg freeze/black checks before exporting your final video.

---

## Web Studio Workbench: Live Terminal & QA View

Switch to the **Live Terminal** tab during production to watch real-time stage logs, verify the novelty score, preview the rendered MP4 directly in-browser, and inspect **Gate 1 (Storyboard)** + **Gate 2 (Motion Flipbook)** contact sheets before exporting:

![Kinetic Story Studio - Live Terminal and QA Deliverables](docs/showcase/web_studio_deliverables.png)

---

## 5 Visual Styles Blended Per Video

Every video mixes multiple visual modes across beats (never the same style twice in a row):

| Style | Visual Look & Role | Powered By |
| :--- | :--- | :--- |
| `character-acting` | Grounded 2-bone IK rigs (`leo`, `pip` stick figure, `fox`, `tabby`, `mira`, `aria`), `yaw` turns, blinks & prop grips | [`character-acting-2d`](skills/character-acting-2d/SKILL.md) |
| `editorial-motion` | Clean daylight/dark grid charts, kinetic typography, KPI badges & split-screen comparisons | [`multi-style-motion-gfx`](skills/multi-style-motion-gfx/SKILL.md) |
| `sketch-notebook` | Hand-drawn chalkboard & notebook diagrams, arrows, cross-outs, stopwatches & blueprint callouts | [`multi-style-motion-gfx`](skills/multi-style-motion-gfx/SKILL.md) |
| `collage-25d` | Taped torn-paper cards, polaroid flashbacks, parallax shadows & optional cutout artwork | [`multi-style-motion-gfx`](skills/multi-style-motion-gfx/SKILL.md) |
| `spatial-3d` | Software-projected 3D blocks, layered depth cards & scale reveals | [`multi-style-motion-gfx`](skills/multi-style-motion-gfx/SKILL.md) |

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

> **[Watch / Download Full MP4 with Audio & SFX (5.0 MB)](docs/showcase/stick_figure_demo.mp4)** · [Project Source (`examples/stick-figure-demo`)](examples/stick-figure-demo/beats.json)

| Studio (`stick-expressive`) | Chalkboard (`sketch-notebook`) | Daylight Chart (`editorial-motion`) | Outdoor Sky (`drawOutdoorStage`) |
| :---: | :---: | :---: | :---: |
| <img src="docs/showcase/frames/demo3_b1_pip_studio.jpg" width="160" /> | <img src="docs/showcase/frames/demo3_b2_stopwatch.jpg" width="160" /> | <img src="docs/showcase/frames/demo3_b3_rocket.jpg" width="160" /> | <img src="docs/showcase/frames/demo3_b5_lightbulb.jpg" width="160" /> |

---

### 3. *The Attention Trap* (`14.3s`, `1080x1920`, Pure Code Multi-Style Benchmark)

<p align="center">
  <img src="docs/showcase/demo1_preview.gif" alt="Attention Trap 14s Preview" width="260" />
</p>

<video src="docs/showcase/attention_trap_demo.mp4" controls width="280"></video>

> **[Watch / Download Full MP4 with Audio & SFX (6.3 MB)](docs/showcase/attention_trap_demo.mp4)** · [Project Source (`examples/attention-trap-demo`)](examples/attention-trap-demo/beats.json)

---

## Quick Start & Install

### Windows One-Click Setup & Launch
1. Run [`requirement.bat`](requirement.bat) — checks `Node.js 20+`, `Python 3.10+`, `FFmpeg/FFprobe`, pip packages, Playwright Chromium, and AI CLIs (`agy`/`claude`/`codex`/`opencode`), installing only what is missing.
2. Double-click [`start.bat`](start.bat) — starts the **Web Studio UI** at `http://127.0.0.1:8765/` and opens your browser (or focuses the existing session if already running).

### Cross-Platform / Manual Setup
- **Dependencies:** `Node.js 20+`, `Python 3.10+`, `FFmpeg` & `FFprobe` on `PATH`:
  ```bash
  pip install numpy pillow requests playwright faster-whisper torch yt-dlp
  python -m playwright install chromium
  ```
- **Start Web Studio UI:**
  ```bash
  python skills/kinetic-story-director/scripts/studio_server.py
  ```
- **Install Skills Globally** (or open this repo directly via [`.agents/skills.json`](.agents/skills.json)):
  ```bash
  npx skills add omnieditxstudio-IT/antigravity-animation-skill -y
  ```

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

## Video Templates & Auto-Variety History DB

Every completed render is logged to `~/.kinetic-studio/history.db` via [`history_db.py`](skills/kinetic-story-director/scripts/history_db.py). Before planning a new video, the pipeline rotates off recent stage worlds (`studio-clean`, `outdoor-city`, `dusk-room`, `storybook-twilight`), palettes, openers, and transitions (`cooldown_window = 2`).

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

## CLI Workflow

### 1. Analyze Old Plans & Scaffold Project
```bash
python skills/kinetic-story-director/scripts/history_db.py analyze
python skills/kinetic-story-director/scripts/init_project.py --list-templates
python skills/kinetic-story-director/scripts/init_project.py my-video --template auto --ratio 9:16
```
Edit `my-video/beats.json` (script + beat styles) and `my-video/scenes.js` (per-beat visuals using `/engine/core/*` and `/shared-assets/props/*.svg`).

### 2. Sync Voiceover, Audit Novelty & Mix SFX
```bash
# Option A: ElevenLabs API with word timestamps (default) or Google AI Studio TTS
python skills/kinetic-story-director/scripts/voice_sync.py my-video
python skills/kinetic-story-director/scripts/voice_sync.py my-video --tts-provider aistudio

# Option B: Existing audio file (.mp3/.wav) or zero-key local draft voice
python skills/kinetic-story-director/scripts/voice_sync.py my-video --input-audio voiceover.mp3 --max-pause-ms 420
python skills/kinetic-story-director/scripts/voice_sync.py my-video --fallback-tts

# Lock cuts (2 frames before cue words), rotate repeated styles, and mix SFX + BGM
python skills/kinetic-story-director/scripts/plan_and_audit.py my-video --auto-replan
python skills/kinetic-story-director/scripts/sfx_studio.py my-video
```

### 3. Visual QA, Live Preview & Render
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
