/**
 * Complete 5-Style Proof Demo (`attention-trap-demo`).
 * Demonstrates seamless multi-style switching (`character-acting`, `sketch-notebook`,
 * `editorial-motion`, `collage-25d`, `spatial-3d`) locked to word timestamps & physics.
 */

import { anticipateAndGo, clamp, EASING, lerp, spring, SPRING_PRESETS, stagger } from '/engine/core/math.js';
import { drawDustMotes, drawLightVeil, drawVignette } from '/engine/core/lighting.js';
import { ACTED_POSES, CHARACTER_LOOKS, drawCharacter, faceAt } from '/engine/core/rig2d.js';
import {
  drawAnimatedSplineChart,
  drawBox3D,
  drawCollageBackdrop,
  drawDeskProp,
  drawEditorialBackdrop,
  drawHighlightedHeadline,
  drawNotebookBackdrop,
  drawPhoneProp,
  drawRoomStage,
  drawRoughArrow,
  drawRoughEllipse,
  drawRoundedBox,
  drawSketchNode,
  drawTornPaperCard,
} from '/engine/core/styles.js';

export function renderBeat(sc) {
  const { ctx, w, h, globalFrame, globalT, beatState, cam, camRig, clock, palette } = sc;
  const { beat, localT } = beatState;

  if (beat.id === 'B1') {
    renderHookCharacter(ctx, w, h, globalFrame, globalT, localT, beat, cam, camRig, clock, palette);
  } else if (beat.style === 'sketch-notebook') {
    renderSketchBeat(ctx, w, h, localT, cam, camRig, palette);
  } else if (beat.style === 'editorial-motion') {
    renderEditorialBeat(ctx, w, h, globalT, localT, cam, camRig, palette);
  } else if (beat.style === 'collage-25d') {
    renderCollageBeat(ctx, w, h, localT, cam, camRig, palette);
  } else if (beat.style === 'spatial-3d') {
    renderSpatial3DBeat(ctx, w, h, globalT, localT, cam, camRig, palette);
  } else {
    renderCallbackCharacter(ctx, w, h, globalFrame, globalT, localT, beat, cam, camRig, clock, palette);
  }

  drawVignette(ctx, w, h, 0.28);
}

function renderHookCharacter(ctx, w, h, globalFrame, globalT, localT, beat, cam, camRig, clock, palette) {
  ctx.save();
  camRig.applyParallax(ctx, cam, 1.0);
  const stage = drawRoomStage(ctx, w, h, globalT, { horizonY: h * 0.64 });

  // Grounded desk on the right
  drawDeskProp(ctx, w * 0.56, stage.horizonY - 40, w * 0.36, 26, stage.horizonY + 120);

  // Word-locked anticipation crouch -> startled reaction right before "phone"
  const cue = clock.cueProgress(globalFrame, 'phone', { beatId: beat.id, leadFrames: 2, durFrames: 14 });
  const react = cue > 0 ? anticipateAndGo(cue, { anticipationFrac: 0.22, anticipationAmt: 0.14, overshootAmt: 0.09 }) : 0;

  const pose = {
    ...ACTED_POSES.curious_lean,
    x: w * 0.42,
    y: stage.horizonY + 120,
    scale: 2.05,
    yaw: lerp(0.42, 0.52, react),
    lean: lerp(6, -8, react),
    headTilt: lerp(6, -9, react),
    squash: react < 0 ? -react * 1.1 : Math.sin(clamp(cue) * Math.PI) * -0.10,
    sway: Math.sin(localT * 3.5) * 0.25 - react * 0.6,
    armL: { a: lerp(18, 34, react), b: lerp(-24, -46, react) },
    armR: { a: lerp(-58, -92, react), b: lerp(-52, -32, react) },
    handR: 'open',
    ...faceAt(localT, [[0, 'curious'], [0.65, 'shocked']], 17),
  };
  const rig = drawCharacter(ctx, pose, CHARACTER_LOOKS.aria, { rimSide: 1, rimColor: '#ffd699' });

  // Phone attached cleanly to Aria's solved right hand joint!
  drawPhoneProp(ctx, rig.armR.end.x + 8, rig.armR.end.y - 6, 1.65, -0.24 + react * 0.12, {
    screenColor: palette.accent2 || '#38bdf8',
    notifCount: cue > 0.25 ? 9 : 1,
    glow: true,
  });

  // Practical pools + warm phone face light
  const phoneLight = { x: rig.armR.end.x, y: rig.armR.end.y - 24, r: 340, color: '#38bdf8', glowAlpha: 0.22 };
  drawLightVeil(ctx, w, h, [stage.lampLight, stage.windowLight, phoneLight].filter(Boolean), 0.34);
  drawDustMotes(ctx, w, h, globalT, { count: 22 });
  ctx.restore();

  // Dark blurred foreground framing prop on left corner for cinematic depth
  ctx.save();
  camRig.applyParallax(ctx, cam, 1.38);
  ctx.fillStyle = 'rgba(6, 9, 18, 0.72)';
  ctx.filter = 'blur(8px)';
  ctx.beginPath();
  ctx.ellipse(w * 0.05, h * 0.88, 170, 260, -0.25, 0, Math.PI * 2);
  ctx.fill();
  ctx.restore();
}

function renderSketchBeat(ctx, w, h, localT, cam, camRig, palette) {
  ctx.save();
  camRig.applyParallax(ctx, cam, 1.0);
  drawNotebookBackdrop(ctx, w, h, { paper: palette.bgLight || '#f7f2e7' });

  // Title annotation in upper safe zone
  const headP = clamp(localT / 0.45);
  ctx.save();
  ctx.globalAlpha = EASING.entranceSharp(headP);
  ctx.fillStyle = '#1e293b';
  ctx.font = '800 54px "Comic Sans MS", "Segoe Print", cursive, sans-serif';
  ctx.textAlign = 'center';
  ctx.fillText('THE HABIT LOOP', w * 0.5, h * 0.20);
  ctx.restore();

  const p1 = clamp((localT - 0.10) / 0.55);
  const a1 = clamp((localT - 0.50) / 0.45);
  const p2 = clamp((localT - 0.82) / 0.55);
  const a2 = clamp((localT - 1.25) / 0.45);
  const p3 = clamp((localT - 1.50) / 0.55);

  drawSketchNode(ctx, w * 0.16, h * 0.27, w * 0.68, 126, '1. RED BADGE CUE', p1, { fill: '#fde68a', seed: 11, fontSize: 34 });
  drawRoughArrow(ctx, w * 0.5, h * 0.345, w * 0.5, h * 0.425, { stroke: '#1e293b', lineWidth: 6, progress: a1, seed: 22 });
  drawSketchNode(ctx, w * 0.16, h * 0.435, w * 0.68, 126, '2. DOPAMINE SPIKE', p2, { fill: '#fecdd3', seed: 33, fontSize: 34 });
  drawRoughArrow(ctx, w * 0.5, h * 0.51, w * 0.5, h * 0.59, { stroke: '#1e293b', lineWidth: 6, progress: a2, seed: 44 });
  drawSketchNode(ctx, w * 0.16, h * 0.60, w * 0.68, 126, '3. AUTO SCROLL', p3, { fill: '#bae6fd', seed: 55, fontSize: 34 });

  // Hand-drawn return arrow closing the loop visually
  const loopP = clamp((localT - 1.35) / 0.55);
  drawRoughArrow(ctx, w * 0.85, h * 0.63, w * 0.85, h * 0.31, {
    stroke: '#ef4444',
    lineWidth: 5,
    progress: loopP,
    seed: 91,
  });
  drawRoughEllipse(ctx, w * 0.5, h * 0.47, w * 0.72, 154, {
    stroke: '#ef4444',
    lineWidth: 4.5,
    progress: loopP,
    seed: 93,
  });
  ctx.restore();
}

function renderEditorialBeat(ctx, w, h, globalT, localT, cam, camRig, palette) {
  ctx.save();
  camRig.applyParallax(ctx, cam, 1.0);
  drawEditorialBackdrop(ctx, w, h, globalT, { bg: palette.bgDark || '#0b1020', accent: palette.accent2 || '#38bdf8' });

  const hiP = clamp((localT - 0.18) / 0.65);
  drawHighlightedHeadline(ctx, 'COST PER GLANCE', w * 0.5, h * 0.23, hiP, {
    fontSize: 64,
    highlightWord: 'GLANCE',
    highlightColor: palette.accent1 || '#fbbf24',
  });

  // Big count-up metric card
  const countP = EASING.settleSoft(clamp(localT / 1.4));
  const mins = Math.round(lerp(1, 20, countP));
  const cardPop = spring(Math.max(0, localT - 0.1), SPRING_PRESETS.snappy);
  ctx.save();
  ctx.translate(w * 0.5, h * 0.34);
  ctx.scale(lerp(0.88, 1, cardPop), lerp(0.88, 1, cardPop));
  ctx.fillStyle = palette.accent1 || '#fbbf24';
  ctx.font = '900 112px Inter, system-ui, sans-serif';
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.fillText(`${mins} MIN`, 0, 0);
  ctx.fillStyle = '#94a3b8';
  ctx.font = '600 28px Inter, system-ui, sans-serif';
  ctx.fillText('TO RECOVER DEEP WORK', 0, 74);
  ctx.restore();

  drawAnimatedSplineChart(
    ctx,
    w * 0.12,
    h * 0.47,
    w * 0.76,
    h * 0.23,
    [0.14, 0.18, 0.29, 0.45, 0.76, 0.96],
    clamp((localT - 0.15) / 1.35),
    { stroke: palette.danger || '#fb7185', fillBottom: 'rgba(251,113,133,0.22)', label: 'PEAK COST' }
  );
  ctx.restore();
}

function renderCollageBeat(ctx, w, h, localT, cam, camRig, palette) {
  ctx.save();
  camRig.applyParallax(ctx, cam, 0.75);
  drawCollageBackdrop(ctx, w, h, { bg: '#1b1917', halftoneAlpha: 0.12 });
  ctx.restore();

  // Tactile 12fps cutout snap gives authentic stop-motion paper collage energy
  const steppedT = Math.floor(localT * 12) / 12;
  const cards = [
    { label: 'CHAT', sub: '14 unread', x: w * 0.10, y: h * 0.21, cw: 380, ch: 215, rot: -5, fill: '#f5efe2', accent: '#fb7185', depth: 0.95 },
    { label: 'CODE', sub: 'half written', x: w * 0.48, y: h * 0.37, cw: 410, ch: 225, rot: 4, fill: '#fef3c7', accent: '#38bdf8', depth: 1.08 },
    { label: 'TABS', sub: '29 open', x: w * 0.14, y: h * 0.55, cw: 400, ch: 215, rot: -3, fill: '#e0f2fe', accent: '#fbbf24', depth: 1.18 },
  ];

  cards.forEach((c, idx) => {
    const u = stagger(localT, idx, 0.24, 0.44);
    const pop = spring(u * 0.65, SPRING_PRESETS.bouncy);
    const wobble = Math.sin(steppedT * 3.2 + idx * 2.1) * 1.4;
    // Later cards drift slightly outward as focus fractures
    const splitPhase = clamp((localT - 1.1) / 0.7);
    const splitX = (idx === 1 ? 1 : -1) * EASING.entranceSharp(splitPhase) * 28;

    ctx.save();
    camRig.applyParallax(ctx, cam, c.depth);
    ctx.translate(c.x + c.cw * 0.5 + splitX, c.y + c.ch * 0.5 + (1 - u) * 110);
    ctx.scale(lerp(0.68, 1, pop), lerp(0.68, 1, pop));
    ctx.translate(-(c.x + c.cw * 0.5), -(c.y + c.ch * 0.5));

    drawTornPaperCard(ctx, c.x, c.y, c.cw, c.ch, { fill: c.fill, rotDeg: c.rot + wobble, seed: 40 + idx * 9, tape: true });

    ctx.save();
    ctx.translate(c.x + c.cw * 0.5, c.y + c.ch * 0.5);
    ctx.rotate(((c.rot + wobble) * Math.PI) / 180);
    ctx.fillStyle = '#0f172a';
    ctx.font = '900 54px Inter, system-ui, sans-serif';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillText(c.label, 0, -16);
    drawRoundedBox(ctx, -95, 22, 190, 42, 21, { fill: '#0f172a' });
    ctx.fillStyle = '#ffffff';
    ctx.font = '700 22px Inter, system-ui, sans-serif';
    ctx.fillText(c.sub, 0, 43);
    ctx.restore();

    ctx.restore();
  });

  // Dramatic red editorial "SPLIT!" stamp landing on beat climax
  const stampU = clamp((localT - 1.15) / 0.35);
  if (stampU > 0) {
    const sPop = spring(stampU * 0.7, SPRING_PRESETS.snappy);
    ctx.save();
    ctx.translate(w * 0.52, h * 0.48);
    ctx.rotate(-0.12);
    ctx.scale(lerp(1.5, 1.0, sPop), lerp(1.5, 1.0, sPop));
    ctx.globalAlpha = clamp(stampU * 2.5, 0, 0.94);
    drawRoundedBox(ctx, -200, -44, 400, 88, 12, { fill: '#ef4444', stroke: '#ffffff', lineWidth: 5 });
    ctx.fillStyle = '#ffffff';
    ctx.font = '900 42px Inter, system-ui, sans-serif';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillText('FOCUS SPLIT!', 0, 0);
    ctx.restore();
  }
}

function renderSpatial3DBeat(ctx, w, h, globalT, localT, cam, camRig, palette) {
  ctx.save();
  camRig.applyParallax(ctx, cam, 1.0);
  drawEditorialBackdrop(ctx, w, h, globalT, { bg: '#090d1b', accent: '#a78bfa' });

  const explode = spring(Math.max(0, localT - 0.15), SPRING_PRESETS.snappy);
  const cam3d = {
    x: 0,
    y: -25,
    z: lerp(-620, -540, EASING.settleSoft(clamp(localT / 1.5))),
    yawDeg: -24 + Math.sin(localT * 1.1) * 9,
    pitchDeg: 18,
  };

  const layers = [
    { name: 'NOISE', color: '#334155', baseY: 160 },
    { name: 'FRICTION BARRIER', color: '#38bdf8', baseY: 20 },
    { name: 'DEEP FOCUS', color: palette.accent1 || '#fbbf24', baseY: -150 },
  ];

  layers.forEach((layer, idx) => {
    const st = stagger(localT, idx, 0.12, 0.45);
    const yPos = lerp(idx * 54, layer.baseY, explode) + (1 - st) * 80;
    drawBox3D(
      ctx,
      { x: 0, y: yPos, z: 0 },
      { w: idx === 2 ? 290 : 250, h: 58, d: 210 },
      { x: 0, y: localT * 20 + idx * 8 },
      cam3d,
      w,
      h,
      { color: layer.color, stroke: '#0b1020', lineWidth: 3 }
    );
  });

  // Crisp callout badge cleanly above separated Focus layer (zero overlap)
  const badgeP = clamp((localT - 0.45) / 0.45);
  if (badgeP > 0) {
    ctx.globalAlpha = EASING.entranceSharp(badgeP);
    drawRoundedBox(ctx, w * 0.5 - 240, h * 0.14, 480, 68, 34, {
      fill: 'rgba(251,191,36,0.16)',
      stroke: palette.accent1 || '#fbbf24',
      lineWidth: 2.5,
    });
    ctx.fillStyle = palette.accent1 || '#fbbf24';
    ctx.font = '800 30px Inter, system-ui, sans-serif';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillText('3 SECONDS OF FRICTION', w * 0.5, h * 0.14 + 34);
  }
  ctx.restore();
}

function renderCallbackCharacter(ctx, w, h, globalFrame, globalT, localT, beat, cam, camRig, clock, palette) {
  ctx.save();
  camRig.applyParallax(ctx, cam, 1.0);
  const stage = drawRoomStage(ctx, w, h, globalT, {
    horizonY: h * 0.65,
    skyTop: '#1d4ed8',
    skyBot: '#fbbf24',
    sunGlow: '#fde68a',
  });

  // Desk with phone placed calmly face-down on the surface (visual callback!)
  const deskY = stage.horizonY - 35;
  drawDeskProp(ctx, w * 0.58, deskY, w * 0.34, 24, stage.horizonY + 120);
  drawRoundedBox(ctx, w * 0.68, deskY - 12, 72, 12, 4, { fill: '#1e293b', stroke: '#475569', lineWidth: 2 });

  const cue = clock.cueProgress(globalFrame, 'snaps', { beatId: beat.id, leadFrames: 2, durFrames: 12 });
  const pop = cue > 0 ? anticipateAndGo(cue, { anticipationFrac: 0.2, anticipationAmt: 0.10, overshootAmt: 0.08 }) : 0;

  const pose = {
    ...ACTED_POSES.present_callout,
    x: w * 0.44,
    y: stage.horizonY + 120,
    scale: 2.15,
    yaw: 0.28,
    lean: lerp(4, -5, pop),
    headTilt: lerp(-2, -8, pop),
    squash: pop < 0 ? -pop : Math.sin(clamp(cue) * Math.PI) * -0.07,
    armR: { a: lerp(-50, -124, pop), b: lerp(-35, -18, pop) },
    handR: pop > 0.4 ? 'point' : 'open',
    ...faceAt(localT, [[0, 'focused'], [0.45, 'happy']], 31),
  };
  drawCharacter(ctx, pose, CHARACTER_LOOKS.aria, { rimSide: 1, rimColor: '#fde68a' });

  drawLightVeil(ctx, w, h, [stage.lampLight, stage.windowLight].filter(Boolean), 0.26);
  drawDustMotes(ctx, w, h, globalT, { count: 24, color: '#fef08a', alpha: 0.3 });
  ctx.restore();
}
