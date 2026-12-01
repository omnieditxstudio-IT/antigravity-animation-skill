#!/usr/bin/env python3
"""
Automated self-tests for the multi-style anti-robotic animation suite:
- ElevenLabs alignment grouping & pause-trimming timestamp shift accuracy
- Anti-robotic & multi-style plan auditor pass/reject rules
- Procedural DSP SFX synthesis safety (no NaN/clipping)
- JS engine kinematics & physics checks via Node
"""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = REPO_ROOT / "skills" / "kinetic-story-director" / "scripts"
ENGINE_CORE = REPO_ROOT / "skills" / "kinetic-story-director" / "engine" / "core"

sys.path.insert(0, str(SCRIPTS_DIR))
import history_db  # noqa: E402
import plan_and_audit  # noqa: E402
import sfx_studio  # noqa: E402
import voice_sync  # noqa: E402


class PipelineTests(unittest.TestCase):
    def test_chars_to_words_and_beat_assignment(self) -> None:
        alignment = {
            "characters": list("Hello world again"),
            "character_start_times_seconds": [i * 0.05 for i in range(17)],
            "character_end_times_seconds": [(i + 1) * 0.05 for i in range(17)],
        }
        words = voice_sync.chars_to_words(alignment)
        self.assertEqual([w["word"] for w in words], ["Hello", "world", "again"])
        beats = [{"id": "B1", "narration": "Hello world"}, {"id": "B2", "narration": "again"}]
        assigned = voice_sync.assign_words_to_beats(words, beats)
        self.assertEqual([w["beat_id"] for w in assigned], ["B1", "B1", "B2"])

    def test_reconcile_words_with_script_handles_am_and_numbers(self) -> None:
        asr = [
            {"word": "at", "start": 1.70, "end": 1.85},
            {"word": "2", "start": 1.85, "end": 2.10},
            {"word": "a", "start": 2.10, "end": 2.20},
            {"word": ".m.?", "start": 2.20, "end": 2.34},
            {"word": "8", "start": 4.00, "end": 4.25},
        ]
        beats = [{"id": "B1", "narration": "at 2 AM? eight"}]
        reconciled = voice_sync.reconcile_words_with_script(asr, beats)
        self.assertEqual([w["word"] for w in reconciled], ["at", "2", "AM?", "eight"])
        self.assertEqual(reconciled[2]["start"], 2.10)
        self.assertEqual(reconciled[2]["end"], 2.34)

    def test_pause_trimmer_keeps_word_sync(self) -> None:
        sr = voice_sync.SAMPLE_RATE
        # 0.2s lead silence, 0.2s word1, 1.0s huge dead pause, 0.2s word2
        sig = np.zeros(int(1.8 * sr), dtype=np.float32)
        sig[int(0.2 * sr):int(0.4 * sr)] = 0.25
        sig[int(1.4 * sr):int(1.6 * sr)] = 0.25
        words = [
            {"word": "one", "start": 0.2, "end": 0.4, "beat_id": "B1"},
            {"word": "two", "start": 1.4, "end": 1.6, "beat_id": "B2"},
        ]
        trimmed, shifted = voice_sync.trim_pauses(sig, sr, words, max_pause_ms=200)
        self.assertLess(len(trimmed) / sr, 1.0)
        self.assertLess(shifted[1]["start"] - shifted[0]["end"], 0.30)
        self.assertGreater(shifted[1]["start"], shifted[0]["end"])

    def test_audit_rejects_single_style_and_consecutive_repeats(self) -> None:
        bad_beats = {
            "fps": 30,
            "aspect_ratio": "9:16",
            "beats": [
                {
                    "id": f"B{i}",
                    "style": "editorial-motion",
                    "shot_size": "medium",
                    "comprehension_goal": "goal",
                    "visual_metaphor": "metaphor",
                    "narration": "word one two three",
                    "camera": {"move": "push_in"},
                    "sub_events": [{"at_sec": 0.5, "desc": "move"}],
                }
                for i in range(1, 5)
            ],
        }
        words = [{"word": f"w{i}", "start": i * 3.5, "end": i * 3.5 + 0.4, "beat_id": f"B{i}"} for i in range(1, 5)]
        tl = plan_and_audit.build_timeline(bad_beats, words, 14.0)
        errs = plan_and_audit.audit_timeline(tl)
        self.assertTrue(any("Style variety too low" in e for e in errs), errs)
        self.assertTrue(any("repeats style" in e for e in errs), errs)

    def test_audit_passes_valid_multi_style_demo(self) -> None:
        for slug in ("attention-trap-demo", "stick-figure-demo"):
            demo_beats = json.loads((REPO_ROOT / "examples" / slug / "beats.json").read_text(encoding="utf-8"))
            words = [
                {"word": f"w{i}", "start": i * 2.3 + 0.1, "end": i * 2.3 + 1.8, "beat_id": b["id"]}
                for i, b in enumerate(demo_beats["beats"])
            ]
            tl = plan_and_audit.build_timeline(demo_beats, words, 14.2)
            errs = plan_and_audit.audit_timeline(tl)
            self.assertEqual(errs, [], f"{slug} failed audit: {errs}")

    def test_stick_figure_template_and_shared_svg_assets_exist(self) -> None:
        cat = history_db.load_catalog()
        self.assertIn("stick-figure-acting", cat["templates"])
        props_dir = REPO_ROOT / "skills" / "kinetic-story-director" / "assets" / "props"
        for svg in ("rocket.svg", "brain.svg", "clock.svg", "target.svg"):
            self.assertTrue((props_dir / svg).is_file(), f"Missing shared prop {svg}")

    def test_sfx_synthesizer_outputs_clean_finite_signals(self) -> None:
        for kind in ["whoosh", "pop", "click", "thud", "pencil", "paper", "chime", "riser"]:
            wav = sfx_studio.synth_sfx(kind, seed=42)
            self.assertGreater(len(wav), 500)
            self.assertTrue(np.all(np.isfinite(wav)), f"Non-finite samples in {kind}")
            self.assertGreater(float(np.max(np.abs(wav))), 0.01)

    def test_js_engine_kinematics_and_physics(self) -> None:
        math_url = (ENGINE_CORE / "math.js").resolve().as_uri()
        rig_url = (ENGINE_CORE / "rig2d.js").resolve().as_uri()
        sync_url = (ENGINE_CORE / "sync.js").resolve().as_uri()
        js = f"""
        import assert from 'node:assert/strict';
        import {{ anticipateAndGo, seededRnd, squashScale }} from '{math_url}';
        import {{ solveIK2Bone, faceAt }} from '{rig_url}';
        import {{ WordClock }} from '{sync_url}';

        // Seeded RNG must be strictly deterministic
        assert.equal(seededRnd(19, 4), seededRnd(19, 4));
        // Anticipation dips negative first before launching positive
        assert.ok(anticipateAndGo(0.1) < 0);
        assert.ok(anticipateAndGo(0.75) > 1.0);
        // Volume-preserving squash keeps sx*sx*sy == 1
        const sq = squashScale(0.2);
        assert.ok(Math.abs(sq.sx * sq.sx * sq.sy - 1) < 1e-6);
        // 2-bone IK keeps segment lengths preserved
        const ik = solveIK2Bone({{ x: 0, y: 0 }}, {{ x: 60, y: 80 }}, 58, 58, 1);
        const l1 = Math.hypot(ik.mid.x, ik.mid.y);
        const l2 = Math.hypot(ik.end.x - ik.mid.x, ik.end.y - ik.mid.y);
        assert.ok(Math.abs(l1 - 58) < 1e-4);
        assert.ok(Math.abs(l2 - 58) < 1e-4);
        // faceAt masks swaps with blink
        const fSwap = faceAt(1.01, [[0, 'neutral'], [1.0, 'shocked']]);
        assert.equal(fSwap.expr, 'shocked');
        assert.ok(fSwap.blink > 0.7);
        // WordClock triggers 2 frames before spoken cue
        const wc = new WordClock({{ fps: 30, beats: [{{ id: 'B1', start_frame: 0, end_frame: 60, start_sec: 0, end_sec: 2 }}] }}, [{{ word: 'phone', start: 1.0, end: 1.3, beat_id: 'B1' }}]);
        assert.ok(wc.cueProgress(29, 'phone', {{ leadFrames: 2, durFrames: 10 }}) > 0);
        console.log('JS_ENGINE_OK');
        """
        res = subprocess.run(["node", "--input-type=module", "-e", js], capture_output=True, text=True, check=True)
        self.assertIn("JS_ENGINE_OK", res.stdout)

    def test_history_db_temporary_cooldown_rotates_and_expires(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            db = tmp / "test_history.db"
            proj1 = tmp / "vid1"
            proj1.mkdir()
            (proj1 / "beats.json").write_text(json.dumps({
                "slug": "vid1",
                "title": "Vid 1",
                "aspect_ratio": "9:16",
                "template_id": "character-story",
                "palette_id": "midnight-amber",
                "beats": [
                    {"id": "B1", "style": "character-acting", "camera": {"move": "push_in"}},
                    {"id": "B2", "style": "collage-25d", "transition": {"kind": "paper_tear"}, "camera": {"move": "pan_right"}},
                ],
            }), encoding="utf-8")
            history_db.record_video(proj1, db_path=db)

            # Immediately after vid1, character-story & midnight-amber & paper_tear are cooled down
            sug1 = history_db.suggest_variety(cooldown_window=2, db_path=db)
            self.assertNotEqual(sug1["recommended_template"], "character-story")
            self.assertNotEqual(sug1["recommended_palette"], "midnight-amber")
            self.assertNotEqual(sug1["priority_transitions"][0], "paper_tear")

            # Push 2 newer different videos so vid1 ages out of window=2 (temporary skip, not permanent!)
            for idx, (tpl, pal, opener) in enumerate([
                ("editorial-explainer", "cobalt-tangerine", "collage-25d"),
                ("blueprint-breakdown", "forest-coral", "sketch-notebook"),
            ], start=2):
                p = tmp / f"vid{idx}"
                p.mkdir()
                (p / "beats.json").write_text(json.dumps({
                    "slug": f"vid{idx}",
                    "title": f"Vid {idx}",
                    "aspect_ratio": "9:16",
                    "template_id": tpl,
                    "palette_id": pal,
                    "beats": [{"id": "B1", "style": opener, "camera": {"move": "push_in"}}],
                }), encoding="utf-8")
                history_db.record_video(p, db_path=db)

            sug_after = history_db.suggest_variety(cooldown_window=2, db_path=db)
            self.assertNotIn("character-story", sug_after["temporarily_skipped"]["templates"])

            # Repetition check flags immediate clone of last video
            rep_warns = history_db.check_project_repetition({
                "template_id": "blueprint-breakdown",
                "palette_id": "forest-coral",
                "beats": [{"id": "B1", "style": "sketch-notebook"}],
            }, cooldown_window=2, db_path=db)
            self.assertGreaterEqual(len(rep_warns), 2)

    def test_init_project_with_template_and_auto_variety(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            db = tmp / "hist.db"
            p1 = tmp / "proj_a"
            p2 = tmp / "proj_b"
            init_py = SCRIPTS_DIR / "init_project.py"

            subprocess.run([sys.executable, str(init_py), str(p1), "--template", "character-story", "--ratio", "16:9", "--db", str(db)], check=True)
            b1 = json.loads((p1 / "beats.json").read_text(encoding="utf-8"))
            self.assertEqual(b1["aspect_ratio"], "16:9")
            self.assertEqual(b1["template_id"], "character-story")
            self.assertEqual(b1["beats"][0]["style"], "character-acting")

            history_db.record_video(p1, db_path=db)
            subprocess.run([sys.executable, str(init_py), str(p2), "--template", "auto", "--ratio", "9:16", "--db", str(db)], check=True)
            b2 = json.loads((p2 / "beats.json").read_text(encoding="utf-8"))
            self.assertNotEqual(b2["template_id"], "character-story")
            self.assertNotEqual(b2["palette_id"], b1["palette_id"])
            self.assertNotEqual(b2["beats"][0]["style"], b1["beats"][0]["style"])


if __name__ == "__main__":
    unittest.main()
