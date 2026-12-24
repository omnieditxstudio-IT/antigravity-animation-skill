/**
 * Cinematic 2D/2.5D Camera Rig: motivated moves, micro-creep on holds (prevents flat freezes),
 * 7-frame decaying impact kicks, Z-depth parallax transforms, and 9:16 / 16:9 safe zones.
 */

import { cameraTrajectory, clamp, EASING, lerp, organicDrift } from './math.js';

export const DESIGN_W = 1920;
export const DESIGN_H = 1080;

const TRAJECTORY_MOVES = new Set([
  'rack_push',
  'orbit_arc',
  'crane_up',
  'pedestal_up',
  'crane_down',
  'dutch_tilt',
  'whip_pan',
]);

export class CameraRig {
  constructor(width = 1080, height = 1920) {
    this.width = width;
    this.height = height;
    this.isPortrait = height > width;
  }

  /**
   * Compute world-to-screen camera state for a beat.
   * Wires named cinema trajectories from math.js and applies subtle continuous
   * living micro-drift so ease-out tails never stall FFmpeg freezedetect.
   */
  resolveBeatCamera(beatState, globalFrame) {
    const { beat, localT, progress } = beatState;
    const cam = beat.camera || {};
    const move = cam.move || 'push_in';
    const u = EASING.travelBalanced(progress);

    let zoom;
    let x;
    let y;
    let roll;

    if (TRAJECTORY_MOVES.has(move)) {
      const traj = cameraTrajectory(progress, move, cam.intensity ?? 1);
      const baseScale = this.isPortrait ? 1.12 : 1.0;
      const z0 = cam.zoom_start ?? baseScale;
      const z1 = cam.zoom_end ?? (baseScale * traj.scale);
      zoom = cam.zoom_start != null && cam.zoom_end != null
        ? lerp(z0, z1, move === 'rack_push' ? EASING.expoOut(clamp(progress, 0, 1)) : u)
        : baseScale * traj.scale;
      x = (cam.pan_x_start != null || cam.pan_x_end != null)
        ? lerp(cam.pan_x_start ?? 0, cam.pan_x_end ?? 0, u)
        : traj.tx;
      y = (cam.pan_y_start != null || cam.pan_y_end != null)
        ? lerp(cam.pan_y_start ?? 0, cam.pan_y_end ?? 0, u)
        : traj.ty;
      roll = cam.roll_deg != null ? lerp(0, cam.roll_deg, u) : traj.rotDeg;
    } else {
      const baseZoom = cam.zoom_start ?? (this.isPortrait ? 1.15 : 1.0);
      const endZoom = cam.zoom_end ?? (move === 'pull_out' ? baseZoom * 0.90 : baseZoom * 1.08);
      const panX0 = cam.pan_x_start ?? 0;
      const panX1 = cam.pan_x_end ?? (move === 'pan_left' ? -60 : move === 'pan_right' ? 60 : 0);
      const panY0 = cam.pan_y_start ?? 0;
      const panY1 = cam.pan_y_end ?? (move === 'tilt_up' ? -45 : move === 'tilt_down' ? 45 : 0);
      const rollDeg = cam.roll_deg ?? 0;
      zoom = lerp(baseZoom, endZoom, u);
      x = lerp(panX0, panX1, u);
      y = lerp(panY0, panY1, u);
      roll = lerp(0, rollDeg, u);
    }

    // Continuous living micro-drift keeps even ease-out tails and holds free of static frames.
    zoom += localT * (move === 'hold' ? 0.0052 : 0.0022);

    // Subtle organic handheld breathe only when explicitly requested (gentle amplitude).
    if (cam.handheld) {
      x += organicDrift(globalFrame / 30, 17, 0.7) * 5;
      y += organicDrift(globalFrame / 30, 31, 0.85) * 4;
      roll += organicDrift(globalFrame / 30, 43, 0.5) * 0.35;
    }

    // Impact kick shakes (decay cleanly over 7 frames, alternating sign per frame).
    if (Array.isArray(beat.kicks)) {
      for (const k of beat.kicks) {
        const dt = Math.round(localT * 30) - k.frame;
        if (dt >= 0 && dt < 7) {
          const decay = (1 - dt / 7) ** 1.6;
          const sign = dt % 2 === 0 ? 1 : -1;
          const amp = k.amp ?? 14;
          x += sign * amp * decay;
          y += (dt % 3 === 0 ? -1 : 1) * amp * 0.55 * decay;
          roll += sign * (amp * 0.08) * decay;
          zoom += (dt === 0 ? 0.025 : 0);
        }
      }
    }

    return { x, y, zoom, roll };
  }

  /** Apply camera transform for a given parallax depth (0.3=far sky, 1.0=midground, 1.45=foreground). */
  applyParallax(ctx, camState, depth = 1.0) {
    const cx = this.width * 0.5;
    const cy = this.height * 0.5;
    const effectiveZoom = 1 + (camState.zoom - 1) * lerp(0.35, 1.25, clamp(depth / 1.4, 0, 1));
    ctx.translate(cx, cy);
    ctx.rotate((camState.roll * Math.PI) / 180);
    ctx.scale(effectiveZoom, effectiveZoom);
    ctx.translate(-cx - camState.x * depth, -cy - camState.y * depth);
  }

  /** Safe content area bounds avoiding TikTok/Reels/Shorts UI chrome. */
  getSafeZone() {
    if (this.isPortrait) {
      return {
        left: 72,
        right: this.width - 135,
        top: 150,
        bottom: this.height - 340,
        cx: this.width * 0.5,
        cy: this.height * 0.44,
        scale: this.width / 1080,
      };
    }
    return {
      left: 96,
      right: this.width - 96,
      top: 72,
      bottom: this.height - 110,
      cx: this.width * 0.5,
      cy: this.height * 0.5,
      scale: this.width / 1920,
    };
  }
}
