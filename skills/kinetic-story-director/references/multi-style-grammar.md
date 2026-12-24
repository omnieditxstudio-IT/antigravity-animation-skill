# Multi-Style Grammar: Never Repeat One Theme Across a Full Video

Robotic explainers repeat the exact same background, character pose, and card layout for 45 seconds. Great human-directed explainers shift visual register intentionally as the story shifts gears—while keeping **one shared color palette and typography family** so the film still feels unified.

## The 6 Style Registers & When to Use Each

| Style ID | Visual Language | Best Narrative Role | Transition Into It |
| --- | --- | --- | --- |
| `character-acting` | Staged perspective room/world, practical light pools, 2-bone IK character acting with props | Relatable human moment, emotional reaction, problem setup, comedic callback | `whip_pan` or `iris_wipe` |
| `editorial-motion` | Dark/matte grid, animated spline/bar charts, highlighter sweeps, sleek UI callouts | Proof, numbers, escalation, comparison, cause-effect metric | `shutter_split` or `flash_cut` |
| `sketch-notebook` | Warm cream/blueprint paper, hand-drawn `rough` strokes drawing on sequentially | Making an abstract mechanism **instantly understandable** ("here is how it actually works") | `paper_tear` or `whip_pan` |
| `collage-25d` | Torn paper cards, masking tape, halftone dots, layered Z-parallax cutouts (or `image-generator` / `flow-connector` art) | Historical fact, surprising twist, cultural contrast, rich real-world metaphor | `paper_tear` or `zoom_through` |
| `spatial-3d` | Software-projected shaded 3D blocks, exploded layers, orbiting depth stacks | System architecture, scale reveal, climax payoff, multi-layer breakdown | `zoom_through` or `flash_cut` |
| `documentary-map` | 3D Orthographic Globe + Albers/Mercator 2.5D relief maps, coastal bathymetry, extruded countries, Great-Circle routes & live HUD | Geopolitics, trade/maritime corridors, expeditions, territorial reach & scale fly-tos | `zoom_through` or `iris_wipe` |

## Dynamic Mixing Rules

1. **Cohesion Anchor (`palette` in `beats.json`):** Define `bgDark`, `bgLight`, `ink`, `accent1`, `accent2` once in `beats.json`. Every style pulls from this shared palette so switching from `character-acting` to `sketch-notebook` to `spatial-3d` feels like one director's film, not random stock clips.
2. **Switch Style on Story Gears:**
   - **Hook (`B1`):** Start in motion (`character-acting` mid-action OR `collage-25d` punch).
   - **Explanation (`B2-B3`):** Shift into `sketch-notebook` or `editorial-motion` so the viewer *understands* the mechanism visually.
   - **Escalation / Twist (`B4`):** Cut to `spatial-3d` or `collage-25d` for depth and scale shock.
   - **Callback / Payoff (`B5`):** Return to `character-acting` (changed state/emotion!) or a bold `editorial-motion` climax card.
3. **Never Stack Identical Shot Sizes:** Pair style shifts with shot-size shifts (`medium` -> `macro_insert` -> `wide` -> `close_up`).
4. **Match-Cut Continuity:** Carry one shared visual color, prop shape, or focal screen coordinate across a transition (`iris_wipe` centered on a phone screen opening into an `editorial-motion` graph!).
