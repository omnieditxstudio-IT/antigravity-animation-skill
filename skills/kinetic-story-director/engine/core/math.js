/**
 * Deterministic motion physics, cubic-bezier anchors, anticipation/overshoot curves,
 * squash-and-stretch helpers, and seeded PRNG for zero-robotic frame evaluation.
 */

export const clamp = (v, min = 0, max = 1) => Math.max(min, Math.min(max, v));
export const lerp = (a, b, t) => a + (b - a) * t;
export const invLerp = (a, b, v) => (b === a ? 0 : clamp((v - a) / (b - a)));
export const smoothstep = (e0, e1, x) => {
  const t = invLerp(e0, e1, x);
  return t * t * (3 - 2 * t);
};
export const smootherstep = (e0, e1, x) => {
  const t = invLerp(e0, e1, x);
  return t * t * t * (t * (t * 6 - 15) + 10);
};

/** Deterministic hash PRNG in [0, 1) from integer/string seed + index. */
export function seededRnd(seed, index = 0) {
  let h = typeof seed === 'number' ? seed | 0 : hashString(String(seed));
  h = (h ^ ((index + 1) * 0x9e3779b9)) >>> 0;
  h = Math.imul(h ^ (h >>> 16), 0x85ebca6b) >>> 0;
  h = Math.imul(h ^ (h >>> 13), 0xc2b2ae35) >>> 0;
  return ((h ^ (h >>> 16)) >>> 0) / 4294967296;
}

export function hashString(str) {
  let h = 2166136261;
  for (let i = 0; i < str.length; i++) {
    h ^= str.charCodeAt(i);
    h = Math.imul(h, 16777619);
  }
  return h >>> 0;
}

/** Exact cubic-bezier evaluator using Newton-Raphson + bisection fallback. */
export function cubicBezier(x1, y1, x2, y2) {
  const sampleX = (u) => ((1 - 3 * x2 + 3 * x1) * u + (3 * x2 - 6 * x1)) * u * u + 3 * x1 * u * u * u;
  // Use standard Bernstein polynomial to avoid algebraic shortcuts.
  const bernX = (u) => {
    const iu = 1 - u;
    return 3 * iu * iu * u * x1 + 3 * iu * u * u * x2 + u * u * u;
  };
  const bernDX = (u) => {
    const iu = 1 - u;
    return 3 * iu * iu * x1 + 6 * iu * u * (x2 - x1) + 3 * u * u * (1 - x2);
  };
  const bernY = (u) => {
    const iu = 1 - u;
    return 3 * iu * iu * u * y1 + 3 * iu * u * u * y2 + u * u * u;
  };
  return (t) => {
    if (t <= 0) return 0;
    if (t >= 1) return 1;
    let u = t;
    for (let i = 0; i < 6; i++) {
      const err = bernX(u) - t;
      if (Math.abs(err) < 1e-5) break;
      const d = bernDX(u);
      if (Math.abs(d) < 1e-5) break;
      u = clamp(u - err / d, 0, 1);
    }
    let lo = 0, hi = 1;
    if (Math.abs(bernX(u) - t) > 1e-4) {
      for (let i = 0; i < 12; i++) {
        u = 0.5 * (lo + hi);
        if (bernX(u) < t) lo = u;
        else hi = u;
      }
    }
    return bernY(u);
  };
}

/** Named motion-taste bezier anchors (never raw linear by default). */
export const EASING = {
  entranceSharp: cubicBezier(0.20, 0.75, 0.34, 0.94),
  settleSoft: cubicBezier(0.00, 0.65, 0.51, 0.99),
  kineticUI: cubicBezier(0.85, 0.46, 0.14, 0.53),
  expressivePop: cubicBezier(0.22, 1.28, 0.36, 1.00),
  travelBalanced: cubicBezier(0.45, 0.05, 0.55, 0.95),
  exitAccel: cubicBezier(0.65, 0.02, 0.88, 0.42),
  travelCut: cubicBezier(0.15, 0.85, 0.95, 0.05),
};

/**
 * Analytic damped harmonic spring in normalized time `tSec`.
 * Produces organic snappy launches and natural settles instead of robotic eases.
 */
export function spring(tSec, { stiffness = 220, damping = 18, mass = 1, overshoot = 0 } = {}) {
  if (tSec <= 0) return 0;
  const w0 = Math.sqrt(stiffness / mass);
  const zeta = damping / (2 * Math.sqrt(stiffness * mass));
  if (zeta < 1) {
    const wd = w0 * Math.sqrt(1 - zeta * zeta);
    const decay = Math.exp(-zeta * w0 * tSec);
    const val = 1 - decay * (Math.cos(wd * tSec) + ((zeta * w0) / wd) * Math.sin(wd * tSec));
    return val + overshoot * decay * Math.sin(wd * tSec);
  }
  const decay = Math.exp(-w0 * tSec);
  return 1 - decay * (1 + w0 * tSec);
}

export const SPRING_PRESETS = {
  snappy: { stiffness: 320, damping: 20, mass: 0.9 },
  heavy: { stiffness: 160, damping: 22, mass: 1.4 },
  bouncy: { stiffness: 260, damping: 12, mass: 1.0 },
  crisp: { stiffness: 420, damping: 28, mass: 0.8 },
};

/**
 * Anticipation + launch + overshoot curve over normalized progress u in [0, 1].
 * First `anticipationFrac` winds back by `-anticipationAmt`, then snaps past 1 and settles.
 */
export function anticipateAndGo(u, { anticipationFrac = 0.18, anticipationAmt = 0.12, overshootAmt = 0.07 } = {}) {
  u = clamp(u, 0, 1);
  if (u < anticipationFrac) {
    const k = u / anticipationFrac;
    return -anticipationAmt * Math.sin(k * Math.PI * 0.5);
  }
  const m = (u - anticipationFrac) / (1 - anticipationFrac);
  if (m < 0.72) {
    const k = EASING.entranceSharp(m / 0.72);
    return lerp(-anticipationAmt, 1 + overshootAmt, k);
  }
  const s = (m - 0.72) / 0.28;
  return lerp(1 + overshootAmt, 1, EASING.settleSoft(s));
}

/** Volume-preserving squash & stretch scales from signed squash amount (-0.4..+0.4). */
export function squashScale(squash) {
  const sy = clamp(1 - squash, 0.55, 1.55);
  const sx = 1 / Math.sqrt(sy);
  return { sx, sy };
}

/** Keyframe evaluator supporting per-segment easings or hold interpolation. */
export function evalKeyframes(t, keys, fallback = 0) {
  if (!keys || keys.length === 0) return fallback;
  if (t <= keys[0][0]) return keys[0][1];
  for (let i = 0; i < keys.length - 1; i++) {
    const [t0, v0, ease0] = keys[i];
    const [t1, v1] = keys[i + 1];
    if (t <= t1) {
      if (ease0 === 'hold') return v0;
      const u = invLerp(t0, t1, t);
      const e = typeof ease0 === 'function' ? ease0(u) : EASING.travelBalanced(u);
      return lerp(v0, v1, e);
    }
  }
  return keys[keys.length - 1][1];
}

/** Staggered normalized progress [0..1] for item `index` inside a beat. */
export function stagger(localT, index, stepSec = 0.08, durSec = 0.38) {
  return clamp((localT - index * stepSec) / durSec, 0, 1);
}

/** Organic multi-frequency micro-noise (deterministic, zero jitter jumps). */
export function organicDrift(tSec, seed = 1, freq = 0.9) {
  const s = seededRnd(seed, 0) * 100;
  return (
    Math.sin(tSec * freq * 1.0 + s) * 0.55 +
    Math.sin(tSec * freq * 2.13 + s * 1.7) * 0.30 +
    Math.cos(tSec * freq * 3.41 + s * 0.6) * 0.15
  );
}
