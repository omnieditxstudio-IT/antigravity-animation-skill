/**
 * 12-Beat Multi-Style 60s Short: "Why Your Brain Ambushes You at 2 AM"
 * Alternates across all 5 styles (`character-acting`, `collage-25d`, `editorial-motion`,
 * `sketch-notebook`, `spatial-3d`) locked to word timestamps & anti-robotic physics.
 */

import { anticipateAndGo, clamp, EASING, lerp, spring, SPRING_PRESETS, stagger } from '/engine/core/math.js';
import { colorWithAlpha, drawDustMotes, drawLightVeil, drawVignette } from '/engine/core/lighting.js';
import { ACTED_POSES, CHARACTER_LOOKS, drawCharacter, faceAt } from '/engine/core/rig2d.js';
import {
  drawAnimatedSplineChart,
  drawBox3D,
  drawCollageBackdrop,
  drawDeskProp,
  drawEditorialBackdrop,
  drawHighlightedHeadline,
  drawNotebookBackdrop,
  drawRoomStage,
  drawRoughArrow,
  drawRoughEllipse,
  drawRoughLine,
  drawRoundedBox,
  drawSketchNode,
  drawTornPaperCard,
} from '/engine/core/styles.js';

export function renderBeat(sc) {
  const { ctx, w, h, beatState } = sc;
  switch (beatState.beat.id) {
    case 'B1': renderB1Hook(sc); break;
    case 'B2': renderB2CollageFlashback(sc); break;
    case 'B3': renderB3BlushCloseUp(sc); break;
    case 'B4': renderB4Lunch404(sc); break;
    case 'B5': renderB5NotFunnySketch(sc); break;
    case 'B6': renderB6Amygdala3D(sc); break;
    case 'B7': renderB7BlueprintLoop(sc); break;
    case 'B8': renderB8MemoryVolumeChart(sc); break;
    case 'B9': renderB9RadarCollage(sc); break;
    case 'B10': renderB10PushFight(sc); break;
    case 'B11': renderB11Separate3D(sc); break;
    case 'B12': renderB12SleepCallback(sc); break;
    default: renderB1Hook(sc);
  }
  drawVignette(ctx, w, h, 0.26);
}

// B1: Hook — 2 AM bedroom ambush (character-acting)
function renderB1Hook(sc) {
  const { ctx, w, h, globalFrame, globalT, beatState, cam, camRig, clock, palette } = sc;
  const { beat, localT } = beatState;

  ctx.save();
  camRig.applyParallax(ctx, cam, 1.0);
  const stage = drawRoomStage(ctx, w, h, globalT, {
    horizonY: h * 0.65,
    wallTop: '#0d1326',
    wallBot: '#090d1b',
    skyTop: '#0f172a',
    skyBot: '#312e81',
    sunGlow: '#e2e8f0',
  });

  const deskY = stage.horizonY - 30;
  drawDeskProp(ctx, w * 0.56, deskY, w * 0.34, 24, stage.horizonY + 115);

  const cue = clock.cueProgress(globalFrame, 'ambush', { beatId: beat.id, leadFrames: 2, durFrames: 12 });
  const snap = cue > 0 ? anticipateAndGo(cue, { anticipationFrac: 0.20, anticipationAmt: 0.16, overshootAmt: 0.11 }) : 0;

  // Digital 02:00 alarm clock on nightstand
  const alarmPulse = 0.7 + 0.3 * Math.sin(localT * 10);
  drawRoundedBox(ctx, w * 0.65, deskY - 46, 130, 44, 8, {
    fill: '#111827',
    stroke: cue > 0.2 ? (palette.danger || '#fb7185') : '#334155',
    lineWidth: 2.5,
  });
  ctx.fillStyle = cue > 0.2 ? `rgba(251,113,133,${alarmPulse})` : '#f87171';
  ctx.font = '800 26px monospace';
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.fillText('02:00', w * 0.65 + 65, deskY - 24);

  // Startle lightning sparks behind head on ambush
  if (cue > 0.18) {
    const sparkP = clamp((cue - 0.18) / 0.5);
    ctx.save();
    ctx.strokeStyle = palette.accent1 || '#fbbf24';
    ctx.lineWidth = 4;
    ctx.lineCap = 'round';
    for (let i = 0; i < 5; i++) {
      const a = -2.4 + i * 0.45;
      const r0 = 78 + sparkP * 14;
      const r1 = r0 + 36;
      ctx.globalAlpha = 1 - sparkP * 0.35;
      ctx.beginPath();
      ctx.moveTo(w * 0.42 + Math.cos(a) * r0, stage.horizonY - 210 + Math.sin(a) * r0);
      ctx.lineTo(w * 0.42 + Math.cos(a) * r1, stage.horizonY - 210 + Math.sin(a) * r1);
      ctx.stroke();
    }
    ctx.restore();
  }

  const pose = {
    ...ACTED_POSES.idle_engaged,
    x: w * 0.42,
    y: stage.horizonY + 115,
    scale: 2.0,
    yaw: 0.36,
    lean: lerp(8, -10, snap),
    headTilt: lerp(12, -8, snap),
    squash: snap < 0 ? -snap * 1.1 : Math.sin(clamp(cue) * Math.PI) * -0.14,
    sway: -snap * 0.85,
    armL: { a: lerp(22, -92, snap), b: lerp(-30, -68, snap) },
    armR: { a: lerp(-18, -102, snap), b: lerp(-32, 68, snap) },
    ...faceAt(localT, [[0, 'exhausted'], [0.75, 'shocked']], 7),
  };
  drawCharacter(ctx, pose, CHARACTER_LOOKS.leo, { rimSide: 1, rimColor: cue > 0.2 ? '#fda4af' : '#93c5fd' });

  const alarmLight = { x: w * 0.71, y: deskY - 24, r: 340, color: '#fb7185', glowAlpha: cue > 0.2 ? 0.26 : 0.14 };
  drawLightVeil(ctx, w, h, [stage.windowLight, alarmLight].filter(Boolean), 0.42);
  drawDustMotes(ctx, w, h, globalT, { count: 16, alpha: 0.2 });
  ctx.restore();
}

// B2: Collage Polaroid Flashback with generated spot illustration (collage-25d)
function renderB2CollageFlashback(sc) {
  const { ctx, w, h, beatState, cam, camRig, assets, palette, clock, globalFrame } = sc;
  const { beat, localT } = beatState;

  ctx.save();
  camRig.applyParallax(ctx, cam, 0.78);
  drawCollageBackdrop(ctx, w, h, { bg: '#19171c', halftoneAlpha: 0.12 });
  ctx.restore();

  const steppedT = Math.floor(localT * 12) / 12;
  const popReplay = clock.cueProgress(globalFrame, 'replays', { beatId: beat.id, leadFrames: 2, durFrames: 12 });
  const replaySpring = popReplay > 0 ? spring(popReplay * 0.65, SPRING_PRESETS.bouncy) : 0;

  // Card 1: Peaceful Sleep card pushed slightly aside when flashback hits
  ctx.save();
  camRig.applyParallax(ctx, cam, 0.92);
  const c1In = spring(clamp(localT / 0.55) * 0.7, SPRING_PRESETS.snappy);
  const shiftAway = lerp(0, -160, replaySpring);
  ctx.translate(shiftAway, (1 - c1In) * 80);
  drawTornPaperCard(ctx, w * 0.14, h * 0.16, 460, 190, { fill: '#e0f2fe', rotDeg: -4, seed: 12, tape: true });
  ctx.save();
  ctx.translate(w * 0.14 + 230, h * 0.16 + 95);
  ctx.rotate(-0.07);
  ctx.fillStyle = '#0f172a';
  ctx.font = '900 42px Inter, system-ui, sans-serif';
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.fillText('SLEEP MODE · Zzz', 0, 0);
  ctx.restore();
  ctx.restore();

  // Card 2: Tilted Polaroid featuring the custom editorial spot illustration
  const cardU = clamp((localT - 0.85) / 0.55);
  if (cardU > 0) {
    const pSpring = spring(cardU * 0.75, SPRING_PRESETS.bouncy);
    const rot = -3 + Math.sin(steppedT * 3.1) * 1.1;
    const cw = 720;
    const ch = 800;
    const cx = w * 0.5 - cw * 0.5;
    const cy = h * 0.25;

    ctx.save();
    camRig.applyParallax(ctx, cam, 1.12);
    ctx.translate(w * 0.5, cy + ch * 0.5 + (1 - clamp(cardU * 1.4)) * 120);
    ctx.scale(lerp(0.66, 1, pSpring), lerp(0.66, 1, pSpring));
    ctx.translate(-w * 0.5, -(cy + ch * 0.5));

    drawTornPaperCard(ctx, cx, cy, cw, ch, { fill: '#f5efe2', rotDeg: rot, seed: 44, tape: true });

    ctx.save();
    ctx.translate(w * 0.5, cy + ch * 0.5);
    ctx.rotate((rot * Math.PI) / 180);

    if (assets.awkwardWave) {
      const imgSize = 590;
      ctx.drawImage(assets.awkwardWave, -imgSize * 0.5, -ch * 0.44, imgSize, imgSize);
    }

    // Polaroid bottom caption strip + red REPLAY badge
    ctx.fillStyle = palette.ink || '#1a1625';
    ctx.font = '800 38px "Comic Sans MS", cursive, sans-serif';
    ctx.textAlign = 'center';
    ctx.fillText('"HEY!! ...oh."', 0, ch * 0.37);

    drawRoundedBox(ctx, -cw * 0.44, -ch * 0.44, 210, 52, 10, { fill: '#ef4444', stroke: '#ffffff', lineWidth: 3 });
    ctx.fillStyle = '#ffffff';
    ctx.font = '900 24px Inter, system-ui, sans-serif';
    ctx.textBaseline = 'middle';
    ctx.fillText('● REPLAYING', -cw * 0.44 + 105, -ch * 0.44 + 26);

    ctx.restore();
    ctx.restore();
  }
}

// B3: Close-up blushing burn + 8 YEARS AGO calendar tag (character-acting)
function renderB3BlushCloseUp(sc) {
  const { ctx, w, h, globalT, beatState, cam, camRig, palette, clock, globalFrame } = sc;
  const { beat, localT } = beatState;

  ctx.save();
  camRig.applyParallax(ctx, cam, 1.0);
  const stage = drawRoomStage(ctx, w, h, globalT, { horizonY: h * 0.66, skyTop: '#1e1b4b', skyBot: '#fb7185', sunGlow: '#fecdd3' });

  const burnLevel = EASING.settleSoft(clamp(localT / 1.4));
  const pose = {
    ...ACTED_POSES.overwhelmed,
    x: w * 0.45,
    y: stage.horizonY + 130,
    scale: 2.15,
    yaw: -0.32,
    lean: -4,
    headTilt: 8,
    squash: Math.sin(localT * 5) * 0.02 + 0.04,
    armL: { a: -40, b: -92 },
    armR: { a: 28, b: -94 },
    ...faceAt(localT, [[0, 'worried'], [1.1, 'oops']], 23),
  };
  const rig = drawCharacter(ctx, pose, CHARACTER_LOOKS.leo, { rimSide: -1, rimColor: '#fda4af' });

  // Glowing hot coral blush glow over cheeks + animated heat squiggles
  const hc = rig.headCenter;
  const blushGrad = ctx.createRadialGradient(hc.x, hc.y + 8, 10, hc.x, hc.y + 8, 95);
  blushGrad.addColorStop(0, `rgba(251, 113, 133, ${0.55 * burnLevel})`);
  blushGrad.addColorStop(1, 'rgba(251, 113, 133, 0)');
  ctx.fillStyle = blushGrad;
  ctx.beginPath();
  ctx.arc(hc.x, hc.y + 8, 95, 0, Math.PI * 2);
  ctx.fill();

  ctx.strokeStyle = palette.danger || '#fb7185';
  ctx.lineWidth = 4;
  ctx.lineCap = 'round';
  for (let i = -1; i <= 1; i++) {
    const hx = hc.x + i * 48;
    const hy = hc.y - 95 - ((localT * 45 + (i + 1) * 18) % 50);
    ctx.globalAlpha = 0.7 * burnLevel;
    ctx.beginPath();
    ctx.moveTo(hx, hy);
    ctx.quadraticCurveTo(hx + 10, hy - 14, hx, hy - 28);
    ctx.stroke();
  }
  ctx.globalAlpha = 1;

  // "8 YEARS AGO" stamp badge snapping in on "eight"
  const eightP = clock.cueProgress(globalFrame, 'eight', { beatId: beat.id, leadFrames: 2, durFrames: 12 });
  if (eightP > 0) {
    const sp = spring(eightP * 0.65, SPRING_PRESETS.snappy);
    ctx.save();
    ctx.translate(w * 0.58, h * 0.29);
    ctx.rotate(0.08);
    ctx.scale(lerp(1.4, 1.0, sp), lerp(1.4, 1.0, sp));
    drawRoundedBox(ctx, -165, -42, 330, 84, 14, { fill: '#fef3c7', stroke: '#ef4444', lineWidth: 4 });
    ctx.fillStyle = '#dc2626';
    ctx.font = '900 32px Inter, system-ui, sans-serif';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillText('8 YEARS AGO', 0, 0);
    ctx.restore();
  }

  drawLightVeil(ctx, w, h, [{ x: hc.x, y: hc.y, r: 420, color: '#fb7185', glowAlpha: 0.22 }], 0.34);
  ctx.restore();
}

// B4: Editorial UI 404 — Yesterday's Lunch missing + WHY? sweep (editorial-motion)
function renderB4Lunch404(sc) {
  const { ctx, w, h, globalT, beatState, cam, camRig, palette, clock, globalFrame } = sc;
  const { beat, localT } = beatState;

  ctx.save();
  camRig.applyParallax(ctx, cam, 1.0);
  drawEditorialBackdrop(ctx, w, h, globalT, { bg: palette.bgDark || '#0b1020', accent: palette.accent2 || '#38bdf8' });

  // Search bar pill
  const barPop = spring(clamp(localT / 0.5) * 0.7, SPRING_PRESETS.snappy);
  ctx.save();
  ctx.translate(w * 0.5, h * 0.22);
  ctx.scale(lerp(0.88, 1, barPop), lerp(0.88, 1, barPop));
  drawRoundedBox(ctx, -380, -44, 760, 88, 44, { fill: '#151e34', stroke: '#334155', lineWidth: 2.5 });
  ctx.fillStyle = '#94a3b8';
  ctx.font = '700 30px Inter, system-ui, sans-serif';
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.fillText("SEARCH: YESTERDAY'S LUNCH", 0, 0);
  ctx.restore();

  // Empty wireframe plate spinning gently
  ctx.save();
  ctx.translate(w * 0.5, h * 0.45);
  ctx.rotate(localT * 0.35);
  ctx.strokeStyle = 'rgba(148,163,184,0.35)';
  ctx.setLineDash([16, 12]);
  ctx.lineWidth = 6;
  ctx.beginPath();
  ctx.arc(0, 0, 175, 0, Math.PI * 2);
  ctx.stroke();
  ctx.beginPath();
  ctx.arc(0, 0, 118, 0, Math.PI * 2);
  ctx.stroke();
  ctx.setLineDash([]);
  ctx.restore();

  // 404 Not Found stamp + WHY? highlight
  const notFoundP = clamp((localT - 1.0) / 0.5);
  if (notFoundP > 0) {
    const sp = spring(notFoundP * 0.7, SPRING_PRESETS.bouncy);
    ctx.save();
    ctx.translate(w * 0.5, h * 0.45);
    ctx.scale(lerp(0.6, 1, sp), lerp(0.6, 1, sp));
    drawRoundedBox(ctx, -200, -50, 400, 100, 18, { fill: 'rgba(251,113,133,0.18)', stroke: '#fb7185', lineWidth: 3 });
    ctx.fillStyle = '#fb7185';
    ctx.font = '900 44px Inter, system-ui, sans-serif';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillText('404 · BLANK', 0, 0);
    ctx.restore();
  }

  const whyCue = clock.cueProgress(globalFrame, 'Why', { beatId: beat.id, leadFrames: 2, durFrames: 14 });
  if (whyCue > 0 || localT > 2.6) {
    const wp = Math.max(whyCue, clamp((localT - 2.6) / 0.5));
    drawHighlightedHeadline(ctx, 'MEMORY ERASED. WHY?', w * 0.5, h * 0.68, wp, {
      fontSize: 54,
      highlightWord: 'WHY?',
      highlightColor: palette.accent1 || '#fbbf24',
    });
  }
  ctx.restore();
}

// B5: Notebook — "HARMLESS STORY" slashed by red X (sketch-notebook)
function renderB5NotFunnySketch(sc) {
  const { ctx, w, h, beatState, cam, camRig, palette, clock, globalFrame } = sc;
  const { beat, localT } = beatState;

  ctx.save();
  camRig.applyParallax(ctx, cam, 1.0);
  drawNotebookBackdrop(ctx, w, h, { paper: palette.bgLight || '#f7f2e7' });

  ctx.fillStyle = '#1e293b';
  ctx.font = '800 50px "Comic Sans MS", cursive, sans-serif';
  ctx.textAlign = 'center';
  ctx.fillText('HOW YOUR BRAIN FILED IT:', w * 0.5, h * 0.22);

  drawSketchNode(ctx, w * 0.16, h * 0.34, w * 0.68, 170, 'HARMLESS FUNNY STORY', clamp(localT / 0.8), {
    fill: '#bbf7d0',
    seed: 19,
    fontSize: 36,
  });

  // Draw bold red X across the card when "harmless" hits
  const xCue = clock.cueProgress(globalFrame, 'harmless', { beatId: beat.id, leadFrames: 2, durFrames: 16 });
  const xp = Math.max(xCue, clamp((localT - 2.3) / 0.7));
  if (xp > 0) {
    drawRoughLine(ctx, w * 0.15, h * 0.32, w * 0.85, h * 0.53, { stroke: '#ef4444', lineWidth: 14, progress: clamp(xp * 2), seed: 81 });
    drawRoughLine(ctx, w * 0.85, h * 0.32, w * 0.15, h * 0.53, { stroke: '#ef4444', lineWidth: 14, progress: clamp((xp - 0.45) * 2), seed: 82 });
    if (xp > 0.65) {
      ctx.save();
      ctx.globalAlpha = clamp((xp - 0.65) / 0.35);
      ctx.fillStyle = '#dc2626';
      ctx.font = '900 48px "Comic Sans MS", cursive, sans-serif';
      ctx.fillText('REJECTED!', w * 0.5, h * 0.62);
      ctx.restore();
    }
  }
  ctx.restore();
}

// B6: Spatial-3D — Social Embarrassment + Physical Danger fuse into Threat Alarm
function renderB6Amygdala3D(sc) {
  const { ctx, w, h, globalT, beatState, cam, camRig, palette, clock, globalFrame } = sc;
  const { beat, localT } = beatState;

  ctx.save();
  camRig.applyParallax(ctx, cam, 1.0);
  drawEditorialBackdrop(ctx, w, h, globalT, { bg: '#090d1b', accent: '#fb7185' });

  const alarmCue = clock.cueProgress(globalFrame, 'alarm', { beatId: beat.id, leadFrames: 2, durFrames: 18 });
  const merge = Math.max(EASING.entranceSharp(clamp((localT - 0.8) / 1.4)), alarmCue);
  const cam3d = {
    x: 0,
    y: -15,
    z: -590,
    yawDeg: -18 + Math.sin(localT * 1.1) * 8,
    pitchDeg: 18,
  };

  const offset = lerp(210, 48, merge);
  drawBox3D(ctx, { x: -offset, y: -20, z: 0 }, { w: 180, h: 120, d: 180 }, { x: 0, y: localT * 24 }, cam3d, w, h, {
    color: palette.accent2 || '#38bdf8',
  });
  drawBox3D(ctx, { x: offset, y: -20, z: 0 }, { w: 180, h: 120, d: 180 }, { x: 0, y: -localT * 24 }, cam3d, w, h, {
    color: palette.danger || '#fb7185',
  });

  // Top label pills
  ctx.fillStyle = '#38bdf8';
  ctx.font = '800 28px Inter, system-ui, sans-serif';
  ctx.textAlign = 'center';
  ctx.fillText('SOCIAL SLIP', w * 0.28, h * 0.24);
  ctx.fillStyle = '#fb7185';
  ctx.fillText('PHYSICAL DANGER', w * 0.72, h * 0.24);

  if (merge > 0.65) {
    const bp = clamp((merge - 0.65) / 0.35);
    ctx.globalAlpha = bp;
    drawRoundedBox(ctx, w * 0.5 - 230, h * 0.64, 460, 78, 18, { fill: '#ef4444', stroke: '#ffffff', lineWidth: 3 });
    ctx.fillStyle = '#ffffff';
    ctx.font = '900 34px Inter, system-ui, sans-serif';
    ctx.textBaseline = 'middle';
    ctx.fillText('SAME AMYGDALA ALARM', w * 0.5, h * 0.64 + 39);
  }
  ctx.restore();
}

// B7: Dark Blueprint Sketch — Infinite Unfinished Threat Loop (sketch-notebook)
function renderB7BlueprintLoop(sc) {
  const { ctx, w, h, beatState, cam, camRig, palette } = sc;
  const { localT } = beatState;

  ctx.save();
  camRig.applyParallax(ctx, cam, 1.0);
  // Blueprint paper variant of sketch-notebook
  drawNotebookBackdrop(ctx, w, h, {
    paper: '#0f172a',
    grid: 'rgba(56,189,248,0.12)',
    margin: 'rgba(251,191,36,0.28)',
  });

  ctx.fillStyle = '#38bdf8';
  ctx.font = '800 44px monospace';
  ctx.textAlign = 'center';
  ctx.fillText('UNFINISHED THREAT LOOP', w * 0.5, h * 0.20);

  drawSketchNode(ctx, w * 0.17, h * 0.27, w * 0.66, 120, '1. REPLAY MEMORY', clamp(localT / 0.7), {
    fill: '#1e293b', stroke: '#38bdf8', textColor: '#f8fafc', seed: 31, fontSize: 32,
  });
  drawRoughArrow(ctx, w * 0.5, h * 0.34, w * 0.5, h * 0.42, { stroke: '#fbbf24', lineWidth: 6, progress: clamp((localT - 0.6) / 0.5), seed: 32 });

  drawSketchNode(ctx, w * 0.17, h * 0.43, w * 0.66, 120, '2. TRY TO SOLVE?', clamp((localT - 1.0) / 0.7), {
    fill: '#1e293b', stroke: '#fbbf24', textColor: '#fef08a', seed: 33, fontSize: 32,
  });
  drawRoughArrow(ctx, w * 0.5, h * 0.50, w * 0.5, h * 0.58, { stroke: '#fb7185', lineWidth: 6, progress: clamp((localT - 1.6) / 0.5), seed: 34 });

  drawSketchNode(ctx, w * 0.17, h * 0.59, w * 0.66, 120, '3. STILL UNRESOLVED!', clamp((localT - 2.0) / 0.7), {
    fill: '#3f1521', stroke: '#fb7185', textColor: '#fecdd3', seed: 35, fontSize: 32,
  });

  // Infinite return loop arrow along right side
  const retP = clamp((localT - 2.6) / 0.8);
  drawRoughArrow(ctx, w * 0.86, h * 0.63, w * 0.86, h * 0.31, {
    stroke: '#fb7185', lineWidth: 6, progress: retP, seed: 36,
  });
  ctx.restore();
}

// B8: Editorial Motion Chart — Normal Facts 0% vs Cringe 100% Volume
function renderB8MemoryVolumeChart(sc) {
  const { ctx, w, h, globalT, beatState, cam, camRig, palette } = sc;
  const { localT } = beatState;

  ctx.save();
  camRig.applyParallax(ctx, cam, 1.0);
  drawEditorialBackdrop(ctx, w, h, globalT, { bg: palette.bgDark || '#0b1020', accent: palette.accent1 || '#fbbf24' });

  drawHighlightedHeadline(ctx, 'MEMORY VOLUME OVER TIME', w * 0.5, h * 0.21, clamp(localT / 0.8), {
    fontSize: 48,
    highlightWord: 'VOLUME',
    highlightColor: palette.accent1 || '#fbbf24',
  });

  // Decaying blue line (Normal Facts -> 0)
  drawAnimatedSplineChart(
    ctx,
    w * 0.12, h * 0.34, w * 0.76, h * 0.28,
    [0.86, 0.55, 0.28, 0.12, 0.04, 0.02],
    clamp(localT / 1.8),
    { stroke: palette.accent2 || '#38bdf8', fillBottom: 'rgba(56,189,248,0.10)', label: 'FACTS: 0%' }
  );

  // High-volume cringe line pinned at top (delayed slightly so viewer reads contrast!)
  drawAnimatedSplineChart(
    ctx,
    w * 0.12, h * 0.34, w * 0.76, h * 0.28,
    [0.88, 0.92, 0.95, 0.96, 0.98, 0.99],
    clamp((localT - 1.5) / 1.8),
    { stroke: palette.danger || '#fb7185', fillBottom: 'rgba(251,113,133,0.18)', label: 'CRINGE: 100%' }
  );

  // Animated EQ volume bars on bottom stage
  const eqP = clamp((localT - 2.3) / 0.8);
  if (eqP > 0) {
    ctx.globalAlpha = eqP;
    for (let i = 0; i < 9; i++) {
      const barH = 24 + (Math.sin(localT * 12 + i * 1.1) * 0.5 + 0.5) * 68;
      drawRoundedBox(ctx, w * 0.27 + i * 56, h * 0.73 - barH, 34, barH, 8, {
        fill: i > 6 ? '#fb7185' : '#fbbf24',
      });
    }
  }
  ctx.restore();
}

// B9: Late-night stress radar + torn warning cards (collage-25d)
function renderB9RadarCollage(sc) {
  const { ctx, w, h, beatState, cam, camRig, palette } = sc;
  const { localT } = beatState;

  ctx.save();
  camRig.applyParallax(ctx, cam, 0.82);
  drawCollageBackdrop(ctx, w, h, { bg: '#16131a', halftoneAlpha: 0.12 });
  ctx.restore();

  // Animated sweeping amber/coral radar dish center stage
  ctx.save();
  camRig.applyParallax(ctx, cam, 1.0);
  const rcx = w * 0.5;
  const rcy = h * 0.44;
  const rMax = 270;
  for (const r of [90, 180, rMax]) {
    ctx.strokeStyle = 'rgba(251,191,36,0.28)';
    ctx.lineWidth = 2.5;
    ctx.beginPath();
    ctx.arc(rcx, rcy, r, 0, Math.PI * 2);
    ctx.stroke();
  }
  const sweep = localT * 2.8;
  const grad = ctx.createRadialGradient(rcx, rcy, 10, rcx, rcy, rMax);
  grad.addColorStop(0, 'rgba(251,113,133,0.45)');
  grad.addColorStop(1, 'rgba(251,113,133,0)');
  ctx.fillStyle = grad;
  ctx.beginPath();
  ctx.moveTo(rcx, rcy);
  ctx.arc(rcx, rcy, rMax, sweep - 0.65, sweep);
  ctx.closePath();
  ctx.fill();

  // Radar blip dots
  const blips = [{ a: 0.9, d: 150 }, { a: 2.8, d: 210 }, { a: 4.9, d: 130 }];
  blips.forEach((b) => {
    const bx = rcx + Math.cos(b.a) * b.d;
    const by = rcy + Math.sin(b.a) * b.d;
    ctx.fillStyle = palette.danger || '#fb7185';
    ctx.beginPath();
    ctx.arc(bx, by, 13, 0, Math.PI * 2);
    ctx.fill();
  });
  ctx.restore();

  // Torn paper label cards staggered around radar
  const cards = [
    { txt: 'LATE NIGHT STRESS', x: w * 0.10, y: h * 0.16, rot: -4, fill: '#fef3c7' },
    { txt: 'ERROR SCAN: ON', x: w * 0.44, y: h * 0.64, rot: 3, fill: '#fecdd3' },
  ];
  cards.forEach((c, idx) => {
    const u = stagger(localT, idx, 0.4, 0.5);
    const sp = spring(u * 0.7, SPRING_PRESETS.snappy);
    ctx.save();
    camRig.applyParallax(ctx, cam, 1.15);
    ctx.translate(c.x + 240, c.y + 65 + (1 - u) * 70);
    ctx.scale(lerp(0.75, 1, sp), lerp(0.75, 1, sp));
    ctx.translate(-(c.x + 240), -(c.y + 65));
    drawTornPaperCard(ctx, c.x, c.y, 480, 125, { fill: c.fill, rotDeg: c.rot, seed: 70 + idx, tape: true });
    ctx.save();
    ctx.translate(c.x + 240, c.y + 62);
    ctx.rotate((c.rot * Math.PI) / 180);
    ctx.fillStyle = '#0f172a';
    ctx.font = '900 32px Inter, system-ui, sans-serif';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillText(c.txt, 0, 0);
    ctx.restore();
    ctx.restore();
  });
}

// B10: Leo tries to push the memory away, then drops hands on "Don't fight" (character-acting)
function renderB10PushFight(sc) {
  const { ctx, w, h, globalFrame, globalT, beatState, cam, camRig, clock, palette } = sc;
  const { beat, localT } = beatState;

  ctx.save();
  camRig.applyParallax(ctx, cam, 1.0);
  const stage = drawRoomStage(ctx, w, h, globalT, { horizonY: h * 0.66 });

  const stopCue = clock.cueProgress(globalFrame, 'fight', { beatId: beat.id, leadFrames: 2, durFrames: 14 });
  const pushEffort = 1 - Math.max(stopCue, clamp((localT - 2.3) / 0.5));
  const strainOsc = Math.sin(localT * 18) * 3 * pushEffort;

  // Giant memory block pushing back on the right
  const blockX = w * 0.55 + (1 - pushEffort) * 60 + strainOsc;
  const blockY = stage.horizonY - 290;
  drawRoundedBox(ctx, blockX, blockY, 340, 290, 22, {
    fill: pushEffort > 0.4 ? '#3f1521' : '#1e293b',
    stroke: pushEffort > 0.4 ? (palette.danger || '#fb7185') : '#64748b',
    lineWidth: 5,
  });
  ctx.fillStyle = '#ffffff';
  ctx.font = '900 40px Inter, system-ui, sans-serif';
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.fillText('2018 WAVE', blockX + 170, blockY + 125);
  ctx.fillStyle = pushEffort > 0.4 ? '#fb7185' : '#94a3b8';
  ctx.font = '700 24px Inter, system-ui, sans-serif';
  ctx.fillText(pushEffort > 0.4 ? 'PUSHING BACK' : 'LET GO', blockX + 170, blockY + 178);

  // Leo bracing 2-bone IK legs and pushing with hands until releasing!
  const pose = {
    x: w * 0.34,
    y: stage.horizonY + 115,
    scale: 2.0,
    yaw: 0.58,
    lean: lerp(4, 18, pushEffort),
    headTilt: lerp(-2, 12, pushEffort),
    squash: lerp(0, 0.14, pushEffort),
    armL: { a: lerp(18, -76, pushEffort), b: lerp(-22, -12, pushEffort) },
    armR: { a: lerp(-16, -84, pushEffort), b: lerp(-24, -10, pushEffort) },
    ...faceAt(localT, [[0, 'determined'], [2.1, 'neutral']], 41),
  };
  drawCharacter(ctx, pose, CHARACTER_LOOKS.leo, { rimSide: 1, rimColor: '#fda4af' });

  drawLightVeil(ctx, w, h, [stage.lampLight, stage.windowLight].filter(Boolean), 0.34);
  ctx.restore();
}

// B11: Spatial-3D — Separate Alarm from Archive + PAST DATA pill
function renderB11Separate3D(sc) {
  const { ctx, w, h, globalT, beatState, cam, camRig, palette, clock, globalFrame } = sc;
  const { beat, localT } = beatState;

  ctx.save();
  camRig.applyParallax(ctx, cam, 1.0);
  drawEditorialBackdrop(ctx, w, h, globalT, { bg: '#090d1b', accent: palette.mint || '#34d399' });

  const sepCue = clock.cueProgress(globalFrame, 'separate', { beatId: beat.id, leadFrames: 2, durFrames: 16 });
  const sep = Math.max(spring(Math.max(0, localT - 1.1), SPRING_PRESETS.snappy), sepCue);
  const cam3d = { x: 0, y: 0, z: -570, yawDeg: -16 + Math.sin(localT * 1.2) * 8, pitchDeg: 18 };

  const alarmY = lerp(-40, -175, sep);
  const archiveY = lerp(40, 130, sep);

  drawBox3D(ctx, { x: 0, y: alarmY, z: 0 }, { w: 260, h: 72, d: 200 }, { x: 0, y: localT * 18 }, cam3d, w, h, {
    color: sep > 0.5 ? '#475569' : '#ef4444',
  });
  drawBox3D(ctx, { x: 0, y: archiveY, z: 0 }, { w: 290, h: 78, d: 210 }, { x: 0, y: -localT * 18 }, cam3d, w, h, {
    color: palette.accent1 || '#fbbf24',
  });

  // Clean mint "PAST DATA" badge locking cleanly in top zone
  const labelP = clamp(localT / 0.7);
  ctx.globalAlpha = EASING.entranceSharp(labelP);
  drawRoundedBox(ctx, w * 0.5 - 200, h * 0.14, 400, 74, 37, {
    fill: 'rgba(52, 211, 153, 0.16)',
    stroke: palette.mint || '#34d399',
    lineWidth: 3,
  });
  ctx.fillStyle = palette.mint || '#34d399';
  ctx.font = '900 32px Inter, system-ui, sans-serif';
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.fillText('TAG: PAST DATA', w * 0.5, h * 0.14 + 37);

  // Layer annotations flanking top & bottom with clean clearance
  ctx.globalAlpha = 1;
  ctx.fillStyle = sep > 0.5 ? '#94a3b8' : '#fb7185';
  ctx.font = '800 26px Inter, system-ui, sans-serif';
  ctx.fillText(sep > 0.5 ? 'ALARM (OFF)' : 'ALARM (ACTIVE)', w * 0.5, h * 0.25);
  ctx.fillStyle = palette.accent1 || '#fbbf24';
  ctx.fillText('ARCHIVED MEMORY', w * 0.5, h * 0.77);
  ctx.restore();
}

// B12: Bedroom calm callback — clock turns mint, Leo rests peacefully (character-acting)
function renderB12SleepCallback(sc) {
  const { ctx, w, h, globalFrame, globalT, beatState, cam, camRig, clock, palette } = sc;
  const { beat, localT } = beatState;

  ctx.save();
  camRig.applyParallax(ctx, cam, 1.0);
  const stage = drawRoomStage(ctx, w, h, globalT, {
    horizonY: h * 0.65,
    skyTop: '#1e3a8a',
    skyBot: '#f59e0b',
    sunGlow: '#fde68a',
  });

  const deskY = stage.horizonY - 30;
  drawDeskProp(ctx, w * 0.56, deskY, w * 0.34, 24, stage.horizonY + 115);

  const endCue = clock.cueProgress(globalFrame, 'ended', { beatId: beat.id, leadFrames: 2, durFrames: 14 });
  const calm = Math.max(endCue, clamp((localT - 1.2) / 0.8));

  drawRoundedBox(ctx, w * 0.65, deskY - 46, 130, 44, 8, {
    fill: '#0f172a',
    stroke: calm > 0.4 ? (palette.mint || '#34d399') : '#fbbf24',
    lineWidth: 2.5,
  });
  ctx.fillStyle = calm > 0.4 ? (palette.mint || '#34d399') : '#fbbf24';
  ctx.font = '800 24px monospace';
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.fillText(calm > 0.4 ? 'SAFE' : '02:04', w * 0.65 + 65, deskY - 24);

  const pose = {
    ...ACTED_POSES.idle_engaged,
    x: w * 0.42,
    y: stage.horizonY + 115,
    scale: 2.05,
    yaw: 0.25,
    lean: lerp(4, -2, calm),
    headTilt: lerp(-2, 4, calm),
    squash: Math.sin(localT * 2.1) * 0.025,
    armL: { a: 14, b: -20 },
    armR: { a: -18, b: -30 },
    ...faceAt(localT, [[0, 'focused'], [0.7, 'happy']], 55),
  };
  drawCharacter(ctx, pose, CHARACTER_LOOKS.leo, { rimSide: 1, rimColor: '#fde68a' });

  drawLightVeil(ctx, w, h, [stage.lampLight, stage.windowLight].filter(Boolean), lerp(0.28, 0.48, clamp((localT - 2.6) / 1.5)));
  drawDustMotes(ctx, w, h, globalT, { count: 22, color: '#fef08a', alpha: 0.28 });
  ctx.restore();
}
