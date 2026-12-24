#!/usr/bin/env python3
"""
Documentary Cartography & Gazetteer Helper (`map_tools.py`, stdlib only).
Builds compact Natural Earth world/region JSON packs and resolves narration cues
(countries, cities, chokepoints, routes, camera fly-to keyframes) into `beat.map` specs.
"""

from __future__ import annotations

import argparse
import gzip
import json
import math
import re
import sys
from pathlib import Path
from typing import Any

SCRIPTS_DIR = Path(__file__).resolve().parent
SKILL_ROOT = SCRIPTS_DIR.parent
REPO_ROOT = SKILL_ROOT.parent.parent

WORLD_PACK_PATH = SKILL_ROOT / "assets" / "maps" / "world_110m.json"
FALLBACK_NE_GZ = REPO_ROOT / "skills" / "brief2mp4" / "data" / "ne_110m_countries.json.gz"

ALIASES: dict[str, str] = {
    "usa": "United States of America",
    "u.s.": "United States of America",
    "u.s.a.": "United States of America",
    "united states": "United States of America",
    "america": "United States of America",
    "uk": "United Kingdom",
    "u.k.": "United Kingdom",
    "britain": "United Kingdom",
    "great britain": "United Kingdom",
    "england": "United Kingdom",
    "uae": "United Arab Emirates",
    "turkiye": "Turkey",
    "drc": "Democratic Republic of the Congo",
    "south korea": "South Korea",
    "north korea": "North Korea",
    "czech republic": "Czechia",
    "burma": "Myanmar",
    "holland": "Netherlands",
}

# Major documentary cities, straits, canals & strategic theaters: name -> (lat, lon, tag, country_hint)
GAZETTEER: dict[str, tuple[float, float, str, str | None]] = {
    "New York": (40.71, -74.01, "PORT / HUB", "United States of America"),
    "Washington": (38.91, -77.04, "CAPITAL", "United States of America"),
    "Los Angeles": (34.05, -118.24, "PACIFIC PORT", "United States of America"),
    "San Francisco": (37.77, -122.42, "BAY", "United States of America"),
    "Silicon Valley": (37.39, -122.08, "TECH CORRIDOR", "United States of America"),
    "Chicago": (41.88, -87.63, "RAIL HUB", "United States of America"),
    "Miami": (25.76, -80.19, "ATLANTIC GATE", "United States of America"),
    "Houston": (29.76, -95.37, "ENERGY HUB", "United States of America"),
    "Hawaii": (21.31, -157.86, "PACIFIC", "United States of America"),
    "Alaska": (64.20, -149.49, "ARCTIC", "United States of America"),
    "London": (51.51, -0.13, "CAPITAL", "United Kingdom"),
    "Paris": (48.86, 2.35, "CAPITAL", "France"),
    "Berlin": (52.52, 13.40, "CAPITAL", "Germany"),
    "Rome": (41.90, 12.50, "CAPITAL", "Italy"),
    "Madrid": (40.42, -3.70, "CAPITAL", "Spain"),
    "Lisbon": (38.72, -9.14, "ATLANTIC PORT", "Portugal"),
    "Amsterdam": (52.37, 4.90, "PORT", "Netherlands"),
    "Brussels": (50.85, 4.35, "EU HUB", "Belgium"),
    "Warsaw": (52.23, 21.01, "CAPITAL", "Poland"),
    "Kyiv": (50.45, 30.52, "CAPITAL", "Ukraine"),
    "Moscow": (55.76, 37.62, "CAPITAL", "Russia"),
    "Crimea": (44.95, 34.10, "PENINSULA", "Ukraine"),
    "Istanbul": (41.01, 28.98, "BOSPORUS", "Turkey"),
    "Ankara": (39.93, 32.86, "CAPITAL", "Turkey"),
    "Athens": (37.98, 23.73, "AEGEAN", "Greece"),
    "Cairo": (30.04, 31.24, "CAPITAL", "Egypt"),
    "Alexandria": (31.20, 29.92, "MEDITERRANEAN", "Egypt"),
    "Suez Canal": (30.58, 32.27, "CHOKEPOINT", "Egypt"),
    "Strait of Hormuz": (26.57, 56.25, "CHOKEPOINT", "Iran"),
    "Hormuz": (26.57, 56.25, "CHOKEPOINT", "Iran"),
    "Red Sea": (20.28, 38.51, "MARITIME LANE", None),
    "Bab el-Mandeb": (12.58, 43.33, "CHOKEPOINT", "Yemen"),
    "Persian Gulf": (26.90, 51.50, "ENERGY CORRIDOR", None),
    "Tehran": (35.69, 51.39, "CAPITAL", "Iran"),
    "Riyadh": (24.71, 46.68, "CAPITAL", "Saudi Arabia"),
    "Dubai": (25.20, 55.27, "TRANSIT HUB", "United Arab Emirates"),
    "Baghdad": (33.31, 44.37, "CAPITAL", "Iraq"),
    "Jerusalem": (31.77, 35.21, "THEATER", "Israel"),
    "Gaza": (31.50, 34.47, "COASTAL STRIP", "Israel"),
    "Beirut": (33.89, 35.50, "LEVANT", "Lebanon"),
    "Beijing": (39.90, 116.40, "CAPITAL", "China"),
    "Shanghai": (31.23, 121.47, "MEGA PORT", "China"),
    "Hong Kong": (22.32, 114.17, "HARBOR", "China"),
    "Taipei": (25.03, 121.57, "CAPITAL", "Taiwan"),
    "Taiwan Strait": (24.48, 119.55, "STRAIT", "Taiwan"),
    "South China Sea": (12.50, 113.50, "MARITIME ROUTE", None),
    "Malacca Strait": (2.50, 101.20, "CHOKEPOINT", "Malaysia"),
    "Strait of Malacca": (2.50, 101.20, "CHOKEPOINT", "Malaysia"),
    "Singapore": (1.35, 103.82, "PORT HUB", None),
    "Tokyo": (35.68, 139.77, "CAPITAL", "Japan"),
    "Seoul": (37.57, 126.98, "CAPITAL", "South Korea"),
    "Pyongyang": (39.04, 125.76, "CAPITAL", "North Korea"),
    "New Delhi": (28.61, 77.21, "CAPITAL", "India"),
    "Mumbai": (19.08, 72.88, "PORT", "India"),
    "Dhaka": (23.81, 90.41, "CAPITAL", "Bangladesh"),
    "Karachi": (24.86, 67.01, "PORT", "Pakistan"),
    "Islamabad": (33.68, 73.05, "CAPITAL", "Pakistan"),
    "Kabul": (34.56, 69.21, "CAPITAL", "Afghanistan"),
    "Bangkok": (13.76, 100.50, "CAPITAL", "Thailand"),
    "Hanoi": (21.03, 105.85, "CAPITAL", "Vietnam"),
    "Jakarta": (-6.21, 106.85, "CAPITAL", "Indonesia"),
    "Manila": (14.60, 120.98, "CAPITAL", "Philippines"),
    "Sydney": (-33.87, 151.21, "PORT", "Australia"),
    "Panama Canal": (9.08, -79.68, "CANAL", "Panama"),
    "Mexico City": (19.43, -99.13, "CAPITAL", "Mexico"),
    "Toronto": (43.65, -79.38, "HUB", "Canada"),
    "Sao Paulo": (-23.55, -46.63, "METRO", "Brazil"),
    "Buenos Aires": (-34.60, -58.38, "PORT", "Argentina"),
    "Nairobi": (-1.29, 36.82, "CAPITAL", "Kenya"),
    "Lagos": (6.52, 3.38, "PORT", "Nigeria"),
    "Johannesburg": (-26.20, 28.05, "HUB", "South Africa"),
    "Cape Town": (-33.92, 18.42, "CAPE ROUTE", "South Africa"),
    "Reykjavik": (64.15, -21.94, "NORTH ATLANTIC", "Iceland"),
    "Black Sea": (43.40, 34.30, "BASIN", None),
    "Mediterranean": (35.50, 18.00, "BASIN", None),
    "North Atlantic": (48.00, -32.00, "OCEAN CORRIDOR", None),
    "Pacific": (18.00, -165.00, "OCEAN BASIN", None),
    "Arctic": (78.00, 15.00, "POLAR PASSAGE", None),
}

CONTINENT_CENTERS: dict[str, tuple[float, float, float]] = {
    "europe": (15.0, 50.0, 48.0),
    "asia": (98.0, 34.0, 76.0),
    "africa": (20.0, 2.0, 68.0),
    "north america": (-98.0, 42.0, 68.0),
    "south america": (-60.0, -16.0, 64.0),
    "oceania": (136.0, -24.0, 62.0),
    "antarctica": (0.0, -78.0, 72.0),
}

_SHIP_WORDS = ("ship", "shipping", "vessel", "fleet", "tanker", "sea", "ocean", "canal", "strait", "maritime", "port", "trade", "cargo", "submarine", "cable")
_PLANE_WORDS = ("flight", "fly", "air", "plane", "jet", "missile", "drone", "bomber", "rocket", "airline")
_ARCHIVE_WORDS = ("17", "18", "19", "century", "ancient", "empire", "history", "colonial", "expedition", "archive", "treaty", "historical", "vintage", "old")
_SAT_WORDS = ("planet", "earth", "satellite", "climate", "forest", "desert", "glacier", "arctic", "ocean", "warming", "elevation", "mountain", "river", "amazon", "sahara")


def _polygons_from_geom(geom: dict[str, Any]) -> list[list[list[list[float]]]]:
    if geom.get("t") == "Polygon":
        return [geom["c"]]
    return list(geom.get("c") or [])


def _ring_area(ring: list[list[float]]) -> float:
    if len(ring) < 3:
        return 0.0
    s = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(ring, ring[1:] + ring[:1])) / 2.0
    avg_lat = sum(p[1] for p in ring) / len(ring)
    return abs(s) * max(0.05, math.cos(math.radians(avg_lat)))


def _main_pieces(polys: list[list[list[list[float]]]]) -> list[list[list[list[float]]]]:
    if not polys:
        return []
    areas = [(_ring_area(p[0]), p) for p in polys if p and p[0]]
    if not areas:
        return []
    biggest = max(a for a, _ in areas)
    return [p for a, p in areas if a >= 0.2 * biggest] or [max(areas, key=lambda item: item[0])[1]]


def _round_coords(coords: Any, digits: int) -> Any:
    if coords and isinstance(coords[0], (int, float)):
        return [round(float(coords[0]), digits), round(float(coords[1]), digits)]
    return [_round_coords(c, digits) for c in coords]


def _enrich_country(entry: dict[str, Any]) -> dict[str, Any]:
    polys = _polygons_from_geom(entry["g"])
    main = _main_pieces(polys)
    pts = [pt for p in main for pt in p[0]]
    if pts:
        bbox = [
            round(min(p[0] for p in pts), 2),
            round(min(p[1] for p in pts), 2),
            round(max(p[0] for p in pts), 2),
            round(max(p[1] for p in pts), 2),
        ]
        biggest_ring = max((p[0] for p in main), key=_ring_area)
        cx = round(sum(p[0] for p in biggest_ring) / len(biggest_ring), 2)
        cy = round(sum(p[1] for p in biggest_ring) / len(biggest_ring), 2)
        center = [cx, cy]
    else:
        bbox = [0.0, 0.0, 0.0, 0.0]
        center = [0.0, 0.0]
    return {**entry, "b": bbox, "p": center}


def convert_geojson_to_pack(geojson: dict[str, Any], digits: int = 2) -> list[dict[str, Any]]:
    """Convert Natural Earth GeoJSON FeatureCollection into compact enriched country list."""
    out: list[dict[str, Any]] = []
    for feat in geojson.get("features", []):
        props = feat.get("properties") or {}
        geom = feat.get("geometry") or {}
        if geom.get("type") not in ("Polygon", "MultiPolygon"):
            continue
        code = props.get("ISO_A3") if props.get("ISO_A3") not in (None, "-99") else props.get("ADM0_A3")
        raw = {
            "n": props.get("NAME") or props.get("ADMIN") or "",
            "a": props.get("ADMIN") or props.get("NAME") or "",
            "i": code or "",
            "c": props.get("CONTINENT") or "",
            "g": {"t": geom["type"], "c": _round_coords(geom["coordinates"], digits)},
        }
        out.append(_enrich_country(raw))
    return out


def build_world_pack(source: Path | None = None, out_path: Path = WORLD_PACK_PATH, digits: int = 2) -> list[dict[str, Any]]:
    """Build or refresh `world_110m.json` from Natural Earth `.json.gz` or `.geojson`."""
    src = Path(source) if source else FALLBACK_NE_GZ
    raw = src.read_bytes()
    data = json.loads((gzip.decompress(raw) if raw[:2] == b"\x1f\x8b" else raw).decode("utf-8"))
    if isinstance(data, dict):
        countries = convert_geojson_to_pack(data, digits=digits)
    else:
        countries = [_enrich_country(item) for item in data]
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(countries, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    return countries


def load_world_countries(path: Path | None = None) -> list[dict[str, Any]]:
    """Load prebuilt compact world countries pack (auto-generating from shipped gz if missing)."""
    src = Path(path) if path else WORLD_PACK_PATH
    if src.is_file():
        raw = src.read_bytes()
        data = json.loads((gzip.decompress(raw) if raw[:2] == b"\x1f\x8b" else raw).decode("utf-8"))
        if isinstance(data, dict):
            return convert_geojson_to_pack(data)
        return data
    if FALLBACK_NE_GZ.is_file():
        return build_world_pack(FALLBACK_NE_GZ, WORLD_PACK_PATH)
    return []


def _country_lookup(countries: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    idx: dict[str, dict[str, Any]] = {}
    for c in countries:
        for key in (c.get("n"), c.get("a"), c.get("i")):
            if key and len(str(key).strip()) >= 2:
                idx.setdefault(str(key).strip().lower(), c)
    for alias, target in ALIASES.items():
        hit = idx.get(target.lower())
        if hit:
            idx.setdefault(alias.lower(), hit)
    return idx


def choose_map_theme(text: str, guidance: str = "", default: str = "dark-telemetry") -> str:
    combined = f"{text} {guidance}".lower()
    if any(k in combined for k in ("parchment", "vintage", "archive", "historical", "vellum", "vox", "johnny harris")) or any(
        w in combined for w in _ARCHIVE_WORDS
    ):
        return "atlas-parchment"
    if any(k in combined for k in ("satellite", "terrain", "topographic", "earth", "biome", "globe")) or any(
        re.search(rf"\b{re.escape(w)}\b", combined) for w in _SAT_WORDS
    ):
        return "satellite-relief"
    if any(k in combined for k in ("daylight", "bright", "clean editorial", "light map", "nytimes")):
        return "editorial-light"
    return default


def extract_map_cues(text: str, countries: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    """Extract ordered countries, cities/chokepoints, continents, and carrier hints from narration text."""
    clist = countries if countries is not None else load_world_countries()
    c_idx = _country_lookup(clist)
    low = text or ""

    # Match longer gazetteer places first so 'Taiwan Strait' wins over 'Taiwan'
    hits: list[tuple[int, str, dict[str, Any]]] = []
    occupied_spans: list[tuple[int, int]] = []

    def _overlaps(s: int, e: int) -> bool:
        return any(not (e <= os or oe <= s) for os, oe in occupied_spans)

    for place in sorted(GAZETTEER.keys(), key=len, reverse=True):
        m = re.search(rf"\b{re.escape(place)}\b", low, flags=re.IGNORECASE)
        if m and not _overlaps(m.start(), m.end()):
            lat, lon, tag, c_hint = GAZETTEER[place]
            occupied_spans.append((m.start(), m.end()))
            hits.append((
                m.start(),
                "place",
                {"name": place.upper(), "lat": lat, "lon": lon, "tag": tag, "country": c_hint},
            ))

    # Match countries & aliases (skip short 2-3 char codes unless uppercase in original text)
    for key in sorted(c_idx.keys(), key=len, reverse=True):
        if len(key) <= 3:
            flags = 0
            pattern = rf"\b{re.escape(key.upper())}\b"
        else:
            flags = re.IGNORECASE
            pattern = rf"\b{re.escape(key)}\b"
        m = re.search(pattern, low, flags=flags)
        if m and not _overlaps(m.start(), m.end()):
            cobj = c_idx[key]
            occupied_spans.append((m.start(), m.end()))
            center = cobj.get("p") or [0.0, 0.0]
            hits.append((
                m.start(),
                "country",
                {"name": cobj["a"], "lat": float(center[1]), "lon": float(center[0]), "bbox": cobj.get("b")},
            ))

    hits.sort(key=lambda h: h[0])

    highlight_countries: list[str] = []
    points: list[dict[str, Any]] = []
    seen_pts: set[str] = set()

    for _, kind, data in hits:
        if kind == "country":
            cname = data["name"]
            if cname not in highlight_countries:
                highlight_countries.append(cname)
            short = cname.replace("United States of America", "UNITED STATES").upper()
            if short not in seen_pts and len(points) < 4:
                seen_pts.add(short)
                points.append({
                    "name": short,
                    "lat": round(data["lat"], 2),
                    "lon": round(data["lon"], 2),
                    "role": "primary" if not points else "secondary",
                    "tag": "REGION",
                })
        else:
            if data.get("country") and data["country"] not in highlight_countries:
                highlight_countries.append(data["country"])
            pname = data["name"]
            if pname not in seen_pts and len(points) < 4:
                seen_pts.add(pname)
                points.append({
                    "name": pname,
                    "lat": round(data["lat"], 2),
                    "lon": round(data["lon"], 2),
                    "role": "target" if "CHOKEPOINT" in data["tag"] or "STRAIT" in data["tag"] else ("primary" if not points else "secondary"),
                    "tag": data["tag"],
                })

    continents = [
        cont for cont in CONTINENT_CENTERS if re.search(rf"\b{re.escape(cont)}\b", low, flags=re.IGNORECASE)
    ]

    low_txt = low.lower()
    if any(re.search(rf"\b{re.escape(w)}\b", low_txt) for w in _SHIP_WORDS):
        carrier = "ship"
    elif any(re.search(rf"\b{re.escape(w)}\b", low_txt) for w in _PLANE_WORDS):
        carrier = "plane"
    else:
        carrier = "arrow"

    return {
        "highlightCountries": highlight_countries[:6],
        "points": points[:4],
        "continents": continents,
        "carrier": carrier,
    }


def resolve_geo_spec(
    text: str,
    guidance: str = "",
    theme: str | None = None,
    countries: list[dict[str, Any]] | None = None,
    beat_index: int = 0,
) -> dict[str, Any]:
    """Synthesize a complete documentary-map beat configuration with fly-to keyframes and routes."""
    clist = countries if countries is not None else load_world_countries()
    cues = extract_map_cues(text, countries=clist)
    chosen_theme = theme or choose_map_theme(text, guidance=guidance)

    points = cues["points"]
    highlights = cues["highlightCountries"]
    carrier = cues["carrier"]

    routes: list[dict[str, Any]] = []
    if len(points) >= 2:
        for i in range(len(points) - 1):
            routes.append({
                "from": points[i]["name"],
                "to": points[i + 1]["name"],
                "carrier": carrier,
                "style": "arc",
            })

    # Compute intelligent framing & globe-to-theater fly-to keyframes (antimeridian-safe!)
    if points:
        lons = [p["lon"] for p in points]
        lats = [p["lat"] for p in points]
        min_lon, max_lon = min(lons), max(lons)
        if (max_lon - min_lon) > 180.0:
            shifted = [lo + 360.0 if lo < 0 else lo for lo in lons]
            min_lon, max_lon = min(shifted), max(shifted)
        min_lat, max_lat = min(lats), max(lats)
        mid_lon = ((min_lon + max_lon) * 0.5 + 180.0) % 360.0 - 180.0
        mid_lat = (min_lat + max_lat) * 0.5
        span = max(18.0, (max_lon - min_lon) * 1.65 + 12.0, (max_lat - min_lat) * 2.1 + 12.0)
        span = min(135.0, span)
        if beat_index == 0 or span >= 70.0:
            projection = "orthographic"
            start_lon = ((mid_lon - 28.0) + 180.0) % 360.0 - 180.0
            cam_keys = [
                {"at": 0.0, "lon": round(start_lon, 2), "lat": round(max(-55.0, min(65.0, mid_lat + 10.0)), 2), "spanDeg": min(145.0, max(95.0, span * 1.9))},
                {"at": 1.0, "lon": round(mid_lon, 2), "lat": round(mid_lat, 2), "spanDeg": round(span, 1)},
            ]
        else:
            projection = "auto"
            start_lon = ((mid_lon - 4.0) + 180.0) % 360.0 - 180.0
            cam_keys = [
                {"at": 0.0, "lon": round(start_lon, 2), "lat": round(mid_lat + 2.5, 2), "spanDeg": round(min(130.0, span * 1.45), 1)},
                {"at": 1.0, "lon": round(mid_lon, 2), "lat": round(mid_lat, 2), "spanDeg": round(span, 1)},
            ]
    elif cues["continents"]:
        clon, clat, cspan = CONTINENT_CENTERS[cues["continents"][0]]
        projection = "orthographic" if beat_index == 0 else "equal_earth"
        cam_keys = [
            {"at": 0.0, "lon": clon - 22.0, "lat": clat + 8.0, "spanDeg": min(145.0, cspan * 1.6)},
            {"at": 1.0, "lon": clon, "lat": clat, "spanDeg": cspan},
        ]
    else:
        # Global strategic corridors fallback (never a dead static rectangle!)
        projection = "orthographic"
        highlights = ["Egypt", "Panama", "Singapore"] if not highlights else highlights
        points = [
            {"name": "ROTTERDAM", "lat": 51.92, "lon": 4.48, "role": "primary", "tag": "ATLANTIC"},
            {"name": "SUEZ CANAL", "lat": 30.58, "lon": 32.27, "role": "target", "tag": "CHOKEPOINT"},
            {"name": "SINGAPORE", "lat": 1.35, "lon": 103.82, "role": "secondary", "tag": "INDO-PACIFIC"},
        ]
        routes = [
            {"from": "ROTTERDAM", "to": "SUEZ CANAL", "carrier": carrier, "style": "arc"},
            {"from": "SUEZ CANAL", "to": "SINGAPORE", "carrier": carrier, "style": "arc"},
        ]
        cam_keys = [
            {"at": 0.0, "lon": 8.0, "lat": 34.0, "spanDeg": 136.0},
            {"at": 1.0, "lon": 54.0, "lat": 20.0, "spanDeg": 92.0},
        ]

    if points:
        theater_tag = " · ".join(p["name"] for p in points[:2])
    elif highlights:
        theater_tag = " · ".join(h.upper() for h in highlights[:2])
    elif cues["continents"]:
        theater_tag = cues["continents"][0].upper()
    else:
        theater_tag = "GLOBAL MARITIME CORRIDOR"

    return {
        "theme": chosen_theme,
        "projection": projection,
        "tilt": 0.16 if projection != "orthographic" else 0.0,
        "theaterTag": theater_tag,
        "highlightCountries": highlights,
        "points": points,
        "routes": routes,
        "cameraKeyframes": cam_keys,
        "showHud": True,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Build Natural Earth map packs and resolve documentary map specs.")
    parser.add_argument("--build-world", action="store_true", help="Rebuild assets/maps/world_110m.json from shipped Natural Earth gz")
    parser.add_argument("--geojson", help="Convert a custom/50m Natural Earth GeoJSON file into compact map pack JSON")
    parser.add_argument("--out", help="Output path when using --geojson")
    parser.add_argument("--resolve", help="Resolve narration text into a documentary map beat JSON spec")
    parser.add_argument("--list", action="store_true", help="Print known country names and gazetteer places")
    args = parser.parse_args()

    if args.build_world:
        countries = build_world_pack()
        print(f"[map_tools] Built {WORLD_PACK_PATH} ({len(countries)} countries)")
        return
    if args.geojson:
        out = Path(args.out) if args.out else WORLD_PACK_PATH
        countries = build_world_pack(Path(args.geojson), out)
        print(f"[map_tools] Converted {args.geojson} -> {out} ({len(countries)} countries)")
        return
    if args.list:
        clist = load_world_countries()
        print("Countries:", ", ".join(sorted(c["a"] for c in clist)))
        print("Gazetteer:", ", ".join(sorted(GAZETTEER.keys())))
        return
    if args.resolve:
        print(json.dumps(resolve_geo_spec(args.resolve), indent=2))
        return
    parser.print_help()


if __name__ == "__main__":
    main()
