# Visual & Motion QA Checklist

Reject and fix the affected beat immediately if ANY item fails:

## Storyboard Checks (`out/storyboard.jpg` + `out/board/*.png`)
- [ ] **One-second read:** At mobile thumbnail scale, the visual metaphor of each beat is unmistakable without needing to read tiny text.
- [ ] **No same-style streak:** Adjacent beats visibly shift visual register (`character-acting`, `sketch-notebook`, `editorial-motion`, `collage-25d`, `spatial-3d`) while sharing the unified palette.
- [ ] **Safe zones clear:** For `9:16`, captions and focal graphics avoid the top `150px`, bottom `340px`, and far-right `135px` platform UI strips.
- [ ] **No floating anatomy/props:** Standing characters and desks sit on visible floor planes with contact shadows. Props match hand endpoints.
- [ ] **Contrast & lighting:** Hero subject/face pops above background luminance; no dark limbs disappearing into dark walls.

## Motion Flipbook Checks (`out/motion_grid.jpg`)
- [ ] **Visible change across enter/act/settle:** Early, middle, and late frames of every beat show clear pose, camera, or graphic progression.
- [ ] **Natural anticipation & follow-through:** Action beats do not jump mechanically or stay rigid across consecutive samples.
- [ ] **Clean transitions:** `paper_tear`, `whip_pan`, `shutter_split`, `zoom_through`, and `iris_wipe` frames show intentional masking/streaks with zero blank white/black glitches.

## Technical Export Checks (`out/render_qa.json`)
- [ ] `passed == true`
- [ ] `freezes == []`
- [ ] `blacks == []`
- [ ] `abs(video_duration - audio_duration) <= 0.5s`
