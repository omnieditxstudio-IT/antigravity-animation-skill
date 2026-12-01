# Acting Dictionary & Physical Beat Recipes

## Available Expressions (`faceAt`)
`neutral`, `happy`, `curious`, `shocked`, `smug`, `worried`, `focused`, `determined`, `skeptical`, `idea`, `oops`, `exhausted`.

## Core Physical Reactions

### 1. Startled / Realization Beat
- `0.00–0.12s`: Anticipation dip (`squash: +0.14`, `lean: +8`, `headTilt: +6`)
- `0.12–0.28s`: Launch (`squash: -0.14`, `jumpY: -18`, `expr: 'shocked'`, hands flare upward)
- `0.28–0.50s`: Overshoot settle (`squash: +0.06` -> `0`, `sway` decays from `-0.8` -> `0`)

### 2. Idea / Eureka Pop
- Anchor 2 frames before the payoff word with `clock.cueProgress(globalFrame, word, { leadFrames: 2, durFrames: 10 })`.
- Transition from `ACTED_POSES.curious_lean` (`expr: 'curious'`) -> `ACTED_POSES.eureka_point` (`expr: 'idea'`, `armR` sweeps up to `-128 deg`, `handR: 'point'`).

### 3. Walking With Weight (`ACTED_POSES.walking_step`)
- Drive `phase = localT * 7.5`.
- Pair `footLOffset` / `footROffset` with opposite arm swing, 5-7 deg forward `lean`, and slight `squash` dip on each plant.
- Match horizontal world travel `x += speed * localT` to `stride * phase` speed so feet never skate on the floor.

### 4. Practical Lighting & Rim Contrast
- Always pass `rimSide: 1` (or `-1`) matching the nearest window/lamp light in `drawRoomStage()`.
- Follow with `drawLightVeil(ctx, w, h, lights, 0.32)` so the character face remains the highest-contrast focal point.
