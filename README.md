# Omni Animate Studio

Turn a plain script or voiceover into a non-robotic animated explainer video that blends **6 visual styles** (including expressive 2-bone IK characters, stick figures, and cinema-grade documentary maps) inside a single deterministic timeline—with an integrated **Status Bar**, **Studio Chat**, and **Live Terminal** workspace powered by **Omniedit X Studio** for **Antigravity (`agy`)**, **Claude Code**, **Codex**, and **OpenCode**.

![Omni Animate Studio Web UI](docs/showcase/web_studio_preview.png)

> **Omni Animate Studio Web UI** — Launch locally with [`start.bat`](start.bat) (Windows) or `python skills/kinetic-story-director/scripts/studio_server.py`.

---

## How It Works

Instead of generating repetitive slides or static talking heads, the studio pairs an AI director agent with a deterministic Canvas2D physics/IK engine and automated audio/visual QA:

```mermaid
flowchart LR
    A["1. Script & Voice<br/>Attach audio or TTS"] --> B["2. AI Choreography<br/>Rotate styles + scenes.js"]
    B --> C["3. Sync & Audio Mix<br/>Cue cuts + -14 LUFS SFX"]
    C --> D["4. 2-Gate QA & Export<br/>MP4 / MOV / WebM / GIF"]
```

1. **Script & Voiceover:** Attach an `.mp3`/`.wav` recording or generate narration from text with **ElevenLabs** or **Google AI Studio** inside the Studio UI.
2. **Novelty & Direction:** [`history_db.py`](skills/kinetic-story-director/scripts/history_db.py) checks prior videos in `~/.kinetic-studio/history.db` (`cooldown_window = 2`) so consecutive videos rotate worlds, palettes, and openers while your chosen AI CLI writes `beats.json` and custom `scenes.js`.
3. **Word-Level Sync & Audio Master:** [`voice_sync.py`](skills/kinetic-story-director/scripts/voice_sync.py) locks transitions 2 frames before cue words, and [`sfx_studio.py`](skills/kinetic-story-director/scripts/sfx_studio.py) synthesizes tactile SFX + BGM mastered to `-14 LUFS`.
4. **Live Terminal, 2-Gate QA & Render:** Watch streaming logs in the **Live Terminal** tab while [`render_video.py`](skills/kinetic-story-director/scripts/render_video.py) captures Gate 1 (`storyboard.jpg`) and Gate 2 (`motion_grid.jpg`) contact sheets, runs FFmpeg freeze/black checks, and exports your final video to preview or download in-browser.

---

## 6 Visual Styles Blended Per Video

Every video mixes multiple visual modes across beats (never the same style twice in a row):

| Style | Visual Look & Role | Powered By |
| :--- | :--- | :--- |
| `character-acting` | Grounded 2-bone IK rigs (`leo`, `pip` stick figure, `fox`, `tabby`, `mira`, `aria`), `yaw` turns, blinks & prop grips | [`character-acting-2d`](skills/character-acting-2d/SKILL.md) |
| `editorial-motion` | Clean daylight/dark grid charts, kinetic typography, KPI badges & split-screen comparisons | [`multi-style-motion-gfx`](skills/multi-style-motion-gfx/SKILL.md) |
| `sketch-notebook` | Hand-drawn chalkboard & notebook diagrams, arrows, cross-outs, stopwatches & blueprint callouts | [`multi-style-motion-gfx`](skills/multi-style-motion-gfx/SKILL.md) |
| `collage-25d` | Taped torn-paper cards, polaroid flashbacks, parallax shadows & optional cutout artwork | [`multi-style-motion-gfx`](skills/multi-style-motion-gfx/SKILL.md) |
| `spatial-3d` | Software-projected 3D blocks, layered depth cards & scale reveals | [`multi-style-motion-gfx`](skills/multi-style-motion-gfx/SKILL.md) |
| `documentary-map` | 3D Orthographic Globe + Albers/Mercator 2.5D relief maps, coastal bathymetry, extruded countries, Great-Circle routes & live HUD | [`maps.js`](skills/kinetic-story-director/engine/core/maps.js) |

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
| [`visual-motion-critic`](skills/visual-motion-critic/SKILL.md) | Storyboard + motion-flipbook contact sheets and FFmpeg freeze/black/flash QA gates |
| [`motion-doctrine`](skills/motion-doctrine/SKILL.md) + [`cut-the-curve`](skills/cut-the-curve/SKILL.md) + [`seam-craft`](skills/seam-craft/SKILL.md) | Velocity-matched seam cuts, Z scale-sign law, anti-idle-wobble doctrine & white-flash guard (Apache-2.0, HyperFrames) |
| [`oversized-cursor`](skills/oversized-cursor/SKILL.md) + [`captions-overlay`](skills/captions-overlay/SKILL.md) | Pointer-led UI ignition choreography & overlay caption discipline (Apache-2.0, HyperFrames) |
| [`shot-director`](skills/shot-director/SKILL.md) + [`still-to-film`](skills/still-to-film/SKILL.md) | 22 cinema camera moves, 6-layer shot specs, WebGL2 depth-parallax (`depthshot.js`) & flash QA (MIT, cinematic-skills) |
| [`threejs-*`](skills/threejs-fundamentals/SKILL.md) (13 skills) + [`algorithmic-art`](skills/algorithmic-art/SKILL.md) | Local WebGL Three.js 3D scenes, shaders & generative Canvas fields (MIT / Apache-2.0) |
| [`brief2mp4`](skills/brief2mp4/SKILL.md) | Spec-checked code-to-video (`SPEC.md` -> `REPORT.md`), 82 art-form recipes, lip-sync skins & optional Blender/3D recipes (MIT) |
| [`watch`](skills/watch/SKILL.md) + [`rea-video`](skills/rea-video/SKILL.md) | Local video inspection (`yt-dlp` + `ffmpeg` + captions/Whisper) & shot-by-shot `VIDEO.md` reverse-engineering (MIT / Apache-2.0) |
| [`props.js`](skills/kinetic-story-director/engine/core/props.js) + [`assets/props/`](skills/kinetic-story-director/assets/props/rocket.svg) | Animated lightbulb, laptop, mug, stopwatch, hourglass, speech bubbles & shared SVG props |

> **Zero Paid Video/Image Model APIs:** All motion graphics, 2D character rigs, 3D WebGL (`threejs-*`), depth-parallax (`depthshot.js`), generative Canvas (`algorithmic-art`), and QA run 100% locally. Prompt-only skills for paid video/image model APIs (`smixs/visual-skills`) and noncommercial-licensed bundles (`video-talkcraft`) were intentionally excluded.

---

## Video Templates & Auto-Variety History DB

Every completed render is logged to `~/.kinetic-studio/history.db` via [`history_db.py`](skills/kinetic-story-director/scripts/history_db.py). Before planning a new video, the pipeline rotates off recent stage worlds (`studio-clean`, `outdoor-city`, `dusk-room`, `storybook-twilight`, `cinema-archive`, `evidence-wall`, `product-stage`, `cosmos-lab`), palettes, openers, and transitions (`cooldown_window = 2`), while [`script_comprehension.py`](skills/kinetic-story-director/scripts/script_comprehension.py) maps narration intents directly into visual layouts and smartly recommends the best-fit template.

| Template ID | Opener Style | Best For |
| :--- | :--- | :--- |
| `character-story` | `character-acting` (`leo`) | Personal hooks, psychology, habits, comedy & callbacks |
| `stick-figure-acting` | `character-acting` (`pip`) | Expressive stick-figure comedy, What-If & habit explainers |
| `animal-story` | `character-acting` (`fox`) | Nature & wildlife fables, habit stories & fox/cat mascot explainers |
| `what-if-scenario` | `editorial-motion` (`pip`) | What-If thought experiments, counterfactual science & split-reality escalation |
| `documentary-film` | `collage-25d` (`aria`) | Mini-documentaries, historical mysteries, investigative essays & Ken Burns archives |
| `documentary-map` | `documentary-map` (`aria`) | Viral map explainers, 3D globe-to-theater zooms, geopolitics & trade corridors |
| `investigative-essay` | `collage-25d` (`aria`) | Red-string evidence walls, investigative journalism & proof-led deep dives |
| `product-launch` | `editorial-motion` (`aria`) | SaaS/product launches, cursor-led UI workflows & hardware/feature reveals |
| `science-sim` | `spatial-3d` (`pip`) | 3Blue1Brown / Veritasium style physics, maths, space scale & equation intuition |
| `myth-vs-fact` | `character-acting` (`pip`) | High-retention split-screen contrast reels & rapid myth debunking |
| `founder-case-study` | `collage-25d` (`leo`) | Company rise-and-fall breakdowns, founder pivots & business case studies |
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
# Option A: ElevenLabs API, Google AI Studio TTS, or Local CPU Pocket-TTS (with optional voice cloning)
python skills/kinetic-story-director/scripts/voice_sync.py my-video
python skills/kinetic-story-director/scripts/voice_sync.py my-video --tts-provider aistudio
python skills/kinetic-story-director/scripts/voice_sync.py my-video --tts-provider pockettts --ref-audio my_voice_10s.wav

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
