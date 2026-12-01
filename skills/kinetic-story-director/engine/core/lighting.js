/**
 * Atmospheric lighting, practical light pools (LightVeil), drifting dust motes,
 * subtle vignette, and tactile paper/halftone overlays.
 */

import { seededRnd } from './math.js';

/** Draw practical light pools by darkening the periphery outside light circles. */
export function drawLightVeil(ctx, w, h, lights = [], darkness = 0.38) {
  if (!lights || lights.length === 0) return;
  ctx.save();
  // Build offscreen-free radial cutout approximation via composite layers.
  // Draw ambient veil then punch soft pools using destination-out on a helper canvas.
  const veil = getVeilCanvas(w, h);
  const vctx = veil.getContext('2d');
  vctx.globalCompositeOperation = 'source-over';
  vctx.clearRect(0, 0, w, h);
  vctx.fillStyle = `rgba(6, 9, 20, ${darkness})`;
  vctx.fillRect(0, 0, w, h);

  vctx.globalCompositeOperation = 'destination-out';
  for (const light of lights) {
    const { x, y, r = 320, strength = 1.0 } = light;
    const grad = vctx.createRadialGradient(x, y, r * 0.08, x, y, r);
    grad.addColorStop(0, `rgba(0,0,0,${strength})`);
    grad.addColorStop(0.55, `rgba(0,0,0,${strength * 0.55})`);
    grad.addColorStop(1, 'rgba(0,0,0,0)');
    vctx.fillStyle = grad;
    vctx.beginPath();
    vctx.arc(x, y, r, 0, Math.PI * 2);
    vctx.fill();
  }
  ctx.drawImage(veil, 0, 0);

  // Add subtle warm/colored additive glow inside each practical pool.
  ctx.globalCompositeOperation = 'screen';
  for (const light of lights) {
    if (!light.color) continue;
    const { x, y, r = 320, color, glowAlpha = 0.16 } = light;
    const g = ctx.createRadialGradient(x, y, 0, x, y, r * 0.85);
    g.addColorStop(0, colorWithAlpha(color, glowAlpha));
    g.addColorStop(1, colorWithAlpha(color, 0));
    ctx.fillStyle = g;
    ctx.beginPath();
    ctx.arc(x, y, r * 0.85, 0, Math.PI * 2);
    ctx.fill();
  }
  ctx.restore();
}

let cachedVeil = null;
function getVeilCanvas(w, h) {
  if (!cachedVeil || cachedVeil.width !== w || cachedVeil.height !== h) {
    cachedVeil = document.createElement('canvas');
    cachedVeil.width = w;
    cachedVeil.height = h;
  }
  return cachedVeil;
}

/** Deterministic drifting dust motes so frames always feel physically alive. */
export function drawDustMotes(ctx, w, h, globalT, { count = 26, color = '#fff4dc', alpha = 0.25, seed = 91 } = {}) {
  ctx.save();
  ctx.fillStyle = color;
  for (let i = 0; i < count; i++) {
    const x0 = seededRnd(seed, i * 3) * w;
    const y0 = seededRnd(seed, i * 3 + 1) * h;
    const r = 1.2 + seededRnd(seed, i * 3 + 2) * 2.8;
    const speed = 8 + seededRnd(seed + 5, i) * 18;
    const x = (x0 + Math.sin(globalT * 0.7 + i) * 24 + globalT * speed * 0.35) % (w + 40) - 20;
    const y = (y0 - globalT * speed * 0.5 + h * 10) % (h + 40) - 20;
    const pulse = 0.45 + 0.55 * Math.sin(globalT * 1.8 + i * 1.9);
    ctx.globalAlpha = alpha * pulse;
    ctx.beginPath();
    ctx.arc(x, y, r, 0, Math.PI * 2);
    ctx.fill();
  }
  ctx.restore();
}

/** Subtle radial vignette preserving central legibility. */
export function drawVignette(ctx, w, h, strength = 0.34) {
  ctx.save();
  const rOuter = Math.hypot(w, h) * 0.58;
  const g = ctx.createRadialGradient(w * 0.5, h * 0.46, rOuter * 0.42, w * 0.5, h * 0.5, rOuter);
  g.addColorStop(0, 'rgba(0,0,0,0)');
  g.addColorStop(1, `rgba(4, 6, 14, ${strength})`);
  ctx.fillStyle = g;
  ctx.fillRect(0, 0, w, h);
  ctx.restore();
}

/** Light halftone dot pattern for editorial/collage beats (cached offscreen). */
let halftonePattern = null;
export function drawHalftoneOverlay(ctx, w, h, alpha = 0.06, dotColor = '#000000') {
  ctx.save();
  if (!halftonePattern) {
    const tile = document.createElement('canvas');
    tile.width = 16;
    tile.height = 16;
    const tctx = tile.getContext('2d');
    tctx.fillStyle = dotColor;
    tctx.beginPath();
    tctx.arc(4, 4, 1.3, 0, Math.PI * 2);
    tctx.arc(12, 12, 1.3, 0, Math.PI * 2);
    tctx.fill();
    halftonePattern = ctx.createPattern(tile, 'repeat');
  }
  ctx.globalAlpha = alpha;
  ctx.fillStyle = halftonePattern;
  ctx.fillRect(0, 0, w, h);
  ctx.restore();
}

export function colorWithAlpha(hex, alpha) {
  const clean = hex.replace('#', '');
  const full = clean.length === 3
    ? clean.split('').map((c) => c + c).join('')
    : clean.padEnd(6, '0').slice(0, 6);
  const r = parseInt(full.slice(0, 2), 16);
  const g = parseInt(full.slice(2, 4), 16);
  const b = parseInt(full.slice(4, 6), 16);
  return `rgba(${r},${g},${b},${alpha})`;
}
