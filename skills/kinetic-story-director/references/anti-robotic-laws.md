# Anti-Robotic Animation Laws

Every scene built under this pipeline MUST obey these mechanical and directorial rules. If any rule is violated, fix the scene code—never hand-wave it.

## 1. Never Use Raw Linear Interpolation for Organic Motion
- Use `spring()` (`SPRING_PRESETS.snappy`, `heavy`, `bouncy`, `crisp`) or `EASING` anchors (`entranceSharp`, `settleSoft`, `expressivePop`, `travelBalanced`, `exitAccel`, `travelCut`).
- Reserve linear interpolation strictly for mechanical gauges, continuous scrolling grids, or constant ambient drift.

## 2. Three-Phase Acting Beats (Anticipation -> Action -> Settle)
- Big movements (jumps, grabs, card slams, reveals) must wind back slightly first (`anticipateAndGo()`), peak cleanly, and overshoot 4-8% before settling.
- Stagger secondary elements by 2-6 frames (`stagger(localT, idx, 0.08, 0.36)`) so elements cascade organically instead of popping simultaneously on frame 0.

## 3. Zero Dead Frames (`freezedetect` must be clean)
- Even during a readable hold, keep the world alive: `CameraRig` applies subtle push-in creep (`0.012/s`), `drawDustMotes()` drifts continuously, practical lamps sway subtly, and characters blink (`faceAt`) or breathe.

## 4. Feet Stay Planted; Props Stay Attached
- Always pass floor `y` to `drawCharacter()` so 2-bone IK bends knees dynamically when `squash` or `jumpY` changes without sinking or floating feet.
- Always draw a ground contact shadow beneath standing characters and furniture.
- Use `computeRigGeometry(pose)` to attach handheld props (`armR.end` / `armL.end`) instead of guessing screen coordinates.

## 5. Cut Before the Word, Hit on the Pause
- Visual cuts land **2 frames before** the opening word of the beat (`plan_and_audit.py` enforces this automatically).
- Visual reactions (`cueProgress(globalFrame, "word", { leadFrames: 2 })`) anticipate the spoken stress word slightly so audio and picture lock naturally.
- Crisp pop/click SFX shift off stressed consonants when overlapping speech (`sfx_studio.py` auto-ducks or shifts).

## 6. Lighting & Depth Create Hierarchy
- Never light a full frame flatly. Use `drawLightVeil()` with practical light pools, directional rim highlights (`rimSide`), and blurred foreground silhouettes (`Foreground`) where appropriate.
- Keep backgrounds slightly lower contrast than the hero character or primary kinetic graphic.
