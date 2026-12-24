/**
 * Non-Robotic Multi-Style Starter Scene Module.
 * Dispatches dynamically across beat style, visual_layout, stage_world, and beatIndex:
 * - Varied character blocking (side, framing scale, yaw, signed arm reach, actor pool)
 * - Oversized cursor interactions & glassmorphic UI window cards
 * - Concentric radial gauges (replaces robotic floating 3D cubes)
 * - Chalkboard & ruled notebook derivations + 2.5D pinned collage boards
 * Replace or extend per-beat renderers while preserving `export function renderBeat(sc)`.
 */

import { anticipateAndGo, clamp, EASING, lerp, spring, SPRING_PRESETS, stagger } from '/engine/core/math.js';
import { drawDustMotes, drawLightVeil, drawVignette } from '/engine/core/lighting.js';
import { ACTED_POSES, CHARACTER_LOOKS, drawCharacter, faceAt, resolveCharacterBlocking } from '/engine/core/rig2d.js';
import { drawLightbulbProp, drawOversizedCursor } from '/engine/core/props.js';
import {
  drawAnimatedSplineChart,
  drawAppWindowCard,
  drawChalkboardBackdrop,
  drawCollageBackdrop,
  drawCosmosStage,
  drawDaylightStudioStage,
  drawDocumentaryLowerThird,
  drawDocumentaryMap,
  drawDocumentaryStage,
  drawEditorialBackdrop,
  drawEvidenceWallStage,
  drawHighlightedHeadline,
  drawNotebookBackdrop,
  drawOutdoorStage,
  drawPhoneProp,
  drawPinnedCollageGrid,
  drawProductStage,
  drawRadialGaugeCard,
  drawRoomStage,
  drawRoughArrow,
  drawSafeTopBanner,
  drawSketchNode,
  drawSplitRealityStage,
  drawStatSpotlightCard,
  drawStepFlowDiagram,
  drawStorybookStage,
} from '/engine/core/styles.js';

export function renderBeat(sc) {
  const { ctx, w, h, globalFrame, globalT, beatState, cam, camRig, clock, palette } = sc;
  const { beat, localT } = beatState;
  const beatIdx = beatState.beatIndex ?? Number(String(beat.id || '0').replace(/\D/g, '')) % 12;
  const isPortrait = h > w;

  if (beat.style === 'documentary-map') {
    drawDocumentaryMap(ctx, w, h, localT, beat, {
      palette,
      assets: sc.assets,
      cam,
      camRig,
      globalT,
      globalFrame,
      clock,
      duration: beatState.duration,
    });
    if (beat.headline_text) {
      drawSafeTopBanner(ctx, w, beat.headline_text, beat.date_tag || 'MAP THEATER', clamp(localT / 0.45), {
        y: isPortrait ? 150 : 122,
        accent: palette.accent1 || '#fbbf24',
        fontSize: isPortrait ? 44 : 50,
      });
    }
    drawVignette(ctx, w, h, 0.24);
    return;
  }

  ctx.save();
  camRig.applyParallax(ctx, cam, 1.0);

  if (beat.style === 'character-acting') {
    const world = beat.stage_world || 'studio-clean';
    const stage = world === 'dusk-room'
      ? drawRoomStage(ctx, w, h, globalT)
      : world === 'outdoor-city'
        ? drawOutdoorStage(ctx, w, h, globalT)
        : world === 'storybook-twilight'
          ? drawStorybookStage(ctx, w, h, globalT, { accent: palette.accent2 || '#eab308' })
          : world === 'cinema-archive'
            ? drawDocumentaryStage(ctx, w, h, globalT, { accent: palette.accent1 || '#e2a84b', dateTag: beat.date_tag || 'ARCHIVE' })
            : world === 'evidence-wall'
              ? drawEvidenceWallStage(ctx, w, h, globalT, { accent: palette.accent1 || '#ef4444', amber: palette.accent2 || '#f59e0b', caseTag: beat.date_tag || 'EVIDENCE' })
              : world === 'cosmos-lab'
                ? drawCosmosStage(ctx, w, h, globalT, { accent: palette.accent1 || '#14b8a6', gold: palette.accent2 || '#facc15' })
                : world === 'product-stage'
                  ? drawProductStage(ctx, w, h, globalT, { accent: palette.accent1 || '#6366f1', cyan: palette.accent2 || '#22d3ee' })
                  : world === 'chalkboard'
                    ? drawChalkboardBackdrop(ctx, w, h, globalT, { accent: palette.accent1 || '#facc15' })
                    : drawDaylightStudioStage(ctx, w, h, globalT, { accent: palette.accent2 || '#10b981' });

    const isDarkWorld = ['dusk-room', 'storybook-twilight', 'cinema-archive', 'evidence-wall', 'cosmos-lab', 'product-stage', 'chalkboard'].includes(world);
    const block = resolveCharacterBlocking(beatIdx, {
      w,
      h,
      horizonY: stage.horizonY,
      shotSize: beat.shot_size || '',
      side: beat.character_side || '',
      defaultActor: 'aria',
    });

    const cueWord = beat.emphasis_word || 'phone';
    const cueP = clock.cueProgress(globalFrame, cueWord, { beatId: beat.id, leadFrames: 2, durFrames: 14 })
      || clamp((localT - 0.85) / 0.65);
    const act = cueP > 0 ? anticipateAndGo(cueP) : 0;

    // Companion UI window or proof card positioned cleanly opposite the character
    if (beat.headline_text || beat.extracted_metric) {
      drawSafeTopBanner(ctx, w, beat.headline_text || 'KEY MOMENT', beat.date_tag || '', clamp(localT / 0.4), {
        y: isPortrait ? 150 : 124,
        color: isDarkWorld ? '#f8fafc' : '#0f172a',
        accent: palette.accent1 || '#fbbf24',
        pillBg: isDarkWorld ? 'rgba(15,23,42,0.88)' : 'rgba(255,255,255,0.92)',
        fontSize: isPortrait ? 44 : 52,
      });
    }

    if (block.side !== 'center' && !isPortrait) {
      const cr = block.contentRect;
      drawAppWindowCard(ctx, cr.x, cr.y + 40, cr.w, Math.min(480, cr.h), {
        title: (beat.date_tag || beat.visual_layout || 'LIVE CONTEXT').toUpperCase(),
        badge: beat.extracted_metric || 'ACTIVE',
        accent: palette.accent2 || '#38bdf8',
        progress: clamp(localT / 0.55),
        tSec: globalT,
        rows: [
          { label: beat.headline_text || 'Primary Signal', stat: beat.extracted_metric || '100%', color: palette.accent1 || '#fbbf24', active: cueP > 0.25 },
          { label: beat.emphasis_word ? `Focus: ${beat.emphasis_word}` : 'Next Action', stat: 'Synced', color: palette.mint || '#34d399', active: cueP > 0.55 },
        ],
      });
    }

    const pose = {
      ...ACTED_POSES.present_callout,
      x: block.x,
      y: block.y,
      scale: block.scale,
      yaw: block.yaw,
      lean: lerp(block.reachLeft ? -4 : 4, block.reachLeft ? 8 : -8, clamp(act)),
      squash: Math.sin(globalT * 2.6) * 0.02 + (cueP > 0 && cueP < 0.3 ? 0.08 : 0),
      armL: block.reachLeft ? block.reachArm(act) : block.restArm,
      armR: block.reachLeft ? block.restArm : block.reachArm(act),
      handL: block.reachLeft && cueP > 0.3 ? 'point' : 'open',
      handR: !block.reachLeft && cueP > 0.3 ? 'point' : 'open',
      ...faceAt(localT, [[0, 'curious'], [0.9, 'idea'], [2.0, 'happy']], 17 + beatIdx * 13),
    };
    const activeLook = block.beatLook || (beatIdx === 0 ? CHARACTER_LOOKS.aria : block.look);
    const rig = drawCharacter(ctx, pose, activeLook, { rimSide: block.rimSide });
    const propHand = block.reachLeft ? rig.armL.end : rig.armR.end;
    if (beatIdx % 2 === 0) {
      drawLightbulbProp(ctx, propHand.x + (block.reachLeft ? -10 : 10), propHand.y - 24, globalT, {
        scale: 1.35,
        lit: clamp(0.35 + cueP * 0.65),
        color: palette.accent1 || '#fbbf24',
      });
    } else {
      drawPhoneProp(ctx, propHand.x + (block.reachLeft ? -10 : 10), propHand.y - 10, 1.25, block.reachLeft ? 0.16 : -0.16, {
        notifCount: cueP > 0.3 ? 9 : 1,
      });
    }

    if (isDarkWorld) {
      drawLightVeil(ctx, w, h, [stage.lampLight, stage.windowLight, stage.lanternLight, stage.projectorLight].filter(Boolean), 0.30);
    }
    drawDustMotes(ctx, w, h, globalT, { count: 14, color: isDarkWorld ? '#fff4dc' : '#ffffff' });
  } else if (beat.style === 'sketch-notebook') {
    const isChalk = beat.stage_world === 'chalkboard';
    if (isChalk) {
      drawChalkboardBackdrop(ctx, w, h, globalT, { accent: palette.accent1 || '#facc15' });
    } else {
      drawNotebookBackdrop(ctx, w, h);
    }
    drawSafeTopBanner(ctx, w, beat.headline_text || 'HOW IT WORKS', isChalk ? 'CHALKBOARD INTUITION' : 'MECHANISM', clamp(localT / 0.45), {
      y: isPortrait ? 150 : 124,
      color: isChalk ? '#f8fafc' : '#0f172a',
      accent: palette.accent1 || '#f59e0b',
      pillBg: isChalk ? 'rgba(15,23,42,0.85)' : 'rgba(255,255,255,0.92)',
      fontSize: isPortrait ? 44 : 50,
    });
    const steps = Array.isArray(beat.flow_steps) && beat.flow_steps.length ? beat.flow_steps : ['1. TRIGGER CUE', '2. MECHANISM', '3. OUTCOME'];
    if (beat.visual_layout === 'causal_flow' || steps.length >= 2) {
      drawStepFlowDiagram(ctx, w * 0.10, h * 0.28, w * 0.80, h * 0.46, steps, clamp(localT / 1.5), {
        fill: isChalk ? '#1e332c' : '#fef3c7',
        activeFill: isChalk ? '#27453b' : '#fde68a',
        accent: palette.accent1 || '#f59e0b',
        textColor: isChalk ? '#f8fafc' : '#0f172a',
      });
    } else {
      const p1 = clamp(localT / 0.7);
      const p2 = clamp((localT - 0.55) / 0.55);
      const p3 = clamp((localT - 1.1) / 0.65);
      drawSketchNode(ctx, w * 0.16, h * 0.26, w * 0.68, 130, steps[0], p1, { fill: '#fde68a', seed: 11 });
      drawRoughArrow(ctx, w * 0.5, h * 0.36, w * 0.5, h * 0.44, { stroke: isChalk ? '#f8fafc' : '#1e293b', lineWidth: 5, progress: p2, seed: 22 });
      drawSketchNode(ctx, w * 0.16, h * 0.46, w * 0.68, 130, steps[1] || '2. RESULT', p3, { fill: '#fecdd3', seed: 33 });
    }
  } else if (beat.style === 'editorial-motion') {
    if (beat.visual_layout === 'split_comparison') {
      drawSplitRealityStage(ctx, w, h, globalT, clamp(localT / 0.9), {
        leftBg: palette.bgDark || '#0f172a',
        rightBg: '#24101c',
        leftAccent: palette.accent2 || '#06b6d4',
        rightAccent: palette.accent1 || '#f43f5e',
        leftLabel: beat.split_left || 'BEFORE',
        rightLabel: beat.split_right || 'AFTER',
      });
      drawHighlightedHeadline(ctx, beat.headline_text || 'THE REAL DIFFERENCE', w * 0.5, h * 0.50, clamp((localT - 0.35) / 0.6), {
        fontSize: isPortrait ? 52 : 58,
        highlightWord: beat.emphasis_word || '',
        highlightColor: palette.accent1 || '#fbbf24',
      });
    } else if (beat.visual_layout === 'metric_spotlight' && beat.extracted_metric) {
      drawEditorialBackdrop(ctx, w, h, globalT, { bg: palette.bgDark || '#0f172a', accent: palette.accent2 || '#38bdf8' });
      drawStatSpotlightCard(ctx, w * 0.14, h * 0.30, w * 0.72, h * 0.32, beat.extracted_metric, beat.headline_text || 'KEY METRIC', clamp(localT / 0.8), {
        accent: palette.accent1 || '#fbbf24',
      });
    } else if (beat.visual_layout === 'cursor_walkthrough' || beat.stage_world === 'product-stage') {
      drawEditorialBackdrop(ctx, w, h, globalT, { bg: palette.bgDark || '#0b1020', accent: palette.accent2 || '#38bdf8' });
      drawSafeTopBanner(ctx, w, beat.headline_text || 'WORKFLOW UPGRADE', 'INTERACTIVE DEMO', clamp(localT / 0.4), {
        y: isPortrait ? 150 : 124,
        accent: palette.accent1 || '#fbbf24',
        fontSize: isPortrait ? 44 : 52,
      });
      const clickP = clamp((localT - 0.95) / 0.75);
      const cardX = isPortrait ? w * 0.08 : w * 0.16;
      const cardY = isPortrait ? h * 0.28 : h * 0.26;
      const cardW = isPortrait ? w * 0.84 : w * 0.68;
      const cardH = isPortrait ? h * 0.42 : h * 0.56;
      drawAppWindowCard(ctx, cardX, cardY, cardW, cardH, {
        title: (beat.date_tag || 'STUDIO WORKSPACE').toUpperCase(),
        badge: clickP > 0.2 ? 'OPTIMIZED ✓' : 'MANUAL',
        accent: clickP > 0.2 ? (palette.mint || '#34d399') : (palette.accent1 || '#fbbf24'),
        progress: clamp(localT / 0.55),
        tSec: globalT,
        rows: [
          { label: beat.headline_text || 'Core Workflow Step', stat: clickP > 0.2 ? 'Automated' : 'Pending', color: palette.accent2 || '#38bdf8', active: clickP > 0.2 },
          { label: beat.emphasis_word ? `Trigger: ${beat.emphasis_word}` : 'Instant Output', stat: beat.extracted_metric || '3.2x Faster', color: palette.mint || '#34d399', active: clickP > 0.45 },
        ],
      });
      // Oversized cursor gliding smoothly from bottom-right to click Row 1
      const moveP = EASING.power4Out(clamp(localT / 0.95));
      const cx = lerp(w + 80, cardX + cardW * 0.68, moveP);
      const cy = lerp(h + 80, cardY + 128, moveP);
      drawOversizedCursor(ctx, cx, cy, clickP, { scale: 1.75, rippleColor: palette.accent2 || '#38bdf8' });
    } else {
      drawEditorialBackdrop(ctx, w, h, globalT, { bg: palette.bgDark || '#0f172a', accent: palette.accent2 || '#38bdf8' });
      const chartP = clamp(localT / 1.4);
      drawAnimatedSplineChart(
        ctx,
        w * 0.12,
        h * 0.38,
        w * 0.76,
        h * 0.32,
        [0.18, 0.24, 0.31, 0.54, 0.72, 0.94],
        chartP,
        { stroke: palette.accent1 || '#fbbf24', label: beat.extracted_metric || 'KEY SHIFT' }
      );
      drawHighlightedHeadline(ctx, beat.headline_text || 'KEY INSIGHT', w * 0.5, h * 0.24, clamp((localT - 0.35) / 0.6), {
        fontSize: isPortrait ? 50 : 58,
        highlightWord: beat.emphasis_word || '',
        highlightColor: palette.accent1 || '#fbbf24',
      });
    }
  } else if (beat.style === 'collage-25d') {
    drawCollageBackdrop(ctx, w, h, { bg: palette.bgDark || '#141210', halftoneAlpha: 0.10 });
    drawSafeTopBanner(ctx, w, beat.headline_text || `${beat.id} · EVIDENCE`, beat.date_tag || 'EVIDENCE BOARD', clamp(localT / 0.4), {
      y: isPortrait ? 148 : 122,
      accent: palette.accent1 || '#fbbf24',
      fontSize: isPortrait ? 44 : 52,
    });
    const steps = Array.isArray(beat.flow_steps) && beat.flow_steps.length >= 2
      ? beat.flow_steps.map((s, i) => ({
        title: s,
        sub: `Factor 0${i + 1}`,
        color: [palette.accent2 || '#38bdf8', palette.accent1 || '#fbbf24', palette.mint || '#34d399'][i % 3],
      }))
      : [
        { title: beat.headline_text || 'PRIMARY CLUE', sub: beat.date_tag || 'Observed Proof', color: palette.accent2 || '#38bdf8' },
        { title: beat.emphasis_word || 'TURNING POINT', sub: 'Core Signal', color: palette.accent1 || '#fbbf24' },
        { title: beat.extracted_metric || 'REAL IMPACT', sub: 'Verified Shift', color: palette.mint || '#34d399' },
      ];
    drawPinnedCollageGrid(ctx, w, h, steps, localT, { accent: palette.accent1 || '#fbbf24', tSec: globalT });
    if (beat.date_tag) {
      drawDocumentaryLowerThird(ctx, w, h, beat.date_tag, beat.headline_text || '', clamp((localT - 0.35) / 0.6), {
        accent: palette.accent1 || '#e2a84b',
      });
    }
  } else if (beat.style === 'spatial-3d') {
    const stage = drawProductStage(ctx, w, h, globalT, {
      accent: palette.accent1 || '#fbbf24',
      cyan: palette.accent2 || '#38bdf8',
      horizonY: h * 0.78,
    });
    drawSafeTopBanner(ctx, w, beat.headline_text || 'SYSTEM ARCHITECTURE', 'PRECISION TELEMETRY', clamp(localT / 0.4), {
      y: isPortrait ? 150 : 122,
      accent: palette.accent2 || '#38bdf8',
      fontSize: isPortrait ? 44 : 52,
    });
    // Non-robotic circular radial gauges + optical aperture (replaces spinning plain 3D cubes)
    const gauges = [
      { label: 'SIGNAL 01', pct: 0.74, val: '74%', sub: 'Retention', col: palette.accent2 || '#38bdf8' },
      { label: beat.emphasis_word || 'CORE ENGINE', pct: 0.92, val: beat.extracted_metric || '92%', sub: 'Primary Driver', col: palette.accent1 || '#fbbf24' },
      { label: 'SIGNAL 03', pct: 0.85, val: '85%', sub: 'Compounding', col: palette.mint || '#34d399' },
    ];
    gauges.forEach((g, idx) => {
      const enter = stagger(localT, idx, 0.18, 0.55);
      if (enter <= 0.02) return;
      const sp = spring(enter * 0.85, SPRING_PRESETS.snappy);
      const gx = isPortrait ? w * 0.5 : w * (0.21 + idx * 0.29);
      const gy = isPortrait ? h * (0.28 + idx * 0.24) : h * 0.54;
      const rad = isPortrait ? 78 : (idx === 1 ? 116 : 98);
      ctx.save();
      ctx.globalAlpha = clamp(enter * 1.4);
      ctx.translate(0, (1 - sp) * 42);
      drawRadialGaugeCard(ctx, gx, gy, rad, g.pct * clamp(enter * 1.15), {
        color: g.col,
        label: g.label,
        valueText: g.val,
        subText: g.sub,
        tSec: globalT,
      });
      ctx.restore();
    });
    drawLightVeil(ctx, w, h, [stage.projectorLight].filter(Boolean), 0.24);
    drawDustMotes(ctx, w, h, globalT, { count: 16, color: '#cbd5e1' });
  }

  ctx.restore();
  drawVignette(ctx, w, h, 0.24);
}
