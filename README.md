# Antigravity Multi-Style Animation Skill Suite

A composable, MIT-licensed multi-skill studio for **Antigravity / Gemini**, **Codex**, and **Claude Code** that turns scripts and ElevenLabs voiceovers into non-robotic animated explainers—blending **5 visual styles** inside one video instead of repeating a single template.

---

## Showcase Outputs

### 1. *Why Your Brain Ambushes You at 2 AM* (`52.8s`, `1080x1920`, ElevenLabs Voice + Cutout Art)

<p align="center">
  <img src="docs/showcase/demo2_preview.gif" alt="2 AM Cringe 60s Preview" width="260" />
</p>

<video src="docs/showcase/midnight_cringe_60s.mp4" controls width="280"></video>

> **[Watch / Download Full MP4 with ElevenLabs Audio & SFX (20.4 MB)](docs/showcase/midnight_cringe_60s.mp4)** · [Project Source (`examples/midnight-cringe-60s`)](examples/midnight-cringe-60s/beats.json)

| Hook (`character-acting`) | Flashback (`collage-25d`) | Reaction (`character-acting`) | Data (`editorial-motion`) | Push (`character-acting`) | Separation (`spatial-3d`) |
| :---: | :---: | :---: | :---: | :---: | :---: |
| <img src="docs/showcase/frames/demo2_b1_hook.jpg" width="140" /> | <img src="docs/showcase/frames/demo2_b2_polaroid.jpg" width="140" /> | <img src="docs/showcase/frames/demo2_b3_blush.jpg" width="140" /> | <img src="docs/showcase/frames/demo2_b8_chart.jpg" width="140" /> | <img src="docs/showcase/frames/demo2_b10_push.jpg" width="140" /> | <img src="docs/showcase/frames/demo2_b11_3d.jpg" width="140" /> |

---

### 2. *The Attention Trap* (`14.3s`, `1080x1920`, Pure Code Multi-Style Benchmark)

<p align="center">
  <img src="docs/showcase/demo1_preview.gif" alt="Attention Trap 14s Preview" width="260" />
</p>

<video src="docs/showcase/attention_trap_demo.mp4" controls width="280"></video>

> **[Watch / Download Full MP4 with Audio & SFX (6.4 MB)](docs/showcase/attention_trap_demo.mp4)** · [Project Source (`examples/attention-trap-demo`)](examples/attention-trap-demo/beats.json)

| Character Acting | Sketch Notebook | Editorial Motion | 2.5D Torn Collage | Spatial 3D |
| :---: | :---: | :---: | :---: | :---: |
| <img src="docs/showcase/frames/demo1_b1_character.jpg" width="150" /> | <img src="docs/showcase/frames/demo1_b2_sketch.jpg" width="150" /> | <img src="docs/showcase/frames/demo1_b3_editorial.jpg" width="150" /> | <img src="docs/showcase/frames/demo1_b4_collage.jpg" width="150" /> | <img src="docs/showcase/frames/demo1_b5_spatial3d.jpg" width="150" /> |

---

## Included Composable Skills

| Skill | Role |
| :--- | :--- |
| [`kinetic-story-director`](skills/kinetic-story-director/SKILL.md) | Orchestrator, multi-style beat planner, MIT physics/camera engine & pipeline scripts |
| [`elevenlabs-sound-director`](skills/elevenlabs-sound-director/SKILL.md) | ElevenLabs `with-timestamps` or `--input-audio` sync, pause trimming, DSP SFX, `-14 LUFS` mix |
| [`character-acting-2d`](skills/character-acting-2d/SKILL.md) | Grounded 2-bone IK limbs, `yaw` turns, squash/anticipation, blink-swaps, prop grips |
| [`multi-style-motion-gfx`](skills/multi-style-motion-gfx/SKILL.md) | `editorial-motion`, `sketch-notebook`, `collage-25d` (with AI cutouts), and `spatial-3d` |
| [`visual-motion-critic`](skills/visual-motion-critic/SKILL.md) | Storyboard + motion-flipbook contact sheets and FFmpeg freeze/black QA gates |

---

## Requirements & Install

- **Node.js 20+**
- **Python 3.10+** (`pip install numpy pillow requests playwright faster-whisper torch` + `playwright install chromium`)
- **FFmpeg & FFprobe** on `PATH`
- **ElevenLabs** (`ELEVENLABS_API_KEY` or an exported `.mp3`/`.wav` file)

Open this repo directly in Antigravity (auto-discovered via [`.agents/skills.json`](.agents/skills.json)), or install globally into Antigravity / Claude Code / Codex:
```bash
npx skills add omnieditxstudio-IT/antigravity-animation-skill -y
```

---

## How It's Used

### 1. Create a New Project
```bash
python skills/kinetic-story-director/scripts/init_project.py my-video
```
Edit `my-video/beats.json` (script + beat styles) and `my-video/scenes.js` (per-beat visuals using `/engine/core/*`).

### 2. Sync Voiceover & Build Timeline
Choose **one** audio source:
```bash
# Option A: ElevenLabs API with word timestamps
python skills/kinetic-story-director/scripts/voice_sync.py my-video

# Option B: Bring your own ElevenLabs web export (.mp3/.wav)
python skills/kinetic-story-director/scripts/voice_sync.py my-video --input-audio voiceover.mp3 --max-pause-ms 420

# Option C: Zero-key local draft voice
python skills/kinetic-story-director/scripts/voice_sync.py my-video --fallback-tts
```
Lock cuts (`2` frames before cue words), audit multi-style diversity, and synthesize SFX:
```bash
python skills/kinetic-story-director/scripts/plan_and_audit.py my-video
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
[MIT](LICENSE)
