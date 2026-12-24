#!/usr/bin/env python3
"""
Dedicated Script-to-Visuals Comprehension Engine (100% local, zero paid video/image APIs).

Parses narration scripts into rhythm-locked visual beats, classifies cognitive/rhetorical
intent (contrast, metric proof, causal chain, archival timeline, 3D scale, human acting),
extracts 1-4 word headlines + emphasis words + prop cues, recommends the best-fit template,
and scores visual comprehension & cognitive load before rendering.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
from pathlib import Path
from typing import Any

SCRIPTS_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS_DIR))
import history_db  # noqa: E402
import map_tools  # noqa: E402

STOPWORDS = {
    "the", "a", "an", "and", "or", "but", "if", "then", "that", "this", "these", "those",
    "is", "are", "was", "were", "be", "been", "being", "to", "of", "in", "on", "at", "for",
    "from", "by", "with", "into", "about", "as", "it", "its", "they", "them", "their", "we",
    "our", "you", "your", "he", "she", "his", "her", "just", "very", "really", "actually",
    "when", "while", "what", "why", "how", "so", "not", "no", "yes", "can", "could", "would",
}

PROP_KEYWORDS: list[tuple[tuple[str, ...], str]] = [
    (("phone", "screen", "scroll", "notification", "app", "ping", "message"), "phone"),
    (("time", "minute", "minutes", "hour", "hours", "second", "seconds", "clock", "wait"), "stopwatch.svg"),
    (("rocket", "launch", "growth", "skyrocket", "startup", "scale", "boost"), "rocket.svg"),
    (("idea", "insight", "aha", "bulb", "think", "spark", "realize"), "lightbulb.svg"),
    (("laptop", "code", "software", "terminal", "browser", "computer", "saas"), "laptop.svg"),
    (("coffee", "morning", "cup", "mug", "focus", "tired"), "coffee-mug.svg"),
    (("hourglass", "deadline", "age", "decay", "drain"), "hourglass.svg"),
    (("say", "said", "talk", "ask", "question", "dialogue"), "speech-bubble.svg"),
]

TEMPLATE_DOMAIN_SIGNALS: dict[str, tuple[str, ...]] = {
    "documentary-map": ("map", "globe", "border", "borders", "route", "strait", "canal", "chokepoint", "territory", "geopolitics", "maritime", "shipping", "corridor", "suez", "hormuz", "taiwan", "ukraine", "europe", "asia", "africa", "mediterranean", "pacific", "atlantic"),
    "documentary-film": ("19", "18", "20", "history", "century", "expedition", "archive", "mystery", "war", "discovered", "signal", "radio", "documentary"),
    "investigative-essay": ("evidence", "hidden", "secret", "conspiracy", "investigate", "clue", "proof", "follow", "money", "truth", "exposed", "scandal"),
    "product-launch": ("app", "tool", "workflow", "launch", "feature", "dashboard", "faster", "clicks", "ui", "saas", "team", "ship", "automate", "api"),
    "science-sim": ("physics", "gravity", "quantum", "atom", "energy", "orbit", "math", "equation", "planet", "cell", "biology", "neuron", "light", "force"),
    "myth-vs-fact": ("myth", "lie", "wrong", "truth", "fact", "actually", "stop", "believe", "instead", "misconception", "everyone thinks", "debunk"),
    "what-if-scenario": ("what if", "imagine", "suppose", "disappeared", "suddenly", "stopped", "overnight", "without"),
    "founder-case-study": ("founder", "company", "billion", "million", "startup", "bankrupt", "pivot", "ceo", "market", "business", "brand", "revenue"),
    "blueprint-breakdown": ("how", "mechanism", "works", "step", "pipeline", "engine", "system", "diagram", "circuit", "inside", "architecture", "algorithm"),
    "animal-story": ("fox", "cat", "dog", "bird", "crow", "wolf", "animal", "forest", "nature", "wildlife", "ocean", "bee"),
    "stick-figure-acting": ("habit", "procrastinate", "two-minute", "rule", "routine", "stick", "funny", "brain", "lazy", "morning"),
    "kinetic-3d-hook": ("massive", "tower", "3d", "scale", "huge", "collapse", "skyscraper", "stack", "depth"),
    "editorial-explainer": ("economy", "study", "percent", "data", "chart", "trend", "report", "research"),
    "character-story": ("you", "your", "midnight", "phone", "sleep", "cringe", "embarrassing", "memory", "feel"),
    "toolkit-breakdown": ("tool", "tools", "free", "chatbot", "canva", "meta", "google", "suite", "backup", "limit", "quota", "workflow", "টুল", "ফ্রি", "বিজনেস", "ব্যাকআপ", "লিমিট"),
    "algorithm-decoder": ("algorithm", "reach", "views", "retention", "watch time", "comments", "shares", "reel", "reels", "instagram", "facebook", "viral", "অ্যালগরিদম", "রিচ", "ভিউ", "কমেন্ট", "শেয়ার"),
    "chalkboard-lecture": ("lesson", "lecture", "formula", "proof", "derive", "theorem", "chalk", "mental model", "economics", "intuition", "সূত্র", "নিয়ম", "ব্যাখ্যা"),
    "ui-cursor-walkthrough": ("click", "cursor", "interface", "tutorial", "walkthrough", "button", "tab", "shortcut", "screen", "setting", "dashboard", "অ্যাপ", "ফিচার"),
    "timeline-chronicle": ("decade", "timeline", "era", "founded", "evolution", "chronicle", "milestone", "century", "origin", "ইতিহাস", "যুগ", "ধারাবাহিক"),
    "debate-duel": ("debate", "versus", "vs", "argument", "pro", "con", "side", "verdict", "opinion", "controversial", "পার্থক্য", "তুলনা", "বনাম"),
}


def _extract_tokens(text: str) -> list[str]:
    """Extract Unicode-aware word/metric tokens (supports Latin, Bengali, Devanagari, Arabic, CJK)."""
    tokens: list[str] = []
    buf: list[str] = []
    for ch in text:
        cat = unicodedata.category(ch)[0]
        if cat in ("L", "N", "M") or ch in "%$'-":
            buf.append(ch)
        else:
            if buf:
                tok = "".join(buf).strip("'-")
                if tok:
                    tokens.append(tok)
                buf = []
    if buf:
        tok = "".join(buf).strip("'-")
        if tok:
            tokens.append(tok)
    return tokens


def _display_token(tok: str) -> str:
    return tok.upper() if tok.isascii() else tok

_METRIC_RE = re.compile(
    r"(\$?\d+(?:[.,]\d+)?\s*(?:%|percent|x|k|m|b|million|billion|thousand|min|mins|minutes|hr|hrs|hours|sec|secs|seconds|days|years)?)",
    re.IGNORECASE,
)
_YEAR_RE = re.compile(r"\b(1[6-9]\d{2}|20[0-2]\d)\b")


def segment_script_into_beats(script: str, hook_max_words: int = 9, target_words: int = 13) -> list[str]:
    """Segment narration into retention-paced visual beats (short hook <=9w, body clauses ~6-15w)."""
    clean = re.sub(r"\s+", " ", (script or "").strip())
    if not clean:
        return []

    # First split by sentence boundaries (Latin .!? plus Bengali/Devanagari ।॥ and CJK 。)
    raw_sentences = [s.strip() for s in re.split(r"(?<=[.!?।॥。])\s+", clean) if s.strip()]
    clauses: list[str] = []
    for sent in raw_sentences:
        words = sent.split()
        limit = hook_max_words if not clauses else target_words
        if len(words) <= limit:
            clauses.append(sent)
            continue
        # Split long sentence along natural rhetorical pauses (, ; : —)
        parts = [p.strip() for p in re.split(r"(?<=[,;:\u2014-])\s+|\s+(?=(?:but|because|so|while|instead|then|until|unless)\b)", sent, flags=re.IGNORECASE) if p.strip()]
        buf: list[str] = []
        for part in parts:
            pw = part.split()
            if buf and len(" ".join(buf).split()) + len(pw) > limit:
                clauses.append(" ".join(buf))
                buf = [part]
            else:
                buf.append(part)
        if buf:
            clauses.append(" ".join(buf))

    # Merge tiny trailing fragments (<4 words) when there are >=2 beats
    merged: list[str] = []
    for cl in clauses:
        if merged and len(cl.split()) < 4 and len(merged[-1].split()) + len(cl.split()) <= target_words + 3:
            merged[-1] = f"{merged[-1]} {cl}"
        else:
            merged.append(cl)

    # Guarantee opening hook is snappy if user pasted one long run-on sentence
    if merged and len(merged[0].split()) > 12:
        w = merged[0].split()
        merged = [" ".join(w[:hook_max_words]), " ".join(w[hook_max_words:])] + merged[1:]

    return merged


def _extract_headline_and_emphasis(text: str, metric: str | None, date_tag: str | None) -> tuple[str, str]:
    """Extract a crisp 1-4 word headline and a single emphasis word for instant screen legibility."""
    tokens = _extract_tokens(text)
    content = [t for t in tokens if t.lower().strip("'-") not in STOPWORDS and len(t) > 1]
    if not content:
        content = tokens[:3] or ["KEY", "POINT"]

    emphasis = ""
    if metric:
        emphasis = _display_token(metric.split()[0])
    elif date_tag:
        emphasis = _display_token(date_tag)
    else:
        # Prefer longest/most concrete word
        emphasis = _display_token(max(content, key=lambda w: (any(c.isdigit() for c in w), len(w))))

    if len(content) <= 4:
        headline_words = content
    else:
        idx = next((i for i, t in enumerate(content) if _display_token(t) == emphasis), len(content) // 2)
        start = max(0, min(len(content) - 3, idx - 1))
        headline_words = content[start : start + 3]

    headline = " ".join(_display_token(w) for w in headline_words[:4])
    if emphasis and emphasis not in headline:
        headline = f"{headline.split()[0]} {emphasis}".strip()
    return headline[:36], emphasis[:24]


def _extract_flow_steps(text: str) -> list[str]:
    """Derive 2-3 concise pipeline nodes from causal/procedural narration (Unicode-safe)."""
    parts = [p.strip() for p in re.split(r"\b(?:because|so|therefore|then|leads to|causes|turns into|first|finally)\b|[,;\u2014।]", text, flags=re.IGNORECASE) if p.strip()]
    nodes: list[str] = []
    for p in parts:
        words = [_display_token(w) for w in _extract_tokens(p) if w.lower() not in STOPWORDS]
        if words:
            nodes.append(" ".join(words[:3]))
    if len(nodes) < 2:
        all_w = [_display_token(w) for w in _extract_tokens(text) if w.lower() not in STOPWORDS]
        if len(all_w) >= 4:
            mid = len(all_w) // 2
            nodes = [" ".join(all_w[:2]), " ".join(all_w[mid : mid + 2]), " ".join(all_w[-2:])]
        else:
            nodes = ["INPUT CUE", "MECHANISM", "OUTCOME"]
    return nodes[:3]


def _extract_split_labels(text: str) -> tuple[str, str]:
    low = text.lower()
    if "myth" in low or "wrong" in low or "lie" in low or "ভুল" in low:
        return ("MYTH", "VERIFIED FACT")
    if "before" in low or "after" in low or "আগে" in low:
        return ("BEFORE", "AFTER")
    if "what if" in low or "imagine" in low:
        return ("REALITY", "WHAT IF")
    parts = [p.strip() for p in re.split(r"\b(?:vs\.?|instead of|rather than|while|but|unlike)\b|বনাম|কিন্তু", text, maxsplit=1, flags=re.IGNORECASE) if p.strip()]
    if len(parts) == 2:
        l_w = [_display_token(w) for w in _extract_tokens(parts[0]) if w.lower() not in STOPWORDS][:2]
        r_w = [_display_token(w) for w in _extract_tokens(parts[1]) if w.lower() not in STOPWORDS][:2]
        return (" ".join(l_w) or "OLD WAY", " ".join(r_w) or "NEW WAY")
    return ("ASSUMPTION", "REALITY")


def _detect_props(text: str) -> list[str]:
    low = text.lower()
    found: list[str] = []
    for kws, prop in PROP_KEYWORDS:
        if any(re.search(rf"\b{re.escape(k)}\b", low) for k in kws):
            if prop not in found:
                found.append(prop)
    return found[:3]


def classify_beat_semantics(
    text: str,
    beat_index: int,
    total_beats: int,
    prev_style: str | None = None,
    template_cfg: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Classify cognitive intent, visual layout, style, camera energy, and props for one beat."""
    low = text.lower()
    tpl = template_cfg or {}

    year_m = _YEAR_RE.search(text)
    date_tag = year_m.group(1) if year_m else None

    metric: str | None = None
    for m in _METRIC_RE.finditer(text):
        cand = m.group(1).strip()
        if cand and (not date_tag or cand != date_tag):
            metric = cand.upper()
            break

    has_contrast = bool(re.search(r"\b(vs|versus|instead|unlike|whereas|myth|reality|before|after|actually|wrong|but)\b", low))
    has_causal = bool(re.search(r"\b(because|therefore|causes|step|first|then|finally|how|works|chain|loop|pipeline|leads to|turns into)\b", low))
    has_timeline = bool(date_tag or re.search(r"\b(ago|century|decade|era|history|archive|discovered|ancient)\b", low))
    has_scale = bool(re.search(r"\b(world|planet|city|network|stack|layer|layers|system|inside|architecture|orbit|3d|universe|massive)\b", low))
    has_human = bool(re.search(r"\b(you|your|we|brain|feel|panics|scroll|phone|person|people|fox|cat|crow|eyes|hands)\b", low))
    map_cues = map_tools.extract_map_cues(text)
    has_geo_kw = bool(re.search(r"\b(map|globe|border|borders|route|routes|strait|canal|chokepoint|geopolitics|maritime|shipping|corridor|peninsula|territory)\b", low))
    has_geo = bool(map_cues["points"] or map_cues["highlightCountries"] or map_cues["continents"] or has_geo_kw)

    if has_geo and not (has_contrast and beat_index > 0):
        intent = "geo_map_theater"
        layout = "map_theater"
        preferred_style = "documentary-map"
    elif has_contrast:
        intent = "contrast_comparison"
        layout = "split_comparison"
        preferred_style = "editorial-motion"
    elif has_timeline:
        intent = "timeline_history"
        layout = "archival_card"
        preferred_style = "collage-25d"
    elif metric:
        intent = "metric_proof"
        layout = "metric_spotlight"
        preferred_style = "editorial-motion"
    elif has_causal:
        intent = "mechanism_causal"
        layout = "causal_flow"
        preferred_style = "sketch-notebook"
    elif has_scale:
        intent = "scale_system"
        layout = "spatial_layers"
        preferred_style = "spatial-3d"
    elif has_human or beat_index == 0:
        intent = "human_reaction"
        layout = "character_action"
        preferred_style = "character-acting"
    else:
        intent = "narrative_step"
        layout = "causal_flow"
        arc = tpl.get("style_arc") or ["character-acting", "editorial-motion", "sketch-notebook", "collage-25d", "spatial-3d", "documentary-map"]
        preferred_style = arc[beat_index % len(arc)]

    # Enforce template opener when beat 0 has no stronger overriding contrast/metric
    if beat_index == 0 and tpl.get("opener_style") and not has_contrast and not metric:
        preferred_style = tpl["opener_style"]

    # Enforce anti-robotic adjacent style rotation
    arc_pool = list(dict.fromkeys((tpl.get("style_arc") or []) + ["editorial-motion", "sketch-notebook", "collage-25d", "character-acting", "spatial-3d", "documentary-map"]))
    style = preferred_style
    if prev_style and style == prev_style:
        style = next((s for s in arc_pool if s != prev_style), "editorial-motion")

    headline, emphasis = _extract_headline_and_emphasis(text, metric, date_tag)
    props = _detect_props(text)
    flow_steps = _extract_flow_steps(text) if layout == "causal_flow" or style == "sketch-notebook" else []
    split_left, split_right = _extract_split_labels(text) if layout == "split_comparison" else ("", "")

    if beat_index == 0:
        energy_role = "hook"
        cam_move = "rack_push" if style != "collage-25d" else "push_in"
        shot_size = "close_up" if style == "character-acting" else "medium"
    elif beat_index == total_beats - 2 and total_beats >= 4:
        # Motion-doctrine stillness-before-climax contrast
        energy_role = "pre_climax_hold"
        cam_move = "pull_out"
        shot_size = "wide"
    elif beat_index == total_beats - 1:
        energy_role = "climax_resolution"
        cam_move = "push_in"
        shot_size = "medium"
    elif intent == "scale_system":
        energy_role = "escalation"
        cam_move = "orbit_arc"
        shot_size = "wide"
    else:
        energy_role = "development"
        cam_move = ["pan_right", "push_in", "pan_left", "crane_up"][beat_index % 4]
        shot_size = ["medium", "macro_insert", "wide", "close_up"][beat_index % 4]

    map_spec = map_tools.resolve_geo_spec(text, beat_index=beat_index) if style == "documentary-map" else None

    if layout == "map_theater" or style == "documentary-map":
        places_str = ", ".join(p["name"] for p in (map_spec or {}).get("points", [])[:2]) or ", ".join((map_spec or {}).get("highlightCountries", [])[:2]) or "global theater"
        metaphor = f"Cinematic documentary map fly-to ({places_str}) with extruded relief terrain, coastal bathymetry, and animated route arc."
    elif layout == "split_comparison":
        metaphor = f"Split-screen comparison ({split_left} vs {split_right}) highlighting '{emphasis}' to make the contrast instantly visible."
    elif layout == "metric_spotlight":
        metaphor = f"Animated KPI spotlight & curve showing '{metric}' ({headline}) locking viewer eyes on the exact number."
    elif layout == "archival_card":
        metaphor = f"Pinned 2.5D archival evidence card ({date_tag or headline}) with slow parallax depth push."
    elif layout == "causal_flow":
        metaphor = f"Hand-drawn causal flow diagram ({' -> '.join(flow_steps)}) assembling step-by-step on cue."
    elif layout == "spatial_layers":
        metaphor = f"Exploded 3D spatial layer stack revealing '{headline}' architecture in depth."
    else:
        prop_note = f" interacting with {props[0]}" if props else ""
        metaphor = f"Grounded 2-bone IK character acting{prop_note} reacting on '{emphasis}'."

    sfx_kind = "thud" if energy_role == "hook" else ("pencil" if style == "sketch-notebook" else ("whoosh" if style == "documentary-map" else ("pop" if metric else "whoosh")))

    return {
        "intent": intent,
        "visual_layout": layout,
        "style": style,
        "energy_role": energy_role,
        "shot_size": shot_size,
        "camera_move": cam_move,
        "headline_text": headline,
        "emphasis_word": emphasis,
        "extracted_metric": metric,
        "date_tag": date_tag,
        "flow_steps": flow_steps,
        "split_left": split_left,
        "split_right": split_right,
        "props": props,
        "map_spec": map_spec,
        "comprehension_goal": f"Clarify '{headline}' ({intent.replace('_', ' ')}) visually so the narration is understood without reading paragraphs.",
        "visual_metaphor": metaphor,
        "sfx_cue_word": emphasis.lower(),
        "sfx_kind": sfx_kind,
    }


def recommend_template_for_script(
    script: str,
    guidance: str = "",
    catalog: dict[str, Any] | None = None,
    variety_analysis: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Smartly match script + creative guidance to the best-fit template (avoiding stale repeats)."""
    cat = catalog or history_db.load_catalog()
    templates = cat.get("templates", {})
    combined = f"{script} {guidance}".lower()
    avoid_tpls = set((variety_analysis or {}).get("avoid_from_recent", {}).get("templates", []))

    scored: list[tuple[int, str, list[str]]] = []
    for tid, tcfg in templates.items():
        kws = TEMPLATE_DOMAIN_SIGNALS.get(tid, ())
        hits = [kw for kw in kws if kw in combined]
        score = len(hits) * 14
        if tid in avoid_tpls:
            score -= 10
        scored.append((score, tid, hits))

    scored.sort(key=lambda x: (-x[0], x[1]))
    top_score, top_id, top_hits = scored[0]
    if top_score <= 0:
        fallback_id = ((variety_analysis or {}).get("replan_blueprint") or {}).get("template_id") or "editorial-explainer"
        top_id = fallback_id if fallback_id in templates else top_id
        reason = "Fresh variety rotation (general narrative script)."
    else:
        reason = f"Matched script signals ({', '.join(top_hits[:4])})."

    return {
        "recommended_template": top_id,
        "template_name": templates.get(top_id, {}).get("name", top_id),
        "reason": reason,
        "top_matches": [
            {"id": tid, "name": templates.get(tid, {}).get("name", tid), "score": sc, "hits": h[:4]}
            for sc, tid, h in scored[:3]
        ],
    }


def analyze_script(
    script: str,
    guidance: str = "",
    template_id: str = "auto",
    audio_duration_sec: float | None = None,
    catalog: dict[str, Any] | None = None,
    variety_analysis: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Run full Script-to-Visual Comprehension Engine analysis and emit a ready-to-use beat plan."""
    cat = catalog or history_db.load_catalog()
    rec = recommend_template_for_script(script, guidance=guidance, catalog=cat, variety_analysis=variety_analysis)
    resolved_tpl_id = rec["recommended_template"] if template_id in ("", "auto", None) else template_id
    tpl_cfg = cat.get("templates", {}).get(resolved_tpl_id, {})

    segments = segment_script_into_beats(script)
    total_words = sum(len(s.split()) for s in segments)
    eff_dur = float(audio_duration_sec) if (audio_duration_sec and audio_duration_sec > 0) else max(8.0, (max(12, total_words) / 145.0) * 60.0)
    wps = round(total_words / max(1.0, eff_dur), 2)

    beats: list[dict[str, Any]] = []
    prev_style: str | None = None
    trans_sig = tpl_cfg.get("transition_signature") or ["cut_the_curve", "whip_pan", "paper_tear", "shutter_split", "zoom_through"]

    cur_t = 0.0
    for idx, seg in enumerate(segments):
        seg_words = max(1, len(seg.split()))
        seg_dur = round(eff_dur * (seg_words / max(1, total_words)), 2)
        sem = classify_beat_semantics(seg, idx, len(segments), prev_style=prev_style, template_cfg=tpl_cfg)
        prev_style = sem["style"]

        sub_events = [{"at_sec": 0.15, "desc": f"Enter {sem['visual_layout']}: {sem['headline_text']}"}]
        if seg_dur > 1.8:
            sub_events.append({"at_sec": round(min(1.8, seg_dur * 0.52), 2), "desc": f"Spotlight '{sem['emphasis_word']}'"})
        if seg_dur > 3.6:
            sub_events.append({"at_sec": round(seg_dur * 0.80, 2), "desc": "Settle + vector exit prep"})

        beat_obj: dict[str, Any] = {
            "id": f"B{idx + 1}",
            "narration": seg,
            "est_start_sec": round(cur_t, 2),
            "est_end_sec": round(cur_t + seg_dur, 2),
            "style": sem["style"],
            "intent": sem["intent"],
            "visual_layout": sem["visual_layout"],
            "energy_role": sem["energy_role"],
            "shot_size": sem["shot_size"],
            "camera": {"move": sem["camera_move"], "zoom_start": 1.0, "zoom_end": 1.10},
            "transition": {"kind": "cut"} if idx == 0 else {"kind": trans_sig[(idx - 1) % len(trans_sig)], "duration_frames": 9},
            "headline_text": sem["headline_text"],
            "emphasis_word": sem["emphasis_word"],
            "comprehension_goal": sem["comprehension_goal"],
            "visual_metaphor": sem["visual_metaphor"],
            "sub_events": sub_events,
            "sfx_cues": [{"at_word": sem["sfx_cue_word"], "kind": sem["sfx_kind"], "gain": 0.45}],
        }
        if sem["extracted_metric"]:
            beat_obj["extracted_metric"] = sem["extracted_metric"]
        if sem["date_tag"]:
            beat_obj["date_tag"] = sem["date_tag"]
        if sem["flow_steps"]:
            beat_obj["flow_steps"] = sem["flow_steps"]
        if sem["split_left"]:
            beat_obj["split_left"] = sem["split_left"]
            beat_obj["split_right"] = sem["split_right"]
        if sem["props"]:
            beat_obj["props"] = sem["props"]
        if sem.get("map_spec"):
            beat_obj["map"] = sem["map_spec"]
        if tpl_cfg.get("stage_world") and sem["style"] == "character-acting":
            beat_obj["stage_world"] = tpl_cfg["stage_world"]

        beats.append(beat_obj)
        cur_t += seg_dur

    # Compute comprehension & clarity score
    distinct_styles = len({b["style"] for b in beats})
    distinct_layouts = len({b["visual_layout"] for b in beats})
    score = 70
    notes: list[str] = []
    if beats and len(beats[0]["narration"].split()) <= 10:
        score += 10
    else:
        notes.append("Consider tightening the opening hook sentence under 10 words for faster retention.")
    if distinct_styles >= 3 or len(beats) < 3:
        score += 10
    else:
        notes.append("Add more contrast or mechanism phrases to diversify visual modes.")
    if distinct_layouts >= 2:
        score += 10
    if wps > 3.1:
        score -= 8
        notes.append(f"Fast speech pace ({wps} words/s); keep on-screen headlines <=3 words so viewers don't read-clash.")
    score = max(0, min(100, score))

    return {
        "resolved_template": resolved_tpl_id,
        "recommended_template": rec["recommended_template"],
        "template_name": rec["template_name"],
        "template_reason": rec["reason"],
        "top_template_matches": rec["top_matches"],
        "word_count": total_words,
        "estimated_duration_sec": round(eff_dur, 1),
        "words_per_sec": wps,
        "distinct_styles": distinct_styles,
        "distinct_layouts": distinct_layouts,
        "comprehension_score": score,
        "clarity_notes": notes,
        "beats": beats,
    }


def score_plan_comprehension(beats_or_timeline: dict[str, Any]) -> dict[str, Any]:
    """Score any beats.json / timeline.json for viewer comprehension & cognitive clarity."""
    beats = beats_or_timeline.get("beats", [])
    if not beats:
        return {"comprehension_score": 0, "issues": ["No beats found."]}

    issues: list[str] = []
    score = 100
    for b in beats:
        bid = b.get("id", "?")
        headline = str(b.get("headline_text") or "").strip()
        if headline and len(headline.split()) > 6:
            score -= 8
            issues.append(f"{bid}: headline_text '{headline}' has >6 words (risks slide-wall overload).")
        nar = str(b.get("narration") or "").strip()
        if not nar:
            score -= 5
        if not str(b.get("comprehension_goal") or "").strip():
            score -= 10
            issues.append(f"{bid}: missing comprehension_goal.")
        if not str(b.get("visual_metaphor") or "").strip():
            score -= 10
            issues.append(f"{bid}: missing visual_metaphor.")

    return {"comprehension_score": max(0, score), "issues": issues}


def main() -> None:
    parser = argparse.ArgumentParser(description="Analyze a narration script into visual comprehension beats.")
    parser.add_argument("script_text", help="Narration script text (or path to .txt file if --file is set)")
    parser.add_argument("--file", action="store_true", help="Treat script_text as a path to a UTF-8 file")
    parser.add_argument("--guidance", default="", help="Optional creative guidance text")
    parser.add_argument("--template", default="auto", help="Template ID or 'auto'")
    args = parser.parse_args()

    txt = Path(args.script_text).read_text(encoding="utf-8") if args.file else args.script_text
    result = analyze_script(txt, guidance=args.guidance, template_id=args.template)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
