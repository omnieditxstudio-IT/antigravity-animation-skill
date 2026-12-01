/**
 * Example #3: Daylight Non-Robotic Stick-Figure Multi-Style Short
 * Distinct from dark navy bedrooms: bright daylight studio (`drawDaylightStudioStage`),
 * emerald chalkboard (`sketch-notebook`), cream editorial chart (`editorial-motion`),
 * torn-paper collage (`collage-25d`), and airy blue-sky outdoor payoff (`drawOutdoorStage`).
 */

import { anticipateAndGo, clamp, EASING, lerp, spring, SPRING_PRESETS, stagger } from '/engine/core/math.js';
import { drawVignette } from '/engine/core/lighting.js';
import { ACTED_POSES, CHARACTER_LOOKS, drawCharacter, faceAt } from '/engine/core/rig2d.js';
import {
  drawHourglassProp,
  drawLightbulbProp,
  drawSpeechBubble,
  drawStopwatchProp,
} from '/engine/core/props.js';
import {
  drawAnimatedSplineChart,
  drawCollageBackdrop,
  drawDaylightStudioStage,
  drawEditorialBackdrop,
  drawHighlightedHeadline,
  drawNotebookBackdrop,
  drawOutdoorStage,
  drawRoughArrow,
  drawRoughLine,
  drawRoundedBox,
  drawSketchNode,
  drawTornPaperCard,
} from '/engine/core/styles.js';

export function renderBeat(sc) {
  const { ctx, w, h, globalFrame, globalT, beatState, cam, camRig, clock, palette, assets } = sc;
  const { beat, localT } = beatState;

  if (beat.id === 'B1') {
    // Bright Daylight Cream Studio + Towering Giant Task Blocks
    ctx.save();
    camRig.applyParallax(ctx, cam, 1.0);
    const stage = drawDaylightStudioStage(ctx, w, h, globalT, {
      wallTop: '#fbf7ef',
      wallBot: '#ede4d3',
      floorColor: '#dfd3be',
      accent: palette.accent2 || '#10b981',
      horizonY: h * 0.67,
    });

    // Towering stack of heavy task blocks on the right with ground contact shadow
    const towerX = w * 0.68;
    const baseY = stage.horizonY + 110;
    ctx.fillStyle = 'rgba(0,0,0,0.20)';
    ctx.beginPath();
    ctx.ellipse(towerX, baseY + 6, 175, 18, 0, 0, Math.PI * 2);
    ctx.fill();

    const blocks = [
      { label: 'TASK #1', w: 290, h: 120, color: '#cbd5e1' },
      { label: 'DEADLINES', w: 265, h: 115, color: '#94a3b8' },
      { label: 'GIANT GOAL', w: 240, h: 125, color: '#e11d48', text: '#ffffff' },
    ];
    let curY = baseY;
    blocks.forEach((b, idx) => {
      const wobble = Math.sin(localT * 14 + idx * 1.3) * (idx + 1) * 1.2;
      curY -= b.h + 4;
      drawRoundedBox(ctx, towerX - b.w * 0.5 + wobble, curY, b.w, b.h, 14, {
        fill: b.color,
        stroke: '#18181b',
        lineWidth: 4,
      });
      ctx.fillStyle = b.text || '#18181b';
      ctx.font = '900 28px Inter, system-ui, sans-serif';
      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';
      ctx.fillText(b.label, towerX + wobble, curY + b.h * 0.5);
    });

    const cue = clock.cueProgress(globalFrame, 'freeze', { beatId: beat.id, leadFrames: 2, durFrames: 12 });
    const snap = cue > 0 ? anticipateAndGo(cue, { anticipationFrac: 0.22, anticipationAmt: 0.14, overshootAmt: 0.08 }) : 0;

    const pose = {
      ...ACTED_POSES.overwhelmed,
      x: w * 0.30,
      y: stage.horizonY + 115,
      scale: 1.95,
      yaw: 0.45,
      lean: lerp(10, -14, snap),
      headTilt: lerp(6, -10, snap),
      squash: snap < 0 ? -snap : Math.sin(clamp(cue) * Math.PI) * -0.10,
      sway: -snap * 0.9,
      armL: { a: lerp(20, -82, snap), b: lerp(-25, -60, snap) },
      armR: { a: lerp(-26, -102, snap), b: lerp(-32, 54, snap) },
      ...faceAt(localT, [[0, 'worried'], [0.75, 'shocked']], 15),
    };
    const rig = drawCharacter(ctx, pose, CHARACTER_LOOKS.pip, { rimSide: 1, rimColor: '#fed7aa' });
    drawSpeechBubble(ctx, rig.headCenter.x - 10, rig.headCenter.y - 145, 'TOO BIG!', clamp((localT - 0.8) / 0.35), {
      bg: '#ffffff',
      ink: '#18181b',
      tailLeft: true,
    });
    ctx.restore();
  } else if (beat.style === 'sketch-notebook') {
    // Deep Emerald Chalkboard Sketch (bold contrast after bright B1!)
    ctx.save();
    camRig.applyParallax(ctx, cam, 1.0);
    drawNotebookBackdrop(ctx, w, h, {
      paper: palette.bgDark || '#064e3b',
      grid: 'rgba(255,255,255,0.08)',
      margin: 'rgba(249,115,22,0.42)',
    });

    drawSketchNode(ctx, w * 0.16, h * 0.21, w * 0.68, 128, 'MASSIVE PROJECT', clamp(localT / 0.45), {
      fill: '#7f1d1d', stroke: '#fecdd3', textColor: '#ffffff', seed: 11, fontSize: 36,
    });
    const xP = clamp((localT - 0.38) / 0.35);
    drawRoughLine(ctx, w * 0.15, h * 0.20, w * 0.85, h * 0.29, { stroke: '#fb7185', lineWidth: 11, progress: xP, seed: 22 });

    drawRoughArrow(ctx, w * 0.5, h * 0.30, w * 0.5, h * 0.40, { stroke: '#ffffff', lineWidth: 6, progress: clamp((localT - 0.55) / 0.35), seed: 33 });

    drawSketchNode(ctx, w * 0.16, h * 0.41, w * 0.68, 138, 'JUST 2 MINUTES', clamp((localT - 0.72) / 0.45), {
      fill: '#10b981', stroke: '#ffffff', textColor: '#052e16', seed: 44, fontSize: 38,
    });

    const propPop = spring(clamp((localT - 0.88) / 0.45) * 0.7, SPRING_PRESETS.snappy);
    ctx.save();
    ctx.globalAlpha = clamp((localT - 0.88) / 0.25);
    drawStopwatchProp(ctx, w * 0.36, h * 0.65, clamp((localT - 0.88) / 1.3), {
      scale: 1.55 * lerp(0.8, 1, propPop),
      accent: '#f97316',
      label: '2:00',
      labelColor: '#ffffff',
    });
    drawHourglassProp(ctx, w * 0.64, h * 0.65, clamp((localT - 0.88) / 1.3), {
      scale: 1.55 * lerp(0.8, 1, propPop),
      sandColor: '#f97316',
    });
    ctx.restore();
    ctx.restore();
  } else if (beat.style === 'editorial-motion') {
    // Crisp Daylight Magazine Editorial Graph (light background!)
    ctx.save();
    camRig.applyParallax(ctx, cam, 1.0);
    drawEditorialBackdrop(ctx, w, h, globalT, {
      bg: '#faf7f0',
      gridColor: 'rgba(24,24,27,0.06)',
      accent: palette.accent2 || '#10b981',
    });

    drawHighlightedHeadline(ctx, 'CROSS THE START LINE', w * 0.5, h * 0.22, clamp(localT / 0.65), {
      fontSize: 52,
      textColor: '#18181b',
      highlightWord: 'START LINE',
      highlightColor: palette.accent1 || '#f97316',
      highlightTextColor: '#ffffff',
    });

    const chartP = clamp((localT - 0.15) / 1.4);
    drawAnimatedSplineChart(
      ctx,
      w * 0.12, h * 0.38, w * 0.76, h * 0.29,
      [0.10, 0.18, 0.42, 0.74, 0.90, 0.97],
      chartP,
      {
        stroke: palette.accent2 || '#10b981',
        fillBottom: 'rgba(16,185,129,0.20)',
        axisColor: 'rgba(24,24,27,0.14)',
        label: '+90% MOMENTUM',
      }
    );

    if (assets.rocket) {
      const rP = EASING.entranceSharp(clamp((localT - 0.8) / 1.0));
      const ry = lerp(h * 0.66, h * 0.33, rP);
      ctx.save();
      ctx.translate(w * 0.25, ry);
      ctx.rotate(-0.18);
      ctx.drawImage(assets.rocket, -68, -68, 136, 136);
      ctx.restore();
    }
    ctx.restore();
  } else if (beat.style === 'collage-25d') {
    // Rich Burgundy-Charcoal Collage contrasting bright B3 & B5
    ctx.save();
    camRig.applyParallax(ctx, cam, 0.78);
    drawCollageBackdrop(ctx, w, h, { bg: '#23141a', halftoneAlpha: 0.14 });
    ctx.restore();

    const cards = [
      { title: 'PLANNING', sub: 'stuck in doubt', asset: assets.clock, x: w * 0.12, y: h * 0.20, rot: -4, fill: '#f5efe2', depth: 0.95 },
      { title: 'ACTION!', sub: '2 min sprint', asset: assets.target, x: w * 0.40, y: h * 0.44, rot: 3, fill: '#d1fae5', depth: 1.12 },
    ];
    cards.forEach((c, idx) => {
      const u = stagger(localT, idx, 0.28, 0.45);
      const pop = spring(u * 0.7, SPRING_PRESETS.bouncy);
      ctx.save();
      camRig.applyParallax(ctx, cam, c.depth);
      ctx.translate(c.x + 250, c.y + 130 + (1 - u) * 90);
      ctx.scale(lerp(0.75, 1, pop), lerp(0.75, 1, pop));
      ctx.translate(-(c.x + 250), -(c.y + 130));
      drawTornPaperCard(ctx, c.x, c.y, 500, 240, { fill: c.fill, rotDeg: c.rot, seed: 50 + idx * 7, tape: true });
      ctx.save();
      ctx.translate(c.x + 250, c.y + 120);
      ctx.rotate((c.rot * Math.PI) / 180);
      if (c.asset) ctx.drawImage(c.asset, -210, -56, 112, 112);
      ctx.fillStyle = '#18181b';
      ctx.font = '900 44px Inter, system-ui, sans-serif';
      ctx.textAlign = 'left';
      ctx.textBaseline = 'middle';
      ctx.fillText(c.title, -70, -18);
      ctx.fillStyle = idx === 1 ? '#047857' : '#64748b';
      ctx.font = '700 24px Inter, system-ui, sans-serif';
      ctx.fillText(c.sub, -70, 26);
      ctx.restore();
      ctx.restore();
    });
  } else {
    // B5 Outdoor Daylight Sky Payoff — Pip leaps onto green START block with tangerine lightbulb!
    ctx.save();
    camRig.applyParallax(ctx, cam, 1.0);
    const stage = drawOutdoorStage(ctx, w, h, globalT, { horizonY: h * 0.67 });

    // Clean emerald step block
    const blockY = stage.horizonY + 25;
    drawRoundedBox(ctx, w * 0.56, blockY, 270, 105, 16, { fill: '#10b981', stroke: '#064e3b', lineWidth: 4 });
    ctx.fillStyle = '#ffffff';
    ctx.font = '900 32px Inter, system-ui, sans-serif';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillText('2-MIN START', w * 0.56 + 135, blockY + 52);

    const cue = clock.cueProgress(globalFrame, 'flow', { beatId: beat.id, leadFrames: 2, durFrames: 14 });
    const leap = cue > 0 ? anticipateAndGo(cue, { anticipationFrac: 0.22, anticipationAmt: 0.16, overshootAmt: 0.10 }) : 0;

    const pose = {
      ...ACTED_POSES.eureka_point,
      x: w * 0.36,
      y: stage.horizonY + 125,
      scale: 1.98,
      yaw: 0.34,
      lean: lerp(4, -7, leap),
      jumpY: leap > 0 ? -Math.sin(clamp(leap) * Math.PI) * 34 : 0,
      squash: leap < 0 ? -leap : Math.sin(clamp(cue) * Math.PI) * -0.12,
      sway: -leap * 0.75,
      armR: { a: lerp(-58, -126, leap), b: lerp(-40, -14, leap) },
      handR: 'open',
      ...faceAt(localT, [[0, 'focused'], [0.45, 'happy']], 73),
    };
    const rig = drawCharacter(ctx, pose, CHARACTER_LOOKS.pip, { rimSide: 1, rimColor: '#fef08a' });
    drawLightbulbProp(ctx, rig.armR.end.x + 8, rig.armR.end.y - 26, globalT, { scale: 1.45, lit: 1, color: '#f97316' });
    ctx.restore();
  }

  drawVignette(ctx, w, h, 0.16);
}
