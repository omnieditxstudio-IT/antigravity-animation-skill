/**
 * Deterministic organic hand-drawn stroke primitives (roughjs-inspired without external deps).
 * Gives sketch/notebook beats genuine ink warmth, wobble, and progressive drawOn(progress).
 */

import { clamp, lerp, seededRnd } from './math.js';

/** Draw a hand-drawn ink line between two points with multi-pass organic wobble and draw-on. */
export function drawRoughLine(ctx, x1, y1, x2, y2, opts = {}) {
  const {
    stroke = '#1e293b',
    lineWidth = 3.5,
    roughness = 1.8,
    seed = 7,
    progress = 1,
    passes = 2,
  } = opts;
  const p = clamp(progress, 0, 1);
  if (p <= 0.005) return;

  const dist = Math.hypot(x2 - x1, y2 - y1);
  const steps = Math.max(4, Math.round(dist / 22));
  const nx = -(y2 - y1) / (dist || 1);
  const ny = (x2 - x1) / (dist || 1);

  ctx.save();
  ctx.strokeStyle = stroke;
  ctx.lineWidth = lineWidth;
  ctx.lineCap = 'round';
  ctx.lineJoin = 'round';

  for (let pass = 0; pass < passes; pass++) {
    ctx.globalAlpha = pass === 0 ? 0.95 : 0.45;
    ctx.beginPath();
    const maxStep = Math.ceil(steps * p);
    for (let i = 0; i <= maxStep; i++) {
      const frac = Math.min(i / steps, p);
      const jitter = (seededRnd(seed + pass * 97, i) - 0.5) * roughness * 2.2;
      const px = lerp(x1, x2, frac) + nx * jitter;
      const py = lerp(y1, y2, frac) + ny * jitter;
      if (i === 0) ctx.moveTo(px, py);
      else ctx.lineTo(px, py);
    }
    ctx.stroke();
  }
  ctx.restore();
}

export function drawRoughPath(ctx, points, opts = {}) {
  if (!points || points.length < 2) return;
  const total = points.length - 1;
  const prog = clamp(opts.progress ?? 1, 0, 1);
  for (let i = 0; i < total; i++) {
    const segP = clamp((prog * total) - i, 0, 1);
    if (segP <= 0) break;
    drawRoughLine(ctx, points[i].x, points[i].y, points[i + 1].x, points[i + 1].y, {
      ...opts,
      seed: (opts.seed ?? 11) + i * 37,
      progress: segP,
    });
  }
}

export function drawRoughRect(ctx, x, y, w, h, opts = {}) {
  const { fill = null, progress = 1 } = opts;
  if (fill) {
    ctx.save();
    ctx.fillStyle = fill;
    ctx.globalAlpha = clamp(progress * 1.4, 0, 1);
    ctx.fillRect(x, y, w, h);
    ctx.restore();
  }
  drawRoughPath(
    ctx,
    [
      { x, y },
      { x: x + w, y },
      { x: x + w, y: y + h },
      { x, y: y + h },
      { x, y },
    ],
    opts
  );
}

export function drawRoughEllipse(ctx, cx, cy, w, h, opts = {}) {
  const {
    fill = null,
    stroke = '#1e293b',
    lineWidth = 3.2,
    roughness = 1.6,
    seed = 23,
    progress = 1,
  } = opts;
  const p = clamp(progress, 0, 1);
  if (p <= 0.005) return;

  const rx = w * 0.5;
  const ry = h * 0.5;
  const segs = 26;

  if (fill) {
    ctx.save();
    ctx.fillStyle = fill;
    ctx.beginPath();
    ctx.ellipse(cx, cy, rx, ry, 0, 0, Math.PI * 2);
    ctx.fill();
    ctx.restore();
  }

  ctx.save();
  ctx.strokeStyle = stroke;
  ctx.lineWidth = lineWidth;
  ctx.lineCap = 'round';
  for (let pass = 0; pass < 2; pass++) {
    ctx.globalAlpha = pass === 0 ? 0.95 : 0.42;
    ctx.beginPath();
    const maxI = Math.ceil(segs * p);
    for (let i = 0; i <= maxI; i++) {
      const a = (Math.min(i, segs) / segs) * Math.PI * 2.04 + pass * 0.12;
      const j = (seededRnd(seed + pass * 53, i) - 0.5) * roughness * 2.1;
      const px = cx + Math.cos(a) * (rx + j);
      const py = cy + Math.sin(a) * (ry + j);
      if (i === 0) ctx.moveTo(px, py);
      else ctx.lineTo(px, py);
    }
    ctx.stroke();
  }
  ctx.restore();
}

export function drawRoughArrow(ctx, x1, y1, x2, y2, opts = {}) {
  const p = clamp(opts.progress ?? 1, 0, 1);
  if (p <= 0.01) return;
  drawRoughLine(ctx, x1, y1, x2, y2, { ...opts, progress: clamp(p / 0.75, 0, 1) });
  if (p > 0.72) {
    const headP = clamp((p - 0.72) / 0.28, 0, 1);
    const ang = Math.atan2(y2 - y1, x2 - x1);
    const headLen = opts.headLen || 22;
    const p1 = { x: x2 - Math.cos(ang - 0.48) * headLen, y: y2 - Math.sin(ang - 0.48) * headLen };
    const p2 = { x: x2 - Math.cos(ang + 0.48) * headLen, y: y2 - Math.sin(ang + 0.48) * headLen };
    drawRoughLine(ctx, x2, y2, p1.x, p1.y, { ...opts, seed: (opts.seed ?? 5) + 101, progress: headP });
    drawRoughLine(ctx, x2, y2, p2.x, p2.y, { ...opts, seed: (opts.seed ?? 5) + 202, progress: headP });
  }
}
