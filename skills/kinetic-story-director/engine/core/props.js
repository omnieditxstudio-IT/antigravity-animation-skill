/**
 * Reusable Animated Explainer Props & Comic Accents (`props.js`).
 * Every prop derives deterministically from `tSec` / `progress` and attaches cleanly
 * to `rig.armR.end` / `rig.armL.end` or world coordinates.
 */

import { clamp, lerp } from './math.js';
import { colorWithAlpha } from './lighting.js';
import { drawRoundedBox } from './styles.js';

/** Glowing lightbulb prop with animated radial rays for eureka / idea beats. */
export function drawLightbulbProp(ctx, x, y, tSec, { scale = 1, lit = 1, color = '#fbbf24' } = {}) {
  ctx.save();
  ctx.translate(x, y);
  ctx.scale(scale, scale);

  if (lit > 0.05) {
    const pulse = 1 + Math.sin(tSec * 8) * 0.08;
    const g = ctx.createRadialGradient(0, -10, 4, 0, -10, 72 * pulse);
    g.addColorStop(0, colorWithAlpha(color, 0.52 * lit));
    g.addColorStop(1, colorWithAlpha(color, 0));
    ctx.fillStyle = g;
    ctx.beginPath();
    ctx.arc(0, -10, 72 * pulse, 0, Math.PI * 2);
    ctx.fill();

    // Animated rays
    ctx.strokeStyle = color;
    ctx.lineWidth = 3.5;
    ctx.lineCap = 'round';
    ctx.globalAlpha = clamp(lit);
    for (let i = 0; i < 6; i++) {
      const a = -Math.PI * 0.88 + (i / 5) * Math.PI * 0.76;
      const r0 = 28;
      const r1 = 40 + Math.sin(tSec * 10 + i) * 4;
      ctx.beginPath();
      ctx.moveTo(Math.cos(a) * r0, -12 + Math.sin(a) * r0);
      ctx.lineTo(Math.cos(a) * r1, -12 + Math.sin(a) * r1);
      ctx.stroke();
    }
    ctx.globalAlpha = 1;
  }

  // Bulb glass
  ctx.fillStyle = lit > 0.3 ? color : '#94a3b8';
  ctx.strokeStyle = '#1a1625';
  ctx.lineWidth = 3;
  ctx.beginPath();
  ctx.arc(0, -12, 18, Math.PI * 0.75, Math.PI * 2.25);
  ctx.quadraticCurveTo(10, 6, 8, 12);
  ctx.lineTo(-8, 12);
  ctx.quadraticCurveTo(-10, 6, -13, 1);
  ctx.closePath();
  ctx.fill();
  ctx.stroke();

  // Screw base
  drawRoundedBox(ctx, -8, 12, 16, 11, 3, { fill: '#475569', stroke: '#1a1625', lineWidth: 2.5 });
  ctx.restore();
}

/** Open laptop prop with screen light spill onto character or desk. */
export function drawLaptopProp(ctx, x, y, tSec, { scale = 1, openAmt = 1, screenColor = '#38bdf8', alert = false } = {}) {
  ctx.save();
  ctx.translate(x, y);
  ctx.scale(scale, scale);

  // Desk contact shadow
  ctx.fillStyle = 'rgba(0,0,0,0.28)';
  ctx.beginPath();
  ctx.ellipse(0, 6, 56, 8, 0, 0, Math.PI * 2);
  ctx.fill();

  // Screen spill glow
  const g = ctx.createRadialGradient(0, -34, 4, 0, -34, 110);
  g.addColorStop(0, colorWithAlpha(alert ? '#fb7185' : screenColor, 0.25));
  g.addColorStop(1, 'rgba(0,0,0,0)');
  ctx.fillStyle = g;
  ctx.beginPath();
  ctx.arc(0, -34, 110, 0, Math.PI * 2);
  ctx.fill();

  // Screen lid tilted back
  ctx.save();
  ctx.translate(-34, 0);
  ctx.rotate(lerp(1.45, -0.18, clamp(openAmt)));
  drawRoundedBox(ctx, 0, -56, 76, 54, 6, { fill: '#1e293b', stroke: '#0f172a', lineWidth: 3 });
  drawRoundedBox(ctx, 5, -51, 66, 44, 3, { fill: alert ? '#4c1d24' : '#0f172a' });
  // Code / task bars on screen
  ctx.fillStyle = alert ? '#fb7185' : screenColor;
  const barW = 24 + Math.sin(tSec * 4) * 10;
  ctx.fillRect(12, -41, barW, 6);
  ctx.fillStyle = 'rgba(255,255,255,0.45)';
  ctx.fillRect(12, -29, 44, 5);
  ctx.fillRect(12, -19, 30, 5);
  ctx.restore();

  // Base keyboard deck
  drawRoundedBox(ctx, -46, -4, 92, 9, 4, { fill: '#475569', stroke: '#0f172a', lineWidth: 2.5 });
  ctx.restore();
}

/** Coffee mug prop with deterministic rising steam curls. */
export function drawCoffeeMugProp(ctx, x, y, tSec, { scale = 1, mugColor = '#fbbf24' } = {}) {
  ctx.save();
  ctx.translate(x, y);
  ctx.scale(scale, scale);

  // Handle
  ctx.strokeStyle = '#1a1625';
  ctx.lineWidth = 4;
  ctx.beginPath();
  ctx.arc(14, 0, 8, -Math.PI * 0.5, Math.PI * 0.5);
  ctx.stroke();

  // Mug body
  drawRoundedBox(ctx, -14, -14, 28, 30, 5, { fill: mugColor, stroke: '#1a1625', lineWidth: 3 });

  // Animated rising steam wisps
  ctx.strokeStyle = 'rgba(255,255,255,0.52)';
  ctx.lineWidth = 2.5;
  ctx.lineCap = 'round';
  for (let i = 0; i < 2; i++) {
    const phase = (tSec * 0.9 + i * 0.5) % 1;
    const sx = (i === 0 ? -5 : 5) + Math.sin(phase * Math.PI * 2) * 4;
    const sy = -20 - phase * 26;
    ctx.globalAlpha = Math.sin(phase * Math.PI) * 0.7;
    ctx.beginPath();
    ctx.moveTo(sx, sy);
    ctx.quadraticCurveTo(sx + 5, sy - 7, sx - 2, sy - 14);
    ctx.stroke();
  }
  ctx.restore();
}

/** Stopwatch / timer prop with sweeping hand and optional progress arc. */
export function drawStopwatchProp(ctx, x, y, progress, { scale = 1, accent = '#34d399', label = '', labelColor = '#ffffff' } = {}) {
  ctx.save();
  ctx.translate(x, y);
  ctx.scale(scale, scale);

  // Top crown button
  drawRoundedBox(ctx, -7, -42, 14, 10, 3, { fill: '#64748b', stroke: '#1a1625', lineWidth: 2.5 });
  // Dial casing
  ctx.fillStyle = '#0f172a';
  ctx.strokeStyle = '#e2e8f0';
  ctx.lineWidth = 4;
  ctx.beginPath();
  ctx.arc(0, 0, 32, 0, Math.PI * 2);
  ctx.fill();
  ctx.stroke();

  // Progress sweep sector
  const p = clamp(progress, 0, 1);
  if (p > 0) {
    ctx.strokeStyle = accent;
    ctx.lineWidth = 6;
    ctx.lineCap = 'round';
    ctx.beginPath();
    ctx.arc(0, 0, 22, -Math.PI * 0.5, -Math.PI * 0.5 + p * Math.PI * 2);
    ctx.stroke();
  }

  // Sweeping needle
  const ang = -Math.PI * 0.5 + p * Math.PI * 2;
  ctx.strokeStyle = '#ffffff';
  ctx.lineWidth = 3;
  ctx.beginPath();
  ctx.moveTo(0, 0);
  ctx.lineTo(Math.cos(ang) * 18, Math.sin(ang) * 18);
  ctx.stroke();

  if (label) {
    ctx.fillStyle = labelColor;
    ctx.font = '800 16px Inter, system-ui, sans-serif';
    ctx.textAlign = 'center';
    ctx.fillText(label, 0, 52);
  }
  ctx.restore();
}

/** Hourglass prop with sand draining from top bulb to bottom bulb over `progress` in [0, 1]. */
export function drawHourglassProp(ctx, x, y, progress, { scale = 1, sandColor = '#fbbf24' } = {}) {
  const p = clamp(progress, 0, 1);
  ctx.save();
  ctx.translate(x, y);
  ctx.scale(scale, scale);

  // Frame caps
  drawRoundedBox(ctx, -26, -42, 52, 9, 4, { fill: '#475569', stroke: '#1a1625', lineWidth: 2.5 });
  drawRoundedBox(ctx, -26, 33, 52, 9, 4, { fill: '#475569', stroke: '#1a1625', lineWidth: 2.5 });

  // Glass outline
  ctx.fillStyle = 'rgba(255,255,255,0.10)';
  ctx.strokeStyle = '#cbd5e1';
  ctx.lineWidth = 3;
  ctx.beginPath();
  ctx.moveTo(-20, -33);
  ctx.lineTo(20, -33);
  ctx.lineTo(4, 0);
  ctx.lineTo(20, 33);
  ctx.lineTo(-20, 33);
  ctx.lineTo(-4, 0);
  ctx.closePath();
  ctx.fill();
  ctx.stroke();

  // Top & bottom sand
  ctx.fillStyle = sandColor;
  const topFrac = 1 - p;
  if (topFrac > 0.04) {
    const ty = lerp(-4, -30, topFrac);
    const tw = lerp(4, 17, topFrac);
    ctx.beginPath();
    ctx.moveTo(-tw, ty);
    ctx.lineTo(tw, ty);
    ctx.lineTo(2, -3);
    ctx.lineTo(-2, -3);
    ctx.closePath();
    ctx.fill();
  }
  if (p > 0.02) {
    const by = lerp(31, 8, p);
    ctx.beginPath();
    ctx.moveTo(-17, 31);
    ctx.lineTo(17, 31);
    ctx.lineTo(2, by);
    ctx.lineTo(-2, by);
    ctx.closePath();
    ctx.fill();
  }
  // Thin falling stream
  if (p < 0.96) {
    ctx.fillRect(-1.5, -2, 3, 33);
  }
  ctx.restore();
}

/** Crisp comic speech/thought pill anchored cleanly next to a character's head. */
export function drawSpeechBubble(ctx, x, y, text, progress, { bg = '#ffffff', ink = '#1a1625', tailLeft = true } = {}) {
  const p = clamp(progress, 0, 1);
  if (p <= 0.02) return;
  ctx.save();
  ctx.font = '800 28px Inter, system-ui, sans-serif';
  const tw = Math.max(120, ctx.measureText(text).width + 44);
  const th = 58;
  ctx.translate(x, y);
  ctx.scale(p, p);

  drawRoundedBox(ctx, -tw * 0.5, -th * 0.5, tw, th, 20, { fill: bg, stroke: ink, lineWidth: 3.5 });
  ctx.fillStyle = bg;
  ctx.strokeStyle = ink;
  ctx.lineWidth = 3.5;
  ctx.beginPath();
  const tx = tailLeft ? -tw * 0.25 : tw * 0.25;
  ctx.moveTo(tx - 10, th * 0.5 - 2);
  ctx.lineTo(tx + (tailLeft ? -22 : 22), th * 0.5 + 18);
  ctx.lineTo(tx + 10, th * 0.5 - 2);
  ctx.closePath();
  ctx.fill();
  ctx.stroke();

  ctx.fillStyle = ink;
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.fillText(text, 0, 1);
  ctx.restore();
}

/**
 * Oversized macOS-style pointer cursor (oversized-cursor doctrine).
 * Enters along a curved path, compresses cleanly on click (`clickProgress` in [0..1]),
 * and emits an expanding radial ripple at the exact pointer tip (0, 0).
 */
export function drawOversizedCursor(ctx, x, y, clickProgress = 0, opts = {}) {
  const {
    scale = 1.65,
    fill = '#ffffff',
    stroke = '#0f172a',
    rippleColor = '#38bdf8',
    tiltDeg = 0,
  } = opts;
  const cp = clamp(clickProgress, 0, 1);
  const press = cp > 0 && cp < 0.45 ? Math.sin((cp / 0.45) * Math.PI) : 0;
  const tapScale = scale * (1 - press * 0.16);

  ctx.save();
  ctx.translate(x, y);

  // Expanding click ripple centered right on the pointer tip
  if (cp > 0.08 && cp < 0.98) {
    const rp = clamp((cp - 0.08) / 0.9);
    ctx.save();
    ctx.strokeStyle = colorWithAlpha(rippleColor, (1 - rp) * 0.85);
    ctx.lineWidth = lerp(5, 1.5, rp);
    ctx.beginPath();
    ctx.arc(0, 0, lerp(10, 56 * scale * 0.55, rp), 0, Math.PI * 2);
    ctx.stroke();
    ctx.restore();
  }

  ctx.rotate((tiltDeg * Math.PI) / 180);
  ctx.scale(tapScale, tapScale);

  // Contact shadow
  ctx.save();
  ctx.shadowColor = 'rgba(0, 0, 0, 0.42)';
  ctx.shadowBlur = 14;
  ctx.shadowOffsetX = 4;
  ctx.shadowOffsetY = 8;

  // Crisp pointer arrow polygon anchored with tip at (0, 0)
  ctx.fillStyle = fill;
  ctx.strokeStyle = stroke;
  ctx.lineWidth = 2.6;
  ctx.lineJoin = 'round';
  ctx.beginPath();
  ctx.moveTo(0, 0);
  ctx.lineTo(0, 34);
  ctx.lineTo(8.5, 25.5);
  ctx.lineTo(14.5, 39);
  ctx.lineTo(20, 36.5);
  ctx.lineTo(14, 23);
  ctx.lineTo(25, 23);
  ctx.closePath();
  ctx.fill();
  ctx.shadowColor = 'transparent';
  ctx.stroke();
  ctx.restore();

  ctx.restore();
}
