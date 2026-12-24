/**
 * Multi-Style Scene Primitives: 5 distinct visual engines on one deterministic frame clock.
 * Styles: `character-acting`, `editorial-motion`, `sketch-notebook`, `collage-25d`, `spatial-3d`.
 */

import { clamp, cutTheCurveOffset, EASING, lerp, seededRnd, spring, SPRING_PRESETS, stagger } from './math.js';
import { colorWithAlpha, drawHalftoneOverlay } from './lighting.js';
import { drawRoughArrow, drawRoughEllipse, drawRoughLine, drawRoughRect } from './rough.js';
import { drawDocumentaryMap, MAP_THEMES } from './maps.js';

export const STYLE_IDS = [
  'character-acting',
  'editorial-motion',
  'sketch-notebook',
  'collage-25d',
  'spatial-3d',
  'documentary-map',
];

export { drawDocumentaryMap, MAP_THEMES };

/** Draw rounded rectangle helper with optional shadow and border. */
export function drawRoundedBox(ctx, x, y, w, h, r = 16, opts = {}) {
  const { fill = null, stroke = null, lineWidth = 2, shadow = null } = opts;
  ctx.save();
  if (shadow) {
    ctx.shadowColor = shadow.color || 'rgba(0,0,0,0.28)';
    ctx.shadowBlur = shadow.blur ?? 24;
    ctx.shadowOffsetX = shadow.dx ?? 0;
    ctx.shadowOffsetY = shadow.dy ?? 10;
  }
  ctx.beginPath();
  ctx.roundRect(x, y, w, h, r);
  if (fill) {
    ctx.fillStyle = fill;
    ctx.fill();
  }
  ctx.shadowColor = 'transparent';
  if (stroke) {
    ctx.strokeStyle = stroke;
    ctx.lineWidth = lineWidth;
    ctx.stroke();
  }
  ctx.restore();
}

// ============================================================================
// 1. CHARACTER-ACTING STAGE (Perspective Room + Practical Lights + Props)
// ============================================================================

export function drawRoomStage(ctx, w, h, tSec, opts = {}) {
  const {
    wallTop = '#182138',
    wallBot = '#12182b',
    floorColor = '#0c1120',
    floorLine = 'rgba(255,255,255,0.06)',
    horizonY = h * 0.68,
    windowRect = { x: w * 0.56, y: h * 0.22, w: w * 0.30, h: h * 0.24 },
    skyTop = '#25396e',
    skyBot = '#e89068',
    sunGlow = '#ffd29d',
  } = opts;

  ctx.save();
  // Back wall gradient
  const wg = ctx.createLinearGradient(0, 0, 0, horizonY);
  wg.addColorStop(0, wallTop);
  wg.addColorStop(1, wallBot);
  ctx.fillStyle = wg;
  ctx.fillRect(0, 0, w, horizonY);

  // Subtle side wall depth lines converging toward center horizon
  ctx.fillStyle = 'rgba(0, 0, 0, 0.16)';
  ctx.beginPath();
  ctx.moveTo(0, 0);
  ctx.lineTo(w * 0.12, h * 0.12);
  ctx.lineTo(w * 0.12, horizonY);
  ctx.lineTo(0, h * 0.78);
  ctx.closePath();
  ctx.fill();

  // Floor with perspective boards
  ctx.fillStyle = floorColor;
  ctx.fillRect(0, horizonY, w, h - horizonY);
  ctx.strokeStyle = floorLine;
  ctx.lineWidth = 2;
  const cx = w * 0.5;
  for (let i = -6; i <= 6; i++) {
    ctx.beginPath();
    ctx.moveTo(cx + i * 75, horizonY);
    ctx.lineTo(cx + i * 260, h);
    ctx.stroke();
  }
  // Baseboard
  ctx.fillStyle = 'rgba(255,255,255,0.06)';
  ctx.fillRect(0, horizonY - 8, w, 8);

  // Practical lit window with warm dusk sky & rays
  if (windowRect) {
    const wr = windowRect;
    const sg = ctx.createLinearGradient(wr.x, wr.y, wr.x, wr.y + wr.h);
    sg.addColorStop(0, skyTop);
    sg.addColorStop(1, skyBot);
    drawRoundedBox(ctx, wr.x, wr.y, wr.w, wr.h, 10, {
      fill: sg,
      stroke: '#2a3352',
      lineWidth: 10,
    });
    // Sun orb
    ctx.fillStyle = sunGlow;
    ctx.beginPath();
    ctx.arc(wr.x + wr.w * 0.72, wr.y + wr.h * 0.74, wr.w * 0.16, 0, Math.PI * 2);
    ctx.fill();
    // Window mullions
    ctx.strokeStyle = '#1b2238';
    ctx.lineWidth = 6;
    ctx.beginPath();
    ctx.moveTo(wr.x + wr.w * 0.5, wr.y);
    ctx.lineTo(wr.x + wr.w * 0.5, wr.y + wr.h);
    ctx.moveTo(wr.x, wr.y + wr.h * 0.5);
    ctx.lineTo(wr.x + wr.w, wr.y + wr.h * 0.5);
    ctx.stroke();

    // Soft window sunbeam onto floor
    const beam = ctx.createLinearGradient(wr.x, wr.y, wr.x - 160, h);
    beam.addColorStop(0, colorWithAlpha(sunGlow, 0.15));
    beam.addColorStop(1, colorWithAlpha(sunGlow, 0));
    ctx.fillStyle = beam;
    ctx.beginPath();
    ctx.moveTo(wr.x, wr.y + wr.h);
    ctx.lineTo(wr.x + wr.w, wr.y + wr.h);
    ctx.lineTo(wr.x + wr.w * 0.6, h);
    ctx.lineTo(wr.x - 240, h);
    ctx.closePath();
    ctx.fill();
  }

  // Hanging pendant lamp swaying subtly with tSec
  const lampX = w * 0.34;
  const sway = Math.sin(tSec * 1.1) * 0.04;
  ctx.save();
  ctx.translate(lampX, 0);
  ctx.rotate(sway);
  ctx.strokeStyle = '#0f1320';
  ctx.lineWidth = 4;
  ctx.beginPath();
  ctx.moveTo(0, 0);
  ctx.lineTo(0, h * 0.16);
  ctx.stroke();
  ctx.fillStyle = '#28314d';
  ctx.beginPath();
  ctx.moveTo(-42, h * 0.19);
  ctx.lineTo(42, h * 0.19);
  ctx.lineTo(24, h * 0.15);
  ctx.lineTo(-24, h * 0.15);
  ctx.closePath();
  ctx.fill();
  ctx.fillStyle = '#ffe5a3';
  ctx.beginPath();
  ctx.arc(0, h * 0.195, 11, 0, Math.PI);
  ctx.fill();
  ctx.restore();

  ctx.restore();
  return {
    horizonY,
    lampLight: { x: lampX, y: h * 0.21, r: w * 0.45, color: '#ffd18c', glowAlpha: 0.18 },
    windowLight: windowRect
      ? { x: windowRect.x + windowRect.w * 0.5, y: windowRect.y + windowRect.h * 0.5, r: w * 0.52, color: '#ffb57c', glowAlpha: 0.14 }
      : null,
  };
}

/** Clean bright daylight studio world — ideal contrast for bold charcoal stick figures. */
export function drawDaylightStudioStage(ctx, w, h, tSec, opts = {}) {
  const {
    wallTop = '#f8f4ec',
    wallBot = '#ebe3d5',
    floorColor = '#dfd4c1',
    accent = '#10b981',
    horizonY = h * 0.68,
  } = opts;

  ctx.save();
  const wg = ctx.createLinearGradient(0, 0, 0, horizonY);
  wg.addColorStop(0, wallTop);
  wg.addColorStop(1, wallBot);
  ctx.fillStyle = wg;
  ctx.fillRect(0, 0, w, horizonY);

  // Soft architectural skylight spotlight on back wall
  const spot = ctx.createRadialGradient(w * 0.5, h * 0.36, 40, w * 0.5, h * 0.38, w * 0.65);
  spot.addColorStop(0, 'rgba(255,255,255,0.75)');
  spot.addColorStop(1, 'rgba(255,255,255,0)');
  ctx.fillStyle = spot;
  ctx.fillRect(0, 0, w, horizonY);

  // Minimalist floating wall shelf / accent graphic frame
  ctx.strokeStyle = 'rgba(24,24,27,0.08)';
  ctx.lineWidth = 2;
  ctx.beginPath();
  ctx.moveTo(0, horizonY);
  ctx.lineTo(w, horizonY);
  ctx.stroke();

  // Floor plane with subtle warm grid lines
  ctx.fillStyle = floorColor;
  ctx.fillRect(0, horizonY, w, h - horizonY);
  ctx.strokeStyle = 'rgba(24,24,27,0.06)';
  ctx.lineWidth = 2;
  for (let i = -5; i <= 5; i++) {
    ctx.beginPath();
    ctx.moveTo(w * 0.5 + i * 90, horizonY);
    ctx.lineTo(w * 0.5 + i * 280, h);
    ctx.stroke();
  }

  // Subtle floating studio geometric shapes drifting smoothly in far background
  ctx.fillStyle = colorWithAlpha(accent, 0.14);
  const floatY = Math.sin(tSec * 1.1) * 14;
  ctx.beginPath();
  ctx.arc(w * 0.82, h * 0.24 + floatY, 76, 0, Math.PI * 2);
  ctx.fill();
  ctx.restore();

  return { horizonY };
}

/** Crisp outdoor daylight skyline/hillside stage — airy blue sky, drifting clouds, grass/ground. */
export function drawOutdoorStage(ctx, w, h, tSec, opts = {}) {
  const {
    skyTop = '#38bdf8',
    skyBot = '#e0f2fe',
    hillBack = '#6ee7b7',
    hillFront = '#10b981',
    groundColor = '#065f46',
    horizonY = h * 0.67,
  } = opts;

  ctx.save();
  const sg = ctx.createLinearGradient(0, 0, 0, horizonY);
  sg.addColorStop(0, skyTop);
  sg.addColorStop(1, skyBot);
  ctx.fillStyle = sg;
  ctx.fillRect(0, 0, w, horizonY);

  // Warm sun orb top-right
  ctx.fillStyle = '#fde047';
  ctx.beginPath();
  ctx.arc(w * 0.78, h * 0.20, 62, 0, Math.PI * 2);
  ctx.fill();

  // Drifting stylized clouds
  const cloudX = ((tSec * 22) % (w + 320)) - 160;
  for (const [cx, cy, s] of [[cloudX, h * 0.19, 1.0], [(cloudX + w * 0.55) % (w + 320) - 160, h * 0.29, 0.8]]) {
    ctx.fillStyle = 'rgba(255,255,255,0.88)';
    ctx.beginPath();
    ctx.arc(cx, cy, 38 * s, 0, Math.PI * 2);
    ctx.arc(cx + 34 * s, cy - 10 * s, 44 * s, 0, Math.PI * 2);
    ctx.arc(cx + 72 * s, cy, 34 * s, 0, Math.PI * 2);
    ctx.fill();
  }

  // Rolling parallax hills
  ctx.fillStyle = hillBack;
  ctx.beginPath();
  ctx.moveTo(0, horizonY);
  ctx.quadraticCurveTo(w * 0.28, horizonY - 110, w * 0.62, horizonY - 30);
  ctx.quadraticCurveTo(w * 0.85, horizonY + 10, w, horizonY - 60);
  ctx.lineTo(w, horizonY + 40);
  ctx.lineTo(0, horizonY + 40);
  ctx.closePath();
  ctx.fill();

  ctx.fillStyle = hillFront;
  ctx.beginPath();
  ctx.moveTo(0, horizonY - 25);
  ctx.quadraticCurveTo(w * 0.42, horizonY + 25, w, horizonY - 50);
  ctx.lineTo(w, h);
  ctx.lineTo(0, h);
  ctx.closePath();
  ctx.fill();

  // Foreground path/ground deck
  ctx.fillStyle = groundColor;
  ctx.fillRect(0, horizonY, w, h - horizonY);
  ctx.restore();

  return { horizonY };
}

/** Atmospheric twilight/golden-hour storybook stage for full narrative visualization. */
export function drawStorybookStage(ctx, w, h, tSec, opts = {}) {
  const {
    skyTop = '#23141c',
    skyMid = '#4c2334',
    skyBot = '#e06d53',
    hillBack = '#341c28',
    hillFront = '#24141d',
    groundColor = '#190e15',
    accent = '#eab308',
    horizonY = h * 0.68,
    chapterTag = '',
  } = opts;

  ctx.save();
  const sg = ctx.createLinearGradient(0, 0, 0, horizonY);
  sg.addColorStop(0, skyTop);
  sg.addColorStop(0.58, skyMid);
  sg.addColorStop(1, skyBot);
  ctx.fillStyle = sg;
  ctx.fillRect(0, 0, w, horizonY);

  // Subtle twinkling storybook stars in upper dusk sky
  for (let i = 0; i < 18; i++) {
    const sx = ((i * 197 + 43) % 100) * 0.01 * w;
    const sy = ((i * 131 + 19) % 44) * 0.01 * horizonY;
    const alpha = 0.25 + 0.5 * (0.5 + 0.5 * Math.sin(tSec * 2.1 + i * 1.4));
    ctx.fillStyle = `rgba(254, 243, 199, ${alpha.toFixed(3)})`;
    ctx.beginPath();
    ctx.arc(sx, sy, (i % 3 === 0 ? 2.4 : 1.5), 0, Math.PI * 2);
    ctx.fill();
  }

  // Warm lantern moon / horizon sun orb
  const orbX = w * 0.74;
  const orbY = horizonY * 0.36;
  const halo = ctx.createRadialGradient(orbX, orbY, 12, orbX, orbY, 180);
  halo.addColorStop(0, colorWithAlpha(accent, 0.42));
  halo.addColorStop(1, colorWithAlpha(accent, 0));
  ctx.fillStyle = halo;
  ctx.fillRect(0, 0, w, horizonY);

  ctx.fillStyle = '#fef3c7';
  ctx.beginPath();
  ctx.arc(orbX, orbY, 44, 0, Math.PI * 2);
  ctx.fill();

  // Layered silhouette ridges for storybook depth
  ctx.fillStyle = hillBack;
  ctx.beginPath();
  ctx.moveTo(0, horizonY);
  ctx.quadraticCurveTo(w * 0.22, horizonY - 120, w * 0.52, horizonY - 40);
  ctx.quadraticCurveTo(w * 0.80, horizonY - 95, w, horizonY - 25);
  ctx.lineTo(w, horizonY + 30);
  ctx.lineTo(0, horizonY + 30);
  ctx.closePath();
  ctx.fill();

  ctx.fillStyle = hillFront;
  ctx.beginPath();
  ctx.moveTo(0, horizonY - 18);
  ctx.quadraticCurveTo(w * 0.38, horizonY + 18, w, horizonY - 45);
  ctx.lineTo(w, h);
  ctx.lineTo(0, h);
  ctx.closePath();
  ctx.fill();

  // Ground deck + soft lantern rim along stage floor
  ctx.fillStyle = groundColor;
  ctx.fillRect(0, horizonY, w, h - horizonY);
  const pathGlow = ctx.createLinearGradient(0, horizonY, 0, horizonY + 46);
  pathGlow.addColorStop(0, colorWithAlpha(accent, 0.16));
  pathGlow.addColorStop(1, colorWithAlpha(accent, 0));
  ctx.fillStyle = pathGlow;
  ctx.fillRect(0, horizonY, w, 46);

  if (chapterTag) {
    ctx.font = '700 20px Georgia, serif';
    ctx.fillStyle = 'rgba(252, 245, 232, 0.72)';
    ctx.textAlign = 'left';
    ctx.textBaseline = 'top';
    ctx.fillText(chapterTag.toUpperCase(), 38, 34);
  }

  ctx.restore();
  return {
    horizonY,
    lanternLight: { x: orbX, y: orbY, r: Math.max(w, h) * 0.55, color: accent },
  };
}

/** Archival documentary film stage — darkroom slate, projector beam, letterbox marks & optional date stamp. */
export function drawDocumentaryStage(ctx, w, h, tSec, opts = {}) {
  const {
    bgTop = '#0c0e12',
    bgBot = '#151922',
    floorColor = '#090b0f',
    accent = '#e2a84b',
    secondary = '#5ba4cf',
    horizonY = h * 0.68,
    dateTag = '',
    letterbox = true,
  } = opts;

  ctx.save();
  const bg = ctx.createLinearGradient(0, 0, 0, horizonY);
  bg.addColorStop(0, bgTop);
  bg.addColorStop(1, bgBot);
  ctx.fillStyle = bg;
  ctx.fillRect(0, 0, w, horizonY);

  // Subtle moving archival timeline ticks along horizon
  const tickStep = 72;
  const tickShift = (tSec * 8) % tickStep;
  ctx.strokeStyle = colorWithAlpha(secondary, 0.14);
  ctx.lineWidth = 1.5;
  for (let x = -tickStep; x < w + tickStep; x += tickStep) {
    const tx = x + tickShift;
    ctx.beginPath();
    ctx.moveTo(tx, horizonY - 22);
    ctx.lineTo(tx, horizonY - 6);
    ctx.stroke();
  }

  // Soft projector beam sweeping gently from off-frame upper-left aperture
  const beamSway = Math.sin(tSec * 0.65) * 28;
  const srcX = w * 0.10;
  const srcY = -40;
  const beam = ctx.createLinearGradient(srcX, 0, w * 0.56 + beamSway, horizonY);
  beam.addColorStop(0, colorWithAlpha(accent, 0.22));
  beam.addColorStop(0.55, colorWithAlpha(accent, 0.07));
  beam.addColorStop(1, colorWithAlpha(accent, 0));
  ctx.fillStyle = beam;
  ctx.beginPath();
  ctx.moveTo(srcX - 45, srcY);
  ctx.lineTo(srcX + 55, srcY);
  ctx.lineTo(w * 0.80 + beamSway, horizonY);
  ctx.lineTo(w * 0.22 + beamSway, horizonY);
  ctx.closePath();
  ctx.fill();

  // Floor plane
  ctx.fillStyle = floorColor;
  ctx.fillRect(0, horizonY, w, h - horizonY);
  ctx.strokeStyle = colorWithAlpha(accent, 0.18);
  ctx.lineWidth = 2;
  ctx.beginPath();
  ctx.moveTo(0, horizonY);
  ctx.lineTo(w, horizonY);
  ctx.stroke();

  // Subtle cinema letterbox bars & corner registration marks
  const barH = letterbox ? Math.round(h * 0.036) : 0;
  if (barH > 0) {
    ctx.fillStyle = '#050608';
    ctx.fillRect(0, 0, w, barH);
    ctx.fillRect(0, h - barH, w, barH);
  }

  const mPadX = Math.round(w * 0.045);
  const mPadY = barH + 22;
  const mLen = 22;
  ctx.strokeStyle = 'rgba(243, 234, 216, 0.26)';
  ctx.lineWidth = 2;
  for (const [cx, cy, dx, dy] of [
    [mPadX, mPadY, 1, 1],
    [w - mPadX, mPadY, -1, 1],
    [mPadX, h - mPadY, 1, -1],
    [w - mPadX, h - mPadY, -1, -1],
  ]) {
    ctx.beginPath();
    ctx.moveTo(cx, cy + dy * mLen);
    ctx.lineTo(cx, cy);
    ctx.lineTo(cx + dx * mLen, cy);
    ctx.stroke();
  }

  if (dateTag) {
    const label = String(dateTag).toUpperCase();
    const isPortrait = h > w;
    ctx.font = '700 18px "JetBrains Mono", "Courier New", monospace';
    const tw = ctx.measureText(label).width;
    const tagX = isPortrait ? 72 : mPadX + 18;
    const tagY = isPortrait ? 156 : barH + 34;
    drawRoundedBox(ctx, tagX, tagY, tw + 26, 32, 4, {
      fill: 'rgba(12, 14, 18, 0.78)',
      stroke: colorWithAlpha(accent, 0.65),
      lineWidth: 1.5,
    });
    ctx.fillStyle = accent;
    ctx.textAlign = 'left';
    ctx.textBaseline = 'middle';
    ctx.fillText(label, tagX + 13, tagY + 16);
  }

  ctx.restore();
  return {
    horizonY,
    projectorLight: { x: w * 0.44, y: h * 0.36, r: Math.max(w, h) * 0.56, color: accent, glowAlpha: 0.16 },
  };
}

/** Investigative evidence-wall stage: tactical grid, red connector string & spotlight. */
export function drawEvidenceWallStage(ctx, w, h, tSec, opts = {}) {
  const {
    bgTop = '#12151c',
    bgBot = '#0b0e14',
    accent = '#ef4444',
    amber = '#f59e0b',
    horizonY = h * 0.72,
    caseTag = 'CASE FILE',
  } = opts;

  ctx.save();
  const bg = ctx.createLinearGradient(0, 0, 0, h);
  bg.addColorStop(0, bgTop);
  bg.addColorStop(1, bgBot);
  ctx.fillStyle = bg;
  ctx.fillRect(0, 0, w, h);

  ctx.strokeStyle = 'rgba(248, 250, 252, 0.045)';
  ctx.lineWidth = 1;
  const step = 68;
  for (let x = 0; x < w; x += step) {
    ctx.beginPath();
    ctx.moveTo(x, 0);
    ctx.lineTo(x, h);
    ctx.stroke();
  }
  for (let y = 0; y < h; y += step) {
    ctx.beginPath();
    ctx.moveTo(0, y);
    ctx.lineTo(w, y);
    ctx.stroke();
  }

  const p1 = { x: w * 0.18, y: h * 0.24 };
  const p2 = { x: w * 0.82, y: h * 0.34 };
  ctx.strokeStyle = colorWithAlpha(accent, 0.55);
  ctx.lineWidth = 3;
  ctx.beginPath();
  ctx.moveTo(p1.x, p1.y);
  ctx.quadraticCurveTo(w * 0.5, h * 0.37, p2.x, p2.y);
  ctx.stroke();
  for (const pt of [p1, p2]) {
    ctx.fillStyle = accent;
    ctx.beginPath();
    ctx.arc(pt.x, pt.y, 7, 0, Math.PI * 2);
    ctx.fill();
  }

  const spot = ctx.createRadialGradient(w * 0.5, h * 0.28, 30, w * 0.5, h * 0.42, w * 0.68);
  spot.addColorStop(0, colorWithAlpha(amber, 0.16));
  spot.addColorStop(1, 'rgba(0,0,0,0)');
  ctx.fillStyle = spot;
  ctx.fillRect(0, 0, w, h);

  if (caseTag) {
    ctx.fillStyle = colorWithAlpha(accent, 0.2);
    ctx.strokeStyle = colorWithAlpha(accent, 0.7);
    ctx.lineWidth = 1.5;
    ctx.beginPath();
    ctx.roundRect(w * 0.07, 48, 170, 34, 6);
    ctx.fill();
    ctx.stroke();
    ctx.fillStyle = '#fca5a5';
    ctx.font = '700 15px ui-monospace, monospace';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillText(caseTag.toUpperCase(), w * 0.07 + 85, 65);
  }
  ctx.restore();

  return {
    horizonY,
    lampLight: { x: w * 0.5, y: h * 0.28, r: w * 0.6, color: amber, glowAlpha: 0.16 },
  };
}

/** Deep science/physics cosmos stage with perspective coordinate plane & orbital arc. */
export function drawCosmosStage(ctx, w, h, tSec, opts = {}) {
  const {
    skyTop = '#050814',
    skyBot = '#0b152a',
    accent = '#14b8a6',
    gold = '#facc15',
    horizonY = h * 0.68,
  } = opts;

  ctx.save();
  const sg = ctx.createLinearGradient(0, 0, 0, h);
  sg.addColorStop(0, skyTop);
  sg.addColorStop(1, skyBot);
  ctx.fillStyle = sg;
  ctx.fillRect(0, 0, w, h);

  ctx.strokeStyle = colorWithAlpha(accent, 0.18);
  ctx.lineWidth = 1.5;
  const cx = w * 0.5;
  for (let i = -7; i <= 7; i++) {
    ctx.beginPath();
    ctx.moveTo(cx + i * 52, horizonY);
    ctx.lineTo(cx + i * 230, h);
    ctx.stroke();
  }
  for (let r = 0; r < 6; r++) {
    const yy = horizonY + Math.pow(r / 5, 1.7) * (h - horizonY);
    ctx.beginPath();
    ctx.moveTo(0, yy);
    ctx.lineTo(w, yy);
    ctx.stroke();
  }

  ctx.strokeStyle = colorWithAlpha(gold, 0.18);
  ctx.lineWidth = 2;
  ctx.beginPath();
  ctx.ellipse(cx, h * 0.42, w * 0.38, h * 0.12, -0.15, 0, Math.PI * 2);
  ctx.stroke();
  ctx.restore();

  return {
    horizonY,
    projectorLight: { x: cx, y: h * 0.35, r: w * 0.58, color: accent, glowAlpha: 0.16 },
  };
}

/** Sleek product-launch hardware/UI stage with glass halo and reflective deck. */
export function drawProductStage(ctx, w, h, tSec, opts = {}) {
  const {
    bgTop = '#07080d',
    bgBot = '#111524',
    accent = '#6366f1',
    cyan = '#22d3ee',
    horizonY = h * 0.72,
  } = opts;

  ctx.save();
  const bg = ctx.createLinearGradient(0, 0, 0, h);
  bg.addColorStop(0, bgTop);
  bg.addColorStop(1, bgBot);
  ctx.fillStyle = bg;
  ctx.fillRect(0, 0, w, h);

  const halo = ctx.createRadialGradient(w * 0.5, h * 0.42, 40, w * 0.5, h * 0.42, w * 0.56);
  halo.addColorStop(0, colorWithAlpha(accent, 0.24));
  halo.addColorStop(0.55, colorWithAlpha(cyan, 0.08));
  halo.addColorStop(1, 'rgba(0,0,0,0)');
  ctx.fillStyle = halo;
  ctx.fillRect(0, 0, w, h);

  ctx.fillStyle = 'rgba(255,255,255,0.03)';
  ctx.fillRect(0, horizonY, w, h - horizonY);
  ctx.strokeStyle = colorWithAlpha(cyan, 0.22);
  ctx.lineWidth = 2;
  ctx.beginPath();
  ctx.moveTo(w * 0.1, horizonY);
  ctx.lineTo(w * 0.9, horizonY);
  ctx.stroke();
  ctx.restore();

  return {
    horizonY,
    projectorLight: { x: w * 0.5, y: h * 0.40, r: w * 0.55, color: accent, glowAlpha: 0.20 },
  };
}

/** High-comprehension 2-to-4 step causal/mechanism pipeline with animated arrow links. */
export function drawStepFlowDiagram(ctx, x, y, w, h, steps, progress = 1, opts = {}) {
  const items = Array.isArray(steps) && steps.length ? steps.slice(0, 4) : ['CAUSE', 'MECHANISM', 'RESULT'];
  const {
    fill = '#182235',
    activeFill = '#1e293b',
    accent = '#38bdf8',
    textColor = '#f8fafc',
    vertical = w < h * 1.1,
  } = opts;
  const p = clamp(progress, 0, 1);
  const n = items.length;

  ctx.save();
  const gap = vertical ? 34 : 38;
  const boxW = vertical ? w : (w - gap * (n - 1)) / n;
  const boxH = vertical ? (h - gap * (n - 1)) / n : h;

  for (let i = 0; i < n; i++) {
    const startP = i / n;
    const localP = clamp((p - startP * 0.72) / 0.34, 0, 1);
    if (localP <= 0) continue;
    const pop = spring(localP * 0.65, SPRING_PRESETS.snappy);

    const bx = vertical ? x : x + i * (boxW + gap);
    const by = vertical ? y + i * (boxH + gap) : y;
    const isLast = i === n - 1 && localP > 0.7;

    ctx.save();
    ctx.globalAlpha = clamp(localP * 1.4, 0, 1);
    ctx.translate(bx + boxW * 0.5, by + boxH * 0.5);
    ctx.scale(lerp(0.86, 1, pop), lerp(0.86, 1, pop));
    ctx.translate(-boxW * 0.5, -boxH * 0.5);

    drawRoundedBox(ctx, 0, 0, boxW, boxH, 16, {
      fill: isLast ? activeFill : fill,
      stroke: isLast ? accent : colorWithAlpha(accent, 0.45),
      lineWidth: isLast ? 4 : 2.5,
      shadow: { blur: 20, dy: 8, color: 'rgba(0,0,0,0.34)' },
    });

    ctx.fillStyle = accent;
    ctx.beginPath();
    ctx.arc(34, boxH * 0.5, 18, 0, Math.PI * 2);
    ctx.fill();
    ctx.fillStyle = '#09111f';
    ctx.font = '800 18px Inter, system-ui, sans-serif';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillText(String(i + 1), 34, boxH * 0.5 + 1);

    ctx.fillStyle = textColor;
    ctx.font = `700 ${Math.min(30, Math.max(20, Math.round(boxH * 0.25)))}px Inter, system-ui, sans-serif`;
    ctx.textAlign = 'left';
    ctx.fillText(String(items[i]).slice(0, 26), 66, boxH * 0.5);
    ctx.restore();

    if (i < n - 1) {
      const ap = clamp((p - (i + 0.45) / n * 0.72) / 0.25, 0, 1);
      if (ap > 0) {
        if (vertical) {
          drawRoughArrow(ctx, bx + boxW * 0.5, by + boxH + 4, bx + boxW * 0.5, by + boxH + gap - 4, {
            stroke: accent, lineWidth: 4, progress: ap, seed: 100 + i,
          });
        } else {
          drawRoughArrow(ctx, bx + boxW + 4, by + boxH * 0.5, bx + boxW + gap - 4, by + boxH * 0.5, {
            stroke: accent, lineWidth: 4, progress: ap, seed: 100 + i,
          });
        }
      }
    }
  }
  ctx.restore();
}

/** Crisp metric / year / KPI spotlight card for instant visual proof. */
export function drawStatSpotlightCard(ctx, x, y, w, h, valueStr, labelStr, progress = 1, opts = {}) {
  const {
    fill = '#111827',
    accent = '#fbbf24',
    textColor = '#ffffff',
    subColor = '#cbd5e1',
  } = opts;
  const p = clamp(progress, 0, 1);
  if (p <= 0) return;
  const pop = spring(p * 0.75, SPRING_PRESETS.snappy);

  ctx.save();
  ctx.globalAlpha = clamp(p * 1.5, 0, 1);
  ctx.translate(x + w * 0.5, y + h * 0.5);
  ctx.scale(lerp(0.82, 1, pop), lerp(0.82, 1, pop));
  ctx.translate(-w * 0.5, -h * 0.5);

  drawRoundedBox(ctx, 0, 0, w, h, 22, {
    fill,
    stroke: accent,
    lineWidth: 3.5,
    shadow: { blur: 28, dy: 12, color: 'rgba(0,0,0,0.42)' },
  });

  ctx.fillStyle = accent;
  ctx.font = `900 ${Math.min(110, Math.round(h * 0.44))}px Inter, system-ui, sans-serif`;
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.fillText(String(valueStr), w * 0.5, h * 0.40);

  ctx.fillStyle = subColor || textColor;
  ctx.font = `700 ${Math.min(30, Math.round(h * 0.14))}px Inter, system-ui, sans-serif`;
  ctx.fillText(String(labelStr).toUpperCase(), w * 0.5, h * 0.76);
  ctx.restore();
}

/** Animated documentary lower-third nameplate / context callout (safe-zone aware). */
export function drawDocumentaryLowerThird(ctx, w, h, title, subtitle = '', progress = 1, opts = {}) {
  const p = clamp(progress, 0, 1);
  if (p <= 0.02 || !title) return;

  const isPortrait = h > w;
  const {
    x = isPortrait ? 72 : 96,
    y = isPortrait ? h - 430 : h - 230,
    accent = '#e2a84b',
    bg = 'rgba(12, 14, 18, 0.86)',
    titleColor = '#f3ead8',
    subtitleColor = 'rgba(243, 234, 216, 0.78)',
  } = opts;

  const barE = EASING.entranceSharp(clamp(p / 0.4));
  const cardE = EASING.entranceSharp(clamp((p - 0.12) / 0.55));
  const textE = EASING.settleSoft(clamp((p - 0.28) / 0.5));

  ctx.save();
  const titleFont = isPortrait ? '700 34px Georgia, "Times New Roman", serif' : '700 38px Georgia, "Times New Roman", serif';
  const subFont = isPortrait ? '600 20px Inter, system-ui, sans-serif' : '600 22px Inter, system-ui, sans-serif';

  ctx.font = titleFont;
  const titleW = ctx.measureText(title).width;
  ctx.font = subFont;
  const subW = subtitle ? ctx.measureText(subtitle).width : 0;

  const maxCardW = w - x - (isPortrait ? 140 : 120);
  const cardW = Math.min(maxCardW, Math.max(280, Math.max(titleW, subW) + 54));
  const cardH = subtitle ? 96 : 64;

  ctx.fillStyle = accent;
  ctx.fillRect(x, y, 6, cardH * barE);

  if (cardE > 0.01) {
    ctx.save();
    ctx.beginPath();
    ctx.rect(x + 6, y, (cardW - 6) * cardE, cardH);
    ctx.clip();

    ctx.fillStyle = bg;
    ctx.fillRect(x + 6, y, cardW - 6, cardH);
    ctx.strokeStyle = colorWithAlpha(accent, 0.32);
    ctx.lineWidth = 1.5;
    ctx.strokeRect(x + 6, y, cardW - 6, cardH);

    ctx.globalAlpha = textE;
    const textShift = lerp(18, 0, textE);
    ctx.fillStyle = titleColor;
    ctx.font = titleFont;
    ctx.textAlign = 'left';
    ctx.textBaseline = 'middle';
    ctx.fillText(title, x + 26 - textShift, y + (subtitle ? 34 : cardH * 0.5));

    if (subtitle) {
      ctx.fillStyle = subtitleColor;
      ctx.font = subFont;
      ctx.fillText(subtitle, x + 26 - textShift, y + 68);
    }
    ctx.restore();
  }
  ctx.restore();
}

/** Draw grounded desk/table with real legs and floor shadow. */
export function drawDeskProp(ctx, x, y, w, h, floorY, opts = {}) {
  const { top = '#4b3b34', leg = '#2c2320', rim = '#ffd6a5' } = opts;
  ctx.save();
  // Ground contact shadow
  ctx.fillStyle = 'rgba(0,0,0,0.34)';
  ctx.beginPath();
  ctx.ellipse(x + w * 0.5, floorY + 4, w * 0.54, 14, 0, 0, Math.PI * 2);
  ctx.fill();
  // Legs
  ctx.fillStyle = leg;
  ctx.fillRect(x + 18, y + h - 4, 14, floorY - (y + h - 4));
  ctx.fillRect(x + w - 32, y + h - 4, 14, floorY - (y + h - 4));
  // Tabletop
  drawRoundedBox(ctx, x, y, w, h, 8, { fill: top });
  // Lit top rim
  ctx.strokeStyle = rim;
  ctx.globalAlpha = 0.45;
  ctx.lineWidth = 3;
  ctx.beginPath();
  ctx.moveTo(x + 6, y + 2);
  ctx.lineTo(x + w - 6, y + 2);
  ctx.stroke();
  ctx.restore();
}

/** Draw handheld glowing phone prop (attaches cleanly to `handPos`!). */
export function drawPhoneProp(ctx, x, y, scale = 1, angleRad = 0, opts = {}) {
  const { screenColor = '#38bdf8', notifCount = 0, glow = true } = opts;
  ctx.save();
  ctx.translate(x, y);
  ctx.rotate(angleRad);
  ctx.scale(scale, scale);

  if (glow) {
    const g = ctx.createRadialGradient(0, -18, 4, 0, -18, 65);
    g.addColorStop(0, colorWithAlpha(screenColor, 0.35));
    g.addColorStop(1, colorWithAlpha(screenColor, 0));
    ctx.fillStyle = g;
    ctx.beginPath();
    ctx.arc(0, -18, 65, 0, Math.PI * 2);
    ctx.fill();
  }

  drawRoundedBox(ctx, -16, -34, 32, 56, 6, { fill: '#0f172a', stroke: '#475569', lineWidth: 2 });
  drawRoundedBox(ctx, -13, -29, 26, 44, 3, { fill: screenColor });

  if (notifCount > 0) {
    ctx.fillStyle = '#ef4444';
    ctx.beginPath();
    ctx.arc(14, -30, 10, 0, Math.PI * 2);
    ctx.fill();
    ctx.fillStyle = '#ffffff';
    ctx.font = 'bold 12px Inter, system-ui, sans-serif';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillText(String(notifCount), 14, -29.5);
  }
  ctx.restore();
}

// ============================================================================
// 2. EDITORIAL MOTION GRAPHICS (Vox / SaaS Kinetic Charts & Callouts)
// ============================================================================

export function drawEditorialBackdrop(ctx, w, h, tSec, opts = {}) {
  const { bg = '#0b1020', gridColor = 'rgba(148,163,184,0.08)', accent = '#38bdf8' } = opts;
  ctx.save();
  ctx.fillStyle = bg;
  ctx.fillRect(0, 0, w, h);

  // Subtle moving dot-grid / hairlines (never static!)
  const spacing = 64;
  const shiftY = (tSec * 14) % spacing;
  ctx.strokeStyle = gridColor;
  ctx.lineWidth = 1;
  for (let x = 0; x < w; x += spacing) {
    ctx.beginPath();
    ctx.moveTo(x, 0);
    ctx.lineTo(x, h);
    ctx.stroke();
  }
  for (let y = -spacing; y < h + spacing; y += spacing) {
    ctx.beginPath();
    ctx.moveTo(0, y + shiftY);
    ctx.lineTo(w, y + shiftY);
    ctx.stroke();
  }

  // Soft ambient corner orb
  const g = ctx.createRadialGradient(w * 0.8, h * 0.2, 10, w * 0.8, h * 0.2, w * 0.7);
  g.addColorStop(0, colorWithAlpha(accent, 0.14));
  g.addColorStop(1, colorWithAlpha(accent, 0));
  ctx.fillStyle = g;
  ctx.fillRect(0, 0, w, h);
  ctx.restore();
}

/** Animated spline line chart with draw-on progress, glowing tip, and kinetic value tag. */
export function drawAnimatedSplineChart(ctx, x, y, w, h, values, progress, opts = {}) {
  const {
    stroke = '#38bdf8',
    fillBottom = 'rgba(56,189,248,0.18)',
    axisColor = 'rgba(255,255,255,0.16)',
    label = '',
  } = opts;
  const p = clamp(progress, 0, 1);
  if (values.length < 2) return;

  ctx.save();
  // Clean horizontal rules (restraint: single weight & color)
  ctx.strokeStyle = axisColor;
  ctx.lineWidth = 1.5;
  for (let i = 0; i <= 3; i++) {
    const ry = y + (i / 3) * h;
    ctx.beginPath();
    ctx.moveTo(x, ry);
    ctx.lineTo(x + w, ry);
    ctx.stroke();
  }

  const pts = values.map((v, i) => ({
    x: x + (i / (values.length - 1)) * w,
    y: y + h - clamp(v, 0, 1) * h,
  }));

  const maxSeg = (pts.length - 1) * EASING.entranceSharp(p);
  const fullCount = Math.floor(maxSeg);
  const frac = maxSeg - fullCount;

  const drawn = pts.slice(0, fullCount + 1);
  if (fullCount < pts.length - 1) {
    const a = pts[fullCount];
    const b = pts[fullCount + 1];
    drawn.push({ x: lerp(a.x, b.x, frac), y: lerp(a.y, b.y, frac) });
  }

  if (drawn.length >= 2) {
    // Area fill under curve
    const areaGrad = ctx.createLinearGradient(0, y, 0, y + h);
    areaGrad.addColorStop(0, fillBottom);
    areaGrad.addColorStop(1, 'rgba(0,0,0,0)');
    ctx.fillStyle = areaGrad;
    ctx.beginPath();
    ctx.moveTo(drawn[0].x, y + h);
    drawn.forEach((pt) => ctx.lineTo(pt.x, pt.y));
    ctx.lineTo(drawn[drawn.length - 1].x, y + h);
    ctx.closePath();
    ctx.fill();

    // Line
    ctx.strokeStyle = stroke;
    ctx.lineWidth = 6;
    ctx.lineCap = 'round';
    ctx.lineJoin = 'round';
    ctx.beginPath();
    drawn.forEach((pt, idx) => (idx === 0 ? ctx.moveTo(pt.x, pt.y) : ctx.lineTo(pt.x, pt.y)));
    ctx.stroke();

    // Glowing terminal dot
    const tip = drawn[drawn.length - 1];
    ctx.fillStyle = colorWithAlpha(stroke, 0.28);
    ctx.beginPath();
    ctx.arc(tip.x, tip.y, 18, 0, Math.PI * 2);
    ctx.fill();
    ctx.fillStyle = '#ffffff';
    ctx.beginPath();
    ctx.arc(tip.x, tip.y, 7, 0, Math.PI * 2);
    ctx.fill();

    if (label && p > 0.6) {
      const lp = clamp((p - 0.6) / 0.35);
      ctx.globalAlpha = lp;
      ctx.font = '700 18px Inter, system-ui, sans-serif';
      const badgeW = Math.max(108, ctx.measureText(label).width + 26);
      const badgeX = clamp(tip.x - badgeW * 0.5, x, x + w - badgeW);
      drawRoundedBox(ctx, badgeX, tip.y - 52, badgeW, 34, 17, { fill: stroke });
      ctx.fillStyle = '#09111f';
      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';
      ctx.fillText(label, badgeX + badgeW * 0.5, tip.y - 35);
    }
  }
  ctx.restore();
}

/** Animated split-reality Reality vs What-If stage backdrop with moving divider & labels. */
export function drawSplitRealityStage(ctx, w, h, tSec, progress = 1, opts = {}) {
  const {
    leftBg = '#0f172a',
    rightBg = '#1f0b18',
    leftAccent = '#06b6d4',
    rightAccent = '#f43f5e',
    leftLabel = 'REALITY',
    rightLabel = 'WHAT IF',
    vertical = w > h,
  } = opts;
  const p = EASING.entranceSharp(clamp(progress, 0, 1));
  ctx.save();

  ctx.fillStyle = leftBg;
  ctx.fillRect(0, 0, w, h);

  // Subtle moving dot/grid lines on baseline side
  const spacing = 56;
  const shift = (tSec * 16) % spacing;
  ctx.strokeStyle = colorWithAlpha(leftAccent, 0.10);
  ctx.lineWidth = 1;
  for (let x = 0; x < w; x += spacing) {
    ctx.beginPath();
    ctx.moveTo(x, 0);
    ctx.lineTo(x, h);
    ctx.stroke();
  }
  for (let y = -spacing; y < h + spacing; y += spacing) {
    ctx.beginPath();
    ctx.moveTo(0, y + shift);
    ctx.lineTo(w, y + shift);
    ctx.stroke();
  }

  // Alternate What-If half sweeps in from edge to center
  const splitFrac = lerp(1.0, 0.5, p);
  ctx.save();
  ctx.beginPath();
  if (vertical) {
    const sx = w * splitFrac;
    ctx.rect(sx, 0, w - sx, h);
  } else {
    const sy = h * splitFrac;
    ctx.rect(0, sy, w, h - sy);
  }
  ctx.clip();
  ctx.fillStyle = rightBg;
  ctx.fillRect(0, 0, w, h);

  // Diagonal warning stripes on What-If side
  ctx.strokeStyle = colorWithAlpha(rightAccent, 0.11);
  ctx.lineWidth = 2;
  const stripeOffset = (tSec * 28) % 64;
  for (let d = -h; d < w + h; d += 64) {
    ctx.beginPath();
    ctx.moveTo(d + stripeOffset, 0);
    ctx.lineTo(d + stripeOffset - h * 0.45, h);
    ctx.stroke();
  }
  ctx.restore();

  // Glowing divider line + center VS badge
  ctx.strokeStyle = rightAccent;
  ctx.lineWidth = 5;
  ctx.beginPath();
  if (vertical) {
    const sx = w * splitFrac;
    ctx.moveTo(sx, 0);
    ctx.lineTo(sx, h);
  } else {
    const sy = h * splitFrac;
    ctx.moveTo(0, sy);
    ctx.lineTo(w, sy);
  }
  ctx.stroke();

  // Corner pill labels
  const drawTag = (label, tx, ty, accent) => {
    ctx.save();
    ctx.font = '800 22px Inter, system-ui, sans-serif';
    const tw = ctx.measureText(label).width;
    ctx.fillStyle = colorWithAlpha(accent, 0.18);
    ctx.strokeStyle = accent;
    ctx.lineWidth = 2;
    ctx.beginPath();
    ctx.roundRect(tx - tw * 0.5 - 16, ty - 18, tw + 32, 36, 18);
    ctx.fill();
    ctx.stroke();
    ctx.fillStyle = '#ffffff';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillText(label, tx, ty);
    ctx.restore();
  };

  if (vertical) {
    drawTag(leftLabel, w * 0.25, 76, leftAccent);
    drawTag(rightLabel, lerp(w * 1.15, w * 0.75, p), 76, rightAccent);
  } else {
    drawTag(leftLabel, w * 0.5, 96, leftAccent);
    drawTag(rightLabel, w * 0.5, lerp(h * 1.05, h * 0.5 + 48, p), rightAccent);
  }

  ctx.restore();
}

/** Highlighter marker sweep behind keyword text (Vox / editorial punch). */
export function drawHighlightedHeadline(ctx, text, cx, cy, progress, opts = {}) {
  const {
    fontSize = 68,
    textColor = '#f8fafc',
    highlightColor = '#fbbf24',
    highlightTextColor = '#0f172a',
    highlightWord = '',
    font = '800',
  } = opts;
  ctx.save();
  ctx.font = `${font} ${fontSize}px Inter, system-ui, sans-serif`;
  ctx.textBaseline = 'middle';

  const metrics = ctx.measureText(text);
  const startX = cx - metrics.width * 0.5;
  ctx.textAlign = 'left';

  if (highlightWord && text.includes(highlightWord)) {
    const idx = text.indexOf(highlightWord);
    const before = text.slice(0, idx);
    const after = text.slice(idx + highlightWord.length);
    const wBefore = ctx.measureText(before).width;
    const wHi = ctx.measureText(highlightWord).width;
    const sweep = EASING.entranceSharp(clamp(progress, 0, 1));

    // Draw highlighter swipe bar
    const padX = 12;
    const barH = fontSize * 1.12;
    ctx.fillStyle = highlightColor;
    ctx.beginPath();
    ctx.roundRect(startX + wBefore - padX, cy - barH * 0.5, (wHi + padX * 2) * sweep, barH, 10);
    ctx.fill();

    ctx.fillStyle = textColor;
    ctx.fillText(before, startX, cy);
    ctx.fillStyle = sweep > 0.45 ? highlightTextColor : textColor;
    ctx.fillText(highlightWord, startX + wBefore, cy);
    ctx.fillStyle = textColor;
    ctx.fillText(after, startX + wBefore + wHi, cy);
  } else {
    ctx.fillStyle = textColor;
    ctx.fillText(text, startX, cy);
  }
  ctx.restore();
}

// ============================================================================
// 3. SKETCH-NOTEBOOK ENGINE (Tactile Hand-Drawn Paper & Diagrams)
// ============================================================================

export function drawNotebookBackdrop(ctx, w, h, opts = {}) {
  const { paper = '#f7f2e7', grid = 'rgba(59,130,246,0.12)', margin = 'rgba(239,68,68,0.28)' } = opts;
  ctx.save();
  ctx.fillStyle = paper;
  ctx.fillRect(0, 0, w, h);

  // Dot or ruled lines
  ctx.strokeStyle = grid;
  ctx.lineWidth = 1.5;
  for (let y = 90; y < h; y += 52) {
    ctx.beginPath();
    ctx.moveTo(0, y);
    ctx.lineTo(w, y);
    ctx.stroke();
  }
  // Vertical margin rule
  ctx.strokeStyle = margin;
  ctx.lineWidth = 2.5;
  ctx.beginPath();
  ctx.moveTo(94, 0);
  ctx.lineTo(94, h);
  ctx.stroke();
  ctx.restore();
}

export function drawSketchNode(ctx, x, y, w, h, label, progress, opts = {}) {
  const {
    fill = '#fef3c7',
    stroke = '#1e293b',
    textColor = '#0f172a',
    seed = 19,
    fontSize = 30,
  } = opts;
  const p = clamp(progress, 0, 1);
  if (p <= 0) return;
  const pop = spring(p * 0.55, SPRING_PRESETS.snappy);
  ctx.save();
  ctx.translate(x + w * 0.5, y + h * 0.5);
  ctx.scale(lerp(0.86, 1, pop), lerp(0.86, 1, pop));
  ctx.translate(-w * 0.5, -h * 0.5);

  drawRoughRect(ctx, 0, 0, w, h, { fill, stroke, lineWidth: 3.5, seed, progress: clamp(p * 1.4, 0, 1) });
  if (p > 0.28) {
    ctx.globalAlpha = clamp((p - 0.28) / 0.35, 0, 1);
    ctx.fillStyle = textColor;
    ctx.font = `700 ${fontSize}px "Comic Sans MS", "Segoe Print", cursive, sans-serif`;
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillText(label, w * 0.5, h * 0.5);
  }
  ctx.restore();
}

export { drawRoughArrow, drawRoughEllipse, drawRoughLine, drawRoughRect };

// ============================================================================
// 4. COLLAGE-25D ENGINE (Torn Paper, Masking Tape, Halftone, Cutout Parallax)
// ============================================================================

export function drawCollageBackdrop(ctx, w, h, opts = {}) {
  const { bg = '#1e1b18', halftoneAlpha = 0.1 } = opts;
  ctx.save();
  ctx.fillStyle = bg;
  ctx.fillRect(0, 0, w, h);
  drawHalftoneOverlay(ctx, w, h, halftoneAlpha, '#ffffff');
  ctx.restore();
}

/** Draw a torn-edge editorial paper card with realistic shadow and masking tape. */
export function drawTornPaperCard(ctx, x, y, w, h, opts = {}) {
  const {
    fill = '#f5efe2',
    rotDeg = -2,
    seed = 44,
    tape = true,
    tapeColor = 'rgba(250, 224, 145, 0.78)',
  } = opts;
  ctx.save();
  ctx.translate(x + w * 0.5, y + h * 0.5);
  ctx.rotate((rotDeg * Math.PI) / 180);

  const hw = w * 0.5;
  const hh = h * 0.5;
  const buildPath = () => {
    ctx.beginPath();
    const stepsX = 18;
    const stepsY = 14;
    for (let i = 0; i <= stepsX; i++) {
      const px = lerp(-hw, hw, i / stepsX);
      const py = -hh + (seededRnd(seed + 1, i) - 0.5) * 10;
      if (i === 0) ctx.moveTo(px, py);
      else ctx.lineTo(px, py);
    }
    for (let i = 1; i <= stepsY; i++) {
      const px = hw + (seededRnd(seed + 2, i) - 0.5) * 10;
      const py = lerp(-hh, hh, i / stepsY);
      ctx.lineTo(px, py);
    }
    for (let i = stepsX - 1; i >= 0; i--) {
      const px = lerp(-hw, hw, i / stepsX);
      const py = hh + (seededRnd(seed + 3, i) - 0.5) * 10;
      ctx.lineTo(px, py);
    }
    for (let i = stepsY - 1; i >= 0; i--) {
      const px = -hw + (seededRnd(seed + 4, i) - 0.5) * 10;
      const py = lerp(-hh, hh, i / stepsY);
      ctx.lineTo(px, py);
    }
    ctx.closePath();
  };

  ctx.shadowColor = 'rgba(0,0,0,0.42)';
  ctx.shadowBlur = 28;
  ctx.shadowOffsetX = 6;
  ctx.shadowOffsetY = 14;
  ctx.fillStyle = fill;
  buildPath();
  ctx.fill();
  ctx.shadowColor = 'transparent';

  if (tape) {
    ctx.save();
    ctx.translate(0, -hh);
    ctx.rotate(-0.08);
    ctx.fillStyle = tapeColor;
    ctx.fillRect(-52, -16, 104, 30);
    ctx.restore();
  }
  ctx.restore();
}

// ============================================================================
// 5. SPATIAL-3D ENGINE (Crisp Software Perspective 3D Boxes & Depth Layers)
// ============================================================================

export function project3D(pt, cam, w, h, fov = 860) {
  const rx = pt.x - (cam.x ?? 0);
  const ry = pt.y - (cam.y ?? 0);
  const rz = pt.z;

  // Orbit yaw & pitch around target origin BEFORE adding camera distance
  const yaw = ((cam.yawDeg ?? 0) * Math.PI) / 180;
  const pitch = ((cam.pitchDeg ?? 0) * Math.PI) / 180;

  const cy = Math.cos(yaw), sy = Math.sin(yaw);
  const x1 = rx * cy - rz * sy;
  const z1 = rx * sy + rz * cy;

  const cp = Math.cos(pitch), sp = Math.sin(pitch);
  const y2 = ry * cp - z1 * sp;
  const z2 = ry * sp + z1 * cp;

  const camDist = Math.abs(cam.z ?? -560);
  const depth = Math.max(40, z2 + camDist);
  const scale = fov / depth;
  return { x: w * 0.5 + x1 * scale, y: h * 0.5 + y2 * scale, z: depth, scale };
}

/** Draw a shaded 3D box/slab using painter's-algorithm face sorting (zero WebGL quirks!). */
export function drawBox3D(ctx, center, size, rotDeg, cam, w, h, opts = {}) {
  const {
    color = '#3b82f6',
    topShade = 22,
    sideShade = -28,
    stroke = 'rgba(15, 23, 42, 0.7)',
    lineWidth = 2,
  } = opts;
  const hx = size.w * 0.5;
  const hy = size.h * 0.5;
  const hz = size.d * 0.5;
  const localVerts = [
    { x: -hx, y: -hy, z: -hz }, { x: hx, y: -hy, z: -hz },
    { x: hx, y: hy, z: -hz },   { x: -hx, y: hy, z: -hz },
    { x: -hx, y: -hy, z: hz },  { x: hx, y: -hy, z: hz },
    { x: hx, y: hy, z: hz },    { x: -hx, y: hy, z: hz },
  ];

  const ry = ((rotDeg.y ?? 0) * Math.PI) / 180;
  const rx = ((rotDeg.x ?? 0) * Math.PI) / 180;
  const worldVerts = localVerts.map((v) => {
    const x1 = v.x * Math.cos(ry) - v.z * Math.sin(ry);
    const z1 = v.x * Math.sin(ry) + v.z * Math.cos(ry);
    const y2 = v.y * Math.cos(rx) - z1 * Math.sin(rx);
    const z2 = v.y * Math.sin(rx) + z1 * Math.cos(rx);
    return { x: center.x + x1, y: center.y + y2, z: center.z + z2 };
  });

  const proj = worldVerts.map((v) => project3D(v, cam, w, h));
  const faces = [
    { idx: [0, 1, 2, 3], shade: 0 },       // front
    { idx: [5, 4, 7, 6], shade: -18 },     // back
    { idx: [4, 0, 3, 7], shade: sideShade },
    { idx: [1, 5, 6, 2], shade: sideShade * 0.5 },
    { idx: [4, 5, 1, 0], shade: topShade },
    { idx: [3, 2, 6, 7], shade: -35 },
  ];

  const sorted = faces
    .map((f) => {
      const p0 = proj[f.idx[0]], p1 = proj[f.idx[1]], p2 = proj[f.idx[2]];
      const cross = (p1.x - p0.x) * (p2.y - p0.y) - (p1.y - p0.y) * (p2.x - p0.x);
      const avgZ = f.idx.reduce((acc, i) => acc + proj[i].z, 0) / 4;
      return { ...f, cross, avgZ };
    })
    .filter((f) => f.cross > 0)
    .sort((a, b) => b.avgZ - a.avgZ);

  ctx.save();
  for (const f of sorted) {
    ctx.fillStyle = shadeHex3D(color, f.shade);
    ctx.beginPath();
    f.idx.forEach((vi, i) => {
      if (i === 0) ctx.moveTo(proj[vi].x, proj[vi].y);
      else ctx.lineTo(proj[vi].x, proj[vi].y);
    });
    ctx.closePath();
    ctx.fill();
    if (stroke) {
      ctx.strokeStyle = stroke;
      ctx.lineWidth = lineWidth;
      ctx.lineJoin = 'round';
      ctx.stroke();
    }
  }
  ctx.restore();
}

function shadeHex3D(hex, delta) {
  const clean = hex.replace('#', '');
  const full = clean.length === 3 ? clean.split('').map((c) => c + c).join('') : clean.padEnd(6, '0').slice(0, 6);
  const c = (n) => Math.max(0, Math.min(255, n));
  return `rgb(${c(parseInt(full.slice(0, 2), 16) + delta)},${c(parseInt(full.slice(2, 4), 16) + delta)},${c(parseInt(full.slice(4, 6), 16) + delta)})`;
}

// ============================================================================
// SAFE-ZONE KINETIC CAPTIONS (Word-Synced, High-Contrast, Non-Intrusive)
// ============================================================================

export function drawCaptions(ctx, w, h, phrase, opts = {}) {
  if (!phrase || !phrase.words || phrase.words.length === 0) return;
  const isPortrait = h > w;
  const y = opts.y ?? (isPortrait ? h - 250 : h - 86);
  const fontSize = opts.fontSize ?? (isPortrait ? 52 : 42);
  const activeColor = opts.activeColor || '#fbbf24';
  const baseColor = opts.baseColor || '#ffffff';

  ctx.save();
  ctx.font = `900 ${fontSize}px Inter, system-ui, sans-serif`;
  ctx.textBaseline = 'middle';

  const gap = fontSize * 0.42;
  const widths = phrase.words.map((item) => ctx.measureText(item.word.toUpperCase()).width);
  const totalW = widths.reduce((a, b) => a + b, 0) + gap * (phrase.words.length - 1);
  let cursorX = w * 0.5 - totalW * 0.5;

  for (let i = 0; i < phrase.words.length; i++) {
    const wordTxt = phrase.words[i].word.toUpperCase();
    const isActive = i === phrase.activeIndex;
    const wordW = widths[i];
    const cx = cursorX + wordW * 0.5;

    ctx.save();
    ctx.translate(cx, y);
    if (isActive) ctx.scale(1.07, 1.07);
    ctx.textAlign = 'center';
    ctx.lineWidth = Math.max(6, fontSize * 0.16);
    ctx.lineJoin = 'round';
    ctx.strokeStyle = 'rgba(7, 10, 18, 0.92)';
    ctx.strokeText(wordTxt, 0, 0);
    ctx.fillStyle = isActive ? activeColor : baseColor;
    ctx.fillText(wordTxt, 0, 0);
    ctx.restore();

    cursorX += wordW + gap;
  }
  ctx.restore();
}

// ============================================================================
// NON-ROBOTIC REUSABLE COMPONENT KIT (UI Windows, Radial Gauges, Chalkboard, Collage)
// ============================================================================

const STUDIO_FONT_UI = '"Nirmala UI", "Noto Sans Bengali", Inter, "Segoe UI", system-ui, sans-serif';

/** Zoom-safe top banner with pill eyebrow + crisp Unicode headline (keeps y >= 124 clear of push-in crops). */
export function drawSafeTopBanner(ctx, w, text, sub = '', progress = 1, opts = {}) {
  const p = clamp(progress, 0, 1);
  if (p <= 0.02 || !text) return;
  const {
    y = 126,
    color = '#f8fafc',
    accent = '#fbbf24',
    pillBg = 'rgba(15, 23, 42, 0.88)',
    fontSize = 52,
  } = opts;
  const slide = cutTheCurveOffset(p, 44, 'up');
  ctx.save();
  ctx.globalAlpha = clamp(p * 1.4, 0, 1);
  ctx.translate(slide.x, slide.y);
  if (sub) {
    ctx.font = `800 20px ${STUDIO_FONT_UI}`;
    const sw = ctx.measureText(sub).width + 38;
    drawRoundedBox(ctx, w * 0.5 - sw * 0.5, y - 64, sw, 32, 16, {
      fill: pillBg,
      stroke: colorWithAlpha(accent, 0.72),
      lineWidth: 2,
    });
    ctx.fillStyle = accent;
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillText(sub, w * 0.5, y - 48);
  }
  ctx.fillStyle = color;
  ctx.font = `900 ${fontSize}px ${STUDIO_FONT_UI}`;
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.fillText(text, w * 0.5, y + (sub ? 22 : 0));
  ctx.restore();
}

/** Glassmorphic product / workflow / chat window card with live animated progress bar. */
export function drawAppWindowCard(ctx, x, y, w, h, opts = {}) {
  const {
    title = 'WORKFLOW CONSOLE',
    badge = 'LIVE',
    rows = [],
    accent = '#38bdf8',
    bg = 'rgba(15, 23, 42, 0.94)',
    progress = 1,
    tSec = 0,
    liveProgress = null,
  } = opts;
  const p = clamp(progress, 0, 1);
  if (p <= 0.02) return;
  const sp = spring(p * 0.85, SPRING_PRESETS.snappy);

  ctx.save();
  ctx.globalAlpha = clamp(p * 1.5, 0, 1);
  ctx.translate(x + w * 0.5, y + h * 0.5 + (1 - sp) * 44);
  ctx.scale(lerp(0.88, 1, sp), lerp(0.88, 1, sp));
  ctx.translate(-w * 0.5, -h * 0.5);

  drawRoundedBox(ctx, 0, 0, w, h, 24, {
    fill: bg,
    stroke: accent,
    lineWidth: 3.5,
    shadow: { blur: 32, dy: 14, color: 'rgba(0, 0, 0, 0.45)' },
  });

  // Window chrome dots + title + badge
  ['#f43f5e', '#f59e0b', '#10b981'].forEach((dc, i) => {
    ctx.fillStyle = dc;
    ctx.beginPath();
    ctx.arc(34 + i * 24, 34, 7, 0, Math.PI * 2);
    ctx.fill();
  });
  ctx.fillStyle = '#e2e8f0';
  ctx.font = `800 22px ${STUDIO_FONT_UI}`;
  ctx.textAlign = 'left';
  ctx.textBaseline = 'middle';
  ctx.fillText(title, 118, 35);

  if (badge) {
    ctx.font = `800 18px ${STUDIO_FONT_UI}`;
    const bw = Math.max(76, ctx.measureText(badge).width + 28);
    drawRoundedBox(ctx, w - bw - 22, 18, bw, 32, 16, {
      fill: colorWithAlpha(accent, 0.2),
      stroke: accent,
      lineWidth: 1.5,
    });
    ctx.fillStyle = accent;
    ctx.textAlign = 'center';
    ctx.fillText(badge, w - bw * 0.5 - 22, 35);
  }

  // Divider
  ctx.strokeStyle = 'rgba(148, 163, 184, 0.22)';
  ctx.lineWidth = 1.5;
  ctx.beginPath();
  ctx.moveTo(20, 64);
  ctx.lineTo(w - 20, 64);
  ctx.stroke();

  // Animated content rows
  const rowList = rows.length ? rows : [
    { label: 'Step 1 · Input Signal', stat: 'Active', color: accent },
    { label: 'Step 2 · Processing', stat: '94%', color: '#10b981' },
  ];
  const availH = h - 122;
  const rowH = Math.min(92, Math.max(58, (availH - (rowList.length - 1) * 14) / rowList.length));

  rowList.forEach((row, idx) => {
    const ry = 82 + idx * (rowH + 14);
    const rCol = row.color || accent;
    const rp = clamp((p - idx * 0.14) / 0.45);
    if (rp <= 0.02) return;
    ctx.save();
    ctx.globalAlpha = clamp(rp * 1.4, 0, 1);
    drawRoundedBox(ctx, 26, ry, w - 52, rowH, 14, {
      fill: row.active ? colorWithAlpha(rCol, 0.16) : 'rgba(30, 41, 59, 0.85)',
      stroke: row.active ? rCol : 'rgba(148, 163, 184, 0.28)',
      lineWidth: row.active ? 2.5 : 1.5,
    });
    ctx.fillStyle = '#ffffff';
    ctx.font = `800 26px ${STUDIO_FONT_UI}`;
    ctx.textAlign = 'left';
    ctx.textBaseline = 'middle';
    ctx.fillText(row.label || '', 48, ry + rowH * 0.5);

    if (row.stat) {
      ctx.fillStyle = rCol;
      ctx.font = `900 24px ${STUDIO_FONT_UI}`;
      ctx.textAlign = 'right';
      ctx.fillText(row.stat, w - 48, ry + rowH * 0.5);
    }
    ctx.restore();
  });

  // Bottom continuous progress / telemetry bar (prevents static tail freeze)
  const barP = liveProgress != null ? clamp(liveProgress, 0.06, 1) : (0.28 + 0.68 * (0.5 + 0.5 * Math.sin(tSec * 1.8)));
  drawRoundedBox(ctx, 26, h - 30, w - 52, 10, 5, { fill: 'rgba(148, 163, 184, 0.22)' });
  drawRoundedBox(ctx, 26, h - 30, Math.max(12, (w - 52) * barP), 10, 5, { fill: accent });
  ctx.restore();
}

/** Precision circular radial gauge / optical aperture card (non-robotic replacement for spinning 3D boxes). */
export function drawRadialGaugeCard(ctx, cx, cy, radius = 112, pct = 0.75, opts = {}) {
  const {
    color = '#fbbf24',
    label = 'SIGNAL',
    valueText = '',
    subText = '',
    tSec = 0,
    cardBg = 'rgba(15, 23, 42, 0.92)',
    showCard = true,
  } = opts;
  const fillP = clamp(pct, 0.02, 1);

  ctx.save();
  ctx.translate(cx, cy);
  if (showCard) {
    const cw = radius * 3.2;
    const ch = radius * 3.4;
    drawRoundedBox(ctx, -cw * 0.5, -ch * 0.5, cw, ch, 26, {
      fill: cardBg,
      stroke: colorWithAlpha(color, 0.72),
      lineWidth: 3.5,
      shadow: { blur: 30, dy: 14, color: colorWithAlpha(color, 0.24) },
    });
  }

  // Outer rotating optical tick ring
  ctx.save();
  ctx.rotate(tSec * 0.45);
  ctx.strokeStyle = colorWithAlpha(color, 0.28);
  ctx.lineWidth = 2.5;
  ctx.setLineDash([8, 12]);
  ctx.beginPath();
  ctx.arc(0, -14, radius + 20, 0, Math.PI * 2);
  ctx.stroke();
  ctx.restore();

  // Track + glowing progress arc
  ctx.strokeStyle = 'rgba(148, 163, 184, 0.22)';
  ctx.lineWidth = 16;
  ctx.beginPath();
  ctx.arc(0, -14, radius, 0, Math.PI * 2);
  ctx.stroke();

  ctx.save();
  ctx.strokeStyle = color;
  ctx.lineWidth = 16;
  ctx.lineCap = 'round';
  ctx.shadowColor = colorWithAlpha(color, 0.48);
  ctx.shadowBlur = 18;
  ctx.beginPath();
  ctx.arc(0, -14, radius, -Math.PI * 0.5, -Math.PI * 0.5 + Math.PI * 2 * fillP);
  ctx.stroke();
  ctx.restore();

  ctx.fillStyle = '#ffffff';
  ctx.font = `900 ${Math.round(radius * 0.34)}px ${STUDIO_FONT_UI}`;
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.fillText(valueText || `${Math.round(fillP * 100)}%`, 0, -24);

  ctx.fillStyle = '#cbd5e1';
  ctx.font = `800 ${Math.round(radius * 0.20)}px ${STUDIO_FONT_UI}`;
  ctx.fillText(label, 0, 14);

  if (subText) {
    ctx.fillStyle = color;
    ctx.font = `800 ${Math.round(radius * 0.22)}px ${STUDIO_FONT_UI}`;
    ctx.fillText(subText, 0, radius + 36);
  }
  ctx.restore();
}

/** Tactile dark-slate chalkboard stage with subtle chalk haze and wooden ledge (bridges brief2mp4 chalkboard look). */
export function drawChalkboardBackdrop(ctx, w, h, tSec = 0, opts = {}) {
  const { bgTop = '#182722', bgBot = '#0f1b17', accent = '#facc15' } = opts;
  ctx.save();
  const grad = ctx.createLinearGradient(0, 0, 0, h);
  grad.addColorStop(0, bgTop);
  grad.addColorStop(1, bgBot);
  ctx.fillStyle = grad;
  ctx.fillRect(0, 0, w, h);

  // Chalk dust smudges (deterministic soft ellipses)
  for (let i = 0; i < 12; i++) {
    const sx = seededRnd(91, i * 2) * w;
    const sy = seededRnd(91, i * 2 + 1) * (h * 0.85);
    const rx = 90 + seededRnd(92, i) * 180;
    const ry = 35 + seededRnd(93, i) * 75;
    const g = ctx.createRadialGradient(sx, sy, 4, sx, sy, rx);
    g.addColorStop(0, 'rgba(255, 255, 255, 0.035)');
    g.addColorStop(1, 'rgba(255, 255, 255, 0)');
    ctx.fillStyle = g;
    ctx.beginPath();
    ctx.ellipse(sx, sy, rx, ry, 0, 0, Math.PI * 2);
    ctx.fill();
  }

  // Subtle chalk grid ticks
  ctx.strokeStyle = 'rgba(255, 255, 255, 0.045)';
  ctx.lineWidth = 1;
  for (let x = 80; x < w; x += 80) {
    ctx.beginPath();
    ctx.moveTo(x, 0);
    ctx.lineTo(x, h - 38);
    ctx.stroke();
  }

  // Wooden chalk tray along bottom edge
  const trayH = 34;
  ctx.fillStyle = '#5c3d28';
  ctx.fillRect(0, h - trayH, w, trayH);
  ctx.fillStyle = '#7c5337';
  ctx.fillRect(0, h - trayH, w, 6);
  // Two resting chalk sticks
  drawRoundedBox(ctx, w * 0.16, h - trayH - 7, 54, 10, 4, { fill: '#f8fafc' });
  drawRoundedBox(ctx, w * 0.21, h - trayH - 7, 42, 10, 4, { fill: accent });
  ctx.restore();
  return { horizonY: h - trayH };
}

/** Multi-card 2.5D pinned collage board with tape strips, pins, and animated dashed evidence threads. */
export function drawPinnedCollageGrid(ctx, w, h, items = [], localT = 1, opts = {}) {
  const { accent = '#fbbf24', centerLabel = '', tSec = localT } = opts;
  const list = items.length ? items.slice(0, 4) : [
    { title: 'CLUE 01', sub: 'Primary source', color: '#38bdf8' },
    { title: 'CLUE 02', sub: 'Pattern shift', color: '#f59e0b' },
    { title: 'CLUE 03', sub: 'Hidden link', color: '#10b981' },
  ];
  const isPortrait = h > w;
  const positions = isPortrait
    ? [
      { x: w * 0.5, y: h * 0.30, rot: -3.5 },
      { x: w * 0.5, y: h * 0.50, rot: 2.8 },
      { x: w * 0.5, y: h * 0.70, rot: -2.2 },
      { x: w * 0.5, y: h * 0.84, rot: 3.0 },
    ]
    : list.length <= 3
      ? [
        { x: w * 0.22, y: h * 0.52, rot: -4.2 },
        { x: w * 0.50, y: h * 0.46, rot: 1.8 },
        { x: w * 0.78, y: h * 0.54, rot: 4.0 },
      ]
      : [
        { x: w * 0.24, y: h * 0.36, rot: -5.0 },
        { x: w * 0.76, y: h * 0.36, rot: 5.0 },
        { x: w * 0.24, y: h * 0.70, rot: 3.5 },
        { x: w * 0.76, y: h * 0.70, rot: -4.2 },
      ];

  // Animated dashed connection strings between pins
  ctx.save();
  ctx.strokeStyle = colorWithAlpha(accent, 0.55);
  ctx.lineWidth = 3;
  ctx.setLineDash([8, 8]);
  ctx.lineDashOffset = -tSec * 26;
  ctx.beginPath();
  for (let i = 0; i < list.length - 1; i++) {
    const a = positions[i];
    const b = positions[i + 1];
    ctx.moveTo(a.x, a.y);
    ctx.lineTo(b.x, b.y);
  }
  ctx.stroke();
  ctx.restore();

  const cw = isPortrait ? w * 0.74 : (list.length <= 3 ? 430 : 410);
  const ch = isPortrait ? 210 : 215;

  list.forEach((item, idx) => {
    const p = stagger(localT, idx, 0.16, 0.5);
    if (p <= 0.02) return;
    const sp = spring(p * 0.85, SPRING_PRESETS.snappy);
    const pos = positions[idx];
    const col = item.color || accent;
    ctx.save();
    ctx.globalAlpha = clamp(p * 1.5);
    ctx.translate(pos.x, pos.y + (1 - sp) * 48);
    ctx.rotate((pos.rot * Math.PI) / 180);
    ctx.scale(lerp(0.84, 1, sp), lerp(0.84, 1, sp));
    drawRoundedBox(ctx, -cw * 0.5, -ch * 0.5, cw, ch, 14, {
      fill: '#f8fafc',
      stroke: colorWithAlpha(col, 0.55),
      lineWidth: 2.5,
      shadow: { blur: 26, dy: 12, color: 'rgba(0, 0, 0, 0.42)' },
    });
    ctx.fillStyle = 'rgba(251, 191, 36, 0.44)';
    ctx.fillRect(-48, -ch * 0.5 - 11, 96, 22);
    ctx.fillStyle = col;
    ctx.beginPath();
    ctx.arc(0, -ch * 0.5 + 26, 8, 0, Math.PI * 2);
    ctx.fill();
    ctx.fillStyle = '#0f172a';
    ctx.font = `900 32px ${STUDIO_FONT_UI}`;
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillText(item.title || `ITEM ${idx + 1}`, 0, -4);
    if (item.sub) {
      ctx.fillStyle = '#475569';
      ctx.font = `700 22px ${STUDIO_FONT_UI}`;
      ctx.fillText(item.sub, 0, 38);
    }
    ctx.restore();
  });

  if (centerLabel && !isPortrait && list.length >= 4) {
    const cp = spring(clamp(localT / 0.65) * 0.85, SPRING_PRESETS.bouncy);
    ctx.save();
    ctx.translate(w * 0.5, h * 0.53);
    ctx.scale(lerp(0.82, 1, cp), lerp(0.82, 1, cp));
    drawRoundedBox(ctx, -185, -72, 370, 144, 24, {
      fill: '#0f172a',
      stroke: accent,
      lineWidth: 4,
      shadow: { blur: 30, dy: 12, color: colorWithAlpha(accent, 0.35) },
    });
    ctx.fillStyle = '#ffffff';
    ctx.font = `900 34px ${STUDIO_FONT_UI}`;
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillText(centerLabel, 0, 2);
    ctx.restore();
  }
}
