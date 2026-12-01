/**
 * Starter Multi-Style Scene Module.
 * Replace or extend each beat renderer while preserving `export function renderBeat(sc)`.
 */

import { anticipateAndGo, clamp, EASING, lerp, spring, SPRING_PRESETS, stagger } from '/engine/core/math.js';
import { drawDustMotes, drawLightVeil, drawVignette } from '/engine/core/lighting.js';
import { ACTED_POSES, CHARACTER_LOOKS, computeRigGeometry, drawCharacter, faceAt } from '/engine/core/rig2d.js';
import {
  drawAnimatedSplineChart,
  drawBox3D,
  drawCollageBackdrop,
  drawDaylightStudioStage,
  drawDocumentaryStage,
  drawEditorialBackdrop,
  drawHighlightedHeadline,
  drawNotebookBackdrop,
  drawOutdoorStage,
  drawPhoneProp,
  drawRoomStage,
  drawRoughArrow,
  drawSketchNode,
  drawStorybookStage,
  drawTornPaperCard,
} from '/engine/core/styles.js';

export function renderBeat(sc) {
  const { ctx, w, h, globalFrame, globalT, beatState, cam, camRig, clock, palette } = sc;
  const { beat, localT } = beatState;

  ctx.save();
  camRig.applyParallax(ctx, cam, 1.0);

  if (beat.style === 'character-acting') {
    const world = sc.beatState.beat.stage_world || 'studio-clean';
    const stage = world === 'dusk-room'
      ? drawRoomStage(ctx, w, h, globalT)
      : world === 'outdoor-city'
        ? drawOutdoorStage(ctx, w, h, globalT)
        : world === 'storybook-twilight'
          ? drawStorybookStage(ctx, w, h, globalT, { accent: palette.accent2 || '#eab308' })
          : world === 'cinema-archive'
            ? drawDocumentaryStage(ctx, w, h, globalT, { accent: palette.accent1 || '#e2a84b', dateTag: beat.date_tag || 'ARCHIVE' })
            : drawDaylightStudioStage(ctx, w, h, globalT, { accent: palette.accent2 || '#10b981' });
    const react = clock.cueProgress(globalFrame, 'phone', { beatId: beat.id, leadFrames: 2, durFrames: 12 });
    const crouch = react > 0 ? anticipateAndGo(react) : 0;
    const pose = {
      ...ACTED_POSES.idle_engaged,
      x: w * 0.48,
      y: stage.horizonY + 180,
      scale: 2.1,
      yaw: 0.35,
      squash: crouch * 0.14 - Math.sin(react * Math.PI) * 0.18,
      armR: { a: lerp(-30, -82, crouch), b: lerp(-50, -30, crouch) },
      ...faceAt(localT, [[0, 'curious'], [0.9, 'shocked']]),
    };
    const rig = drawCharacter(ctx, pose, CHARACTER_LOOKS.aria, { rimSide: 1 });
    drawPhoneProp(ctx, rig.armR.end.x, rig.armR.end.y, 1.4, -0.25, { notifCount: react > 0.3 ? 9 : 1 });
    const isDarkWorld = world === 'dusk-room' || world === 'storybook-twilight' || world === 'cinema-archive';
    if (isDarkWorld) {
      drawLightVeil(ctx, w, h, [stage.lampLight, stage.windowLight, stage.lanternLight, stage.projectorLight].filter(Boolean), 0.32);
    }
    drawDustMotes(ctx, w, h, globalT, { count: 14, color: isDarkWorld ? '#fff4dc' : '#ffffff' });
  } else if (beat.style === 'sketch-notebook') {
    drawNotebookBackdrop(ctx, w, h);
    const p1 = clamp(localT / 0.7);
    const p2 = clamp((localT - 0.55) / 0.55);
    const p3 = clamp((localT - 1.1) / 0.65);
    drawSketchNode(ctx, w * 0.16, h * 0.25, w * 0.68, 130, '1. RED BADGE CUE', p1, { fill: '#fde68a', seed: 11 });
    drawRoughArrow(ctx, w * 0.5, h * 0.34, w * 0.5, h * 0.43, { stroke: '#1e293b', lineWidth: 5, progress: p2, seed: 22 });
    drawSketchNode(ctx, w * 0.16, h * 0.44, w * 0.68, 130, '2. DOPAMINE LOOP', p3, { fill: '#fecdd3', seed: 33 });
  } else if (beat.style === 'editorial-motion') {
    drawEditorialBackdrop(ctx, w, h, globalT, { accent: palette.accent2 || '#38bdf8' });
    const chartP = clamp(localT / 1.4);
    drawAnimatedSplineChart(
      ctx,
      w * 0.12,
      h * 0.38,
      w * 0.76,
      h * 0.28,
      [0.18, 0.24, 0.31, 0.54, 0.72, 0.94],
      chartP,
      { stroke: palette.accent1 || '#fbbf24', label: '20 MIN LOST' }
    );
    drawHighlightedHeadline(ctx, 'COST PER GLANCE', w * 0.5, h * 0.26, clamp((localT - 0.6) / 0.6), {
      fontSize: 64,
      highlightWord: 'GLANCE',
      highlightColor: palette.accent1 || '#fbbf24',
    });
  } else if (beat.style === 'collage-25d') {
    drawCollageBackdrop(ctx, w, h, { bg: palette.bgDark || '#1b1917', halftoneAlpha: 0.12 });
    const pop = spring(clamp(localT / 0.55) * 0.7, SPRING_PRESETS.snappy);
    ctx.translate(w * 0.5, h * 0.44);
    ctx.scale(lerp(0.8, 1, pop), lerp(0.8, 1, pop));
    ctx.translate(-w * 0.5, -h * 0.44);
    drawTornPaperCard(ctx, w * 0.14, h * 0.30, w * 0.72, h * 0.24, { fill: palette.bgLight || '#f5efe2', rotDeg: -3, seed: 44, tape: true });
    ctx.fillStyle = palette.ink || '#161822';
    ctx.font = '900 46px Inter, system-ui, sans-serif';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillText(beat.id + ' · COLLAGE', w * 0.5, h * 0.42);
  } else if (beat.style === 'spatial-3d') {
    drawEditorialBackdrop(ctx, w, h, globalT, { bg: '#090d1a', accent: '#a78bfa' });
    const cam3d = { x: 0, y: -30, z: -560, yawDeg: -22 + Math.sin(localT * 0.9) * 8, pitchDeg: 18 };
    const sep = spring(Math.max(0, localT - 0.25), SPRING_PRESETS.snappy);
    for (let i = 0; i < 3; i++) {
      const st = stagger(localT, i, 0.1, 0.45);
      const yPos = lerp(120, -140 + i * 140, sep) + (1 - st) * 90;
      drawBox3D(
        ctx,
        { x: 0, y: yPos, z: 0 },
        { w: 260, h: 52, d: 220 },
        { x: 0, y: localT * 18 + i * 6 },
        cam3d,
        w,
        h,
        { color: i === 0 ? (palette.accent1 || '#fbbf24') : '#38bdf8' }
      );
    }
  }

  ctx.restore();
  drawVignette(ctx, w, h, 0.28);
}
