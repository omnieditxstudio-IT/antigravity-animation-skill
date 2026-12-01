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
      const e = EASING.travelBalanced(u);
      if (u < 0.45) {
        const k = u / 0.45;
        const s = lerp(1, 2.6, EASING.exitAccel(k));
        ctx.save();
        ctx.translate(w * 0.5, h * 0.5);
        ctx.scale(s, s);
        ctx.translate(-w * 0.5, -h * 0.5);
        ctx.globalAlpha = 1 - k * 0.7;
        drawPrev();
        ctx.restore();
      } else {
        const k = (u - 0.45) / 0.55;
        const s = lerp(0.76, 1.0, EASING.settleSoft(k));
        ctx.save();
        ctx.translate(w * 0.5, h * 0.5);
        ctx.scale(s, s);
        ctx.translate(-w * 0.5, -h * 0.5);
        ctx.globalAlpha = clamp(k * 1.4, 0, 1);
        drawNext();
        ctx.restore();
      }
      break;
    }

    case 'flash_cut': {
      drawNext();
      if (u < 0.45) {
        const flashA = lerp(0.85, 0, u / 0.45);
        ctx.save();
        ctx.fillStyle = opts.flashColor || '#ffffff';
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
