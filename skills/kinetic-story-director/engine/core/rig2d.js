/**
 * Anti-robotic 2D Character Acting Rig:
 * - Analytical 2-bone IK limbs (keeps feet planted during crouches & weight shifts)
 * - 3/4 & profile yaw projection (`yaw` in [-1, 1])
 * - Volume-preserving squash & stretch anchored at the floor contact
 * - Secondary overlapping lag on hair/scarf/coat tails
 * - Blink-masked expression transitions (`faceAt`) + organic eye saccades
 * - `getHandWorldPos()` for physically attached props
 * - 3 distinct art skins (`editorial`, `ink-toon`, `sketch-rough`)
 */

import { clamp, EASING, lerp, seededRnd, squashScale } from './math.js';
import { drawRoughEllipse, drawRoughPath } from './rough.js';

/** Solve 2-bone IK in 2D space. Returns `{ mid, end }` reachable points. */
export function solveIK2Bone(root, target, l1, l2, bendSign = 1) {
  const dx = target.x - root.x;
  const dy = target.y - root.y;
  const rawDist = Math.hypot(dx, dy) || 0.001;
  const maxReach = Math.max(0.01, l1 + l2 - 0.5);
  const minReach = Math.abs(l1 - l2) + 0.5;
  const dist = clamp(rawDist, minReach, maxReach);

  const baseAngle = Math.atan2(dy, dx);
  const cosA = clamp((l1 * l1 + dist * dist - l2 * l2) / (2 * l1 * dist), -1, 1);
  const angleA = Math.acos(cosA);
  const shoulderAngle = baseAngle + bendSign * angleA;

  const mid = {
    x: root.x + Math.cos(shoulderAngle) * l1,
    y: root.y + Math.sin(shoulderAngle) * l1,
  };
  const scaleBack = dist / rawDist;
  const end = {
    x: root.x + dx * scaleBack,
    y: root.y + dy * scaleBack,
  };
  return { mid, end };
}

/** Resolve two-bone joint from angles `{ a, b }` (deg from straight down + lower bend). */
export function solveFK2Bone(root, l1, l2, angles = { a: 0, b: 0 }) {
  const rad1 = ((angles.a ?? 0) * Math.PI) / 180 + Math.PI * 0.5;
  const mid = {
    x: root.x + Math.cos(rad1) * l1,
    y: root.y + Math.sin(rad1) * l1,
  };
  const rad2 = rad1 + ((angles.b ?? 0) * Math.PI) / 180;
  const end = {
    x: mid.x + Math.cos(rad2) * l2,
    y: mid.y + Math.sin(rad2) * l2,
  };
  return { mid, end };
}

/**
 * Compute expression + automatic blink envelope around expression swaps & periodic blinks.
 * `keys`: array of `[timeSec, exprName]` sorted ascending.
 */
export function faceAt(tSec, keys = [[0, 'neutral']], seed = 13) {
  let expr = keys[0]?.[1] || 'neutral';
  let swapBlink = 0;
  for (let i = 0; i < keys.length; i++) {
    const [kt, ke] = keys[i];
    if (tSec >= kt) expr = ke;
    // Blink cleanly across expression swaps (prevents robotic instantaneous pops).
    if (i > 0) {
      const dt = Math.abs(tSec - kt);
      if (dt < 0.08) swapBlink = Math.max(swapBlink, 1 - dt / 0.08);
    }
  }
  // Natural periodic blinks every ~2.3 seconds.
  const cycle = 2.1 + seededRnd(seed, 0) * 0.9;
  const phase = (tSec + seededRnd(seed, 1) * 1.5) % cycle;
  let naturalBlink = 0;
  if (phase < 0.13) {
    naturalBlink = Math.sin((phase / 0.13) * Math.PI);
  }
  return { expr, blink: clamp(Math.max(swapBlink, naturalBlink)) };
}

/** Preset acted poses — expressive, asymmetric, grounded (never stiff symmetry!). */
export const ACTED_POSES = {
  idle_engaged: {
    lean: 4, headTilt: -3, squash: 0,
    armL: { a: 14, b: -24 }, armR: { a: -18, b: -42 },
    handL: 'rest', handR: 'open',
  },
  curious_lean: {
    lean: 12, headTilt: 11, squash: 0.04,
    armL: { a: 22, b: -30 }, armR: { a: -54, b: -68 },
    handL: 'rest', handR: 'chin',
  },
  anticipation_crouch: {
    lean: 18, headTilt: -10, squash: 0.18,
    armL: { a: 36, b: -50 }, armR: { a: 30, b: -45 },
    handL: 'fist', handR: 'fist',
  },
  eureka_point: {
    lean: -8, headTilt: -7, squash: -0.09,
    armL: { a: 18, b: -25 }, armR: { a: -128, b: -16 },
    handL: 'hip', handR: 'point',
  },
  overwhelmed: {
    lean: -10, headTilt: 14, squash: 0.10,
    armL: { a: -98, b: -75 }, armR: { a: -106, b: 78 },
    handL: 'open', handR: 'open',
  },
  present_callout: {
    lean: 6, headTilt: -4, squash: -0.02,
    armL: { a: 26, b: -18 }, armR: { a: -78, b: -22 },
    handL: 'rest', handR: 'open',
  },
  walking_step: (phase, stride = 38) => {
    const s = Math.sin(phase);
    const c = Math.cos(phase);
    return {
      lean: 7,
      headTilt: c * 2.5,
      squash: -Math.abs(s) * 0.04,
      footLOffset: { x: s * stride, y: Math.max(0, -c) * -22 },
      footROffset: { x: -s * stride, y: Math.max(0, c) * -22 },
      armL: { a: -s * 34, b: -24 },
      armR: { a: s * 34, b: -24 },
    };
  },
};

export const CHARACTER_LOOKS = {
  aria: {
    skin: 'editorial',
    head: '#f4d3b8',
    hair: '#1f2336',
    top: '#3b82f6',
    bottom: '#1e293b',
    shoe: '#f8fafc',
    ink: '#161822',
    accent: '#fbbf24',
    hairStyle: 'bob',
  },
  leo: {
    skin: 'ink-toon',
    head: '#f1c9a5',
    hair: '#2b1d2e',
    top: '#ef6c4d',
    bottom: '#273043',
    shoe: '#e2e8f0',
    ink: '#221526',
    accent: '#ffd166',
    hairStyle: 'tuft',
  },
  sketch: {
    skin: 'sketch-rough',
    head: '#fffdf7',
    hair: '#1e293b',
    top: '#fef08a',
    bottom: '#334155',
    shoe: '#1e293b',
    ink: '#171717',
    accent: '#fb7185',
    hairStyle: 'messy',
  },
  pip: {
    skin: 'stick-expressive',
    head: '#ffffff',
    hair: '#18181b',
    top: '#18181b',
    bottom: '#18181b',
    shoe: '#f97316',
    ink: '#18181b',
    accent: '#f97316',
    hairStyle: 'none',
  },
  pip_light: {
    skin: 'stick-expressive',
    head: '#fffcf5',
    hair: '#1c1427',
    top: '#f8fafc',
    bottom: '#f8fafc',
    shoe: '#fbbf24',
    ink: '#1c1427',
    accent: '#fbbf24',
    hairStyle: 'none',
  },
  fox: {
    skin: 'ink-toon',
    head: '#ea580c',
    hair: '#ea580c',
    top: '#ea580c',
    bottom: '#c2410c',
    shoe: '#261a14',
    ink: '#261a14',
    accent: '#fed7aa',
    muzzle: '#fff7ed',
    tailTip: '#fff7ed',
    ears: 'fox',
    tail: 'bushy',
    whiskers: true,
    hairStyle: 'none',
  },
  tabby: {
    skin: 'ink-toon',
    head: '#f59e0b',
    hair: '#f59e0b',
    top: '#fef3c7',
    bottom: '#d97706',
    shoe: '#fffbeb',
    ink: '#292018',
    accent: '#ea580c',
    muzzle: '#fffbeb',
    tailTip: '#fef3c7',
    ears: 'cat',
    tail: 'curved',
    whiskers: true,
    hairStyle: 'none',
  },
  mira: {
    skin: 'ink-toon',
    head: '#f5cfa8',
    hair: '#3b1f2b',
    top: '#e06d53',
    bottom: '#2c3e50',
    shoe: '#eab308',
    ink: '#21151c',
    accent: '#eab308',
    hairStyle: 'bob',
  },
};

/** Compute solved rig geometry in world space so props & cameras can bind to joints/hands. */
export function computeRigGeometry(pose, dims = {}) {
  const scale = pose.scale ?? 1;
  const h = 260 * scale;
  const thighLen = 58 * scale;
  const shinLen = 58 * scale;
  const torsoLen = 78 * scale;
  const upperArmLen = 46 * scale;
  const foreArmLen = 42 * scale;
  const headR = 36 * scale;

  const { sx, sy } = squashScale(pose.squash ?? 0);
  const footY = pose.y ?? 0;
  const groundHipOffset = (thighLen + shinLen - 3 * scale) * sy;
  const leanRad = ((pose.lean ?? 0) * Math.PI) / 180;

  const hip = {
    x: (pose.x ?? 0) + Math.sin(leanRad) * 10 * scale,
    y: footY - groundHipOffset + (pose.jumpY ?? 0) * scale,
  };
  const shoulder = {
    x: hip.x + Math.sin(leanRad) * torsoLen * sx,
    y: hip.y - Math.cos(leanRad) * torsoLen * sy,
  };
  const headCenter = {
    x: shoulder.x + Math.sin(leanRad + ((pose.headTilt ?? 0) * Math.PI) / 180) * (headR * 1.18),
    y: shoulder.y - Math.cos(leanRad) * (headR * 1.24),
  };

  const yaw = clamp(pose.yaw ?? 0.35, -1, 1);
  const hipHalf = lerp(16, 6, Math.abs(yaw)) * scale * sx;
  const shHalf = lerp(22, 8, Math.abs(yaw)) * scale * sx;

  const footLOff = pose.footLOffset || { x: 0, y: 0 };
  const footROff = pose.footROffset || { x: 0, y: 0 };
  const legBend = yaw >= 0 ? -1 : 1;

  const legL = solveIK2Bone(
    { x: hip.x - hipHalf, y: hip.y },
    { x: (pose.x ?? 0) - hipHalf * 1.2 + footLOff.x * scale, y: footY + footLOff.y * scale },
    thighLen,
    shinLen,
    legBend
  );
  const legR = solveIK2Bone(
    { x: hip.x + hipHalf, y: hip.y },
    { x: (pose.x ?? 0) + hipHalf * 1.2 + footROff.x * scale, y: footY + footROff.y * scale },
    thighLen,
    shinLen,
    legBend
  );

  const shL = { x: shoulder.x - shHalf, y: shoulder.y + 8 * scale };
  const shR = { x: shoulder.x + shHalf, y: shoulder.y + 8 * scale };

  const armL = pose.handLTarget
    ? solveIK2Bone(shL, pose.handLTarget, upperArmLen, foreArmLen, -1)
    : solveFK2Bone(shL, upperArmLen, foreArmLen, pose.armL || { a: 16, b: -20 });
  const armR = pose.handRTarget
    ? solveIK2Bone(shR, pose.handRTarget, upperArmLen, foreArmLen, 1)
    : solveFK2Bone(shR, upperArmLen, foreArmLen, pose.armR || { a: -20, b: -35 });

  return {
    scale, sx, sy, yaw, h, headR, torsoLen,
    hip, shoulder, headCenter, shL, shR, legL, legR, armL, armR, footY,
  };
}

/** Draw the complete articulated character with ground shadow, rim light, and acted face. */
export function drawCharacter(ctx, pose, look = CHARACTER_LOOKS.aria, opts = {}) {
  const g = computeRigGeometry(pose);
  const skin = opts.skin || look.skin || 'editorial';
  const isSketch = skin === 'sketch-rough';
  const isStick = skin === 'stick-expressive';
  const rimSide = opts.rimSide ?? 1; // +1 right lit rim, -1 left lit rim, 0 off
  const rimColor = opts.rimColor || '#ffd9a0';
  const sway = pose.sway ?? 0;

  ctx.save();

  // 1. Grounded contact shadow (prevents floating!)
  const shadowW = 48 * g.scale * g.sx;
  ctx.fillStyle = 'rgba(0, 0, 0, 0.28)';
  ctx.beginPath();
  ctx.ellipse(pose.x ?? 0, g.footY + 3 * g.scale, shadowW, 10 * g.scale, 0, 0, Math.PI * 2);
  ctx.fill();

  const farArmFirst = g.yaw >= 0;
  const drawLimb = (root, limb, color, width, isArm = false, handMode = 'open') => {
    if (isSketch) {
      drawRoughPath(ctx, [root, limb.mid, limb.end], {
        stroke: look.ink,
        lineWidth: width,
        seed: isArm ? 21 : 31,
        roughness: 1.5,
      });
    } else {
      ctx.lineCap = 'round';
      ctx.lineJoin = 'round';
      // Outline pass for ink-toon & light stick-expressive styles (skip double outline when limb itself is dark ink)
      const isDarkStickLimb = isStick && color.toLowerCase() === look.ink.toLowerCase();
      if (skin === 'ink-toon' || (isStick && !isDarkStickLimb)) {
        ctx.strokeStyle = look.ink;
        ctx.lineWidth = width + (isStick ? 4.2 : 5) * g.scale;
        ctx.beginPath();
        ctx.moveTo(root.x, root.y);
        ctx.lineTo(limb.mid.x, limb.mid.y);
        ctx.lineTo(limb.end.x, limb.end.y);
        ctx.stroke();
      }
      ctx.strokeStyle = color;
      ctx.lineWidth = width;
      ctx.beginPath();
      ctx.moveTo(root.x, root.y);
      ctx.lineTo(limb.mid.x, limb.mid.y);
      ctx.lineTo(limb.end.x, limb.end.y);
      ctx.stroke();
    }

    if (isArm) {
      drawHand(ctx, limb.end, limb.mid, handMode, look, g.scale, skin);
    } else {
      drawShoe(ctx, limb.end, g.yaw, look, g.scale, skin);
    }
  };

  const legW = (isStick ? 7.8 : 14) * g.scale;
  const armW = (isStick ? 6.6 : 11) * g.scale;

  // Far arm behind torso
  if (farArmFirst) {
    drawLimb(g.shL, g.armL, shadeHex(look.top, -18), armW, true, pose.handL || 'rest');
  } else {
    drawLimb(g.shR, g.armR, shadeHex(look.top, -18), armW, true, pose.handR || 'open');
  }

  // Animal tail behind hips/legs with secondary lag
  if (look.tail) {
    drawAnimalTail(ctx, g, pose, look);
  }

  // Legs
  const legHipOff = isStick ? 3 * g.scale : 6 * g.scale;
  drawLimb({ x: g.hip.x - (g.yaw >= 0 ? legHipOff : -legHipOff), y: g.hip.y }, g.legL, shadeHex(look.bottom, g.yaw >= 0 ? -12 : 0), legW, false);
  drawLimb({ x: g.hip.x + (g.yaw >= 0 ? legHipOff : -legHipOff), y: g.hip.y }, g.legR, shadeHex(look.bottom, g.yaw < 0 ? -12 : 0), legW, false);

  // Neck + Torso: seamless single-layer ink silhouette under inner fill for stick-expressive
  if (isStick) {
    ctx.save();
    ctx.lineCap = 'round';
    ctx.lineJoin = 'round';
    const midSpineX = (g.hip.x + g.shoulder.x) * 0.5 - ((pose.lean ?? 0) * 0.35) * g.scale;
    const midSpineY = (g.hip.y + g.shoulder.y) * 0.5;
    const drawStickBody = (strokeStyle, extraW) => {
      ctx.strokeStyle = strokeStyle;
      // Neck
      ctx.lineWidth = (5.5 + extraW) * g.scale * g.sx;
      ctx.beginPath();
      ctx.moveTo(g.shoulder.x, g.shoulder.y + 6 * g.scale);
      ctx.lineTo(g.headCenter.x, g.headCenter.y + g.headR * 0.55);
      ctx.stroke();
      // Curved Spine
      ctx.lineWidth = (9.2 + extraW) * g.scale * g.sx;
      ctx.beginPath();
      ctx.moveTo(g.hip.x, g.hip.y + 1 * g.scale);
      ctx.quadraticCurveTo(midSpineX, midSpineY, g.shoulder.x, g.shoulder.y + 6 * g.scale);
      ctx.stroke();
      // Collar crossbar connecting shoulders
      ctx.lineWidth = (6.2 + extraW) * g.scale;
      ctx.beginPath();
      ctx.moveTo(g.shL.x, g.shL.y);
      ctx.lineTo(g.shR.x, g.shR.y);
      ctx.stroke();
    };
    const isDarkStick = look.top.toLowerCase() === look.ink.toLowerCase();
    drawStickBody(look.ink, isDarkStick ? 1.0 : 4.4);
    if (!isDarkStick) drawStickBody(look.top, 0);
    ctx.restore();
  } else {
    // Neck connecting shoulder & head cleanly (prevents floating head gap)
    ctx.save();
    ctx.strokeStyle = shadeHex(look.head, -14);
    ctx.lineWidth = 14 * g.scale * g.sx;
    ctx.lineCap = 'round';
    ctx.beginPath();
    ctx.moveTo(g.shoulder.x, g.shoulder.y + 4 * g.scale);
    ctx.lineTo(g.headCenter.x, g.headCenter.y + g.headR * 0.55);
    ctx.stroke();
    ctx.restore();

    const torsoTopW = lerp(24, 14, Math.abs(g.yaw)) * g.scale * g.sx;
    const torsoBotW = lerp(20, 13, Math.abs(g.yaw)) * g.scale * g.sx;
    ctx.save();
    ctx.beginPath();
    ctx.moveTo(g.shoulder.x - torsoTopW, g.shoulder.y + 3 * g.scale);
    ctx.quadraticCurveTo(g.shoulder.x, g.shoulder.y - 6 * g.scale, g.shoulder.x + torsoTopW, g.shoulder.y + 3 * g.scale);
    ctx.quadraticCurveTo(g.hip.x + torsoBotW * 1.1, (g.shoulder.y + g.hip.y) * 0.5, g.hip.x + torsoBotW, g.hip.y + 8 * g.scale);
    ctx.lineTo(g.hip.x - torsoBotW, g.hip.y + 8 * g.scale);
    ctx.quadraticCurveTo(g.hip.x - torsoBotW * 1.1, (g.shoulder.y + g.hip.y) * 0.5, g.shoulder.x - torsoTopW, g.shoulder.y + 3 * g.scale);
    ctx.closePath();
    ctx.fillStyle = look.top;
    ctx.fill();
    if (skin === 'ink-toon' || isSketch) {
      ctx.strokeStyle = look.ink;
      ctx.lineWidth = (isSketch ? 3.2 : 3.8) * g.scale;
      ctx.stroke();
    }
    // Animal cream belly bib OR human silhouette rim highlight
    if (look.ears && look.muzzle) {
      ctx.fillStyle = look.muzzle;
      ctx.beginPath();
      const bellyCx = (g.shoulder.x + g.hip.x) * 0.5 + g.yaw * torsoTopW * 0.25;
      const bellyCy = (g.shoulder.y + g.hip.y) * 0.5 + 4 * g.scale;
      ctx.ellipse(bellyCx, bellyCy, torsoTopW * 0.52, g.torsoLen * 0.36, 0, 0, Math.PI * 2);
      ctx.fill();
    } else if (rimSide !== 0) {
      ctx.strokeStyle = rimColor;
      ctx.lineWidth = 3 * g.scale;
      ctx.globalAlpha = 0.72;
      ctx.beginPath();
      const rxS = g.shoulder.x + rimSide * (torsoTopW - 2 * g.scale);
      const rxH = g.hip.x + rimSide * (torsoBotW - 2 * g.scale);
      ctx.moveTo(rxS, g.shoulder.y + 4 * g.scale);
      ctx.lineTo(rxH, g.hip.y + 2 * g.scale);
      ctx.stroke();
      ctx.globalAlpha = 1;
    }
    ctx.restore();
  }

  // Secondary overlapping scarf/drawstring tail lagging behind motion (human outfits)
  if (look.accent && !look.ears) {
    ctx.save();
    ctx.strokeStyle = look.accent;
    ctx.lineWidth = 5 * g.scale;
    ctx.lineCap = 'round';
    const tailX = g.shoulder.x - g.yaw * 10 * g.scale + sway * 18 * g.scale;
    ctx.beginPath();
    ctx.moveTo(g.shoulder.x, g.shoulder.y + 6 * g.scale);
    ctx.quadraticCurveTo(
      g.shoulder.x + sway * 10 * g.scale,
      g.shoulder.y + 24 * g.scale,
      tailX,
      g.shoulder.y + 38 * g.scale
    );
    ctx.stroke();
    ctx.restore();
  }

  // Head + Hair + Expressive Face
  drawHeadAndFace(ctx, g, pose, look, skin, rimSide, rimColor);

  // Near arm in front of torso
  if (farArmFirst) {
    drawLimb(g.shR, g.armR, look.top, armW, true, pose.handR || 'open');
  } else {
    drawLimb(g.shL, g.armL, look.top, armW, true, pose.handL || 'rest');
  }

  ctx.restore();
  return g;
}

function drawAnimalTail(ctx, g, pose, look) {
  const dir = g.yaw >= 0 ? -1 : 1;
  const sway = (pose.sway ?? 0) * 18 + Math.sin((pose.tSec ?? pose.jumpY ?? 0) * 3.4) * 8;
  const s = g.scale;
  const baseX = g.hip.x + dir * 10 * s;
  const baseY = g.hip.y + 4 * s;
  const tipX = baseX + dir * (look.tail === 'bushy' ? 62 : 52) * s + sway * s;
  const tipY = baseY - (look.tail === 'bushy' ? 42 : 50) * s;
  const midX = (baseX + tipX) * 0.5 + dir * 14 * s;
  const midY = baseY + 12 * s;

  ctx.save();
  ctx.lineCap = 'round';
  ctx.strokeStyle = look.ink;
  ctx.lineWidth = (look.tail === 'bushy' ? 28 : 16) * s;
  ctx.beginPath();
  ctx.moveTo(baseX, baseY);
  ctx.quadraticCurveTo(midX, midY, tipX, tipY);
  ctx.stroke();

  ctx.strokeStyle = look.head;
  ctx.lineWidth = (look.tail === 'bushy' ? 21 : 10) * s;
  ctx.stroke();

  if (look.tailTip) {
    ctx.fillStyle = look.tailTip;
    ctx.beginPath();
    ctx.arc(tipX, tipY, (look.tail === 'bushy' ? 11 : 6) * s, 0, Math.PI * 2);
    ctx.fill();
  }
  ctx.restore();
}

function drawHeadAndFace(ctx, g, pose, look, skin, rimSide, rimColor) {
  const { headCenter, headR, sx, sy, yaw, scale } = g;
  const rx = headR * lerp(1.0, 0.9, Math.abs(yaw)) * sx;
  const ry = headR * 0.94 * sy;
  const headRot = ((pose.headTilt ?? 0) * Math.PI) / 180;

  ctx.save();
  ctx.translate(headCenter.x, headCenter.y);
  ctx.rotate(headRot);

  // Back hair silhouette behind head for appealing bob/character shape
  if (look.hairStyle === 'bob') {
    ctx.fillStyle = shadeHex(look.hair, -10);
    ctx.beginPath();
    ctx.ellipse(-yaw * rx * 0.22, ry * 0.12, rx * 1.08, ry * 1.06, 0, Math.PI * 0.85, Math.PI * 2.15);
    ctx.fill();
  }

  // Head silhouette (bean-shaped slight chin taper for natural appeal)
  const headScale = skin === 'stick-expressive' ? 1.12 : 1.0;
  const hrx = rx * headScale;
  const hry = ry * headScale;

  // Animal pointed ears behind head edge (inherits head tilt & depth yaw)
  if (look.ears) {
    const earH = (look.ears === 'fox' ? 0.96 : 0.78) * hry;
    const earW = (look.ears === 'fox' ? 0.38 : 0.34) * hrx;
    [-1, 1].forEach((side) => {
      const ex = side * hrx * 0.56 + yaw * hrx * 0.12;
      const ey = -hry * 0.72;
      ctx.save();
      ctx.translate(ex, ey);
      ctx.rotate(side * 0.26);
      ctx.beginPath();
      ctx.moveTo(-earW, hry * 0.24);
      ctx.lineTo(0, -earH);
      ctx.lineTo(earW, hry * 0.24);
      ctx.closePath();
      ctx.fillStyle = look.head;
      ctx.fill();
      ctx.strokeStyle = look.ink;
      ctx.lineWidth = 3.2 * scale;
      ctx.stroke();

      ctx.beginPath();
      ctx.moveTo(-earW * 0.52, hry * 0.14);
      ctx.lineTo(0, -earH * 0.62);
      ctx.lineTo(earW * 0.52, hry * 0.14);
      ctx.closePath();
      ctx.fillStyle = look.accent || look.muzzle || '#fed7aa';
      ctx.fill();
      ctx.restore();
    });
  }

  if (skin === 'sketch-rough') {
    drawRoughEllipse(ctx, 0, 0, hrx * 2, hry * 2, {
      fill: look.head,
      stroke: look.ink,
      lineWidth: 3 * scale,
      seed: 109,
    });
  } else {
    ctx.beginPath();
    ctx.ellipse(0, 0, hrx, hry, 0, 0, Math.PI * 2);
    ctx.fillStyle = look.head;
    ctx.fill();
    if (skin === 'ink-toon' || skin === 'stick-expressive') {
      ctx.strokeStyle = look.ink;
      ctx.lineWidth = (skin === 'stick-expressive' ? 3.4 : 3.8) * scale;
      ctx.stroke();
    }
    if (rimSide !== 0) {
      ctx.save();
      ctx.strokeStyle = rimColor;
      ctx.lineWidth = 3 * scale;
      ctx.globalAlpha = 0.78;
      ctx.beginPath();
      if (rimSide > 0) ctx.arc(0, 0, hrx - 2 * scale, -Math.PI * 0.35, Math.PI * 0.35);
      else ctx.arc(0, 0, hrx - 2 * scale, Math.PI * 0.65, Math.PI * 1.35);
      ctx.stroke();
      ctx.restore();
    }
  }

  // Front hair bangs / tuft (skipped when hairStyle === 'none' for clean stick-expressive silhouette)
  if (look.hairStyle !== 'none') {
    ctx.fillStyle = look.hair;
    ctx.beginPath();
    if (look.hairStyle === 'tuft') {
      ctx.arc(0, -hry * 0.18, hrx * 1.03, Math.PI * 1.05, Math.PI * 1.98);
      ctx.quadraticCurveTo(hrx * 0.25, -hry * 1.35, -hrx * 0.2, -hry * 0.92);
      ctx.closePath();
    } else {
      ctx.arc(0, -hry * 0.18, hrx * 1.05, Math.PI * 0.95, Math.PI * 2.05);
      ctx.quadraticCurveTo(hrx * 0.35, -hry * 0.28, -hrx * 0.15, -hry * 0.56);
      ctx.quadraticCurveTo(-hrx * 0.65, -hry * 0.22, -hrx * 1.04, -hry * 0.10);
      ctx.closePath();
    }
    ctx.fill();
  }

  // Face features shift cleanly with yaw
  const faceX = yaw * rx * 0.34;
  if (look.muzzle) {
    ctx.fillStyle = look.muzzle;
    ctx.beginPath();
    ctx.ellipse(faceX, hry * 0.38, hrx * 0.62, hry * 0.44, 0, 0, Math.PI * 2);
    ctx.fill();
    // Cute animal nose
    ctx.fillStyle = look.ink;
    ctx.beginPath();
    ctx.moveTo(faceX - 4.5 * scale, ry * 0.11);
    ctx.lineTo(faceX + 4.5 * scale, ry * 0.11);
    ctx.lineTo(faceX, ry * 0.22);
    ctx.closePath();
    ctx.fill();
    if (look.whiskers) {
      ctx.strokeStyle = look.ink;
      ctx.lineWidth = 1.6 * scale;
      ctx.globalAlpha = 0.55;
      [-1, 1].forEach((side) => {
        for (const dy of [-2, 4]) {
          ctx.beginPath();
          ctx.moveTo(faceX + side * hrx * 0.42, ry * 0.28 + dy * scale);
          ctx.lineTo(faceX + side * hrx * 0.98, ry * 0.22 + dy * 1.8 * scale);
          ctx.stroke();
        }
      });
      ctx.globalAlpha = 1;
    }
  }
  const eyeSpread = rx * 0.32 * lerp(1, 0.72, Math.abs(yaw));
  const eyeY = -ry * 0.06;
  const expr = pose.expr || 'neutral';
  const blink = clamp(pose.blink ?? 0);
  const lookX = clamp(pose.look ?? yaw * 0.5, -1, 1) * 3.5 * scale;

  // Expressive Eyes + Brows
  [-1, 1].forEach((side) => {
    const ex = faceX + side * eyeSpread;
    const ey = eyeY;

    // Brow
    ctx.strokeStyle = look.ink;
    ctx.lineWidth = 2.8 * scale;
    ctx.lineCap = 'round';
    let browOffY = -12 * scale;
    let browTilt = 0;
    if (expr === 'shocked' || expr === 'curious' || expr === 'idea') browOffY = -16 * scale;
    if (expr === 'determined' || expr === 'focused') { browOffY = -10 * scale; browTilt = -side * 4 * scale; }
    if (expr === 'worried' || expr === 'oops') { browTilt = side * 4 * scale; }
    if (expr === 'skeptical' && side === 1) browOffY = -16 * scale;

    ctx.beginPath();
    ctx.moveTo(ex - 6 * scale, ey + browOffY - browTilt * 0.5);
    ctx.lineTo(ex + 6 * scale, ey + browOffY + browTilt * 0.5);
    ctx.stroke();

    // Eye
    if (blink > 0.72 || expr === 'exhausted') {
      ctx.beginPath();
      ctx.moveTo(ex - 5 * scale, ey + 1 * scale);
      ctx.quadraticCurveTo(ex, ey + (expr === 'happy' ? -4 : 4) * scale, ex + 5 * scale, ey + 1 * scale);
      ctx.stroke();
    } else {
      const eyeR = (expr === 'shocked' ? 6.2 : 4.6) * scale * (1 - blink * 0.75);
      ctx.fillStyle = '#ffffff';
      ctx.beginPath();
      ctx.ellipse(ex, ey, 5.5 * scale, eyeR, 0, 0, Math.PI * 2);
      ctx.fill();
      ctx.fillStyle = look.ink;
      const pupilR = (expr === 'shocked' ? 2.1 : 2.9) * scale;
      ctx.beginPath();
      ctx.arc(ex + lookX, ey, pupilR, 0, Math.PI * 2);
      ctx.fill();
      // Smug / focused upper lid clip
      if (expr === 'smug' || expr === 'skeptical') {
        ctx.fillStyle = look.head;
        ctx.fillRect(ex - 7 * scale, ey - 8 * scale, 14 * scale, 6 * scale);
        ctx.beginPath();
        ctx.moveTo(ex - 6 * scale, ey - 2 * scale);
        ctx.lineTo(ex + 6 * scale, ey - 2 * scale);
        ctx.stroke();
      }
    }
  });

  // Expressive Mouth (emotional poses, never robotic sine-flap!)
  const my = ry * 0.42;
  ctx.strokeStyle = look.ink;
  ctx.lineWidth = 2.8 * scale;
  ctx.beginPath();
  if (expr === 'happy' || expr === 'idea') {
    ctx.arc(faceX, my - 3 * scale, 8 * scale, 0.12 * Math.PI, 0.88 * Math.PI);
    ctx.stroke();
  } else if (expr === 'shocked' || expr === 'oops') {
    ctx.fillStyle = look.ink;
    ctx.ellipse(faceX, my + 1 * scale, 5 * scale, 6.5 * scale, 0, 0, Math.PI * 2);
    ctx.fill();
  } else if (expr === 'worried') {
    ctx.arc(faceX, my + 6 * scale, 7 * scale, 1.15 * Math.PI, 1.85 * Math.PI);
    ctx.stroke();
  } else if (expr === 'smug') {
    ctx.moveTo(faceX - 5 * scale, my + 2 * scale);
    ctx.quadraticCurveTo(faceX + 2 * scale, my + 4 * scale, faceX + 8 * scale, my - 2 * scale);
    ctx.stroke();
  } else if (expr === 'curious' || expr === 'skeptical') {
    ctx.moveTo(faceX - 6 * scale, my);
    ctx.lineTo(faceX + 6 * scale, my - 2 * scale);
    ctx.stroke();
  } else {
    ctx.moveTo(faceX - 5 * scale, my);
    ctx.quadraticCurveTo(faceX, my + 2 * scale, faceX + 5 * scale, my);
    ctx.stroke();
  }

  ctx.restore();
}

function drawHand(ctx, pos, elbow, mode, look, scale, skin) {
  ctx.save();
  const ang = Math.atan2(pos.y - elbow.y, pos.x - elbow.x);
  ctx.translate(pos.x, pos.y);
  ctx.rotate(ang);
  ctx.fillStyle = look.head;
  ctx.strokeStyle = look.ink;
  ctx.lineWidth = 2.4 * scale;

  ctx.beginPath();
  if (mode === 'point') {
    ctx.ellipse(3 * scale, 0, 7 * scale, 4.5 * scale, 0, 0, Math.PI * 2);
    ctx.fill();
    if (skin !== 'editorial') ctx.stroke();
    // Pointing finger
    ctx.beginPath();
    ctx.moveTo(6 * scale, -1 * scale);
    ctx.lineTo(15 * scale, -1 * scale);
    ctx.strokeStyle = look.head;
    ctx.lineWidth = 4 * scale;
    ctx.stroke();
  } else {
    ctx.arc(0, 0, 6.2 * scale, 0, Math.PI * 2);
    ctx.fill();
    if (skin !== 'editorial') ctx.stroke();
  }
  ctx.restore();
}

function drawShoe(ctx, pos, yaw, look, scale, skin) {
  ctx.save();
  const dir = yaw >= 0 ? 1 : -1;
  ctx.fillStyle = look.shoe;
  ctx.strokeStyle = look.ink;
  ctx.lineWidth = 2.4 * scale;
  ctx.beginPath();
  ctx.ellipse(pos.x + dir * 6 * scale, pos.y - 2 * scale, 12 * scale, 6 * scale, 0, 0, Math.PI * 2);
  ctx.fill();
  if (skin === 'ink-toon' || skin === 'sketch-rough' || skin === 'stick-expressive') ctx.stroke();
  ctx.restore();
}

function shadeHex(hex, delta) {
  const clean = hex.replace('#', '');
  const full = clean.length === 3 ? clean.split('').map((c) => c + c).join('') : clean.padEnd(6, '0').slice(0, 6);
  const clampByte = (n) => Math.max(0, Math.min(255, n));
  const r = clampByte(parseInt(full.slice(0, 2), 16) + delta);
  const g = clampByte(parseInt(full.slice(2, 4), 16) + delta);
  const b = clampByte(parseInt(full.slice(4, 6), 16) + delta);
  return `rgb(${r},${g},${b})`;
}

/**
 * Deterministic anti-robotic character blocking helper.
 * Rotates stage side (left / right / center), shot framing (wide / medium / close-up waist-up),
 * inward yaw, rim light side, actor look, and signed reach-arm angles (+a reaches -X, -a reaches +X).
 */
export function resolveCharacterBlocking(beatIndex = 0, opts = {}) {
  const {
    w = 1920,
    h = 1080,
    horizonY = h * 0.72,
    shotSize = '',
    side = '',
    actors = ['aria', 'leo', 'pip'],
    defaultActor = '',
  } = opts;
  const isPortrait = h > w;
  const presets = [
    { side: 'left', framing: 'wide', scale16: 1.68, scale9: 1.75, yaw: 0.46, rimSide: 1 },
    { side: 'right', framing: 'close_up', scale16: 2.78, scale9: 2.45, yaw: -0.46, rimSide: -1 },
    { side: 'center', framing: 'medium', scale16: 2.28, scale9: 2.15, yaw: 0.06, rimSide: 1 },
    { side: 'right', framing: 'wide', scale16: 1.56, scale9: 1.70, yaw: -0.48, rimSide: -1 },
    { side: 'left', framing: 'close_up', scale16: 2.72, scale9: 2.40, yaw: 0.44, rimSide: 1 },
  ];
  const idx = Math.abs(Math.trunc(beatIndex)) % presets.length;
  const base = presets[idx];
  const resolvedSide = side || base.side;
  const framing = shotSize === 'close_up' || shotSize === 'wide' || shotSize === 'medium'
    ? shotSize
    : base.framing;

  const scale = framing === 'close_up'
    ? (isPortrait ? 2.45 : 2.78)
    : framing === 'wide'
      ? (isPortrait ? 1.72 : 1.64)
      : (isPortrait ? 2.12 : 2.22);

  const xFrac = resolvedSide === 'left'
    ? (isPortrait ? 0.30 : 0.22)
    : resolvedSide === 'right'
      ? (isPortrait ? 0.70 : 0.78)
      : 0.50;

  const y = framing === 'close_up'
    ? (isPortrait ? h + 170 : h + 235)
    : horizonY + (framing === 'wide' ? 118 : 145);

  const yaw = resolvedSide === 'left' ? 0.46 : resolvedSide === 'right' ? -0.46 : 0.06;
  const rimSide = resolvedSide === 'right' ? -1 : 1;
  const pool = Array.isArray(actors) && actors.length ? actors : ['aria', 'leo', 'pip'];
  const actorKey = (defaultActor && CHARACTER_LOOKS[defaultActor] && beatIndex === 0)
    ? defaultActor
    : pool[Math.abs(Math.trunc(beatIndex)) % pool.length];
  const look = CHARACTER_LOOKS[actorKey] || CHARACTER_LOOKS.aria;

  // Signed arm helper: +angle points screen-left (-X), -angle points screen-right (+X)
  const reachLeft = resolvedSide === 'right';
  const reachArm = (amt = 0.5) => (reachLeft
    ? { a: lerp(52, 108, clamp(amt)), b: lerp(28, 16, clamp(amt)) }
    : { a: lerp(-52, -108, clamp(amt)), b: lerp(-28, -16, clamp(amt)) });
  const restArm = reachLeft ? { a: -18, b: -22 } : { a: 18, b: 22 };

  return {
    side: resolvedSide,
    framing,
    x: w * xFrac,
    y,
    scale,
    yaw,
    rimSide,
    actorKey,
    look,
    reachLeft,
    reachArm,
    restArm,
    contentRect: resolvedSide === 'left'
      ? { x: w * 0.44, y: h * 0.22, w: w * 0.50, h: h * 0.62 }
      : resolvedSide === 'right'
        ? { x: w * 0.06, y: h * 0.22, w: w * 0.50, h: h * 0.62 }
        : { x: w * 0.08, y: h * 0.20, w: w * 0.84, h: h * 0.28 },
  };
}
