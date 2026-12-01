#!/usr/bin/env python3
"""
Automated self-tests for the multi-style anti-robotic animation suite:
- ElevenLabs alignment grouping & pause-trimming timestamp shift accuracy
- Anti-robotic & multi-style plan auditor pass/reject rules
- Procedural DSP SFX synthesis safety (no NaN/clipping)
- JS engine kinematics & physics checks via Node
"""

import base64
import io
import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
import urllib.error
import urllib.request
import wave
from pathlib import Path

import numpy as np

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = REPO_ROOT / "skills" / "kinetic-story-director" / "scripts"
ENGINE_CORE = REPO_ROOT / "skills" / "kinetic-story-director" / "engine" / "core"

sys.path.insert(0, str(SCRIPTS_DIR))
import history_db  # noqa: E402
import plan_and_audit  # noqa: E402
import sfx_studio  # noqa: E402
import studio_server  # noqa: E402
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

    def test_history_db_legacy_migration_and_plan_analysis(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            legacy_db = tmp / "legacy.db"
            conn = sqlite3.connect(legacy_db)
            conn.execute("""
                CREATE TABLE video_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    slug TEXT NOT NULL,
                    title TEXT NOT NULL,
                    aspect_ratio TEXT NOT NULL,
                    template_id TEXT,
                    palette_id TEXT,
                    opener_style TEXT,
                    styles_json TEXT NOT NULL,
                    transitions_json TEXT NOT NULL,
                    cameras_json TEXT NOT NULL,
                    duration_sec REAL NOT NULL,
                    qa_passed INTEGER NOT NULL,
                    created_at TEXT NOT NULL
                )
            """)
            conn.execute(
                """
                INSERT INTO video_history (
                    slug, title, aspect_ratio, template_id, palette_id, opener_style,
                    styles_json, transitions_json, cameras_json, duration_sec, qa_passed, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    "old_vid", "Old Vid", "9:16", "character-story", "midnight-amber", "character-acting",
                    json.dumps(["character-acting", "sketch-notebook", "collage-25d"]),
                    json.dumps(["paper_tear", "whip_pan"]),
                    json.dumps(["push_in", "pan_right"]),
                    30.0, 1, "2026-01-01T00:00:00+00:00",
                ),
            )
            conn.commit()
            conn.close()

            with history_db.open_db(legacy_db) as migrated:
                cols = {r[1] for r in migrated.execute("PRAGMA table_info(video_history)").fetchall()}
            self.assertIn("visual_plan_json", cols)

            # Record a full plan with stage_world, shot_size, and visual_metaphor motifs
            full_db = tmp / "full.db"
            old_proj = tmp / "old_proj"
            old_proj.mkdir()
            (old_proj / "beats.json").write_text(json.dumps({
                "slug": "old_proj",
                "title": "Old Proj",
                "aspect_ratio": "9:16",
                "template_id": "character-story",
                "palette_id": "midnight-amber",
                "stage_world": "dusk-room",
                "beats": [
                    {
                        "id": "B1",
                        "style": "character-acting",
                        "stage_world": "dusk-room",
                        "shot_size": "medium",
                        "visual_metaphor": "character scrolling smartphone at bedroom desk lamp",
                        "camera": {"move": "push_in"},
                    },
                    {
                        "id": "B2",
                        "style": "sketch-notebook",
                        "transition": {"kind": "paper_tear"},
                        "camera": {"move": "pan_right"},
                    },
                ],
            }), encoding="utf-8")
            history_db.record_video(old_proj, db_path=full_db)

            clone_plan = json.loads((old_proj / "beats.json").read_text(encoding="utf-8"))
            clone_analysis = history_db.analyze_visual_plans(clone_plan, cooldown_window=2, db_path=full_db)
            self.assertEqual(clone_analysis["history_analyzed"], 1)
            self.assertLess(clone_analysis["novelty_score"], 40)
            actions_text = "\n".join(clone_analysis["replan_actions"])
            self.assertIn("Opener style", actions_text)
            self.assertIn("Opening stage world", actions_text)
            self.assertIn("Visual metaphors overlap", actions_text)

            fresh_plan = {
                "template_id": "blueprint-breakdown",
                "palette_id": "forest-coral",
                "stage_world": "blueprint-grid",
                "beats": [
                    {
                        "id": "B1",
                        "style": "sketch-notebook",
                        "stage_world": "blueprint-grid",
                        "shot_size": "wide",
                        "visual_metaphor": "circuit diagram and turbine gear schematic",
                    },
                    {"id": "B2", "style": "spatial-3d", "transition": {"kind": "iris_wipe"}},
                ],
            }
            fresh_analysis = history_db.analyze_visual_plans(fresh_plan, cooldown_window=2, db_path=full_db)
            self.assertEqual(fresh_analysis["novelty_score"], 100)
            self.assertEqual(fresh_analysis["replan_actions"], [])

    def test_replan_beats_config_and_plan_and_audit_auto_replan(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            db = tmp / "replan.db"
            init_py = SCRIPTS_DIR / "init_project.py"
            plan_py = SCRIPTS_DIR / "plan_and_audit.py"
            p_old = tmp / "p_old"
            p_clone = tmp / "p_clone"

            subprocess.run([sys.executable, str(init_py), str(p_old), "--template", "character-story", "--ratio", "9:16", "--db", str(db)], check=True)
            history_db.record_video(p_old, db_path=db)

            subprocess.run([sys.executable, str(init_py), str(p_clone), "--template", "character-story", "--ratio", "9:16", "--db", str(db)], check=True)
            before_cfg = json.loads((p_clone / "beats.json").read_text(encoding="utf-8"))
            before_cfg["fallback_duration_sec"] = 10.0
            (p_clone / "beats.json").write_text(json.dumps(before_cfg, indent=2), encoding="utf-8")
            (p_clone / "words.json").write_text(json.dumps([
                {"word": f"w{i}", "start": i * 2.3 + 0.1, "end": i * 2.3 + 1.8, "beat_id": b["id"]}
                for i, b in enumerate(before_cfg["beats"])
            ]), encoding="utf-8")

            updated_cfg, post_analysis = history_db.replan_beats_config(before_cfg, db_path=db)
            self.assertNotEqual(updated_cfg["template_id"], "character-story")
            self.assertNotEqual(updated_cfg["palette_id"], before_cfg["palette_id"])
            self.assertGreaterEqual(post_analysis["novelty_score"], 80)

            subprocess.run([sys.executable, str(plan_py), str(p_clone), "--auto-replan", "--db", str(db)], check=True)
            report = json.loads((p_clone / "out" / "audit_report.json").read_text(encoding="utf-8"))
            after_cfg = json.loads((p_clone / "beats.json").read_text(encoding="utf-8"))
            self.assertTrue(report["passed"])
            self.assertTrue(report["replanned"])
            self.assertEqual(report["old_plans_analyzed"], 1)
            self.assertGreaterEqual(report["novelty_score"], 80)
            self.assertNotEqual(after_cfg["template_id"], "character-story")
            self.assertNotEqual(after_cfg["beats"][0]["style"], "character-acting")

    def test_studio_server_validation_estimator_and_http_flow(self) -> None:
        # 1. Time estimator sanity
        est = studio_server.estimate_production_time(20.0, 50, agent_id="agy", ratio="9:16")
        self.assertEqual(est["estimated_frames"], 600)
        self.assertEqual(est["resolution"], "1080x1920")
        self.assertGreater(est["total_sec"], 60)
        self.assertEqual(sum(est["stages"].values()), est["total_sec"])

        # 2. Strict all-fields validation
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            wav_file = tmp / "sample.wav"
            voice_sync.write_wav_mono(wav_file, np.zeros(48000, dtype=np.float32), 48000)

            missing_errs = studio_server.validate_job_payload({}, None)
            self.assertGreaterEqual(len(missing_errs), 7)

            valid_errs = studio_server.validate_job_payload({
                "template_id": "auto",
                "ratio": "9:16",
                "agent": "agy",
                "video_name": "fox-demo",
                "video_format": "mp4",
                "output_dir": str(tmp),
                "guidance": "Use crisp daylight contrast and snappy cuts.",
                "script": "Wait two seconds before answering your phone.",
            }, wav_file)
            self.assertEqual(valid_errs, [])

            # 3. Non-interactive agent CLI builders
            brief = tmp / "PRODUCTION_BRIEF.md"
            brief.write_text("# Brief", encoding="utf-8")
            self.assertIn("--dangerously-skip-permissions", studio_server.build_agent_command("agy", brief, REPO_ROOT))
            self.assertIn("--dangerously-skip-permissions", studio_server.build_agent_command("claude", brief, REPO_ROOT))
            self.assertIn("--dangerously-bypass-approvals-and-sandbox", studio_server.build_agent_command("codex", brief, REPO_ROOT))
            oc_cmd = studio_server.build_agent_command("opencode", brief, REPO_ROOT)
            self.assertIn("run", oc_cmd)
            self.assertIn("--auto", oc_cmd)

            # 4. Live HTTP endpoints (HTML, bootstrap, upload, 400 validation, Range request, path guard)
            projects_dir = tmp / "Projects"
            httpd, port, _mgr = studio_server.start_studio_server(port=0, projects_dir=projects_dir)
            base = f"http://127.0.0.1:{port}"
            try:
                with urllib.request.urlopen(f"{base}/") as r:
                    html = r.read().decode("utf-8")
                    self.assertEqual(r.status, 200)
                    self.assertIn("Kinetic Story", html)
                    self.assertIn("ttsScriptSlot", html)
                    self.assertIn("scriptSlot", html)

                with urllib.request.urlopen(f"{base}/app.js") as r:
                    self.assertIn("ttsScriptSlot", r.read().decode("utf-8"))

                with urllib.request.urlopen(f"{base}/api/bootstrap") as r:
                    boot = json.loads(r.read().decode("utf-8"))
                    self.assertEqual(set(boot["templates"].keys()), set(history_db.load_catalog()["templates"].keys()))
                    self.assertIn("documentary-film", boot["templates"])
                    self.assertEqual(len(boot["agents"]), 4)
                    self.assertIn("opencode", {a["id"] for a in boot["agents"]})
                    self.assertGreaterEqual(len(boot["output_dirs"]), 1)
                    self.assertIn("mov", boot["video_formats"])

                req_up = urllib.request.Request(
                    f"{base}/api/voiceover",
                    data=wav_file.read_bytes(),
                    headers={"Content-Type": "application/octet-stream", "X-Filename": "sample.wav"},
                    method="POST",
                )
                with urllib.request.urlopen(req_up) as r:
                    up_meta = json.loads(r.read().decode("utf-8"))
                    self.assertEqual(up_meta["filename"], "sample.wav")
                    self.assertAlmostEqual(up_meta["duration_sec"], 1.0, places=1)

                bad_req = urllib.request.Request(
                    f"{base}/api/jobs",
                    data=json.dumps({"template_id": "auto", "ratio": "9:16"}).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with self.assertRaises(urllib.error.HTTPError) as ctx:
                    urllib.request.urlopen(bad_req)
                self.assertEqual(ctx.exception.code, 400)
                ctx.exception.close()

                sample_asset = projects_dir / "demo" / "out" / "clip.bin"
                sample_asset.parent.mkdir(parents=True)
                sample_asset.write_bytes(b"0123456789abcdef")
                range_req = urllib.request.Request(f"{base}/projects/demo/out/clip.bin", headers={"Range": "bytes=2-5"})
                with urllib.request.urlopen(range_req) as r:
                    self.assertEqual(r.status, 206)
                    self.assertEqual(r.read(), b"2345")
            finally:
                httpd.shutdown()
                httpd.server_close()

    def test_animal_template_rig_and_low_sfx_bgm_mix(self) -> None:
        cat = history_db.load_catalog()
        self.assertIn("animal-story", cat["templates"])
        self.assertEqual(cat["templates"]["animal-story"]["character_look"], "fox")

        # Animal look rigs render cleanly on Canvas2D without errors
        rig_url = (ENGINE_CORE / "rig2d.js").resolve().as_uri()
        js = f"""
        import assert from 'node:assert/strict';
        import {{ CHARACTER_LOOKS, drawCharacter, ACTED_POSES }} from '{rig_url}';
        assert.equal(CHARACTER_LOOKS.fox.ears, 'fox');
        assert.equal(CHARACTER_LOOKS.tabby.ears, 'cat');
        const noop = () => {{}};
        const ctx = new Proxy({{}}, {{ get: (_, p) => p === 'fillStyle' || p === 'strokeStyle' || p === 'lineWidth' || p === 'globalAlpha' || p === 'lineCap' || p === 'lineJoin' ? '' : noop }});
        drawCharacter(ctx, {{ ...ACTED_POSES.idle_engaged, x: 400, y: 800, tSec: 1.2 }}, CHARACTER_LOOKS.fox);
        drawCharacter(ctx, {{ ...ACTED_POSES.curious_lean, x: 400, y: 800, tSec: 1.2 }}, CHARACTER_LOOKS.tabby);
        console.log('ANIMAL_RIG_OK');
        """
        res = subprocess.run(["node", "--input-type=module", "-e", js], capture_output=True, text=True, check=True)
        self.assertIn("ANIMAL_RIG_OK", res.stdout)

        # Animal SFX kinds & leading-silence transient trimmer
        for kind in ["chirp", "meow", "bark", "rustle", "footstep"]:
            sig = sfx_studio.synth_sfx(kind, seed=7)
            self.assertGreater(len(sig), 500)
            self.assertTrue(np.all(np.isfinite(sig)))

        sr = sfx_studio.SR
        padded = np.zeros(int(1.2 * sr), dtype=np.float32)
        padded[int(0.65 * sr) : int(0.85 * sr)] = 0.8
        trimmed = sfx_studio.extract_clean_transient(padded, sr, max_dur_sec=0.30)
        self.assertLess(len(trimmed), int(0.35 * sr))
        self.assertGreater(float(np.max(np.abs(trimmed[: int(0.10 * sr)]))), 0.3)

        # Full mix honors low SFX & even lower continuous BGM across entire video
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            proj = tmp / "animal_mix"
            (proj / "out").mkdir(parents=True)
            t = np.arange(sr * 3, dtype=np.float32) / sr
            voice = (0.30 * np.sin(2 * np.pi * 180 * t)).astype(np.float32)
            sfx_studio.write_wav_mono(proj / "voice.wav", voice, sr)
            (proj / "words.json").write_text(json.dumps([
                {"word": "Hello", "start": 0.2, "end": 0.6, "beat_id": "B1"},
            ]), encoding="utf-8")
            (proj / "timeline.json").write_text(json.dumps({
                "slug": "animal_mix",
                "duration_sec": 3.0,
                "sfx_events": [
                    {"time": 0.9, "kind": "chirp", "gain": 0.45},
                    {"time": 1.8, "kind": "rustle", "gain": 0.45},
                ],
            }), encoding="utf-8")
            subprocess.run(
                [sys.executable, str(SCRIPTS_DIR / "sfx_studio.py"), str(proj), "--no-yt", "--cache-dir", str(tmp / "cache")],
                check=True,
            )
            report = json.loads((proj / "out" / "sfx_report.json").read_text(encoding="utf-8"))
            self.assertEqual(report["bgm_source"], "dsp-fallback")
            self.assertAlmostEqual(report["sfx_level"], 0.50, places=2)
            self.assertAlmostEqual(report["bgm_level"], 0.25, places=2)
            self.assertAlmostEqual(report["target_sfx_rms"] / report["voice_rms"], 0.50, places=2)
            self.assertAlmostEqual(report["actual_bgm_rms"] / report["target_sfx_rms"], 0.50, places=2)
            self.assertTrue((proj / "master_audio.wav").is_file())
            sfx_stem, _ = sfx_studio.read_wav_mono(proj / "out" / "sfx_stem.wav")
            sfx_active = sfx_studio.active_rms(sfx_stem, floor=0.005)
            self.assertAlmostEqual(sfx_active / report["voice_rms"], 0.50, delta=0.08)
            self.assertGreater(report["voice_rms"], sfx_active)
            self.assertGreater(sfx_active, report["actual_bgm_rms"])

    def test_voice_modes_settings_tts_and_chat_endpoints(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            settings_file = tmp / "settings.json"
            projects_dir = tmp / "Projects"

            # Isolate settings and clear env keys so test never reads/mutates user ~/.kinetic-studio/settings.json
            clean_env = {
                "KINETIC_STUDIO_SETTINGS": str(settings_file),
                "ELEVENLABS_API_KEY": "",
                "GEMINI_API_KEY": "",
                "GOOGLE_API_KEY": "",
            }
            with mock.patch.dict(os.environ, clean_env, clear=False):
                # 1. Script mode validation requires API key (or staged audio)
                base_payload = {
                    "template_id": "auto",
                    "ratio": "9:16",
                    "agent": "agy",
                    "video_name": "tts-demo",
                    "video_format": "mp4",
                    "output_dir": str(tmp),
                    "guidance": "Bright daylight style with crisp typography.",
                    "script": "Wait two seconds before answering your phone.",
                    "voice_mode": "script",
                    "tts_provider": "elevenlabs",
                }
                errs_missing = studio_server.validate_job_payload(base_payload, None)
                self.assertTrue(any("ElevenLabs" in e for e in errs_missing), errs_missing)

                # 2. Decode Google AI Studio raw L16 PCM into a valid WAV
                pcm_samples = np.zeros(2400, dtype=np.int16).tobytes()
                inline_wav = voice_sync.decode_aistudio_inline_audio(
                    {"mimeType": "audio/L16;codec=pcm;rate=24000", "data": base64.b64encode(pcm_samples).decode("ascii")},
                    tmp / "decoded_24k.wav",
                )
                with wave.open(str(inline_wav), "rb") as wf:
                    self.assertEqual(wf.getframerate(), 24000)
                    self.assertEqual(wf.getnchannels(), 1)
                    self.assertEqual(wf.getnframes(), 2400)

                # 3. Chat block extraction helper
                sample_reply = (
                    "Here is a punchier hook.\n\n"
                    "```script\nStop scrolling for two seconds.\n```\n\n"
                    "```guidance\nOpen in daylight studio with bold kinetic ink.\n```"
                )
                ext_script, ext_guidance = studio_server.extract_chat_blocks(sample_reply)
                self.assertEqual(ext_script, "Stop scrolling for two seconds.")
                self.assertEqual(ext_guidance, "Open in daylight studio with bold kinetic ink.")

                # 4. Live HTTP flows for /api/settings, /api/voices, /api/tts (AI Studio + ElevenLabs), /api/chat, /staging/
                httpd, port, _mgr = studio_server.start_studio_server(port=0, projects_dir=projects_dir)
                base = f"http://127.0.0.1:{port}"
                try:
                    # Save both API keys via /api/settings & verify secrets are masked in response
                    save_req = urllib.request.Request(
                        f"{base}/api/settings",
                        data=json.dumps({
                            "elevenlabs_api_key": "xi-secret-12345678",
                            "gemini_api_key": "AIza-secret-98765432",
                            "default_tts_provider": "aistudio",
                        }).encode("utf-8"),
                        headers={"Content-Type": "application/json"},
                        method="POST",
                    )
                    with urllib.request.urlopen(save_req) as r:
                        saved = json.loads(r.read().decode("utf-8"))
                        self.assertTrue(saved["elevenlabs_configured"])
                        self.assertTrue(saved["gemini_configured"])
                        self.assertNotIn("12345678", json.dumps(saved))
                        self.assertNotIn("98765432", json.dumps(saved))
                        self.assertEqual(saved["default_tts_provider"], "aistudio")

                    # Now script-mode validation passes with saved keys
                    self.assertEqual(studio_server.validate_job_payload(base_payload, None), [])
                    self.assertEqual(
                        studio_server.validate_job_payload({**base_payload, "tts_provider": "aistudio"}, None),
                        [],
                    )

                    # Updating non-key setting preserves saved API keys
                    keep_req = urllib.request.Request(
                        f"{base}/api/settings",
                        data=json.dumps({"gemini_tts_voice": "Puck"}).encode("utf-8"),
                        headers={"Content-Type": "application/json"},
                        method="POST",
                    )
                    with urllib.request.urlopen(keep_req) as r:
                        kept = json.loads(r.read().decode("utf-8"))
                        self.assertTrue(kept["elevenlabs_configured"])
                        self.assertTrue(kept["gemini_configured"])
                        self.assertEqual(kept["gemini_tts_voice"], "Puck")

                    # /api/voices for Google AI Studio
                    with urllib.request.urlopen(f"{base}/api/voices?provider=aistudio") as r:
                        v_data = json.loads(r.read().decode("utf-8"))
                        self.assertEqual(v_data["provider"], "aistudio")
                        self.assertIn("Kore", {v["id"] for v in v_data["voices"]})

                    # Mocked requests.post for AI Studio TTS, ElevenLabs TTS, and Gemini Chat
                    valid_wav_buf = io.BytesIO()
                    with wave.open(valid_wav_buf, "wb") as wf:
                        wf.setnchannels(1)
                        wf.setsampwidth(2)
                        wf.setframerate(24000)
                        wf.writeframes(np.zeros(4800, dtype=np.int16).tobytes())
                    tiny_wav_bytes = valid_wav_buf.getvalue()

                    def fake_post(url, headers=None, params=None, json=None, timeout=None):
                        resp = mock.Mock()
                        resp.status_code = 200
                        if "with-timestamps" in url:
                            # Reuse a tiny valid WAV payload decoded as base64; ffmpeg handles conversion when aligning
                            resp.json.return_value = {
                                "audio_base64": base64.b64encode(tiny_wav_bytes).decode("ascii"),
                                "normalized_alignment": {
                                    "characters": list("Hello world"),
                                    "character_start_times_seconds": [i * 0.05 for i in range(11)],
                                    "character_end_times_seconds": [(i + 1) * 0.05 for i in range(11)],
                                },
                            }
                        elif "preview-tts" in url:
                            resp.json.return_value = {
                                "candidates": [{
                                    "content": {
                                        "parts": [{
                                            "inlineData": {
                                                "mimeType": "audio/L16;codec=pcm;rate=24000",
                                                "data": base64.b64encode(pcm_samples).decode("ascii"),
                                            }
                                        }]
                                    }
                                }]
                            }
                        else:
                            resp.json.return_value = {
                                "candidates": [{"content": {"parts": [{"text": sample_reply}]}}]
                            }
                        return resp

                    with mock.patch("requests.post", side_effect=fake_post):
                        # 4a. Google AI Studio TTS generation + staging playback
                        tts_ai_req = urllib.request.Request(
                            f"{base}/api/tts",
                            data=json.dumps({
                                "text": "Hello world from AI Studio",
                                "provider": "aistudio",
                                "voice_id": "Kore",
                            }).encode("utf-8"),
                            headers={"Content-Type": "application/json"},
                            method="POST",
                        )
                        with urllib.request.urlopen(tts_ai_req) as r:
                            ai_meta = json.loads(r.read().decode("utf-8"))
                            self.assertEqual(ai_meta["provider"], "aistudio")
                            self.assertEqual(ai_meta["voice_id"], "Kore")
                            self.assertTrue(ai_meta["audio_url"].startswith("/staging/"))
                        with urllib.request.urlopen(f"{base}{ai_meta['audio_url']}") as r:
                            self.assertEqual(r.status, 200)
                            self.assertTrue(r.read().startswith(b"RIFF"))

                        # 4b. ElevenLabs TTS generation stages .alignment.json sidecar + voice_sync reuses it without Whisper
                        tts_el_req = urllib.request.Request(
                            f"{base}/api/tts",
                            data=json.dumps({
                                "text": "Hello world",
                                "provider": "elevenlabs",
                                "voice_id": "JBFqnCBsd6RMkjVDRZzb",
                            }).encode("utf-8"),
                            headers={"Content-Type": "application/json"},
                            method="POST",
                        )
                        with urllib.request.urlopen(tts_el_req) as r:
                            el_meta = json.loads(r.read().decode("utf-8"))
                            self.assertEqual(el_meta["provider"], "elevenlabs")
                            self.assertTrue(el_meta["alignment_available"])

                        # Verify sidecar alignment works end-to-end inside voice_sync.import_and_align_audio
                        proj_align = tmp / "align_proj"
                        proj_align.mkdir()
                        # Write a valid tiny WAV next to the sidecar so ffmpeg converts reliably in test
                        test_src_wav = proj_align / "source_voice.wav"
                        test_src_wav.write_bytes(tiny_wav_bytes)
                        shutil_src_align = _mgr.uploads[el_meta["upload_id"]]["alignment_path"]
                        (proj_align / "source_voice.alignment.json").write_text(
                            Path(shutil_src_align).read_text(encoding="utf-8"), encoding="utf-8"
                        )
                        _rw, aligned_words, align_cost = voice_sync.import_and_align_audio(
                            proj_align,
                            test_src_wav,
                            {"beats": [{"id": "B1", "narration": "Hello world"}]},
                        )
                        self.assertEqual([w["word"] for w in aligned_words], ["Hello", "world"])
                        self.assertEqual(align_cost["provider"], "elevenlabs")

                        # 4c. Studio Chat endpoint via Google AI Studio
                        chat_req = urllib.request.Request(
                            f"{base}/api/chat",
                            data=json.dumps({
                                "messages": [{"role": "user", "content": "Write a 5s hook"}],
                                "context": {"ratio": "9:16", "template_id": "auto"},
                            }).encode("utf-8"),
                            headers={"Content-Type": "application/json"},
                            method="POST",
                        )
                        with urllib.request.urlopen(chat_req) as r:
                            chat_res = json.loads(r.read().decode("utf-8"))
                            self.assertEqual(chat_res["backend"], "aistudio")
                            self.assertEqual(chat_res["extracted_script"], "Stop scrolling for two seconds.")
                            self.assertEqual(chat_res["extracted_guidance"], "Open in daylight studio with bold kinetic ink.")

                    # Clear key & confirm cleared
                    clr_req = urllib.request.Request(
                        f"{base}/api/settings",
                        data=json.dumps({"clear_elevenlabs_key": True}).encode("utf-8"),
                        headers={"Content-Type": "application/json"},
                        method="POST",
                    )
                    with urllib.request.urlopen(clr_req) as r:
                        cleared = json.loads(r.read().decode("utf-8"))
                        self.assertFalse(cleared["elevenlabs_configured"])
                finally:
                    httpd.shutdown()
                    httpd.server_close()

    def test_what_if_template_scaffold_split_stage_and_audit(self) -> None:
        cat = history_db.load_catalog()
        self.assertIn("what-if-scenario", cat["templates"])
        self.assertIn("paradox-crimson", cat["palettes"])
        tpl = cat["templates"]["what-if-scenario"]
        self.assertEqual(tpl["opener_style"], "editorial-motion")
        self.assertEqual(tpl["default_palette"], "paradox-crimson")
        self.assertEqual(tpl["character_look"], "pip")
        self.assertGreaterEqual(len(tpl.get("story_beats", [])), 5)

        styles_url = (ENGINE_CORE / "styles.js").resolve().as_uri()
        js = f"""
        import assert from 'node:assert/strict';
        import {{ drawSplitRealityStage }} from '{styles_url}';
        const noop = () => ({{ width: 90 }});
        const ctx = new Proxy({{}}, {{
          get: (_, p) => p === 'measureText' ? noop : (['fillStyle','strokeStyle','lineWidth','font','textAlign','textBaseline','globalAlpha'].includes(p) ? '' : noop)
        }});
        drawSplitRealityStage(ctx, 1080, 1920, 0.8, 0.75, {{ leftLabel: 'REALITY', rightLabel: 'WHAT IF' }});
        drawSplitRealityStage(ctx, 1920, 1080, 1.4, 1.0, {{ leftLabel: 'NOW', rightLabel: 'ZERO GRAVITY' }});
        console.log('SPLIT_STAGE_OK');
        """
        res = subprocess.run(["node", "--input-type=module", "-e", js], capture_output=True, text=True, check=True)
        self.assertIn("SPLIT_STAGE_OK", res.stdout)

        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            proj = tmp / "what_if_proj"
            db = tmp / "hist.db"
            subprocess.run(
                [sys.executable, str(SCRIPTS_DIR / "init_project.py"), str(proj), "--template", "what-if-scenario", "--ratio", "9:16", "--db", str(db)],
                check=True,
            )
            beats_cfg = json.loads((proj / "beats.json").read_text(encoding="utf-8"))
            self.assertEqual(beats_cfg["template_id"], "what-if-scenario")
            self.assertEqual(beats_cfg["palette_id"], "paradox-crimson")
            self.assertEqual(beats_cfg["beats"][0]["style"], "editorial-motion")
            self.assertGreaterEqual(len(beats_cfg.get("story_beats", [])), 5)
            self.assertIn("CHARACTER_LOOKS.pip", (proj / "scenes.js").read_text(encoding="utf-8"))

            # Verify plan_and_audit passes cleanly with generated draft words
            voice_sync.write_wav_mono(proj / "voice.wav", np.zeros(voice_sync.SAMPLE_RATE * 10, dtype=np.float32), voice_sync.SAMPLE_RATE)
            (proj / "words.json").write_text(json.dumps([
                {"word": f"w{i}", "start": i * 2.2 + 0.1, "end": i * 2.2 + 1.6, "beat_id": b["id"]}
                for i, b in enumerate(beats_cfg["beats"])
            ]), encoding="utf-8")
            subprocess.run([sys.executable, str(SCRIPTS_DIR / "plan_and_audit.py"), str(proj), "--db", str(db)], check=True)
            report = json.loads((proj / "out" / "audit_report.json").read_text(encoding="utf-8"))
            self.assertTrue(report["passed"], report)

            brief = studio_server.build_production_brief(
                proj, "what-if-demo", "what-if-scenario", "9:16", proj / "voice.wav", 10.0,
                "Split reality hook", "What if gravity vanished for five seconds?",
                history_db.analyze_visual_plans(db_path=db),
            )
            self.assertIn("Template Narrative Arc", brief.read_text(encoding="utf-8"))

    def test_storybook_stage_and_mira_look(self) -> None:
        self.assertIn("storybook-twilight", history_db.ALL_WORLDS)
        rig_url = (ENGINE_CORE / "rig2d.js").resolve().as_uri()
        styles_url = (ENGINE_CORE / "styles.js").resolve().as_uri()
        js = f"""
        import assert from 'node:assert/strict';
        import {{ CHARACTER_LOOKS, drawCharacter, ACTED_POSES }} from '{rig_url}';
        import {{ drawStorybookStage }} from '{styles_url}';
        assert.equal(CHARACTER_LOOKS.mira.skin, 'ink-toon');
        const noop = () => ({{ width: 80 }});
        const grad = () => ({{ addColorStop: () => {{}} }});
        const ctx = new Proxy({{}}, {{
          get: (_, p) => p === 'createLinearGradient' || p === 'createRadialGradient' ? grad : (p === 'measureText' ? noop : (['fillStyle','strokeStyle','lineWidth','font','textAlign','textBaseline','globalAlpha','lineCap','lineJoin'].includes(p) ? '' : noop))
        }});
        const stage = drawStorybookStage(ctx, 1080, 1920, 1.1, {{ chapterTag: 'Chapter I' }});
        assert.ok(stage.horizonY > 0 && stage.lanternLight);
        drawCharacter(ctx, {{ ...ACTED_POSES.idle_engaged, x: 540, y: stage.horizonY + 140, tSec: 1.1 }}, CHARACTER_LOOKS.mira);
        console.log('STORYBOOK_STAGE_OK');
        """
        res = subprocess.run(["node", "--input-type=module", "-e", js], capture_output=True, text=True, check=True)
        self.assertIn("STORYBOOK_STAGE_OK", res.stdout)

    def test_documentary_template_scaffold_stage_and_audit(self) -> None:
        cat = history_db.load_catalog()
        self.assertIn("documentary-film", cat["templates"])
        self.assertIn("cinema-archive", cat["palettes"])
        self.assertIn("cinema-archive", history_db.ALL_WORLDS)
        tpl = cat["templates"]["documentary-film"]
        self.assertEqual(tpl["opener_style"], "collage-25d")
        self.assertEqual(tpl["stage_world"], "cinema-archive")
        self.assertEqual(tpl["default_palette"], "cinema-archive")
        self.assertEqual(tpl["character_look"], "aria")
        self.assertGreaterEqual(len(tpl.get("story_beats", [])), 5)

        styles_url = (ENGINE_CORE / "styles.js").resolve().as_uri()
        rig_url = (ENGINE_CORE / "rig2d.js").resolve().as_uri()
        js = f"""
        import assert from 'node:assert/strict';
        import {{ drawDocumentaryStage, drawDocumentaryLowerThird }} from '{styles_url}';
        import {{ CHARACTER_LOOKS, drawCharacter, ACTED_POSES }} from '{rig_url}';
        const noop = () => ({{ width: 90 }});
        const grad = () => ({{ addColorStop: () => {{}} }});
        const ctx = new Proxy({{}}, {{
          get: (_, p) => p === 'createLinearGradient' || p === 'createRadialGradient' ? grad : (p === 'measureText' ? noop : (['fillStyle','strokeStyle','lineWidth','font','textAlign','textBaseline','globalAlpha','lineCap','lineJoin'].includes(p) ? '' : noop))
        }});
        const s9 = drawDocumentaryStage(ctx, 1080, 1920, 0.9, {{ dateTag: 'NOV 1969 · ARCHIVE' }});
        assert.ok(s9.horizonY > 0 && s9.projectorLight);
        drawCharacter(ctx, {{ ...ACTED_POSES.idle_engaged, x: 540, y: s9.horizonY + 140, tSec: 0.9 }}, CHARACTER_LOOKS.aria);
        drawDocumentaryLowerThird(ctx, 1080, 1920, 'PROJECT APOLLO', 'Archival Telemetry Log', 0.85);
        const s16 = drawDocumentaryStage(ctx, 1920, 1080, 1.6, {{ dateTag: 'CASE FILE 04' }});
        assert.ok(s16.horizonY > 0 && s16.projectorLight);
        drawDocumentaryLowerThird(ctx, 1920, 1080, 'DECLASSIFIED 1974', 'Maritime Signal Record', 1.0);
        console.log('DOCUMENTARY_STAGE_OK');
        """
        res = subprocess.run(["node", "--input-type=module", "-e", js], capture_output=True, text=True, check=True)
        self.assertIn("DOCUMENTARY_STAGE_OK", res.stdout)

        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            proj = tmp / "doc_proj"
            db = tmp / "hist.db"
            subprocess.run(
                [sys.executable, str(SCRIPTS_DIR / "init_project.py"), str(proj), "--template", "documentary-film", "--ratio", "16:9", "--db", str(db)],
                check=True,
            )
            beats_cfg = json.loads((proj / "beats.json").read_text(encoding="utf-8"))
            self.assertEqual(beats_cfg["template_id"], "documentary-film")
            self.assertEqual(beats_cfg["palette_id"], "cinema-archive")
            self.assertEqual(beats_cfg["stage_world"], "cinema-archive")
            self.assertEqual(beats_cfg["beats"][0]["style"], "collage-25d")
            self.assertGreaterEqual(len(beats_cfg.get("story_beats", [])), 5)
            scenes_txt = (proj / "scenes.js").read_text(encoding="utf-8")
            self.assertIn("CHARACTER_LOOKS.aria", scenes_txt)
            self.assertIn("drawDocumentaryStage", scenes_txt)
            self.assertIn("cinema-archive", scenes_txt)

            voice_sync.write_wav_mono(proj / "voice.wav", np.zeros(voice_sync.SAMPLE_RATE * 10, dtype=np.float32), voice_sync.SAMPLE_RATE)
            (proj / "words.json").write_text(json.dumps([
                {"word": f"w{i}", "start": i * 2.2 + 0.1, "end": i * 2.2 + 1.6, "beat_id": b["id"]}
                for i, b in enumerate(beats_cfg["beats"])
            ]), encoding="utf-8")
            subprocess.run([sys.executable, str(SCRIPTS_DIR / "plan_and_audit.py"), str(proj), "--db", str(db)], check=True)
            report = json.loads((proj / "out" / "audit_report.json").read_text(encoding="utf-8"))
            self.assertTrue(report["passed"], report)

            brief = studio_server.build_production_brief(
                proj, "apollo-doc", "documentary-film", "16:9", proj / "voice.wav", 10.0,
                "Archival documentary tone with slow Ken Burns push-ins",
                "In November 1969 an anomalous radio signal crossed the Pacific.",
                history_db.analyze_visual_plans(db_path=db),
            )
            brief_txt = brief.read_text(encoding="utf-8")
            self.assertIn("Template Narrative Arc", brief_txt)
            self.assertIn("Cold-open archival hook", brief_txt)


if __name__ == "__main__":
    unittest.main()
