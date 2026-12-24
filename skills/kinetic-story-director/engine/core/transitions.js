/**
 * Expressive non-robotic transitions between multi-style beats:
 * whip-pan with motion streaks, iris portal, shutter split, paper tear, flash cut, and zoom-through.
 */

import { clamp, EASING, lerp, seededRnd } from './math.js';

/**
 * Render outgoing/incoming frame transition given transition spec and normalized progress `u` in [0, 1].
 * `drawPrev()` and `drawNext()` render the two full scenes onto the shared canvas context.
 */
export function renderTransition(ctx, w, h, kind, u, drawPrev, drawNext, opts = {}) {
  u = clamp(u, 0, 1);
  if (kind === 'cut' || !drawPrev) {
    drawNext();
    return;
  }

  switch (kind) {
    case 'whip_pan': {
      const dir = opts.dir === 'right' ? 1 : -1;
      const e = EASING.travelCut(u);
      const offset = e * w * dir;
      ctx.save();
      ctx.translate(offset, 0);
      drawPrev();
      ctx.restore();

      ctx.save();
      ctx.translate(offset - w * dir, 0);
      drawNext();
      ctx.restore();

      // Speed blur streaks peaked at mid-whip for human-edited feel.
      const blurStrength = Math.sin(u * Math.PI);
      if (blurStrength > 0.08) {
        drawSpeedStreaks(ctx, w, h, blurStrength, opts.accent || '#ffffff');
      }
      break;
    }

    case 'iris_wipe': {
      drawPrev();
      const cx = (opts.cx ?? 0.5) * w;
      const cy = (opts.cy ?? 0.48) * h;
      const maxR = Math.hypot(Math.max(cx, w - cx), Math.max(cy, h - cy));
      const r = maxR * EASING.entranceSharp(u);
      ctx.save();
      ctx.beginPath();
      ctx.arc(cx, cy, Math.max(1, r), 0, Math.PI * 2);
      ctx.clip();
      drawNext();
      ctx.restore();
      break;
    }

    case 'paper_tear': {
      drawPrev();
      const e = EASING.entranceSharp(u);
      const tearX = lerp(-80, w + 80, e);
      ctx.save();
      ctx.beginPath();
      ctx.moveTo(0, 0);
      const steps = 28;
      for (let i = 0; i <= steps; i++) {
        const y = (i / steps) * h;
        const jag = (seededRnd(77, i) - 0.5) * 44;
        ctx.lineTo(tearX + jag, y);
      }
      ctx.lineTo(0, h);
      ctx.closePath();
      ctx.save();
      ctx.clip();
      drawNext();
      ctx.restore();

      // Crisp torn white paper edge along the seam.
      ctx.strokeStyle = opts.paperEdge || '#f7f3ea';
      ctx.lineWidth = 10;
      ctx.lineJoin = 'round';
      ctx.beginPath();
      for (let i = 0; i <= steps; i++) {
        const y = (i / steps) * h;
        const jag = (seededRnd(77, i) - 0.5) * 44;
        if (i === 0) ctx.moveTo(tearX + jag, y);
        else ctx.lineTo(tearX + jag, y);
      }
      ctx.stroke();
      ctx.restore();
      break;
    }

    case 'shutter_split': {
      drawPrev();
      const e = EASING.entranceSharp(u);
      const gap = e * (h * 0.55);
      ctx.save();
      ctx.beginPath();
      ctx.rect(0, h * 0.5 - gap, w, gap * 2);
      ctx.clip();
      drawNext();
      ctx.restore();
      break;
    }

    case 'zoom_through': {
      // Opaque outgoing base prevents canvas alpha dip (seam-craft white/dark flash guard).
      if (u < 0.48) {
        const k = u / 0.48;
        const s = lerp(1, 1.55, EASING.power4In(k));
        ctx.save();
        ctx.translate(w * 0.5, h * 0.5);
        ctx.scale(s, s);
        ctx.translate(-w * 0.5, -h * 0.5);
        drawPrev();
        ctx.restore();
      } else {
        const k = (u - 0.48) / 0.52;
        const sPrev = lerp(1.55, 1.85, k);
        ctx.save();
        ctx.translate(w * 0.5, h * 0.5);
        ctx.scale(sPrev, sPrev);
        ctx.translate(-w * 0.5, -h * 0.5);
        drawPrev();
        ctx.restore();

        const sNext = lerp(0.84, 1.0, EASING.power4Out(k));
        ctx.save();
        ctx.globalAlpha = clamp(0.38 + k * 0.85, 0, 1);
        ctx.translate(w * 0.5, h * 0.5);
        ctx.scale(sNext, sNext);
        ctx.translate(-w * 0.5, -h * 0.5);
        drawNext();
        ctx.restore();
      }
      break;
    }

    case 'inverse_zoom': {
      // Mirrored scale-sign depth seam (cut-the-curve): outgoing recedes, incoming settles from front.
      if (u < 0.48) {
        const k = u / 0.48;
        const s = lerp(1.0, 0.84, EASING.power4In(k));
        drawNext();
        ctx.save();
        ctx.globalAlpha = clamp(1 - k * 0.35, 0, 1);
        ctx.translate(w * 0.5, h * 0.5);
        ctx.scale(s, s);
        ctx.translate(-w * 0.5, -h * 0.5);
        drawPrev();
        ctx.restore();
      } else {
        const k = (u - 0.48) / 0.52;
        const s = lerp(1.16, 1.0, EASING.power4Out(k));
        drawPrev();
        ctx.save();
        ctx.globalAlpha = clamp(0.4 + k * 0.85, 0, 1);
        ctx.translate(w * 0.5, h * 0.5);
        ctx.scale(s, s);
        ctx.translate(-w * 0.5, -h * 0.5);
        drawNext();
        ctx.restore();
      }
      break;
    }

    case 'cut_the_curve': {
      // Partial-travel (~14% frame) velocity-matched directional cut (power4In -> power4Out).
      const dir = opts.dir === 'right' ? 1 : -1;
      const travel = w * 0.14;
      if (u < 0.46) {
        const k = u / 0.46;
        const dx = dir * travel * EASING.power4In(k);
        drawNext();
        ctx.save();
        ctx.globalAlpha = clamp(1 - k * 0.4, 0, 1);
        ctx.translate(dx, 0);
        drawPrev();
        ctx.restore();
      } else {
        const k = (u - 0.46) / 0.54;
        const dx = -dir * travel * (1 - EASING.power4Out(k));
        drawPrev();
        ctx.save();
        ctx.globalAlpha = clamp(0.4 + k * 0.85, 0, 1);
        ctx.translate(dx, 0);
        drawNext();
        ctx.restore();
      }
      const blur = Math.sin(u * Math.PI);
      if (blur > 0.18) drawSpeedStreaks(ctx, w, h, blur * 0.55, opts.accent || '#fbbf24');
      break;
    }

    case 'card_wipe': {
      // Angled editorial reveal with accent seam stroke.
      drawPrev();
      const e = EASING.entranceSharp(u);
      const slant = w * 0.12;
      const edgeX = lerp(-slant, w + slant, e);
      ctx.save();
      ctx.beginPath();
      ctx.moveTo(0, 0);
      ctx.lineTo(edgeX + slant * 0.5, 0);
      ctx.lineTo(edgeX - slant * 0.5, h);
      ctx.lineTo(0, h);
      ctx.closePath();
      ctx.save();
      ctx.clip();
      drawNext();
      ctx.restore();
      ctx.strokeStyle = opts.accent || '#fbbf24';
      ctx.lineWidth = 6;
      ctx.beginPath();
      ctx.moveTo(edgeX + slant * 0.5, 0);
      ctx.lineTo(edgeX - slant * 0.5, h);
      ctx.stroke();
      ctx.restore();
      break;
    }

    case 'flash_cut': {
      // Capped peak alpha (0.38) prevents false luma flash QA failures (>52 luma jump).
      drawNext();
      if (u < 0.45) {
        const flashA = lerp(0.38, 0, u / 0.45);
        ctx.save();
        ctx.fillStyle = opts.flashColor || '#fef3c7';
        ctx.globalAlpha = flashA;
        ctx.fillRect(0, 0, w, h);
        ctx.restore();
      }
      break;
    }

    default:
      drawNext();
  }
}

function drawSpeedStreaks(ctx, w, h, strength, color) {
  ctx.save();
  ctx.strokeStyle = color;
  for (let i = 0; i < 16; i++) {
    const y = seededRnd(401, i) * h;
    const len = 180 + seededRnd(402, i) * 420;
    const x = seededRnd(403, i) * (w - len);
    ctx.globalAlpha = strength * (0.14 + seededRnd(404, i) * 0.22);
    ctx.lineWidth = 2 + seededRnd(405, i) * 6;
    ctx.beginPath();
    ctx.moveTo(x, y);
    ctx.lineTo(x + len, y);
    ctx.stroke();
  }
  ctx.restore();
}
