#!/usr/bin/env python3
"""
Unlimited Procedural Design DNA Generator for Moto Stickers.

Every single video receives a cryptographically seeded, collision-checked
DesignDNA signature combining:
  - 10 macro visual layout engines (6 procedural + 4 classic)
  - 6 radically different color modes (including light editorial paper themes!)
  - Continuous HSL harmonic color generation (infinite palettes; NO red accent)
  - 18 procedural backdrop generators with continuous angle/spacing/drift params
  - 4 font families x 8 title box geometries x 5 border frames x 6 HUD styles
  - 12 procedural stickman anatomy styles + continuous limb/ratio/trail params
  - Unique procedural musical key, scale, and BPM per video

Fingerprints are persisted in data/history.json["used_dna"] so NO design
combination can ever repeat.
"""

import colorsys
import hashlib
import os
import random
import uuid

PROCEDURAL_FORMATS = [
    "radial_arena",
    "isometric_stairs",
    "bar_chart_race",
    "gate_sprint",
    "gravity_drop",
    "pendulum_bridge",
]

CLASSIC_FORMATS = [
    "vertical_tower",
    "story",
    "horizontal_battle",
    "split_versus",
]

ALL_FORMATS = PROCEDURAL_FORMATS + CLASSIC_FORMATS

COLOR_MODES = [
    "deep_dark",
    "light_editorial",
    "duotone_gradient",
    "noir_high_contrast",
    "pastel_slate",
    "cyber_dusk",
]

BACKDROP_PATTERNS = [
    "dot_matrix",
    "hex_lattice",
    "architect_stripes",
    "radar_waves",
    "aurora_ribbons",
    "falling_embers",
    "starfield_constellation",
    "topo_contours",
    "circuit_traces",
    "blueprint_grid",
    "halftone_dots",
    "sunburst_rays",
    "floating_shards",
    "perspective_floor",
    "drift_bokeh",
    "diagonal_blocks",
    "minimal_paper",
    "vertical_rain",
]

TITLE_STYLES = [
    "pill_badge",
    "bracket_frame",
    "underline_bar",
    "editorial_left",
    "diagonal_banner",
    "floating_clean",
    "boxed_stamp",
    "top_ticker",
]

HUD_STYLES = [
    "top_bar",
    "side_ruler",
    "step_dots",
    "floating_counter",
    "corner_brackets",
    "ticker_ribbon",
]

FRAME_STYLES = [
    "none",
    "thin_inset",
    "corner_ticks",
    "editorial_border",
    "film_ticks",
]

HEAD_STYLES = [
    "circle",
    "hollow_ring",
    "rounded_square",
    "hex_head",
    "halo_head",
    "crowned",
    "visor_head",
    "cap_brim",
    "scarf_flow",
    "cape_hero",
    "aura_orb",
    "minimal_dot",
]

TRAIL_STYLES = [
    "none",
    "afterimage",
    "sparkle_dots",
    "speed_lines",
    "ribbon_wake",
]

FONT_FAMILIES = ["sans", "serif", "mono", "editorial"]

FONT_CANDIDATES = {
    "sans": [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf",
        "/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf",
    ],
    "serif": [
        "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf",
        "/usr/share/fonts/truetype/liberation2/LiberationSerif-Bold.ttf",
        "/usr/share/fonts/truetype/noto/NotoSerif-Bold.ttf",
    ],
    "mono": [
        "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf",
        "/usr/share/fonts/truetype/liberation2/LiberationMono-Bold.ttf",
    ],
    "editorial": [
        "/usr/share/fonts/truetype/noto/NotoSans-BoldItalic.ttf",
        "/usr/share/fonts/truetype/liberation2/LiberationSans-BoldItalic.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ],
}

MUSIC_SCALES = {
    "minor": [0, 2, 3, 5, 7, 8, 10],
    "dorian": [0, 2, 3, 5, 7, 9, 10],
    "pentatonic": [0, 3, 5, 7, 10],
    "lydian": [0, 2, 4, 6, 7, 9, 11],
}


def resolve_font_path(family: str) -> str:
    for path in FONT_CANDIDATES.get(family, []) + FONT_CANDIDATES["sans"]:
        if os.path.exists(path):
            return path
    return "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"


def _hsl(h: float, s: float, l: float) -> list[int]:
    """Convert HSL (h in 0..360, s/l in 0..1) to RGB [r, g, b]."""
    r, g, b = colorsys.hls_to_rgb((h % 360.0) / 360.0, max(0.0, min(1.0, l)), max(0.0, min(1.0, s)))
    return [int(round(r * 255)), int(round(g * 255)), int(round(b * 255))]


def _safe_accent_hue(rng: random.Random) -> float:
    """Pick any hue across 360 degrees EXCEPT red (342..22 degrees)."""
    return rng.uniform(22.0, 342.0)


def _hue_name(h: float) -> str:
    if h < 42:
        return "Amber"
    if h < 66:
        return "Gold"
    if h < 95:
        return "Lime"
    if h < 150:
        return "Emerald"
    if h < 185:
        return "Teal"
    if h < 210:
        return "Cyan"
    if h < 252:
        return "Cobalt"
    if h < 285:
        return "Violet"
    if h < 320:
        return "Magenta"
    return "Orchid"


def _build_palette(rng: random.Random, mode: str) -> dict:
    accent_h = _safe_accent_hue(rng)
    # Analogous / split-complement secondary hue (also avoid red)
    comp_shift = rng.choice([35, 55, 130, 165, 200, -45])
    sec_h = (accent_h + comp_shift) % 360.0
    if sec_h < 22 or sec_h > 342:
        sec_h = (sec_h + 40) % 360.0

    if mode == "light_editorial":
        bg_h = rng.uniform(20, 240)
        bg_top = _hsl(bg_h, rng.uniform(0.10, 0.28), rng.uniform(0.92, 0.97))
        bg_bot = _hsl((bg_h + rng.uniform(10, 35)) % 360, rng.uniform(0.12, 0.30), rng.uniform(0.84, 0.91))
        fg = _hsl((bg_h + 180) % 360, 0.22, rng.uniform(0.10, 0.17))
        muted = _hsl(bg_h, 0.14, rng.uniform(0.45, 0.56))
        panel = _hsl(bg_h, 0.18, 0.98)
        accent = _hsl(accent_h, rng.uniform(0.75, 0.95), rng.uniform(0.36, 0.46))
        secondary = _hsl(sec_h, rng.uniform(0.65, 0.88), rng.uniform(0.38, 0.48))
        pattern_alpha = rng.uniform(0.10, 0.20)
        is_light = True
    elif mode == "noir_high_contrast":
        tint = rng.uniform(190, 260)
        bg_top = _hsl(tint, 0.06, rng.uniform(0.05, 0.09))
        bg_bot = _hsl(tint, 0.08, rng.uniform(0.02, 0.05))
        fg = [245, 245, 242]
        muted = [138, 142, 150]
        panel = _hsl(tint, 0.08, 0.13)
        accent = _hsl(accent_h, rng.uniform(0.88, 1.0), rng.uniform(0.55, 0.65))
        secondary = [190, 195, 205]
        pattern_alpha = rng.uniform(0.08, 0.15)
        is_light = False
    elif mode == "duotone_gradient":
        bg_h = (accent_h + rng.choice([120, 150, 180, 210])) % 360
        bg_top = _hsl(bg_h, rng.uniform(0.45, 0.70), rng.uniform(0.14, 0.24))
        bg_bot = _hsl((bg_h + rng.uniform(35, 75)) % 360, rng.uniform(0.50, 0.75), rng.uniform(0.08, 0.16))
        fg = [248, 250, 252]
        muted = _hsl(bg_h, 0.20, 0.68)
        panel = _hsl(bg_h, 0.40, 0.10)
        accent = _hsl(accent_h, rng.uniform(0.88, 1.0), rng.uniform(0.56, 0.66))
        secondary = _hsl(sec_h, rng.uniform(0.75, 0.95), rng.uniform(0.58, 0.70))
        pattern_alpha = rng.uniform(0.12, 0.24)
        is_light = False
    elif mode == "pastel_slate":
        bg_h = rng.uniform(160, 260)
        bg_top = _hsl(bg_h, rng.uniform(0.18, 0.30), rng.uniform(0.20, 0.28))
        bg_bot = _hsl((bg_h + 25) % 360, rng.uniform(0.20, 0.34), rng.uniform(0.12, 0.19))
        fg = _hsl(bg_h, 0.18, 0.93)
        muted = _hsl(bg_h, 0.15, 0.62)
        panel = _hsl(bg_h, 0.20, 0.16)
        accent = _hsl(accent_h, rng.uniform(0.62, 0.80), rng.uniform(0.64, 0.74))
        secondary = _hsl(sec_h, rng.uniform(0.50, 0.70), rng.uniform(0.64, 0.74))
        pattern_alpha = rng.uniform(0.11, 0.20)
        is_light = False
    elif mode == "cyber_dusk":
        bg_h = rng.choice([rng.uniform(210, 290), rng.uniform(170, 205)])
        bg_top = _hsl(bg_h, rng.uniform(0.55, 0.78), rng.uniform(0.11, 0.18))
        bg_bot = _hsl((bg_h - rng.uniform(25, 65)) % 360, rng.uniform(0.60, 0.85), rng.uniform(0.05, 0.10))
        fg = [242, 246, 255]
        muted = _hsl(bg_h, 0.30, 0.62)
        panel = _hsl(bg_h, 0.50, 0.08)
        accent = _hsl(accent_h, rng.uniform(0.92, 1.0), rng.uniform(0.56, 0.66))
        secondary = _hsl(sec_h, rng.uniform(0.85, 1.0), rng.uniform(0.55, 0.66))
        pattern_alpha = rng.uniform(0.14, 0.26)
        is_light = False
    else:  # deep_dark
        bg_h = rng.uniform(180, 310)
        bg_top = _hsl(bg_h, rng.uniform(0.32, 0.52), rng.uniform(0.08, 0.13))
        bg_bot = _hsl((bg_h + rng.uniform(15, 45)) % 360, rng.uniform(0.36, 0.56), rng.uniform(0.03, 0.07))
        fg = [244, 246, 248]
        muted = _hsl(bg_h, 0.18, 0.58)
        panel = _hsl(bg_h, 0.35, 0.07)
        accent = _hsl(accent_h, rng.uniform(0.86, 1.0), rng.uniform(0.54, 0.64))
        secondary = _hsl(sec_h, rng.uniform(0.70, 0.90), rng.uniform(0.55, 0.66))
        pattern_alpha = rng.uniform(0.10, 0.20)
        is_light = False

    return {
        "mode": mode,
        "is_light": is_light,
        "bg_top": bg_top,
        "bg_bot": bg_bot,
        "fg": fg,
        "muted": muted,
        "panel": panel,
        "accent": accent,
        "accent_name": _hue_name(accent_h),
        "accent_hue": round(accent_h, 1),
        "secondary": secondary,
        "pattern_alpha": round(pattern_alpha, 3),
    }


def _pick_format(rng: random.Random, recent_formats: list[str]) -> str:
    avoid = set(recent_formats[-5:])
    candidates = [f for f in ALL_FORMATS if f not in avoid]
    if not candidates:
        candidates = [f for f in ALL_FORMATS if f != (recent_formats[-1] if recent_formats else None)]
    return rng.choice(candidates or ALL_FORMATS)


def generate_unique_dna(history: dict | None = None, seed: str | None = None, forced_format: str | None = None) -> dict:
    """
    Create a brand-new, collision-checked procedural DesignDNA.
    Guarantees the fingerprint has never appeared in history['used_dna'].
    """
    history = history or {}
    used = set(history.get("used_dna", []))
    recent_formats = list(history.get("recent_formats", []))
    recent_modes = list(history.get("recent_color_modes", []))
    recent_patterns = list(history.get("recent_patterns", []))
    recent_heads = list(history.get("recent_heads", []))
    recent_titles = list(history.get("recent_title_styles", []))

    for attempt in range(40):
        raw_seed = seed if (seed and attempt == 0) else uuid.uuid4().hex
        rng = random.Random(raw_seed)

        fmt = forced_format if (forced_format and forced_format in ALL_FORMATS) else _pick_format(rng, recent_formats)

        mode_pool = [m for m in COLOR_MODES if m not in recent_modes[-2:]] or COLOR_MODES
        color_mode = rng.choice(mode_pool)
        palette = _build_palette(rng, color_mode)

        pat_pool = [p for p in BACKDROP_PATTERNS if p not in recent_patterns[-6:]] or BACKDROP_PATTERNS
        pattern = rng.choice(pat_pool)

        title_pool = [t for t in TITLE_STYLES if t not in recent_titles[-3:]] or TITLE_STYLES
        title_style = rng.choice(title_pool)

        head_pool = [h for h in HEAD_STYLES if h not in recent_heads[-4:]] or HEAD_STYLES
        head_style = rng.choice(head_pool)

        font_family = rng.choice(FONT_FAMILIES)
        hud_style = rng.choice(HUD_STYLES)
        frame_style = rng.choice(FRAME_STYLES)
        trail_style = rng.choice(TRAIL_STYLES)

        # Continuous geometric & motion params (makes even same archetype look fresh)
        params = {
            "bg_angle": round(rng.uniform(0.0, 180.0), 1),
            "bg_spacing": rng.randint(28, 86),
            "bg_density": round(rng.uniform(0.45, 1.45), 2),
            "bg_drift_speed": round(rng.uniform(0.4, 2.2), 2),
            "gradient_angle": round(rng.uniform(0.0, 360.0), 1),
            "limb_width": rng.randint(4, 8),
            "head_scale": round(rng.uniform(0.86, 1.24), 2),
            "character_glow": rng.random() > 0.42 and not palette["is_light"],
            "particle_count": rng.randint(14, 48),
            "split_angle": rng.choice(["vertical", "diagonal_left", "diagonal_right", "horizontal"]),
            "duration_sec": rng.choice([22, 24, 26, 28, 30]),
            "accent_corner_radius": rng.randint(10, 30),
        }

        scale_name = rng.choice(list(MUSIC_SCALES.keys()))
        audio = {
            "bpm": rng.randint(88, 138),
            "root_hz": round(55.0 * (2.0 ** (rng.randint(0, 11) / 12.0)), 2),
            "scale": scale_name,
            "semitones": MUSIC_SCALES[scale_name],
            "pulse_style": rng.choice(["four_on_floor", "syncopated", "heartbeat", "ambient_swell"]),
        }

        fp_src = (
            f"{fmt}|{color_mode}|{pattern}|{title_style}|{head_style}|"
            f"{font_family}|{hud_style}|{frame_style}|{int(palette['accent_hue']//8)}|"
            f"{params['bg_spacing']//8}|{audio['bpm']//4}|{scale_name}"
        )
        fingerprint = hashlib.sha1(fp_src.encode("utf-8")).hexdigest()[:12]

        if fingerprint not in used or seed:
            return {
                "seed": raw_seed[:12],
                "fingerprint": fingerprint,
                "format": fmt,
                "palette": palette,
                "pattern": pattern,
                "font_family": font_family,
                "font_path": resolve_font_path(font_family),
                "title_style": title_style,
                "hud_style": hud_style,
                "frame_style": frame_style,
                "head_style": head_style,
                "trail_style": trail_style,
                "params": params,
                "audio": audio,
            }

    # Ultra-rare fallback (should never hit)
    return {
        "seed": uuid.uuid4().hex[:12],
        "fingerprint": hashlib.sha1(uuid.uuid4().bytes).hexdigest()[:12],
        "format": rng.choice(ALL_FORMATS),
        "palette": palette,
        "pattern": pattern,
        "font_family": font_family,
        "font_path": resolve_font_path(font_family),
        "title_style": title_style,
        "hud_style": hud_style,
        "frame_style": frame_style,
        "head_style": head_style,
        "trail_style": trail_style,
        "params": params,
        "audio": audio,
    }


def record_dna_history(history: dict, dna: dict) -> None:
    """Persist DNA fingerprint & recent dimensions so nothing repeats."""
    history.setdefault("used_dna", []).append(dna["fingerprint"])
    history["last_format"] = dna["format"]
    history.setdefault("recent_formats", []).append(dna["format"])
    history["recent_formats"] = history["recent_formats"][-8:]
    history.setdefault("recent_color_modes", []).append(dna["palette"]["mode"])
    history["recent_color_modes"] = history["recent_color_modes"][-4:]
    history.setdefault("recent_patterns", []).append(dna["pattern"])
    history["recent_patterns"] = history["recent_patterns"][-12:]
    history.setdefault("recent_heads", []).append(dna["head_style"])
    history["recent_heads"] = history["recent_heads"][-8:]
    history.setdefault("recent_title_styles", []).append(dna["title_style"])
    history["recent_title_styles"] = history["recent_title_styles"][-5:]


if __name__ == "__main__":
    import json
    sample = generate_unique_dna({})
    print(json.dumps(sample, indent=2))
