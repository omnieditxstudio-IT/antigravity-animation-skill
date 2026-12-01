# Multi-Style Scene Recipes & AI Cutout Integration

## Staggered Card / Node Choreography
Never reveal 3 cards on frame 0 simultaneously:
```js
for (let i = 0; i < items.length; i++) {
  const u = stagger(localT, i, 0.11, 0.42);
  const pop = spring(u * 0.65, SPRING_PRESETS.snappy);
  // scale/translate using `pop`, opacity resolving early in first 4 frames
}
```

## Integrating Optional AI Cutouts (`collage-25d`)
When a beat genuinely benefits from a custom illustrated prop or historical cutout:
1. Generate **one clean cutout per planned shot** (prefer solid high-contrast or transparent background) via Antigravity's `image-generator` or `flow-generate`.
2. Save under `<project>/assets/<name>.png` and register in `beats.json` -> `"assets": { "heroObj": "assets/hero.png" }`.
3. In `scenes.js`, composite `sc.assets.heroObj` inside a `drawTornPaperCard()` frame or across parallax depths (`0.7`, `1.0`, `1.3`) with subtle 12fps cutout snap:
   ```js
   const steppedT = Math.floor(localT * 12) / 12;
   const tilt = Math.sin(steppedT * 3) * 0.03;
   ```

## Spatial-3D Exploded Layer Pattern
Use `drawBox3D()` with `stagger()` and spring separation to show complex ideas becoming simple:
- Start layers compressed together (`y = 0`), then spring-explode vertically (`-140, 0, +140`) on the payoff word.
- Highlight the active layer in `palette.accent1` while keeping supporting layers cool/muted so focus stays unmistakable.
