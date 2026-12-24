/**
 * Word-level synchronization bus for ElevenLabs `with-timestamps` words.json
 * and deterministic beat timeline tracking.
 */

import { clamp } from './math.js';

export class WordClock {
  constructor(timeline, wordsData) {
    this.timeline = timeline;
    this.fps = timeline.fps || 30;
    this.words = Array.isArray(wordsData) ? wordsData : (wordsData?.words || []);
    this.beats = timeline.beats || [];
  }

  frameToSec(frame) {
    return frame / this.fps;
  }

  secToFrame(sec) {
    return Math.round(sec * this.fps);
  }

  /** Active beat object and local clock `localT` (sec) & `localFrame` at `globalFrame`. */
  getBeatAt(globalFrame) {
    const t = this.frameToSec(globalFrame);
    for (let i = 0; i < this.beats.length; i++) {
      const b = this.beats[i];
      if (globalFrame >= b.start_frame && globalFrame < b.end_frame) {
        return {
          index: i,
          beat: b,
          nextBeat: this.beats[i + 1] || null,
          prevBeat: this.beats[i - 1] || null,
          localFrame: globalFrame - b.start_frame,
          localT: t - b.start_sec,
          duration: Math.max(0.001, b.end_sec - b.start_sec),
          progress: clamp((globalFrame - b.start_frame) / Math.max(1, b.end_frame - b.start_frame)),
        };
      }
    }
    const last = this.beats[this.beats.length - 1];
    if (!last) return null;
    return {
      index: this.beats.length - 1,
      beat: last,
      nextBeat: null,
      prevBeat: this.beats[this.beats.length - 2] || null,
      localFrame: Math.max(0, last.end_frame - last.start_frame - 1),
      localT: Math.max(0, last.end_sec - last.start_sec),
      duration: Math.max(0.001, last.end_sec - last.start_sec),
      progress: 1,
    };
  }

  /** Find word entry inside an optional beat id, supporting substring/normalized match. */
  findWord(query, beatId = null, occurrence = 0) {
    const norm = (s) => String(s || '').toLowerCase().replace(/[^\p{L}\p{N}\p{M}']/gu, '');
    const target = norm(query);
    if (!target) return null;
    let hits = 0;
    for (const w of this.words) {
      if (beatId && w.beat_id && w.beat_id !== beatId) continue;
      if (norm(w.word) === target) {
        if (hits === occurrence) return w;
        hits++;
      }
    }
    return null;
  }

  /** Trigger progress [0..1] anchored `leadFrames` BEFORE a spoken cue word. */
  cueProgress(globalFrame, query, { beatId = null, leadFrames = 2, durFrames = 10, occurrence = 0 } = {}) {
    const w = this.findWord(query, beatId, occurrence);
    if (!w) return 0;
    const startF = Math.round(w.start * this.fps) - leadFrames;
    return clamp((globalFrame - startF) / Math.max(1, durFrames));
  }

  /** Active word and caption chunk (3-4 word phrase window) at global frame. */
  getActiveWordState(globalFrame) {
    const t = this.frameToSec(globalFrame);
    let activeIdx = -1;
    for (let i = 0; i < this.words.length; i++) {
      if (t >= this.words[i].start - 0.04 && t <= this.words[i].end + 0.08) {
        activeIdx = i;
        break;
      }
      if (t > this.words[i].end) activeIdx = i;
    }
    return {
      t,
      activeIdx,
      activeWord: activeIdx >= 0 ? this.words[activeIdx] : null,
    };
  }

  /** Group spoken words into compact 2-4 word caption phrases for phone readability. */
  getCaptionPhrase(globalFrame, maxWords = 3) {
    const t = this.frameToSec(globalFrame);
    if (this.words.length === 0) return null;

    // Build deterministic chunks grouped by beat + maxWords + natural pauses > 0.24s.
    const chunks = [];
    let current = [];
    for (let i = 0; i < this.words.length; i++) {
      const w = this.words[i];
      const prev = current[current.length - 1];
      const gap = prev ? w.start - prev.end : 0;
      const beatChanged = prev && prev.beat_id !== w.beat_id;
      const sentenceEnd = prev && /[.!?]$/.test(prev.word);
      if (current.length >= maxWords || gap > 0.24 || beatChanged || sentenceEnd) {
        if (current.length) chunks.push(current);
        current = [w];
      } else {
        current.push(w);
      }
    }
    if (current.length) chunks.push(current);

    for (const chunk of chunks) {
      const cStart = chunk[0].start - 0.05;
      const cEnd = chunk[chunk.length - 1].end + 0.14;
      if (t >= cStart && t <= cEnd) {
        return {
          words: chunk,
          start: cStart,
          end: cEnd,
          activeIndex: chunk.findIndex((w) => t >= w.start - 0.03 && t <= w.end + 0.06),
        };
      }
    }
    return null;
  }
}
