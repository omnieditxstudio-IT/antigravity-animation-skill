/**
 * Example #3: Non-Robotic Expressive Stick-Figure Multi-Style Short
 * Showcases `CHARACTER_LOOKS.pip` (`stick-expressive`), animated props (`props.js`),
 * shared SVG vector resources (`/shared-assets/props/*.svg`), and 4 visual styles.
 */

import { anticipateAndGo, clamp, EASING, lerp, spring, SPRING_PRESETS, stagger } from '/engine/core/math.js';
import { drawDustMotes, drawLightVeil, drawVignette } from '/engine/core/lighting.js';
import { ACTED_POSES, CHARACTER_LOOKS, drawCharacter, faceAt } from '/engine/core/rig2d.js';
import {
  drawCoffeeMugProp,
  drawHourglassProp,
  drawLaptopProp,
  drawLightbulbProp,
  drawSpeechBubble,
  drawStopwatchProp,
} from '/engine/core/props.js';
import {
  drawAnimatedSplineChart,
  drawCollageBackdrop,
  drawDeskProp,
  drawEditorialBackdrop,
  drawHighlightedHeadline,
  drawNotebookBackdrop,
  drawRoomStage,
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
    ctx.save();
    camRig.applyParallax(ctx, cam, 1.0);
    const stage = drawRoomStage(ctx, w, h, globalT, { horizonY: h * 0.65 });
    const deskY = stage.horizonY - 34;
    drawDeskProp(ctx, w * 0.52, deskY, w * 0.40, 24, stage.horizonY + 120);
    drawLaptopProp(ctx, w * 0.69, deskY - 4, globalT, { scale: 1.45, alert: true });
    drawCoffeeMugProp(ctx, w * 0.85, deskY - 14, globalT, { scale: 1.15, mugColor: palette.accent1 || '#fbbf24' });

    const cue = clock.cueProgress(globalFrame, 'freeze', { beatId: beat.id, leadFrames: 2, durFrames: 12 });
    const snap = cue > 0 ? anticipateAndGo(cue, { anticipationFrac: 0.20, anticipationAmt: 0.14, overshootAmt: 0.08 }) : 0;

    const pose = {
      ...ACTED_POSES.overwhelmed,
      x: w * 0.38,
      y: stage.horizonY + 120,
      scale: 2.0,
      yaw: 0.42,
      lean: lerp(6, -12, snap),
      headTilt: lerp(6, -9, snap),
      squash: snap < 0 ? -snap : Math.sin(clamp(cue) * Math.PI) * -0.10,
      sway: -snap * 0.9,
      armL: { a: lerp(18, -86, snap), b: lerp(-25, -62, snap) },
      armR: { a: lerp(-24, -104, snap), b: lerp(-30, 56, snap) },
      ...faceAt(localT, [[0, 'worried'], [0.85, 'shocked']], 15),
    };
    const rig = drawCharacter(ctx, pose, CHARACTER_LOOKS.pip, { rimSide: 1, rimColor: '#fda4af' });
    drawSpeechBubble(ctx, rig.headCenter.x - 45, rig.headCenter.y - 145, 'TOO BIG!', clamp((localT - 0.9) / 0.35), {
      bg: '#fffbf2',
      ink: '#1c1427',
      tailLeft: false,
    });

    drawLightVeil(ctx, w, h, [stage.lampLight, stage.windowLight, { x: w * 0.69, y: deskY - 40, r: 300, color: '#fb7185', glowAlpha: 0.18 }].filter(Boolean), 0.34);
    drawDustMotes(ctx, w, h, globalT, { count: 18 });
    ctx.restore();
  } else if (beat.style === 'sketch-notebook') {
    ctx.save();
    camRig.applyParallax(ctx, cam, 1.0);
    drawNotebookBackdrop(ctx, w, h, { paper: palette.bgLight || '#fffbf2' });

    drawSketchNode(ctx, w * 0.16, h * 0.22, w * 0.68, 130, 'MASSIVE PROJECT', clamp(localT / 0.45), {
      fill: '#fecdd3', seed: 11, fontSize: 36,
    });
    const xP = clamp((localT - 0.38) / 0.35);
    drawRoughLine(ctx, w * 0.15, h * 0.21, w * 0.85, h * 0.30, { stroke: '#ef4444', lineWidth: 10, progress: xP, seed: 22 });

    drawRoughArrow(ctx, w * 0.5, h * 0.31, w * 0.5, h * 0.41, { stroke: '#1c1427', lineWidth: 6, progress: clamp((localT - 0.55) / 0.35), seed: 33 });

    drawSketchNode(ctx, w * 0.16, h * 0.42, w * 0.68, 140, 'JUST 2 MINUTES', clamp((localT - 0.72) / 0.45), {
      fill: '#bbf7d0', seed: 44, fontSize: 38,
    });

    // Live stopwatch + hourglass on bottom sketch tray
    const propPop = spring(clamp((localT - 0.88) / 0.45) * 0.7, SPRING_PRESETS.snappy);
    ctx.save();
    ctx.globalAlpha = clamp((localT - 0.88) / 0.25);
    drawStopwatchProp(ctx, w * 0.36, h * 0.66, clamp((localT - 0.88) / 1.3), { scale: 1.55 * lerp(0.8, 1, propPop), accent: '#34d399', label: '2:00' });
    drawHourglassProp(ctx, w * 0.64, h * 0.66, clamp((localT - 0.88) / 1.3), { scale: 1.55 * lerp(0.8, 1, propPop), sandColor: '#fbbf24' });
    ctx.restore();
    ctx.restore();
  } else if (beat.style === 'editorial-motion') {
    ctx.save();
    camRig.applyParallax(ctx, cam, 1.0);
    drawEditorialBackdrop(ctx, w, h, globalT, { bg: palette.bgDark || '#121622', accent: palette.accent2 || '#2dd4bf' });

    drawHighlightedHeadline(ctx, 'CROSS THE START LINE', w * 0.5, h * 0.22, clamp(localT / 0.65), {
      fontSize: 54,
      highlightWord: 'START LINE',
      highlightColor: palette.accent1 || '#fbbf24',
    });

    const chartP = clamp((localT - 0.15) / 1.4);
    drawAnimatedSplineChart(
      ctx,
      w * 0.12, h * 0.38, w * 0.76, h * 0.29,
      [0.10, 0.18, 0.42, 0.74, 0.90, 0.97],
      chartP,
      { stroke: palette.accent2 || '#2dd4bf', fillBottom: 'rgba(45,212,191,0.22)', label: '+90% MOMENTUM' }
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
    ctx.save();
    camRig.applyParallax(ctx, cam, 0.78);
    drawCollageBackdrop(ctx, w, h, { bg: '#19171c', halftoneAlpha: 0.12 });
    ctx.restore();

    const cards = [
      { title: 'PLANNING', sub: 'stuck in doubt', asset: assets.clock, x: w * 0.12, y: h * 0.20, rot: -4, fill: '#f5efe2', depth: 0.95 },
      { title: 'ACTION!', sub: '2 min sprint', asset: assets.target, x: w * 0.40, y: h * 0.44, rot: 3, fill: '#fef3c7', depth: 1.12 },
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
      ctx.fillStyle = '#1c1427';
      ctx.font = '900 44px Inter, system-ui, sans-serif';
      ctx.textAlign = 'left';
      ctx.textBaseline = 'middle';
      ctx.fillText(c.title, -70, -18);
      ctx.fillStyle = idx === 1 ? '#059669' : '#64748b';
      ctx.font = '700 24px Inter, system-ui, sans-serif';
      ctx.fillText(c.sub, -70, 26);
      ctx.restore();
      ctx.restore();
    });
  } else {
    // B5 Callback: Pip leaps in sunlit flow state holding glowing lightbulb!
    ctx.save();
    camRig.applyParallax(ctx, cam, 1.0);
    const stage = drawRoomStage(ctx, w, h, globalT, { horizonY: h * 0.65, skyTop: '#1d4ed8', skyBot: '#fbbf24', sunGlow: '#fde68a' });
    const deskY = stage.horizonY - 34;
    drawDeskProp(ctx, w * 0.56, deskY, w * 0.36, 24, stage.horizonY + 120);
    drawLaptopProp(ctx, w * 0.74, deskY - 4, globalT, { scale: 1.4, alert: false, screenColor: '#2dd4bf' });

    const cue = clock.cueProgress(globalFrame, 'flow', { beatId: beat.id, leadFrames: 2, durFrames: 14 });
    const leap = cue > 0 ? anticipateAndGo(cue, { anticipationFrac: 0.22, anticipationAmt: 0.16, overshootAmt: 0.10 }) : 0;

    const pose = {
      ...ACTED_POSES.eureka_point,
      x: w * 0.39,
      y: stage.horizonY + 120,
      scale: 2.05,
      yaw: 0.32,
      lean: lerp(4, -6, leap),
      jumpY: leap > 0 ? -Math.sin(clamp(leap) * Math.PI) * 32 : 0,
      squash: leap < 0 ? -leap : Math.sin(clamp(cue) * Math.PI) * -0.12,
      sway: -leap * 0.75,
      armR: { a: lerp(-58, -132, leap), b: lerp(-40, -14, leap) },
      handR: 'open',
      ...faceAt(localT, [[0, 'focused'], [0.45, 'happy']], 73),
    };
    const rig = drawCharacter(ctx, pose, CHARACTER_LOOKS.pip, { rimSide: 1, rimColor: '#fde68a' });
    drawLightbulbProp(ctx, rig.armR.end.x + 8, rig.armR.end.y - 26, globalT, { scale: 1.45, lit: 1, color: '#fbbf24' });

    drawLightVeil(ctx, w, h, [stage.lampLight, stage.windowLight, { x: rig.armR.end.x, y: rig.armR.end.y - 24, r: 340, color: '#fbbf24', glowAlpha: 0.24 }].filter(Boolean), 0.25);
    drawDustMotes(ctx, w, h, globalT, { count: 24, color: '#fef08a', alpha: 0.32 });
    ctx.restore();
  }

  drawVignette(ctx, w, h, 0.26);
}
