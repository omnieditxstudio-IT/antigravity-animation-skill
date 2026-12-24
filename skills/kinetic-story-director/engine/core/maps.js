/**
 * Documentary Cartography & Cinema Map Engine (`maps.js`).
 * Renders non-robotic, realistic documentary maps (3D Orthographic Globe + Equal Earth / Albers / Mercator
 * with 2.5D tabletop tilt, coastal bathymetry shelves, world-anchored terrain relief, solar terminator lighting,
 * extruded hero territories, elevated Great-Circle routes with carriers, and collision-free callouts).
 */

import { anticipateAndGo, clamp, EASING, holdMoveHold, lerp, seededRnd, spring, SPRING_PRESETS } from './math.js';
import { colorWithAlpha, drawDustMotes } from './lighting.js';

const DEG2RAD = Math.PI / 180;
const RAD2DEG = 180 / Math.PI;
const EARTH_RADIUS_KM = 6371;
const EE_A1 = 1.340264;
const EE_A2 = -0.081106;
const EE_A3 = 0.000893;
const EE_A4 = 0.003796;

export const MAP_THEMES = {
  'dark-telemetry': {
    id: 'dark-telemetry',
    isDark: true,
    backdropTop: '#050912',
    backdropBot: '#091222',
    oceanDeep: '#061120',
    oceanMid: '#0d233a',
    shelfColor: '#19647e',
    landFill: '#172233',
    landAlt: '#1e2c40',
    borderColor: 'rgba(148, 163, 184, 0.34)',
    coastHighlight: 'rgba(125, 211, 252, 0.32)',
    gridColor: 'rgba(56, 189, 248, 0.14)',
    heroFill: '#1e3a5f',
    heroStroke: '#38bdf8',
    heroAccent: '#f59e0b',
    routeColor: '#f59e0b',
    routeGlow: '#fbbf24',
    pinColor: '#38bdf8',
    targetColor: '#f43f5e',
    hudBg: 'rgba(8, 14, 26, 0.84)',
    hudBorder: 'rgba(56, 189, 248, 0.38)',
    hudText: '#f1f5f9',
    hudMuted: '#94a3b8',
    atmoColor: '#38bdf8',
  },
  'atlas-parchment': {
    id: 'atlas-parchment',
    isDark: false,
    backdropTop: '#16120e',
    backdropBot: '#211b14',
    oceanDeep: '#96adb4',
    oceanMid: '#bfd0d4',
    shelfColor: '#8aa5ad',
    landFill: '#ece2ce',
    landAlt: '#e2d5bc',
    borderColor: 'rgba(72, 58, 42, 0.38)',
    coastHighlight: 'rgba(255, 250, 238, 0.55)',
    gridColor: 'rgba(65, 52, 38, 0.14)',
    heroFill: '#dfb98e',
    heroStroke: '#b4412b',
    heroAccent: '#c84b31',
    routeColor: '#c84b31',
    routeGlow: '#e07a5f',
    pinColor: '#9f2d1b',
    targetColor: '#b91c1c',
    hudBg: 'rgba(28, 22, 17, 0.88)',
    hudBorder: 'rgba(226, 168, 75, 0.52)',
    hudText: '#f5ebd6',
    hudMuted: '#cbbba0',
    atmoColor: '#e2a84b',
  },
  'satellite-relief': {
    id: 'satellite-relief',
    isDark: true,
    backdropTop: '#030711',
    backdropBot: '#081326',
    oceanDeep: '#071a30',
    oceanMid: '#123e63',
    shelfColor: '#1f7a8c',
    landFill: '#2f4b38',
    landAlt: '#4b5c43',
    borderColor: 'rgba(226, 232, 240, 0.25)',
    coastHighlight: 'rgba(186, 230, 253, 0.36)',
    gridColor: 'rgba(186, 230, 253, 0.11)',
    heroFill: '#3b6d4f',
    heroStroke: '#fbbf24',
    heroAccent: '#fbbf24',
    routeColor: '#fbbf24',
    routeGlow: '#fde68a',
    pinColor: '#38bdf8',
    targetColor: '#fb7185',
    hudBg: 'rgba(6, 12, 24, 0.84)',
    hudBorder: 'rgba(251, 191, 36, 0.42)',
    hudText: '#f8fafc',
    hudMuted: '#cbd5e1',
    atmoColor: '#60a5fa',
    biomeShading: true,
  },
  'editorial-light': {
    id: 'editorial-light',
    isDark: false,
    backdropTop: '#e2e8f0',
    backdropBot: '#cbd5e1',
    oceanDeep: '#dce4ec',
    oceanMid: '#eef2f6',
    shelfColor: '#b7cadb',
    landFill: '#ded8cc',
    landAlt: '#d4cec2',
    borderColor: 'rgba(30, 41, 59, 0.28)',
    coastHighlight: 'rgba(255, 255, 255, 0.72)',
    gridColor: 'rgba(30, 41, 59, 0.11)',
    heroFill: '#fed7aa',
    heroStroke: '#e11d48',
    heroAccent: '#e11d48',
    routeColor: '#e11d48',
    routeGlow: '#fb7185',
    pinColor: '#0284c7',
    targetColor: '#e11d48',
    hudBg: 'rgba(15, 23, 42, 0.88)',
    hudBorder: 'rgba(225, 29, 72, 0.48)',
    hudText: '#f8fafc',
    hudMuted: '#cbd5e1',
    atmoColor: '#38bdf8',
  },
};

const NIGHT_CITIES = [
  [51.5, -0.1], [48.8, 2.3], [40.7, -74.0], [34.0, -118.2], [41.9, -87.6],
  [35.7, 139.8], [31.2, 121.5], [39.9, 116.4], [22.3, 114.2], [37.6, 127.0],
  [19.1, 72.9], [28.6, 77.2], [30.0, 31.2], [41.0, 29.0], [55.8, 37.6],
  [-23.5, -46.6], [-34.6, -58.4], [1.35, 103.8], [25.2, 55.3], [-33.9, 151.2],
];

// Deterministic offscreen terrain relief tile cache (browser only)
const _reliefPatternCache = new Map();

function getReliefTile(themeId, isDark) {
  if (typeof document === 'undefined' || typeof document.createElement !== 'function') return null;
  const key = `${themeId}:${isDark ? 1 : 0}`;
  if (_reliefPatternCache.has(key)) return _reliefPatternCache.get(key);

  // Seamless organic paper-fiber & micro-relief grain (zero ring/rosette artifacts)
  const sz = 256;
  const canvas = document.createElement('canvas');
  canvas.width = sz;
  canvas.height = sz;
  const g = canvas.getContext('2d');
  if (!g || typeof g.createImageData !== 'function') return null;

  const img = g.createImageData(sz, sz);
  const d = img.data;
  const wrapNoise = (px, py, period, seed) => {
    const gx = (px / sz) * period;
    const gy = (py / sz) * period;
    const x0 = Math.floor(gx) % period;
    const y0 = Math.floor(gy) % period;
    const x1 = (x0 + 1) % period;
    const y1 = (y0 + 1) % period;
    const fx = gx - Math.floor(gx);
    const fy = gy - Math.floor(gy);
    const u = fx * fx * (3 - 2 * fx);
    const v = fy * fy * (3 - 2 * fy);
    const h = (ix, iy) => seededRnd(seed, iy * period + ix);
    return lerp(lerp(h(x0, y0), h(x1, y0), u), lerp(h(x0, y1), h(x1, y1), u), v);
  };

  for (let py = 0; py < sz; py++) {
    for (let px = 0; px < sz; px++) {
      const coarse = wrapNoise(px, py, 6, 107);
      const mid = wrapNoise(px, py, 16, 211);
      const fine = (seededRnd(911, py * sz + px) - 0.5) * 0.24;
      const e = coarse * 0.62 + mid * 0.38;
      const ex = wrapNoise(px + 2, py, 6, 107) * 0.62 + wrapNoise(px + 2, py, 16, 211) * 0.38;
      const ey = wrapNoise(px, py + 2, 6, 107) * 0.62 + wrapNoise(px, py + 2, 16, 211) * 0.38;
      const slope = (ex - e) * -3.5 + (ey - e) * -3.5;
      const shade = clamp(0.5 + slope * 0.65 + (e - 0.5) * 0.32 + fine, 0, 1);

      const idx = (py * sz + px) * 4;
      if (isDark) {
        const val = shade > 0.5 ? 245 : 8;
        const alpha = Math.abs(shade - 0.5) * 34;
        d[idx] = val;
        d[idx + 1] = val;
        d[idx + 2] = val;
        d[idx + 3] = clamp(Math.round(alpha), 0, 22);
      } else {
        const light = shade > 0.5;
        d[idx] = light ? 255 : 64;
        d[idx + 1] = light ? 250 : 52;
        d[idx + 2] = light ? 238 : 38;
        d[idx + 3] = clamp(Math.round(Math.abs(shade - 0.5) * 40), 0, 26);
      }
    }
  }
  g.putImageData(img, 0, 0);
  _reliefPatternCache.set(key, canvas);
  return canvas;
}

function wrapLon(lon, lon0) {
  let d = lon - lon0;
  while (d > 180) d -= 360;
  while (d < -180) d += 360;
  return d;
}

function lonLatToSphere(lon, lat) {
  const lam = lon * DEG2RAD;
  const phi = lat * DEG2RAD;
  const cp = Math.cos(phi);
  return { x: cp * Math.cos(lam), y: cp * Math.sin(lam), z: Math.sin(phi) };
}

function resolveProjectionName(specProj, spanDeg, camLat) {
  if (specProj && specProj !== 'auto') return specProj;
  if (spanDeg >= 82) return 'orthographic';
  if (Math.abs(camLat) >= 22 && spanDeg >= 16) return 'albers';
  return 'mercator';
}

function makeProjector(projName, camLon, camLat, spanDeg, w, h, tilt = 0) {
  const cx = w * 0.5;
  const cy = h * 0.485;
  const minDim = Math.min(w, h);

  if (projName === 'orthographic') {
    const halfRad = Math.min(Math.PI * 0.49, Math.max(4, spanDeg * 0.5) * DEG2RAD);
    const frameFactor = lerp(0.50, 0.43, clamp((spanDeg - 55) / 55, 0, 1));
    const radius = (minDim * frameFactor) / Math.sin(halfRad);
    const phi0 = camLat * DEG2RAD;
    const lam0 = camLon * DEG2RAD;
    const sinPhi0 = Math.sin(phi0);
    const cosPhi0 = Math.cos(phi0);
    const viewDir = lonLatToSphere(camLon, camLat);

    const project = (lon, lat) => {
      const lam = wrapLon(lon, camLon) * DEG2RAD;
      const phi = lat * DEG2RAD;
      const sinPhi = Math.sin(phi);
      const cosPhi = Math.cos(phi);
      const cosLam = Math.cos(lam);
      const cosC = sinPhi0 * sinPhi + cosPhi0 * cosPhi * cosLam;
      const px = cx + radius * cosPhi * Math.sin(lam);
      const py = cy - radius * (cosPhi0 * sinPhi - sinPhi0 * cosPhi * cosLam);
      return { x: px, y: py, visible: cosC >= 0, cosC };
    };

    const projectVec = (v) => {
      // Transform sphere unit vector into view-relative frame
      const lat = Math.asin(clamp(v.z, -1, 1)) * RAD2DEG;
      const lon = Math.atan2(v.y, v.x) * RAD2DEG;
      return project(lon, lat);
    };

    return {
      name: 'orthographic',
      cx,
      cy,
      radius,
      camLon,
      camLat,
      lam0,
      phi0,
      viewDir,
      pxPerKm: radius / EARTH_RADIUS_KM,
      project,
      projectVec,
      applyTilt: (x, y) => ({ x, y }),
    };
  }

  // Planar projections (equal_earth, albers, mercator) + optional 2.5D tabletop tilt
  const rawProj = (lon, lat) => {
    const dl = wrapLon(lon, camLon) * DEG2RAD;
    if (projName === 'equal_earth') {
      const t = Math.asin(clamp((Math.sqrt(3) / 2) * Math.sin(lat * DEG2RAD), -1, 1));
      const t2 = t * t;
      const t6 = t2 * t2 * t2;
      const x = (2 * Math.sqrt(3) * dl * Math.cos(t)) / (3 * (EE_A1 + 3 * EE_A2 * t2 + t6 * (7 * EE_A3 + 9 * EE_A4 * t2)));
      const y = t * (EE_A1 + EE_A2 * t2 + t6 * (EE_A3 + EE_A4 * t2));
      return [x, y];
    }
    if (projName === 'albers') {
      const p1 = clamp(camLat - spanDeg * 0.25, -80, 80) * DEG2RAD;
      const p2 = clamp(camLat + spanDeg * 0.25, -80, 80) * DEG2RAD;
      const p0 = camLat * DEG2RAD;
      const n = (Math.sin(p1) + Math.sin(p2)) / 2 || 1e-6;
      const c = Math.cos(p1) ** 2 + 2 * n * Math.sin(p1);
      const rho0 = Math.sqrt(Math.max(0, c - 2 * n * Math.sin(p0))) / n;
      const rho = Math.sqrt(Math.max(0, c - 2 * n * Math.sin(lat * DEG2RAD))) / n;
      const th = n * dl;
      return [rho * Math.sin(th), rho0 - rho * Math.cos(th)];
    }
    // Mercator
    const latClamped = clamp(lat, -84, 84) * DEG2RAD;
    return [dl, Math.asinh(Math.tan(latClamped))];
  };

  const [cx0, cy0] = rawProj(camLon, camLat);
  const [rx1] = rawProj(camLon + Math.min(85, spanDeg * 0.5), camLat);
  const halfUnits = Math.max(0.01, Math.abs(rx1 - cx0));
  const scale = (minDim * 0.46) / halfUnits;
  const effTilt = clamp(tilt, 0, 0.45);

  const applyTilt = (px, py) => {
    if (effTilt <= 0.001) return { x: px, y: py };
    const dyNorm = clamp((py - cy) / (h * 0.55), -1.4, 1.4);
    const persp = 1 / (1 - effTilt * 0.34 * dyNorm);
    const foreshorten = 1 - effTilt * 0.32;
    return {
      x: cx + (px - cx) * persp,
      y: cy + (py - cy) * foreshorten * persp,
    };
  };

  const project = (lon, lat) => {
    const [rx, ry] = rawProj(lon, lat);
    const baseX = cx + (rx - cx0) * scale;
    const baseY = cy - (ry - cy0) * scale;
    const tilted = applyTilt(baseX, baseY);
    return { x: tilted.x, y: tilted.y, baseX, baseY, visible: true, cosC: 1 };
  };

  const kmPerLonDeg = 111.32 * Math.max(0.2, Math.cos(camLat * DEG2RAD));
  const spanKm = Math.max(50, spanDeg * kmPerLonDeg);
  return {
    name: projName,
    cx,
    cy,
    radius: 0,
    scale,
    camLon,
    camLat,
    pxPerKm: (minDim * 0.92) / spanKm,
    project,
    applyTilt,
  };
}

function buildRingPathOrtho(ctx, ring, proj) {
  // Watertight horizon-clamped orthographic projection for a single polygon ring
  if (!ring || ring.length < 3) return false;
  const { cx, cy, radius, viewDir, projectVec } = proj;
  const pts3D = ring.map(([lon, lat]) => lonLatToSphere(lon, lat));
  const dots = pts3D.map((v) => v.x * viewDir.x + v.y * viewDir.y + v.z * viewDir.z);
  let maxDot = -1;
  for (const d of dots) if (d > maxDot) maxDot = d;
  if (maxDot < -0.02) return false;

  const clampToHorizon = (v) => {
    const d = v.x * viewDir.x + v.y * viewDir.y + v.z * viewDir.z;
    const tx = v.x - viewDir.x * d;
    const ty = v.y - viewDir.y * d;
    const tz = v.z - viewDir.z * d;
    const mag = Math.hypot(tx, ty, tz);
    const clamped = mag > 1e-6
      ? { x: tx / mag, y: ty / mag, z: tz / mag }
      : { x: -viewDir.y || 1, y: viewDir.x, z: 0 };
    return projectVec(clamped);
  };

  const outPts = [];
  const n = pts3D.length;
  for (let i = 0; i < n; i++) {
    const a = pts3D[i];
    const b = pts3D[(i + 1) % n];
    const da = dots[i];
    const db = dots[(i + 1) % n];

    if (da >= 0) {
      outPts.push(projectVec(a));
    } else {
      outPts.push(clampToHorizon(a));
    }

    if ((da >= 0 && db < 0) || (da < 0 && db >= 0)) {
      const t = da / (da - db);
      const ix = lerp(a.x, b.x, t);
      const iy = lerp(a.y, b.y, t);
      const iz = lerp(a.z, b.z, t);
      const imag = Math.hypot(ix, iy, iz) || 1;
      outPts.push(projectVec({ x: ix / imag, y: iy / imag, z: iz / imag }));
    } else if (da < 0 && db < 0) {
      // Subdivide long hidden spans along horizon arc so polygon hugs globe edge
      const pA = clampToHorizon(a);
      const pB = clampToHorizon(b);
      const angA = Math.atan2(pA.y - cy, pA.x - cx);
      let angB = Math.atan2(pB.y - cy, pB.x - cx);
      let diff = angB - angA;
      while (diff > Math.PI) diff -= Math.PI * 2;
      while (diff < -Math.PI) diff += Math.PI * 2;
      if (Math.abs(diff) > 0.35) {
        const segs = Math.ceil(Math.abs(diff) / 0.25);
        for (let s = 1; s < segs; s++) {
          const ang = angA + diff * (s / segs);
          outPts.push({ x: cx + Math.cos(ang) * radius, y: cy + Math.sin(ang) * radius });
        }
      }
    }
  }

  if (outPts.length < 3) return false;
  ctx.moveTo(outPts[0].x, outPts[0].y);
  let last = outPts[0];
  for (let i = 1; i < outPts.length; i++) {
    const p = outPts[i];
    if (Math.abs(p.x - last.x) + Math.abs(p.y - last.y) >= 0.7) {
      ctx.lineTo(p.x, p.y);
      last = p;
    }
  }
  ctx.closePath();
  return true;
}

function buildRingPathPlanar(ctx, ring, proj) {
  if (!ring || ring.length < 3) return false;
  let started = false;
  let prevLon = wrapLon(ring[0][0], proj.camLon);
  let lastPt = null;

  for (let i = 0; i < ring.length; i++) {
    const [lon, lat] = ring[i];
    const wLon = wrapLon(lon, proj.camLon);
    const p = proj.project(lon, lat);
    if (!started) {
      ctx.moveTo(p.x, p.y);
      started = true;
      lastPt = p;
    } else if (Math.abs(wLon - prevLon) > 170) {
      // Split cleanly across antimeridian wrap seam
      ctx.moveTo(p.x, p.y);
      lastPt = p;
    } else if (!lastPt || Math.abs(p.x - lastPt.x) + Math.abs(p.y - lastPt.y) >= 0.7) {
      ctx.lineTo(p.x, p.y);
      lastPt = p;
    }
    prevLon = wLon;
  }
  if (started) ctx.closePath();
  return started;
}

function traceCountryPath(ctx, country, proj, offset = { dx: 0, dy: 0 }) {
  const g = country.g;
  if (!g) return false;
  const polys = g.t === 'Polygon' ? [g.c] : g.c;
  let any = false;
  ctx.save();
  if (offset.dx || offset.dy) ctx.translate(offset.dx, offset.dy);
  ctx.beginPath();
  for (const poly of polys) {
    for (const ring of poly) {
      const ok = proj.name === 'orthographic'
        ? buildRingPathOrtho(ctx, ring, proj)
        : buildRingPathPlanar(ctx, ring, proj);
      if (ok) any = true;
    }
  }
  ctx.restore();
  return any;
}

function countryNearView(country, proj, w, h, spanDeg) {
  if (proj.name === 'orthographic') {
    const b = country.b;
    if (!b) return true;
    const pts = [
      [b[0], b[1]], [b[2], b[1]], [b[2], b[3]], [b[0], b[3]],
      [(b[0] + b[2]) * 0.5, (b[1] + b[3]) * 0.5],
    ];
    for (const [lon, lat] of pts) {
      const v = lonLatToSphere(lon, lat);
      const d = v.x * proj.viewDir.x + v.y * proj.viewDir.y + v.z * proj.viewDir.z;
      if (d > -0.35) return true;
    }
    return false;
  }
  const b = country.b;
  if (!b || spanDeg >= 130) return true;
  const corners = [[b[0], b[1]], [b[2], b[1]], [b[2], b[3]], [b[0], b[3]]].map(([lo, la]) => proj.project(lo, la));
  const minX = Math.min(...corners.map((c) => c.x));
  const maxX = Math.max(...corners.map((c) => c.x));
  const minY = Math.min(...corners.map((c) => c.y));
  const maxY = Math.max(...corners.map((c) => c.y));
  return !(maxX < -w * 0.25 || minX > w * 1.25 || maxY < -h * 0.25 || minY > h * 1.25);
}

function biomeLandColor(country, theme) {
  if (!theme.biomeShading) return theme.landFill;
  const lat = Math.abs(country.p?.[1] ?? 25);
  const lon = country.p?.[0] ?? 0;
  const seedShift = (seededRnd(country.i || country.a || 'x', 1) - 0.5) * 14;
  if (lat > 63) return '#cbd5e1'; // Arctic / ice tundra
  if (lat > 50) return '#324a3e'; // Boreal forest
  if (lat >= 18 && lat <= 34 && lon > -18 && lon < 66) return '#8d7952'; // Sahara / Arabian arid belt
  if (lat >= 22 && lat <= 36 && lon > 95 && lon < 118) return '#4b6344';
  if (lat < 14) return '#244b2f'; // Equatorial forest
  return seedShift > 0 ? '#3f5a40' : '#35503a';
}

function drawGraticule(ctx, proj, theme, spanDeg) {
  const step = spanDeg < 30 ? 5 : spanDeg < 75 ? 10 : spanDeg < 130 ? 20 : 30;
  ctx.save();
  ctx.strokeStyle = theme.gridColor;
  ctx.lineWidth = 1.1;
  ctx.beginPath();

  for (let lon = -180; lon <= 180; lon += step) {
    let penDown = false;
    for (let lat = -82; lat <= 82; lat += 4) {
      const p = proj.project(lon, lat);
      if (proj.name === 'orthographic' && !p.visible) {
        penDown = false;
        continue;
      }
      if (proj.name !== 'orthographic' && Math.abs(wrapLon(lon, proj.camLon)) > 170) {
        penDown = false;
        continue;
      }
      if (!penDown) {
        ctx.moveTo(p.x, p.y);
        penDown = true;
      } else {
        ctx.lineTo(p.x, p.y);
      }
    }
  }

  for (let lat = -60; lat <= 80; lat += step) {
    let penDown = false;
    let prevW = null;
    for (let lon = -180; lon <= 180; lon += 4) {
      const wLon = wrapLon(lon, proj.camLon);
      const p = proj.project(lon, lat);
      if (proj.name === 'orthographic' && !p.visible) {
        penDown = false;
        prevW = wLon;
        continue;
      }
      if (!penDown || (prevW !== null && Math.abs(wLon - prevW) > 150)) {
        ctx.moveTo(p.x, p.y);
        penDown = true;
      } else {
        ctx.lineTo(p.x, p.y);
      }
      prevW = wLon;
    }
  }
  ctx.stroke();
  ctx.restore();
}

function interpolateGreatCircle(a, b, steps = 48) {
  const va = lonLatToSphere(a.lon, a.lat);
  const vb = lonLatToSphere(b.lon, b.lat);
  const dot = clamp(va.x * vb.x + va.y * vb.y + va.z * vb.z, -1, 1);
  const omega = Math.acos(dot);
  const pts = [];
  for (let i = 0; i <= steps; i++) {
    const f = i / steps;
    let vx, vy, vz;
    if (omega < 0.002) {
      vx = lerp(va.x, vb.x, f);
      vy = lerp(va.y, vb.y, f);
      vz = lerp(va.z, vb.z, f);
    } else {
      const s = Math.sin(omega);
      const w0 = Math.sin((1 - f) * omega) / s;
      const w1 = Math.sin(f * omega) / s;
      vx = va.x * w0 + vb.x * w1;
      vy = va.y * w0 + vb.y * w1;
      vz = va.z * w0 + vb.z * w1;
    }
    const mag = Math.hypot(vx, vy, vz) || 1;
    const lat = Math.asin(clamp(vz / mag, -1, 1)) * RAD2DEG;
    const lon = Math.atan2(vy / mag, vx / mag) * RAD2DEG;
    pts.push({ lon, lat, f });
  }
  return pts;
}

function drawCarrierIcon(ctx, x, y, angleRad, carrier, color) {
  ctx.save();
  ctx.translate(x, y);
  ctx.rotate(angleRad);
  ctx.fillStyle = color;
  ctx.strokeStyle = 'rgba(6, 10, 18, 0.85)';
  ctx.lineWidth = 2;

  if (carrier === 'plane') {
    ctx.beginPath();
    ctx.moveTo(16, 0);
    ctx.lineTo(-4, -14);
    ctx.lineTo(-1, -4);
    ctx.lineTo(-12, -5);
    ctx.lineTo(-15, -10);
    ctx.lineTo(-18, -10);
    ctx.lineTo(-15, 0);
    ctx.lineTo(-18, 10);
    ctx.lineTo(-15, 10);
    ctx.lineTo(-12, 5);
    ctx.lineTo(-1, 4);
    ctx.lineTo(-4, 14);
    ctx.closePath();
    ctx.fill();
    ctx.stroke();
  } else if (carrier === 'ship') {
    // Sleek maritime vessel hull + wake lines
    ctx.strokeStyle = colorWithAlpha('#ffffff', 0.45);
    ctx.lineWidth = 2;
    ctx.beginPath();
    ctx.moveTo(-10, -3);
    ctx.lineTo(-24, -9);
    ctx.moveTo(-10, 3);
    ctx.lineTo(-24, 9);
    ctx.stroke();

    ctx.fillStyle = color;
    ctx.strokeStyle = 'rgba(6, 10, 18, 0.85)';
    ctx.lineWidth = 2;
    ctx.beginPath();
    ctx.moveTo(15, 0);
    ctx.lineTo(5, -6);
    ctx.lineTo(-13, -6);
    ctx.lineTo(-13, 6);
    ctx.lineTo(5, 6);
    ctx.closePath();
    ctx.fill();
    ctx.stroke();
  } else if (carrier === 'arrow') {
    ctx.beginPath();
    ctx.moveTo(14, 0);
    ctx.lineTo(-8, -9);
    ctx.lineTo(-3, 0);
    ctx.lineTo(-8, 9);
    ctx.closePath();
    ctx.fill();
    ctx.stroke();
  } else {
    ctx.beginPath();
    ctx.arc(0, 0, 7, 0, Math.PI * 2);
    ctx.fill();
    ctx.stroke();
  }
  ctx.restore();
}

function drawRouteArc(ctx, fromPt, toPt, proj, theme, progress, tSec, opts = {}) {
  const p = EASING.power4InOut(clamp(progress, 0, 1));
  if (p <= 0.01) return;
  const routeColor = opts.color || theme.routeColor;
  const glowColor = opts.glow || theme.routeGlow;
  const carrier = opts.carrier || 'arrow';
  const isDashed = opts.style === 'dashed';

  const geoSamples = interpolateGreatCircle(fromPt, toPt, 46);
  const groundPts = [];
  const airPts = [];

  const pa = proj.project(fromPt.lon, fromPt.lat);
  const pb = proj.project(toPt.lon, toPt.lat);
  const screenDist = Math.hypot(pb.x - pa.x, pb.y - pa.y);
  const arcLift = clamp(screenDist * 0.22, 18, 120);

  for (const gs of geoSamples) {
    if (gs.f > p) break;
    const sp = proj.project(gs.lon, gs.lat);
    if (proj.name === 'orthographic' && !sp.visible) continue;
    const elev = Math.sin(gs.f * Math.PI) * arcLift;
    groundPts.push({ x: sp.x, y: sp.y });
    if (proj.name === 'orthographic') {
      // Lift smoothly outward scaled by radius (never divide by small d near globe center!)
      const rNorm = Math.max(1, proj.radius);
      const nx = (sp.x - proj.cx) / rNorm;
      const ny = (sp.y - proj.cy) / rNorm;
      airPts.push({ x: sp.x + nx * elev * 0.55, y: sp.y + ny * elev * 0.35 - elev * 0.72 });
    } else {
      airPts.push({ x: sp.x, y: sp.y - elev });
    }
  }
  if (airPts.length < 2) return;

  ctx.save();
  ctx.lineCap = 'round';
  ctx.lineJoin = 'round';

  // Ground shadow curve underneath lifted flight/maritime arc
  if (groundPts.length >= 2) {
    ctx.strokeStyle = 'rgba(0, 0, 0, 0.32)';
    ctx.lineWidth = 4;
    ctx.beginPath();
    groundPts.forEach((pt, idx) => (idx === 0 ? ctx.moveTo(pt.x, pt.y) : ctx.lineTo(pt.x, pt.y)));
    ctx.stroke();
  }

  // Luminous aura
  ctx.strokeStyle = colorWithAlpha(glowColor, 0.28);
  ctx.lineWidth = 11;
  ctx.beginPath();
  airPts.forEach((pt, idx) => (idx === 0 ? ctx.moveTo(pt.x, pt.y) : ctx.lineTo(pt.x, pt.y)));
  ctx.stroke();

  // Crisp core line
  ctx.strokeStyle = routeColor;
  ctx.lineWidth = 4;
  if (isDashed && typeof ctx.setLineDash === 'function') {
    ctx.setLineDash([12, 8]);
    ctx.lineDashOffset = -tSec * 42;
  }
  ctx.beginPath();
  airPts.forEach((pt, idx) => (idx === 0 ? ctx.moveTo(pt.x, pt.y) : ctx.lineTo(pt.x, pt.y)));
  ctx.stroke();
  if (isDashed && typeof ctx.setLineDash === 'function') ctx.setLineDash([]);

  // Leading carrier icon oriented along trajectory tangent
  const tip = airPts[airPts.length - 1];
  const prev = airPts[airPts.length - 2];
  const ang = Math.atan2(tip.y - prev.y, tip.x - prev.x);

  const headHalo = ctx.createRadialGradient(tip.x, tip.y, 2, tip.x, tip.y, 24);
  headHalo.addColorStop(0, colorWithAlpha(glowColor, 0.65));
  headHalo.addColorStop(1, colorWithAlpha(glowColor, 0));
  ctx.fillStyle = headHalo;
  ctx.beginPath();
  ctx.arc(tip.x, tip.y, 24, 0, Math.PI * 2);
  ctx.fill();

  if (carrier !== 'none') {
    drawCarrierIcon(ctx, tip.x, tip.y, ang, carrier, '#ffffff');
  }
  ctx.restore();
}

function drawGeoZone(ctx, zone, proj, theme, progress, tSec) {
  const p = EASING.entranceSharp(clamp(progress, 0, 1));
  if (p <= 0.02) return;
  const center = proj.project(zone.lon, zone.lat);
  if (proj.name === 'orthographic' && !center.visible) return;
  const rPx = Math.max(18, (zone.radiusKm || 450) * proj.pxPerKm * p);
  const color = zone.color || theme.targetColor;

  ctx.save();
  const grad = ctx.createRadialGradient(center.x, center.y, rPx * 0.1, center.x, center.y, rPx);
  grad.addColorStop(0, colorWithAlpha(color, 0.24));
  grad.addColorStop(0.75, colorWithAlpha(color, 0.12));
  grad.addColorStop(1, colorWithAlpha(color, 0));
  ctx.fillStyle = grad;
  ctx.beginPath();
  ctx.arc(center.x, center.y, rPx, 0, Math.PI * 2);
  ctx.fill();

  ctx.strokeStyle = colorWithAlpha(color, 0.72);
  ctx.lineWidth = 2;
  if (typeof ctx.setLineDash === 'function') {
    ctx.setLineDash([8, 6]);
    ctx.lineDashOffset = -tSec * 20;
  }
  ctx.beginPath();
  ctx.arc(center.x, center.y, rPx, 0, Math.PI * 2);
  ctx.stroke();
  if (typeof ctx.setLineDash === 'function') ctx.setLineDash([]);
  ctx.restore();
}

function boxesOverlap(a, b) {
  return !(a.x + a.w <= b.x || b.x + b.w <= a.x || a.y + a.h <= b.y || b.y + b.h <= a.y);
}

function drawCalloutPin(ctx, pt, proj, theme, progress, tSec, placedBoxes, safeZone, isTilted) {
  const u = clamp(progress, 0, 1);
  if (u <= 0.01) return;
  const sp = proj.project(pt.lon, pt.lat);
  if (proj.name === 'orthographic' && !sp.visible) return;

  const pop = spring(u * 0.8, SPRING_PRESETS.snappy);
  const anti = anticipateAndGo(clamp(u * 1.35, 0, 1), { anticipationFrac: 0.16, anticipationAmt: 0.10, overshootAmt: 0.08 });
  const color = pt.role === 'target' ? theme.targetColor : (pt.color || theme.pinColor);

  ctx.save();
  // Pulsing radar wave around location
  const waveT = (((tSec * 0.85 + Math.abs(pt.lon || 0) * 0.1) % 1) + 1) % 1;
  const waveR = Math.max(1, lerp(8, 38, waveT) * clamp(pop, 0.3, 1.2));
  ctx.strokeStyle = colorWithAlpha(color, (1 - waveT) * 0.65 * clamp(u * 2, 0, 1));
  ctx.lineWidth = 2.2;
  ctx.beginPath();
  ctx.arc(sp.x, sp.y, waveR, 0, Math.PI * 2);
  ctx.stroke();

  // Optional 2.5D upright pin stalk
  const stalkH = isTilted ? 22 * clamp(anti, 0, 1.2) : 0;
  if (stalkH > 2) {
    ctx.strokeStyle = colorWithAlpha('#ffffff', 0.78);
    ctx.lineWidth = 2.5;
    ctx.beginPath();
    ctx.moveTo(sp.x, sp.y);
    ctx.lineTo(sp.x, sp.y - stalkH);
    ctx.stroke();
  }

  const headX = sp.x;
  const headY = sp.y - stalkH;
  const dotR = Math.max(1.5, 7.5 * clamp(pop, 0.2, 1.2));
  ctx.fillStyle = color;
  ctx.strokeStyle = theme.isDark ? '#060a14' : '#ffffff';
  ctx.lineWidth = 2.5;
  ctx.beginPath();
  ctx.arc(headX, headY, dotR, 0, Math.PI * 2);
  ctx.fill();
  ctx.stroke();

  // Editorial callout badge with collision-free quadrant placement
  const label = String(pt.name || '').toUpperCase();
  const tag = pt.tag ? String(pt.tag).toUpperCase() : '';
  ctx.font = '800 18px Inter, system-ui, sans-serif';
  const labelW = ctx.measureText(label).width;
  ctx.font = '700 12px "JetBrains Mono", monospace';
  const tagW = tag ? ctx.measureText(tag).width : 0;
  const boxW = Math.max(106, Math.max(labelW, tagW) + 26);
  const boxH = tag ? 46 : 32;

  const candidates = [
    { dx: 36, dy: -48 },
    { dx: -boxW - 36, dy: -48 },
    { dx: 36, dy: 24 },
    { dx: -boxW - 36, dy: 24 },
    { dx: -boxW * 0.5, dy: -74 },
    { dx: -boxW * 0.5, dy: 34 },
  ];
  let chosen = candidates[0];
  for (const cand of candidates) {
    const bx = headX + cand.dx;
    const by = headY + cand.dy;
    const rect = { x: bx, y: by, w: boxW, h: boxH };
    const inSafe = bx >= safeZone.left && bx + boxW <= safeZone.right && by >= safeZone.top + 38 && by + boxH <= safeZone.bottom - 38;
    if (inSafe && !placedBoxes.some((b) => boxesOverlap(rect, b))) {
      chosen = cand;
      break;
    }
  }

  const bx = clamp(headX + chosen.dx, safeZone.left, safeZone.right - boxW);
  const by = clamp(headY + chosen.dy, safeZone.top + 36, safeZone.bottom - boxH - 36);
  placedBoxes.push({ x: bx - 6, y: by - 6, w: boxW + 12, h: boxH + 12 });

  const badgeAlpha = clamp((u - 0.14) / 0.45, 0, 1);
  if (badgeAlpha > 0.02) {
    ctx.globalAlpha = badgeAlpha;
    // 45-degree elbow leader line
    const anchorX = bx + boxW * 0.5 > headX ? bx : bx + boxW;
    const anchorY = by + boxH * 0.5;
    const midX = lerp(headX, anchorX, 0.45);
    ctx.strokeStyle = colorWithAlpha(color, 0.85);
    ctx.lineWidth = 2;
    ctx.beginPath();
    ctx.moveTo(headX, headY);
    ctx.lineTo(midX, anchorY);
    ctx.lineTo(anchorX, anchorY);
    ctx.stroke();

    ctx.fillStyle = theme.hudBg;
    ctx.strokeStyle = colorWithAlpha(color, 0.72);
    ctx.lineWidth = 1.8;
    ctx.beginPath();
    ctx.roundRect(bx, by, boxW, boxH, 7);
    ctx.fill();
    ctx.stroke();

    // Accent strip
    ctx.fillStyle = color;
    ctx.fillRect(bx, by + 5, 4, boxH - 10);

    ctx.fillStyle = theme.hudText;
    ctx.font = '800 18px Inter, system-ui, sans-serif';
    ctx.textAlign = 'left';
    ctx.textBaseline = 'middle';
    ctx.fillText(label, bx + 13, tag ? by + 16 : by + boxH * 0.5);

    if (tag) {
      ctx.fillStyle = theme.hudMuted;
      ctx.font = '700 11.5px "JetBrains Mono", monospace';
      ctx.fillText(tag, bx + 13, by + 34);
    }
  }
  ctx.restore();
}

function drawDocumentaryMapHud(ctx, w, h, camLon, camLat, pxPerKm, theme, beat, safeZone, localT) {
  const enter = EASING.entranceSharp(clamp(localT / 0.55, 0, 1));
  if (enter <= 0.02) return;

  ctx.save();
  ctx.globalAlpha = enter;

  // Top-left Theater / Date tag inside safe zone
  const theater = String(beat.map?.theaterTag || beat.date_tag || beat.headline_text || '').toUpperCase();
  if (theater) {
    ctx.font = '700 16px "JetBrains Mono", monospace';
    const tw = ctx.measureText(theater).width;
    const tx = safeZone.left;
    const ty = safeZone.top + 8;
    ctx.fillStyle = theme.hudBg;
    ctx.strokeStyle = theme.hudBorder;
    ctx.lineWidth = 1.5;
    ctx.beginPath();
    ctx.roundRect(tx, ty, Math.min(safeZone.right - safeZone.left, tw + 34), 34, 6);
    ctx.fill();
    ctx.stroke();
    ctx.fillStyle = theme.heroAccent;
    ctx.fillRect(tx + 10, ty + 11, 8, 12);
    ctx.fillStyle = theme.hudText;
    ctx.textAlign = 'left';
    ctx.textBaseline = 'middle';
    ctx.fillText(theater, tx + 24, ty + 17);
  }

  // Bottom-left Live Coordinate Telemetry + Dynamic Scale Bar (above caption safe margin)
  const latStr = `${Math.abs(camLat).toFixed(2)}°${camLat >= 0 ? 'N' : 'S'}`;
  const lonStr = `${Math.abs(camLon).toFixed(2)}°${camLon >= 0 ? 'E' : 'W'}`;
  const coordTxt = `LAT ${latStr}  ·  LON ${lonStr}`;

  const rawKm = 120 / Math.max(0.02, pxPerKm);
  const niceSteps = [25, 50, 100, 250, 500, 1000, 2000, 4000];
  const scaleKm = niceSteps.find((s) => s >= rawKm * 0.7) || 4000;
  const barW = clamp(scaleKm * pxPerKm, 48, 175);

  const hudY = safeZone.bottom - 52;
  const hudX = safeZone.left;
  ctx.font = '700 14px "JetBrains Mono", monospace';
  const cw = ctx.measureText(coordTxt).width;
  const pillW = Math.max(cw + 28, barW + 96);

  ctx.fillStyle = theme.hudBg;
  ctx.strokeStyle = theme.hudBorder;
  ctx.lineWidth = 1.4;
  ctx.beginPath();
  ctx.roundRect(hudX, hudY, pillW, 48, 8);
  ctx.fill();
  ctx.stroke();

  ctx.fillStyle = theme.hudText;
  ctx.textAlign = 'left';
  ctx.textBaseline = 'middle';
  ctx.fillText(coordTxt, hudX + 14, hudY + 15);

  // Scale bar tick
  const bx0 = hudX + 14;
  const by0 = hudY + 35;
  ctx.strokeStyle = theme.heroAccent;
  ctx.lineWidth = 2.5;
  ctx.beginPath();
  ctx.moveTo(bx0, by0 - 4);
  ctx.lineTo(bx0, by0);
  ctx.lineTo(bx0 + barW, by0);
  ctx.lineTo(bx0 + barW, by0 - 4);
  ctx.stroke();

  ctx.fillStyle = theme.hudMuted;
  ctx.font = '700 12px "JetBrains Mono", monospace';
  ctx.fillText(`${scaleKm} KM`, bx0 + barW + 10, by0 - 1);

  // Compact North Compass badge on top-right inside safe zone
  const compX = safeZone.right - 26;
  const compY = safeZone.top + 25;
  ctx.fillStyle = theme.hudBg;
  ctx.strokeStyle = theme.hudBorder;
  ctx.lineWidth = 1.5;
  ctx.beginPath();
  ctx.arc(compX, compY, 20, 0, Math.PI * 2);
  ctx.fill();
  ctx.stroke();
  ctx.fillStyle = theme.heroAccent;
  ctx.beginPath();
  ctx.moveTo(compX, compY - 12);
  ctx.lineTo(compX + 5, compY);
  ctx.lineTo(compX - 5, compY);
  ctx.closePath();
  ctx.fill();
  ctx.fillStyle = theme.hudMuted;
  ctx.font = '800 9px Inter, sans-serif';
  ctx.textAlign = 'center';
  ctx.fillText('N', compX, compY + 9);

  ctx.restore();
}

function interpolateCamera(keyframes, progress, localT, fallbackSpan) {
  const keys = Array.isArray(keyframes) && keyframes.length
    ? keyframes
    : [{ at: 0, lon: 15, lat: 24, spanDeg: fallbackSpan }, { at: 1, lon: 31, lat: 30, spanDeg: fallbackSpan * 0.55 }];
  if (keys.length === 1) {
    const k = keys[0];
    return {
      lon: k.lon + localT * 0.45,
      lat: k.lat,
      spanDeg: Math.max(8, (k.spanDeg || fallbackSpan) - localT * 0.6),
    };
  }
  const u = holdMoveHold(clamp(progress, 0, 1), { holdStart: 0.08, holdEnd: 0.10, ease: EASING.power4InOut });
  let a = keys[0];
  let b = keys[keys.length - 1];
  for (let i = 0; i < keys.length - 1; i++) {
    if (u >= (keys[i].at ?? 0) && u <= (keys[i + 1].at ?? 1)) {
      a = keys[i];
      b = keys[i + 1];
      break;
    }
  }
  const spanT = Math.max(0.001, (b.at ?? 1) - (a.at ?? 0));
  const f = clamp((u - (a.at ?? 0)) / spanT, 0, 1);
  // Shortest angular longitude path across ±180° + living micro-creep
  const microCreep = localT * 0.35;
  const dLon = wrapLon(b.lon - a.lon, 0);
  return {
    lon: wrapLon(a.lon + dLon * f + microCreep * 0.18, 0),
    lat: lerp(a.lat, b.lat, f),
    spanDeg: Math.max(8, lerp(a.spanDeg || fallbackSpan, b.spanDeg || fallbackSpan, f) - microCreep * 0.25),
  };
}

/**
 * Render a full cinema-grade documentary map frame onto `ctx`.
 */
export function drawDocumentaryMap(ctx, w, h, localT, beat = {}, opts = {}) {
  const mapCfg = beat.map || opts.map || {};
  const palette = opts.palette || {};
  const assets = opts.assets || {};
  const clock = opts.clock || null;
  const globalFrame = opts.globalFrame ?? 0;
  const globalT = opts.globalT ?? localT;
  const beatDur = Math.max(0.5, opts.duration || (beat.end_sec && beat.start_sec != null ? beat.end_sec - beat.start_sec : 3.5));
  const progress = clamp(opts.progress ?? (localT / beatDur), 0, 1);

  const baseTheme = MAP_THEMES[mapCfg.theme || opts.theme || 'dark-telemetry'] || MAP_THEMES['dark-telemetry'];
  const theme = {
    ...baseTheme,
    heroAccent: palette.accent1 && mapCfg.usePaletteAccent ? palette.accent1 : baseTheme.heroAccent,
  };

  const countries = opts.countries || assets[mapCfg.dataAsset || 'worldMap'] || assets.worldMap || [];
  const defaultSpan = w > h ? 75 : 85;
  const camState = interpolateCamera(mapCfg.cameraKeyframes, progress, localT, defaultSpan);
  // Keep one consistent projection throughout the beat so a fly-in never snaps from globe to flat mid-shot
  const keys = Array.isArray(mapCfg.cameraKeyframes) && mapCfg.cameraKeyframes.length ? mapCfg.cameraKeyframes : [{ spanDeg: defaultSpan, lat: camState.lat }];
  const maxBeatSpan = Math.max(...keys.map((k) => k.spanDeg || defaultSpan));
  const refLat = keys[keys.length - 1]?.lat ?? camState.lat;
  const projName = resolveProjectionName(mapCfg.projection || 'auto', maxBeatSpan, refLat);
  const tilt = projName === 'orthographic' ? 0 : (mapCfg.tilt ?? 0.15);
  const proj = makeProjector(projName, camState.lon, camState.lat, camState.spanDeg, w, h, tilt);

  const safeZone = opts.camRig?.getSafeZone
    ? opts.camRig.getSafeZone()
    : (h > w
      ? { left: 72, right: w - 135, top: 150, bottom: h - 340 }
      : { left: 96, right: w - 96, top: 72, bottom: h - 110 });

  ctx.save();
  // 1. Backdrop + Ocean Field
  const bgGrad = ctx.createLinearGradient(0, 0, 0, h);
  bgGrad.addColorStop(0, proj.name === 'orthographic' ? theme.backdropTop : theme.oceanDeep);
  bgGrad.addColorStop(1, proj.name === 'orthographic' ? theme.backdropBot : theme.oceanMid);
  ctx.fillStyle = bgGrad;
  ctx.fillRect(0, 0, w, h);

  if (proj.name === 'orthographic') {
    // Deep atmospheric outer Rayleigh glow + subtle stars for dark/satellite themes
    if (theme.isDark) {
      for (let i = 0; i < 42; i++) {
        const sx = seededRnd(303, i * 2) * w;
        const sy = seededRnd(303, i * 2 + 1) * h;
        const alpha = 0.15 + 0.25 * (0.5 + 0.5 * Math.sin(globalT * 1.4 + i));
        ctx.fillStyle = `rgba(226, 232, 240, ${alpha.toFixed(3)})`;
        ctx.beginPath();
        ctx.arc(sx, sy, i % 4 === 0 ? 1.8 : 1.1, 0, Math.PI * 2);
        ctx.fill();
      }
    }
    const atmo = ctx.createRadialGradient(proj.cx, proj.cy, proj.radius * 0.92, proj.cx, proj.cy, proj.radius * 1.16);
    atmo.addColorStop(0, colorWithAlpha(theme.atmoColor, 0.36));
    atmo.addColorStop(0.5, colorWithAlpha(theme.atmoColor, 0.12));
    atmo.addColorStop(1, 'rgba(0,0,0,0)');
    ctx.fillStyle = atmo;
    ctx.beginPath();
    ctx.arc(proj.cx, proj.cy, proj.radius * 1.16, 0, Math.PI * 2);
    ctx.fill();

    // Clip remaining Earth globe contents to sphere disc
    ctx.save();
    ctx.beginPath();
    ctx.arc(proj.cx, proj.cy, proj.radius, 0, Math.PI * 2);
    ctx.clip();

    const seaG = ctx.createRadialGradient(proj.cx - proj.radius * 0.28, proj.cy - proj.radius * 0.25, proj.radius * 0.08, proj.cx, proj.cy, proj.radius);
    seaG.addColorStop(0, theme.oceanMid);
    seaG.addColorStop(1, theme.oceanDeep);
    ctx.fillStyle = seaG;
    ctx.fillRect(0, 0, w, h);
  } else {
    // Focal ocean spotlight around theater center
    const seaSpot = ctx.createRadialGradient(proj.cx, proj.cy, 40, proj.cx, proj.cy, Math.max(w, h) * 0.65);
    seaSpot.addColorStop(0, theme.oceanMid);
    seaSpot.addColorStop(1, theme.oceanDeep);
    ctx.fillStyle = seaSpot;
    ctx.fillRect(0, 0, w, h);
  }

  // 2. Spherical / Projected Graticule
  drawGraticule(ctx, proj, theme, camState.spanDeg);

  // Filter visible countries + identify hero highlights
  const highlightSet = new Set((mapCfg.highlightCountries || []).map((s) => String(s).toLowerCase()));
  const visibleCountries = countries.filter((c) => countryNearView(c, proj, w, h, camState.spanDeg));
  const ctxCountries = [];
  const heroCountries = [];
  for (const c of visibleCountries) {
    const names = [c.a, c.n, c.i].filter(Boolean).map((s) => String(s).toLowerCase());
    if (names.some((nm) => highlightSet.has(nm))) heroCountries.push(c);
    else ctxCountries.push(c);
  }

  // 3. Coastal Continental Shelf Bathymetry Glow under landmasses
  ctx.save();
  ctx.lineJoin = 'round';
  ctx.lineCap = 'round';
  for (const [lw, al] of [[32, 0.08], [15, 0.13], [5, 0.20]]) {
    ctx.strokeStyle = colorWithAlpha(theme.shelfColor, al);
    ctx.lineWidth = lw;
    for (const c of visibleCountries) {
      if (traceCountryPath(ctx, c, proj)) ctx.stroke();
    }
  }
  ctx.restore();

  // 4. Context Landmasses + Coastal Drop Shadow + Terrain Relief Shading
  const reliefTile = getReliefTile(theme.id, theme.isDark);
  const reliefPat = reliefTile && typeof ctx.createPattern === 'function' ? ctx.createPattern(reliefTile, 'repeat') : null;

  ctx.save();
  ctx.shadowColor = 'rgba(0, 0, 0, 0.32)';
  ctx.shadowBlur = 12;
  ctx.shadowOffsetX = 4;
  ctx.shadowOffsetY = 6;
  for (const c of ctxCountries) {
    if (!traceCountryPath(ctx, c, proj)) continue;
    ctx.fillStyle = biomeLandColor(c, theme);
    ctx.fill('evenodd');
  }
  ctx.shadowColor = 'transparent';

  // World-anchored terrain hillshade + inner coastal highlight
  for (const c of ctxCountries) {
    if (!traceCountryPath(ctx, c, proj)) continue;
    if (reliefPat) {
      ctx.save();
      ctx.clip('evenodd');
      // Anchor tile offset smoothly to geographic center so relief never swims or jumps at ±180°
      const ox = ((-proj.camLon * 14) % 256 + 256) % 256;
      const oy = ((proj.camLat * 14) % 256 + 256) % 256;
      ctx.translate(ox - 256, oy - 256);
      ctx.fillStyle = reliefPat;
      ctx.fillRect(256 - ox, 256 - oy, w, h);
      ctx.restore();
    }
    ctx.strokeStyle = theme.borderColor;
    ctx.lineWidth = 1.15;
    ctx.stroke();
  }
  ctx.restore();

  // 5. Extruded 2.5D Hero Highlight Territories
  const heroPop = spring(clamp(localT / 0.72, 0, 1) * 0.85, SPRING_PRESETS.snappy);
  if (heroCountries.length > 0) {
    const liftDx = -3 * heroPop;
    const liftDy = -7 * heroPop;

    // Cast deep ambient shadow beneath lifted country
    ctx.save();
    for (const c of heroCountries) {
      if (!traceCountryPath(ctx, c, proj, { dx: 5 * heroPop, dy: 8 * heroPop })) continue;
      ctx.fillStyle = 'rgba(0, 0, 0, 0.44)';
      ctx.fill('evenodd');
    }
    ctx.restore();

    // Lifted top face + luminous rim + subtle engraved diagonal hatch
    for (const c of heroCountries) {
      if (!traceCountryPath(ctx, c, proj, { dx: liftDx, dy: liftDy })) continue;
      ctx.save();
      ctx.fillStyle = theme.heroFill;
      ctx.fill('evenodd');
      ctx.save();
      ctx.clip('evenodd');
      ctx.strokeStyle = colorWithAlpha(theme.heroStroke, 0.16);
      ctx.lineWidth = 2;
      for (let d = -h; d < w + h; d += 14) {
        ctx.beginPath();
        ctx.moveTo(d, 0);
        ctx.lineTo(d - h * 0.5, h);
        ctx.stroke();
      }
      ctx.restore();

      ctx.strokeStyle = colorWithAlpha(theme.heroStroke, 0.35);
      ctx.lineWidth = 6;
      ctx.stroke();
      ctx.strokeStyle = theme.heroStroke;
      ctx.lineWidth = 2.2;
      ctx.stroke();
      ctx.restore();
    }
  }

  // 6. Orthographic 3D Globe Terminator Lighting, Night City Lights, Clouds & Limb Rim
  if (proj.name === 'orthographic') {
    // Solar terminator shadow from SE
    const termG = ctx.createRadialGradient(
      proj.cx - proj.radius * 0.36,
      proj.cy - proj.radius * 0.32,
      proj.radius * 0.15,
      proj.cx + proj.radius * 0.16,
      proj.cy + proj.radius * 0.18,
      proj.radius * 1.15
    );
    termG.addColorStop(0, 'rgba(255, 252, 240, 0.08)');
    termG.addColorStop(0.58, 'rgba(0, 0, 0, 0)');
    termG.addColorStop(1, theme.isDark ? 'rgba(2, 6, 16, 0.56)' : 'rgba(24, 18, 12, 0.32)');
    ctx.fillStyle = termG;
    ctx.fillRect(proj.cx - proj.radius, proj.cy - proj.radius, proj.radius * 2, proj.radius * 2);

    // Subtle city lights emerging on shadowed side for dark/satellite globes
    if (theme.isDark) {
      for (const [clat, clon] of NIGHT_CITIES) {
        const sp = proj.project(clon, clat);
        if (!sp.visible) continue;
        const sunDot = ((sp.x - proj.cx) * 0.7 + (sp.y - proj.cy) * 0.7) / Math.max(1, proj.radius);
        if (sunDot > 0.12) {
          const glowA = clamp((sunDot - 0.12) * 0.9, 0, 0.7);
          ctx.fillStyle = colorWithAlpha('#fbbf24', glowA);
          ctx.beginPath();
          ctx.arc(sp.x, sp.y, 2.2, 0, Math.PI * 2);
          ctx.fill();
        }
      }
    }

    // Subtle drifting translucent cloud wisps in satellite-relief
    if (theme.biomeShading) {
      ctx.save();
      for (let i = 0; i < 6; i++) {
        const clLon = ((seededRnd(707, i * 2) * 360 - 180) + globalT * (2.2 + i * 0.4)) % 360 - 180;
        const clLat = (seededRnd(707, i * 2 + 1) - 0.5) * 110;
        const sp = proj.project(clLon, clLat);
        if (!sp.visible) continue;
        ctx.fillStyle = `rgba(255, 255, 255, ${(0.08 * sp.cosC).toFixed(3)})`;
        ctx.beginPath();
        ctx.ellipse(sp.x, sp.y, proj.radius * 0.22, proj.radius * 0.055, -0.2 + i * 0.15, 0, Math.PI * 2);
        ctx.fill();
      }
      ctx.restore();
    }

    // Crisp atmospheric inner rim
    ctx.strokeStyle = colorWithAlpha(theme.atmoColor, 0.48);
    ctx.lineWidth = 3;
    ctx.beginPath();
    ctx.arc(proj.cx, proj.cy, proj.radius - 1, 0, Math.PI * 2);
    ctx.stroke();
    ctx.restore(); // End globe disc clip
  }

  // 7. Geodesic Radius Zones
  for (const [zi, z] of (mapCfg.zones || []).entries()) {
    const zProg = clamp((progress - 0.15 - zi * 0.08) / 0.45, 0, 1);
    drawGeoZone(ctx, z, proj, theme, zProg, globalT);
  }

  // 8. Animated Great-Circle Routes + Carriers
  const ptsList = mapCfg.points || [];
  const ptByName = new Map(ptsList.map((pt) => [String(pt.name || '').toLowerCase(), pt]));
  for (const [ri, r] of (mapCfg.routes || []).entries()) {
    const fromPt = typeof r.from === 'string' ? ptByName.get(r.from.toLowerCase()) : r.from;
    const toPt = typeof r.to === 'string' ? ptByName.get(r.to.toLowerCase()) : r.to;
    if (!fromPt || !toPt) continue;
    const startF = r.startFrac ?? (0.18 + ri * 0.14);
    const endF = r.endFrac ?? Math.min(0.92, startF + 0.48);
    let rProg = clamp((progress - startF) / Math.max(0.08, endF - startF), 0, 1);
    if (clock && r.cueWord) {
      const cp = clock.cueProgress(globalFrame, r.cueWord, { beatId: beat.id, leadFrames: 2, durFrames: 24 });
      if (cp > 0) rProg = Math.max(rProg, cp);
    }
    drawRouteArc(ctx, fromPt, toPt, proj, theme, rProg, globalT, r);
  }

  // 9. Animated Location Pins & Collision-Free Callout Badges
  const placedBoxes = [];
  for (const [pi, pt] of ptsList.entries()) {
    const startF = pt.startFrac ?? (0.08 + pi * 0.14);
    let pProg = clamp((progress - startF) / 0.32, 0, 1);
    if (clock && pt.cueWord) {
      const cp = clock.cueProgress(globalFrame, pt.cueWord, { beatId: beat.id, leadFrames: 2, durFrames: 12 });
      if (cp > 0) pProg = Math.max(pProg, cp);
    }
    drawCalloutPin(ctx, pt, proj, theme, pProg, globalT, placedBoxes, safeZone, tilt > 0.04);
  }

  // 10. Documentary Cartographic HUD + Living Atmosphere Dust Motes
  if (mapCfg.showHud !== false) {
    drawDocumentaryMapHud(ctx, w, h, camState.lon, camState.lat, proj.pxPerKm, theme, beat, safeZone, localT);
  }
  drawDustMotes(ctx, w, h, globalT, { count: 10, alpha: theme.isDark ? 0.14 : 0.08, color: theme.isDark ? '#e2e8f0' : '#475569' });

  ctx.restore();
  return { projName, camLon: camState.lon, camLat: camState.lat, spanDeg: camState.spanDeg };
}
