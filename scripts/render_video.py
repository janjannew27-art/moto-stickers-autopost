#!/usr/bin/env python3
"""
High-engagement multi-scene vertical 9:16 stickman Short renderer
for Moto Stickers.

Highlights:
- Supports BOTH 2-person ("X vs Y") AND 3-person ("X vs Y vs Z") battles!
- 120 unique visual background themes (12 palettes x 10 pattern styles)
- 12 distinct rotating visual scene archetypes
- 6 distinct rotating character styles (classic, headband, cape, visor, crowned, hooded)
- Continuous nonstop DAY 1 -> DAY 365 counter (zero black pause cards!)
- Camera micro-shake on eliminations, flash callouts, speed trails, confetti
- Solid zero-glow accent 'YOU' on final 'WHICH ONE ARE YOU?' card

Usage:
  python3 scripts/render_video.py --plan out/plan.json
  python3 scripts/render_video.py --plan out/plan.json --full
"""

import argparse
import json
import math
import os
import subprocess
import wave

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

DESIGN_W, DESIGN_H = 1080, 1920
FPS = 30
ACTION_DURATION = 27.0
TOTAL_DURATION = 30.0
TOTAL_FRAMES = int(round(TOTAL_DURATION * FPS))
SAMPLE_RATE = 44100

WHITE = (248, 248, 246)
LIGHT_GRAY = (214, 218, 224)
MUTED_GRAY = (145, 150, 160)
TILE_TOP = (106, 112, 126)
TILE_BODY = (46, 50, 58)

LANE_YS_3 = [790.0, 1165.0, 1540.0]
LANE_YS_2 = [890.0, 1380.0]
LEFT_END = 160.0
RIGHT_START = 920.0
SPAN = RIGHT_START - LEFT_END

# Timing constants
CHAR1_FAIL_T3 = 8.4
CHAR2_FAIL_T3 = 18.8
CHAR1_FAIL_T2 = 14.2   # Early-lead comeback twist in 2-person battles!
WINNER_FINISH_T = 24.8


def _find_font(candidates):
    for p in candidates:
        if os.path.exists(p):
            return p
    return "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"


FONT_DISPLAY = _find_font([
    "/usr/share/fonts/truetype/remy-style-packs/BebasNeue-Regular.ttf",
    "/usr/share/fonts/truetype/oswald/Oswald-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
])
FONT_BOLD = _find_font([
    "/usr/share/fonts/truetype/remy-style-packs/Montserrat-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
])


def clamp(x, lo=0.0, hi=1.0):
    return lo if x < lo else (hi if x > hi else x)


def lerp(a, b, t):
    return a + (b - a) * t


def smoothstep(t):
    t = clamp(t)
    return t * t * (3.0 - 2.0 * t)


def ease_out_cubic(t):
    t = clamp(t)
    return 1.0 - (1.0 - t) ** 3


def continuous_day(t: float) -> int:
    frac = clamp(t / (ACTION_DURATION - 0.5))
    return 1 + int(round(frac * 364.0))


# ---------------------------------------------------------------------------
# AUDIO SYNTHESIS (continuous rising tempo + eliminations + victory fanfare)
# ---------------------------------------------------------------------------
def build_soundtrack(wav_path: str, scene_id: str, mode: int) -> None:
    """Rich layered retention soundtrack: synth bass groove, rising pulse, whooshes, arpeggio."""
    os.makedirs(os.path.dirname(wav_path), exist_ok=True)
    n = int(TOTAL_DURATION * SAMPLE_RATE)
    buf = np.zeros(n, dtype=np.float32)
    rng = np.random.default_rng(abs(hash(scene_id)) % (2**31))

    def add_tone(t0, dur, freq0, freq1=None, amp=0.16, decay=4.0, harmonics=False):
        i0 = max(0, int(t0 * SAMPLE_RATE))
        i1 = min(n, i0 + int(dur * SAMPLE_RATE))
        if i1 <= i0:
            return
        ts = np.arange(i1 - i0, dtype=np.float32) / SAMPLE_RATE
        if freq1 is None:
            phase = 2.0 * math.pi * freq0 * ts
        else:
            freqs = np.linspace(freq0, freq1, i1 - i0, dtype=np.float32)
            phase = 2.0 * math.pi * np.cumsum(freqs) / SAMPLE_RATE
        sig = np.sin(phase)
        if harmonics:
            sig = 0.72 * sig + 0.20 * np.sin(2.0 * phase) + 0.08 * np.sin(3.0 * phase)
        env = np.exp(-decay * ts) * np.minimum(1.0, ts / 0.012)
        buf[i0:i1] += amp * sig * env

    def add_noise(t0, dur, amp=0.12, decay=6.5, rise=False):
        i0 = max(0, int(t0 * SAMPLE_RATE))
        i1 = min(n, i0 + int(dur * SAMPLE_RATE))
        if i1 <= i0:
            return
        ts = np.arange(i1 - i0, dtype=np.float32) / SAMPLE_RATE
        env = (ts / max(dur, 1e-4)) ** 1.8 if rise else np.exp(-decay * ts)
        buf[i0:i1] += amp * rng.standard_normal(i1 - i0).astype(np.float32) * env

    # Subtle rhythmic bass & chord pad progression (keeps viewers engaged nonstop)
    bass_notes = [110.0, 98.0, 87.31, 130.81]  # A2 -> G2 -> F2 -> C3
    bar = 0
    tb = 0.0
    while tb < ACTION_DURATION:
        bn = bass_notes[bar % len(bass_notes)]
        add_tone(tb, 1.9, bn * 0.5, None, amp=0.145, decay=0.85, harmonics=True)
        add_tone(tb, 1.6, bn * 1.5, None, amp=0.075, decay=1.0)
        add_tone(tb + 0.5, 1.1, bn * 2.0, None, amp=0.055, decay=1.3)
        tb += 2.0
        bar += 1

    # Accelerating tempo ticks driving tension Day 1 -> 365
    t = 0.0
    step = 0
    while t < ACTION_DURATION:
        progress = t / ACTION_DURATION
        base_f = 84.0 + progress * 52.0
        add_tone(t, 0.05, base_f if step % 2 == 0 else base_f * 0.85, None, amp=0.085 + progress * 0.055, decay=32.0)
        t += lerp(0.46, 0.22, progress)
        step += 1

    # Anticipation whoosh + punchy elimination hits
    fail_times = [CHAR1_FAIL_T2] if mode == 2 else [CHAR1_FAIL_T3, CHAR2_FAIL_T3]
    for ft in fail_times:
        add_noise(max(0.0, ft - 0.55), 0.55, amp=0.10, rise=True)
        add_tone(ft, 0.72, 310, 58, amp=0.22, decay=3.0, harmonics=True)
        add_noise(ft, 0.34, amp=0.16, decay=6.0)

    # Bright ascending victory arpeggio + warm chord shimmer
    arp = [261.63, 329.63, 392.00, 523.25, 659.25, 783.99]
    for idx, freq in enumerate(arp):
        add_tone(WINNER_FINISH_T + idx * 0.08, 1.4, freq, freq * 1.002, amp=0.095, decay=1.8, harmonics=True)
    add_noise(WINNER_FINISH_T, 0.35, amp=0.09, decay=6.0)

    # Final CTA chime
    add_tone(ACTION_DURATION, 1.2, 523.25, 392.0, amp=0.14, decay=2.2, harmonics=True)
    add_tone(ACTION_DURATION + 0.14, 1.4, 659.25, 523.25, amp=0.11, decay=1.9)

    buf = np.tanh(buf * 1.45)
    peak = float(np.max(np.abs(buf)))
    if peak > 0.01:
        buf *= 0.92 / peak
    pcm = (buf * 32767.0).astype(np.int16)
    with wave.open(wav_path, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(pcm.tobytes())


# ---------------------------------------------------------------------------
# 10 DISTINCT BACKGROUND PATTERN RENDERERS (12 palettes x 10 = 120 themes!)
# ---------------------------------------------------------------------------
def draw_themed_background(draw, theme, t, accent_rgb):
    pat = theme.get("pattern", "grid")
    grid_col = tuple(theme["grid"])

    if pat == "grid":
        for gx in range(0, DESIGN_W, 90):
            draw.line([(gx, 0), (gx, DESIGN_H)], fill=grid_col, width=1)
        for gy in range(0, DESIGN_H, 90):
            draw.line([(0, gy), (DESIGN_W, gy)], fill=grid_col, width=1)

    elif pat == "dots":
        for gx in range(36, DESIGN_W, 76):
            for gy in range(44, DESIGN_H, 76):
                draw.ellipse([gx - 2, gy - 2, gx + 2, gy + 2], fill=grid_col)

    elif pat == "stars":
        for k in range(36):
            px = (k * 197 + 43) % DESIGN_W
            py = int(((k * 311 + 87) - t * (18 + (k % 5) * 6)) % DESIGN_H)
            r = 2 if k % 3 != 0 else 3
            draw.ellipse([px - r, py - r, px + r, py + r], fill=accent_rgb if k % 11 == 0 else grid_col)

    elif pat == "speedlines":
        for k in range(16):
            sx = ((k * 130 + int(t * 95)) % (DESIGN_W + 260)) - 130
            sy = (k * 145) % DESIGN_H
            draw.line([(sx, sy), (sx + 105, sy - 44)], fill=grid_col, width=2)

    elif pat == "scanlines":
        for gy in range(0, DESIGN_H, 24):
            draw.line([(0, gy), (DESIGN_W, gy)], fill=grid_col, width=1)

    elif pat == "chevrons":
        shift = int(t * 48) % 160
        for row in range(0, DESIGN_H + 160, 160):
            y = row + shift - 80
            draw.line([(80, y), (DESIGN_W // 2, y - 55), (DESIGN_W - 80, y)], fill=grid_col, width=2)

    elif pat == "hex_mist":
        for k in range(18):
            cx = (k * 239 + 60) % DESIGN_W
            cy = int(((k * 347 + 40) - t * 14) % DESIGN_H)
            r = 24 + (k % 4) * 14
            draw.polygon([(cx, cy - r), (cx + r, cy), (cx, cy + r), (cx - r, cy)], outline=grid_col, width=2)

    elif pat == "radar":
        cx, cy = DESIGN_W // 2, DESIGN_H // 2 + 120
        base_r = int((t * 90) % 240)
        for ring in range(6):
            r = base_r + ring * 210
            draw.ellipse([cx - r, cy - r, cx + r, cy + r], outline=grid_col, width=2)

    elif pat == "pillars":
        for k in range(9):
            px = 60 + k * 120
            w = 18 + (k % 3) * 10
            draw.rectangle([px, 0, px + w, DESIGN_H], fill=grid_col)

    elif pat == "horizon":
        vy = 390
        for k in range(-6, 7):
            draw.line([(DESIGN_W // 2, vy), (DESIGN_W // 2 + k * 210, DESIGN_H)], fill=grid_col, width=2)
        for gy in range(vy + 80, DESIGN_H, 130):
            draw.line([(0, gy), (DESIGN_W, gy)], fill=grid_col, width=1)


def draw_particles(draw, cx, cy, t, t_event, color_rgb, count=16, spread=130.0, multicolor=False):
    dt = t - t_event
    if dt < 0.0 or dt > 1.45:
        return
    fade = 1.0 - (dt / 1.45)
    r = max(2, int(7 * fade))
    palette = [color_rgb, (255, 224, 68), (56, 228, 255), (255, 118, 212), WHITE]
    for i in range(count):
        ang = (i / count) * 2.0 * math.pi + 0.35
        spd = spread * (0.55 + (i % 4) * 0.25)
        px = cx + math.cos(ang) * spd * dt
        py = cy + math.sin(ang) * spd * dt + 135.0 * dt * dt
        col = palette[i % len(palette)] if multicolor else color_rgb
        draw.ellipse([px - r, py - r, px + r, py + r], fill=col)


# ---------------------------------------------------------------------------
# CHARACTER DESIGN VARIATIONS
# ---------------------------------------------------------------------------
def draw_stickman(draw, x, y, phase=0.0, scale=1.0, state="run",
                  color=WHITE, stroke=9, style="classic", accent_rgb=(255, 208, 43), is_winner=False):
    hr = 17 * scale
    torso = 50 * scale
    leg = 44 * scale

    if state == "idle":
        bob = math.sin(phase * 2.2) * 2.0 * scale
        hip_y = y - leg + bob
        sh_y = hip_y - torso
        head_y = sh_y - hr - 3 * scale
        hip, sh = (x, hip_y), (x, sh_y)
        l_foot, r_foot = (x - 13 * scale, y), (x + 13 * scale, y)
        l_hand, r_hand = (sh[0] - 18 * scale, sh[1] + 28 * scale), (sh[0] + 18 * scale, sh[1] + 28 * scale)
    elif state == "celebrate":
        bob = abs(math.sin(phase * 6.0)) * 14 * scale
        hip_y = y - leg - bob
        sh_y = hip_y - torso
        head_y = sh_y - hr - 3 * scale
        hip, sh = (x, hip_y), (x, sh_y)
        l_foot, r_foot = (x - 14 * scale, y - bob * 0.4), (x + 14 * scale, y - bob * 0.4)
        l_hand, r_hand = (x - 28 * scale, sh_y - 32 * scale), (x + 28 * scale, sh_y - 32 * scale)
    elif state == "fall":
        hip_y = y - leg * 0.7
        sh_y = hip_y - torso * 0.85
        head_y = sh_y - hr - 2 * scale
        hip, sh = (x, hip_y), (x - 18 * scale, sh_y)
        w = math.sin(phase * 14.0) * 14 * scale
        l_foot, r_foot = (x + 20 * scale, y + w * 0.4), (x - 12 * scale, y - w * 0.4)
        l_hand = (sh[0] - 24 * scale, sh_y - 26 * scale + w * 0.3)
        r_hand = (sh[0] + 24 * scale, sh_y - 28 * scale - w * 0.3)
    else:
        s = math.sin(phase * 10.5)
        bob = abs(s) * 9 * scale
        lean = 15 * scale
        hip_y = y - leg * 0.94 - bob
        sh_y = hip_y - torso
        head_y = sh_y - hr - 3 * scale
        hip, sh = (x, hip_y), (x + lean, sh_y)
        l_foot = (x + s * 29 * scale, y - max(0.0, s) * 15 * scale)
        r_foot = (x - s * 29 * scale, y - max(0.0, -s) * 15 * scale)
        l_hand = (sh[0] - s * 27 * scale, sh[1] + 26 * scale)
        r_hand = (sh[0] + s * 27 * scale, sh[1] + 26 * scale)

    lw = max(2, int(stroke * scale))
    hx = sh[0] + (3 * scale if state == "run" else 0)
    trim = accent_rgb if is_winner else (180, 186, 200)

    if style == "cape":
        flap = math.sin(phase * 12.0) * 10 * scale
        cape_pts = [
            sh,
            (sh[0] - 42 * scale, sh[1] + 24 * scale + flap * 0.5),
            (sh[0] - 54 * scale, hip_y + 18 * scale - flap),
            (sh[0] - 22 * scale, hip_y + 4 * scale),
        ]
        draw.polygon(cape_pts, fill=trim)

    def _draw_joint_limb(p0, p1, bend_x):
        mx = (p0[0] + p1[0]) * 0.5 + bend_x * scale
        my = (p0[1] + p1[1]) * 0.5 - 3.0 * scale
        draw.line([p0, (mx, my)], fill=color, width=lw)
        draw.line([(mx, my), p1], fill=color, width=lw)
        jr = lw * 0.48
        draw.ellipse([mx - jr, my - jr, mx + jr, my + jr], fill=color)

    bend_dir = 7.0 if state == "run" else 3.0
    _draw_joint_limb(hip, l_foot, bend_dir)
    _draw_joint_limb(hip, r_foot, bend_dir)
    draw.line([hip, sh], fill=color, width=lw)
    _draw_joint_limb(sh, l_hand, -bend_dir * 0.7)
    _draw_joint_limb(sh, r_hand, -bend_dir * 0.7)
    draw.ellipse([hx - hr, head_y - hr, hx + hr, head_y + hr], fill=color)

    if style == "headband":
        draw.line([(hx - hr, head_y - 4 * scale), (hx + hr, head_y - 4 * scale)], fill=trim, width=max(3, int(5 * scale)))
        wave_y = math.sin(phase * 13.0) * 6 * scale
        draw.line([(hx - hr, head_y - 4 * scale), (hx - hr - 24 * scale, head_y - 9 * scale + wave_y)], fill=trim, width=4)
        draw.line([(hx - hr, head_y - 2 * scale), (hx - hr - 19 * scale, head_y + 4 * scale - wave_y)], fill=trim, width=3)
    elif style == "visor":
        draw.rectangle([hx - 2 * scale, head_y - 5 * scale, hx + hr + 2 * scale, head_y + 3 * scale], fill=trim)
    elif style == "crowned" and is_winner:
        cy = head_y - hr - 6 * scale
        crown = [
            (hx - 14 * scale, cy), (hx - 14 * scale, cy - 12 * scale),
            (hx - 5 * scale, cy - 5 * scale), (hx, cy - 16 * scale),
            (hx + 5 * scale, cy - 5 * scale), (hx + 14 * scale, cy - 12 * scale),
            (hx + 14 * scale, cy),
        ]
        draw.polygon(crown, fill=accent_rgb)
    elif style == "hooded":
        hood = [
            (hx - hr - 4 * scale, head_y + 4 * scale),
            (hx - hr - 8 * scale, head_y - hr + 2 * scale),
            (hx + 4 * scale, head_y - hr - 7 * scale),
            (hx + hr + 2 * scale, head_y - 4 * scale),
        ]
        draw.polygon(hood, fill=trim)
        draw.ellipse([hx + 4 * scale, head_y - 4 * scale, hx + 10 * scale, head_y + 2 * scale], fill=(12, 14, 18))


def draw_glow_disc(base_img, cx, cy, radius, color_rgb, alpha_strength):
    if alpha_strength <= 0.02:
        return
    r = int(radius)
    pad = int(r * 0.5)
    size = (r + pad) * 2
    overlay = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    c = size // 2
    a = int(clamp(alpha_strength, 0.0, 1.0) * 185)
    od.ellipse([c - r, c - r, c + r, c + r], fill=(color_rgb[0], color_rgb[1], color_rgb[2], a))
    overlay = overlay.filter(ImageFilter.GaussianBlur(radius=max(6, int(r * 0.45))))
    base_img.alpha_composite(overlay, (int(cx - c), int(cy - c)))


# ---------------------------------------------------------------------------
# LANE & SCENE RENDERER (supports 2-way and 3-way battles!)
# ---------------------------------------------------------------------------
def draw_scene_lane(img, draw, lane_idx, mode, y, scene_id, t, day_num,
                    char_x, char_y, char_state, phase, accent_rgb, label,
                    char_style, theme):
    is_winner = (lane_idx == mode - 1)
    scale = 1.18 if mode == 2 else 1.0
    ledge_body = tuple(theme["ledge"])
    ledge_top = tuple(theme["top"])

    y_left = y if scene_id != "steep_climb" else y + 36
    y_right = y if scene_id != "steep_climb" else y - 82

    draw.rectangle([0, y_left, LEFT_END, y_left + 125], fill=ledge_body)
    draw.rectangle([0, y_left, LEFT_END, y_left + 10], fill=ledge_top)

    end_top = accent_rgb if is_winner else ledge_top
    draw.rectangle([RIGHT_START, y_right, DESIGN_W, y_right + 145], fill=ledge_body)
    draw.rectangle([RIGHT_START, y_right, DESIGN_W, y_right + 12], fill=end_top)

    fail_t = CHAR1_FAIL_T2 if (mode == 2 and lane_idx == 0) else (CHAR1_FAIL_T3 if lane_idx == 0 else CHAR2_FAIL_T3)

    if scene_id == "falling_floor":
        n_tiles = 10
        tw = SPAN / n_tiles
        for i in range(n_tiles):
            tx = LEFT_END + i * tw + 3
            frac = i / max(1, n_tiles - 1)
            progress = clamp((char_x - LEFT_END) / SPAN)
            dropped = max(0.0, progress - frac - 0.06) * 400.0 if is_winner else 0.0
            if not is_winner and t > fail_t and i in ((3, 4) if lane_idx == 0 else (5, 6)):
                dropped = (t - fail_t) * 320.0
            if dropped < 155:
                tc = (46, 215, 110) if (lane_idx == 0 and i == 3 and t < fail_t) else TILE_TOP
                draw.rectangle([tx, y + dropped, tx + tw - 6, y + dropped + 22], fill=TILE_BODY)
                draw.rectangle([tx, y + dropped, tx + tw - 6, y + dropped + 6], fill=tc)

    elif scene_id == "burning_rope":
        burn_frac = clamp(t / ACTION_DURATION) * 0.88 if not is_winner else clamp((t - 2.0) / ACTION_DURATION) * 0.82
        burn_x = LEFT_END + SPAN * burn_frac
        pts = [(LEFT_END + SPAN * (s / 24.0), y + math.sin((s / 24.0) * math.pi) * 26.0) for s in range(25)]
        remaining = [p for p in pts if p[0] >= burn_x]
        if len(remaining) >= 2:
            draw.line(remaining, fill=(198, 152, 86), width=9)
        if LEFT_END < burn_x < RIGHT_START:
            ey = y + math.sin(burn_frac * math.pi) * 26.0
            draw.ellipse([burn_x - 16, ey - 18, burn_x + 16, ey + 14], fill=(255, 128, 22))
            draw.ellipse([burn_x - 8, ey - 11, burn_x + 8, ey + 6], fill=(255, 228, 84))

    elif scene_id == "rising_water":
        water_rise = clamp(t / ACTION_DURATION) * 68.0
        wy = y + 66 - water_rise
        draw.rectangle([LEFT_END, wy, RIGHT_START, y + 115], fill=(24, 96, 155))
        for wx in range(int(LEFT_END), int(RIGHT_START), 28):
            off = math.sin(t * 5.2 + wx * 0.06) * 4.0
            draw.ellipse([wx - 16, wy - 5 + off, wx + 16, wy + 7 + off], fill=(64, 172, 232))
        for i in range(6):
            px = LEFT_END + 35 + i * 124
            ph = 32 + i * 8
            draw.rectangle([px, y + 60 - ph, px + 56, y + 115], fill=TILE_BODY)
            draw.rectangle([px, y + 60 - ph, px + 56, y + 60 - ph + 7], fill=TILE_TOP)

    elif scene_id == "steep_climb":
        poly = [(LEFT_END, y_left), (RIGHT_START, y_right), (RIGHT_START, y_left + 120), (LEFT_END, y_left + 120)]
        draw.polygon(poly, fill=ledge_body)
        draw.line([(LEFT_END, y_left), (RIGHT_START, y_right)], fill=ledge_top, width=10)
        for k in range(5):
            wx = RIGHT_START - ((t * 360 + k * 190) % SPAN)
            wy = y - 140 + (k % 3) * 48
            draw.line([(wx, wy), (wx + 52, wy + 12)], fill=(120, 130, 148), width=3)

    elif scene_id == "breaking_bridge":
        n_panels = 8
        pw = SPAN / n_panels
        for i in range(n_panels):
            px = LEFT_END + i * pw + 4
            shattered = (not is_winner and t > fail_t and i in ((2, 3) if lane_idx == 0 else (4, 5)))
            if not shattered:
                fill_c = (48, 128, 152) if i % 2 == 0 else (38, 102, 128)
                draw.rectangle([px, y, px + pw - 8, y + 16], fill=fill_c)
                draw.rectangle([px, y, px + pw - 8, y + 4], fill=(150, 232, 250))
            else:
                fall_y = (t - fail_t) * 310.0
                if fall_y < 150:
                    draw.rectangle([px + 6, y + fall_y, px + pw * 0.48, y + fall_y + 14], fill=(120, 210, 235))
                    draw.rectangle([px + pw * 0.55, y + fall_y * 1.15, px + pw - 8, y + fall_y * 1.15 + 12], fill=(95, 185, 215))

    elif scene_id == "wall_breaker":
        draw.rectangle([LEFT_END, y, RIGHT_START, y + 20], fill=TILE_TOP)
        for wx in (340, 560, 770):
            if char_x <= wx + 18:
                draw.rectangle([wx - 18, y - 138, wx + 18, y], fill=(74, 78, 92))
                draw.rectangle([wx - 18, y - 138, wx + 18, y - 130], fill=(120, 126, 144))
            else:
                draw.rectangle([wx - 10, y - 14, wx + 12, y], fill=(82, 86, 102))
                draw.rectangle([wx + 16, y - 10, wx + 32, y], fill=(64, 68, 82))

    elif scene_id == "laser_gates":
        draw.rectangle([LEFT_END, y, RIGHT_START, y + 18], fill=TILE_TOP)
        beam_col = (56, 224, 255) if is_winner else (255, 168, 36)
        for gi, gx in enumerate((300, 460, 620, 780)):
            draw.rectangle([gx - 16, y - 164, gx + 16, y - 144], fill=(64, 70, 84))
            draw.rectangle([gx - 16, y - 10, gx + 16, y], fill=(64, 70, 84))
            cycle = math.sin(t * 3.6 + gi * 1.4)
            active = cycle > 0.25 if is_winner else cycle > -0.15
            if active:
                draw.line([(gx, y - 144), (gx, y - 10)], fill=beam_col, width=7)
                draw.line([(gx, y - 144), (gx, y - 10)], fill=WHITE, width=2)
            else:
                draw.ellipse([gx - 5, y - 140, gx + 5, y - 130], fill=beam_col)

    elif scene_id == "moving_trains":
        draw.rectangle([LEFT_END, y, RIGHT_START, y + 16], fill=(38, 42, 52))
        for rx in range(int(LEFT_END), int(RIGHT_START), 34):
            draw.rectangle([rx, y + 4, rx + 18, y + 16], fill=(78, 84, 98))
        draw.line([(LEFT_END, y + 2), (RIGHT_START, y + 2)], fill=(170, 178, 195), width=4)
        period = SPAN + 460.0
        tx = RIGHT_START + 120.0 - ((t * (280.0 + lane_idx * 40.0) + lane_idx * 240.0) % period)
        tw, th = 220, 86
        ty = y - th - 6
        if tx + tw > LEFT_END and tx < RIGHT_START:
            draw.rounded_rectangle([tx, ty, tx + tw, y - 6], radius=10, fill=(44, 52, 68), outline=(110, 122, 145), width=3)
            for wi in range(4):
                wx = tx + 24 + wi * 46
                draw.rectangle([wx, ty + 18, wx + 30, ty + 46], fill=(255, 212, 92))
            draw.polygon([(tx, ty + 52), (tx - 90, ty + 20), (tx - 90, y - 8)], fill=(95, 86, 52))
            for woff in (38, 80, tw - 80, tw - 38):
                draw.ellipse([tx + woff - 9, y - 15, tx + woff + 9, y + 3], fill=(22, 24, 30), outline=LIGHT_GRAY, width=2)

    elif scene_id == "collapsing_bridge":
        for sx in (LEFT_END - 8, RIGHT_START + 8):
            draw.rectangle([sx - 8, y - 150, sx + 8, y], fill=(78, 84, 98))
        cable_pts = [(LEFT_END, y - 144 + math.sin((i / 20.0) * math.pi) * 98.0) for i in range(21)]
        draw.line(cable_pts, fill=(130, 138, 154), width=4)
        n_planks = 12
        pw = SPAN / n_planks
        for i in range(n_planks):
            px = LEFT_END + i * pw + 3
            frac = i / max(1, n_planks - 1)
            prog = clamp((char_x - LEFT_END) / SPAN)
            drop = 0.0
            if is_winner and prog > frac + 0.08:
                drop = (prog - frac - 0.08) * 340.0
            elif not is_winner and t > fail_t and i in ((2, 3, 4) if lane_idx == 0 else (5, 6, 7)):
                drop = (t - fail_t) * 300.0
            if drop < 145:
                if drop < 10:
                    hy = y - 144 + math.sin(frac * math.pi) * 98.0
                    draw.line([(px + pw * 0.5, hy), (px + pw * 0.5, y)], fill=(96, 102, 118), width=2)
                draw.rectangle([px, y + drop, px + pw - 6, y + drop + 18], fill=(138, 96, 58))
                draw.rectangle([px, y + drop, px + pw - 6, y + drop + 5], fill=(182, 132, 82))

    elif scene_id == "spike_pit":
        pit_y = y + 88
        draw.rectangle([LEFT_END, pit_y, RIGHT_START, pit_y + 26], fill=(30, 34, 42))
        for sx in range(int(LEFT_END), int(RIGHT_START) - 10, 32):
            draw.polygon([(sx, pit_y), (sx + 16, pit_y - 46), (sx + 32, pit_y)], fill=(185, 192, 206))
        for i in range(6):
            lx = LEFT_END + 24 + i * 126
            draw.rectangle([lx, y, lx + 78, y + 16], fill=TILE_BODY)
            draw.rectangle([lx, y, lx + 78, y + 5], fill=accent_rgb if is_winner else TILE_TOP)

    elif scene_id == "rolling_boulder":
        draw.rectangle([LEFT_END, y, RIGHT_START, y + 20], fill=TILE_TOP)
        b_rad = 56
        bx = clamp(char_x - 165.0 + math.sin(t * 2.2) * 14.0, LEFT_END - 40.0, RIGHT_START - 120.0)
        by = y - b_rad
        draw.ellipse([bx - b_rad, by - b_rad, bx + b_rad, by + b_rad], fill=(92, 96, 108), outline=(145, 152, 168), width=4)
        ang = t * 5.0
        for k in range(3):
            a = ang + k * (2.0 * math.pi / 3.0)
            draw.line([
                (bx + math.cos(a) * b_rad * 0.25, by + math.sin(a) * b_rad * 0.25),
                (bx + math.cos(a) * b_rad * 0.85, by + math.sin(a) * b_rad * 0.85),
            ], fill=(54, 58, 68), width=5)

    elif scene_id == "moving_platforms":
        for i in range(5):
            px = LEFT_END + 28 + i * 148
            drift = math.sin(t * (2.2 + i * 0.35) + i * 1.2) * 32.0
            py = y + drift
            draw.rectangle([px, py, px + 104, py + 18], fill=(52, 58, 72))
            draw.rectangle([px, py, px + 104, py + 6], fill=accent_rgb if is_winner else (130, 198, 250))
            draw.rectangle([px + 22, py + 18, px + 82, py + 24], fill=(64, 156, 224))

    # Glow aura + speed trails behind winning runner
    if is_winner:
        strength = lerp(0.30, 0.96, clamp((day_num - 1) / 364.0))
        rad = lerp(54.0, 106.0, clamp((day_num - 1) / 364.0)) * scale
        draw_glow_disc(img, char_x, char_y - 52 * scale, rad, accent_rgb, strength)
        if char_state == "run" and t > 14.0:
            for tr in (1, 2):
                draw_stickman(
                    draw, char_x - tr * 24, char_y, phase=phase - tr * 0.14, scale=scale,
                    state=char_state, color=(accent_rgb[0] // 2, accent_rgb[1] // 2, accent_rgb[2] // 2),
                    stroke=5, style="classic", accent_rgb=accent_rgb, is_winner=False,
                )

    draw_stickman(
        draw, char_x, char_y, phase=phase, scale=scale, state=char_state,
        color=WHITE, stroke=9, style=char_style, accent_rgb=accent_rgb, is_winner=is_winner,
    )

    if not is_winner:
        fx = 520 if mode == 2 else (390 if lane_idx == 0 else 600)
        draw_particles(draw, fx, y - 35, t, fail_t, (255, 165, 58), count=16, spread=130.0)
    else:
        draw_particles(draw, 995, y - 90, t, WINNER_FINISH_T, accent_rgb, count=30, spread=185.0, multicolor=True)

    # Expressive mini speech bubble on characters for personality & humor!
    btxt = None
    if not is_winner and t < fail_t and 2.5 < t < 7.0 and lane_idx == 0:
        btxt = "Easy!"
    elif not is_winner and fail_t - 1.2 < t < fail_t:
        btxt = "Wait..!"
    elif is_winner and 12.0 < t < 16.5:
        btxt = "Keep going!"
    elif is_winner and t >= WINNER_FINISH_T:
        btxt = "MADE IT!"
    if btxt:
        fb = ImageFont.truetype(FONT_BOLD, 22)
        bb = draw.textbbox((0, 0), btxt, font=fb)
        bw_t = bb[2] - bb[0]
        bx = clamp(char_x - bw_t // 2, 30, DESIGN_W - bw_t - 50)
        by = char_y - (188 * scale)
        draw.rounded_rectangle([bx - 12, by - 6, bx + bw_t + 12, by + 30], radius=14, fill=(18, 22, 30), outline=accent_rgb if is_winner else LIGHT_GRAY, width=2)
        draw.text((bx, by), btxt, font=fb, fill=accent_rgb if is_winner else WHITE)

    # Lane label + live progress badge
    font_lbl = ImageFont.truetype(FONT_BOLD, 40 if mode == 2 else 34)
    font_stat = ImageFont.truetype(FONT_BOLD, 28 if mode == 2 else 26)
    lbl_col = accent_rgb if is_winner else LIGHT_GRAY
    y_lbl = y - (226 if mode == 2 else 204)
    draw.text((48, y_lbl), label, font=font_lbl, fill=lbl_col)

    pct = int(clamp((char_x - LEFT_END) / SPAN) * 100)
    if not is_winner and t >= fail_t:
        stat_txt, stat_col = f"OUT • DAY {continuous_day(fail_t)}", (255, 165, 58)
    elif is_winner and t >= WINNER_FINISH_T:
        stat_txt, stat_col = "WINNER • 100%", accent_rgb
    else:
        stat_txt, stat_col = f"{pct}%", (accent_rgb if is_winner else MUTED_GRAY)
    sw = draw.textlength(stat_txt, font=font_stat)
    draw.text((DESIGN_W - 48 - sw, y_lbl + 6), stat_txt, font=font_stat, fill=stat_col)


def compute_char_motion(lane_idx, mode, scene_id, t):
    lane_ys = LANE_YS_2 if mode == 2 else LANE_YS_3
    base_y = lane_ys[lane_idx]

    def ground_y(px):
        if scene_id == "steep_climb":
            u = clamp((px - LEFT_END) / SPAN)
            return lerp(base_y + 36, base_y - 82, u)
        elif scene_id == "burning_rope":
            u = clamp((px - LEFT_END) / SPAN)
            if LEFT_END < px < RIGHT_START:
                return base_y + math.sin(u * math.pi) * 26.0
        return base_y

    if mode == 2:
        if lane_idx == 0:
            # Exciting early lead comeback twist!
            if t < 9.5:
                x = lerp(95, 520, ease_out_cubic(t / 9.5))
                return x, ground_y(x), "run", t * 1.15
            elif t < CHAR1_FAIL_T2:
                return 520, ground_y(520), "celebrate", t
            else:
                return 520, ground_y(520) + min((t - CHAR1_FAIL_T2) * 320.0, 145.0), "fall", t
        else:
            if t < WINNER_FINISH_T:
                x = lerp(95, 995, smoothstep(t / WINNER_FINISH_T))
                return x, ground_y(x), "run", t * 1.25
            return 995, ground_y(995), "celebrate", t

    # 3-person battle
    if lane_idx == 0:
        if t < 6.2:
            x = lerp(95, 390, ease_out_cubic(t / 6.2))
            return x, ground_y(x), "run", t
        elif t < CHAR1_FAIL_T3:
            return 390, ground_y(390), "celebrate", t
        else:
            return 390, ground_y(390) + min((t - CHAR1_FAIL_T3) * 320.0, 125.0), "fall", t

    if lane_idx == 1:
        if t < CHAR2_FAIL_T3:
            x = lerp(95, 600, smoothstep(t / CHAR2_FAIL_T3))
            return x, ground_y(x), "run", t * 0.95
        else:
            return 600, ground_y(600) + min((t - CHAR2_FAIL_T3) * 310.0, 125.0), "fall", t

    if t < WINNER_FINISH_T:
        x = lerp(95, 995, smoothstep(t / WINNER_FINISH_T))
        return x, ground_y(x), "run", t * 1.25
    return 995, ground_y(995), "celebrate", t


def render_frame(t, plan, out_w, out_h):
    accent_rgb = tuple(plan["accent_rgb"])
    words = plan["words"]
    mode = len(words)
    scene_id = plan["scene"]
    thoughts = plan["thoughts"]
    char_style = plan.get("character_style", "classic")
    theme = plan.get("theme") or {
        "id": "obsidian_grid",
        "pattern": "grid",
        "bg": [7, 8, 11],
        "grid": [22, 26, 36],
        "ledge": [24, 26, 32],
        "top": [74, 78, 90],
    }
    brand = os.environ.get("CHANNEL_BRAND", "MOTO STICKERS")

    img = Image.new("RGBA", (DESIGN_W, DESIGN_H), tuple(theme["bg"]) + (255,))
    draw = ImageDraw.Draw(img)
    draw_themed_background(draw, theme, t, accent_rgb)
    # Soft colorful atmospheric horizon glow for richer depth
    draw_glow_disc(img, DESIGN_W // 2, 160, 320, accent_rgb, 0.14)
    draw_glow_disc(img, DESIGN_W // 2, DESIGN_H - 120, 260, accent_rgb, 0.10)

    font_sub = ImageFont.truetype(FONT_BOLD, 32)
    font_hud = ImageFont.truetype(FONT_DISPLAY, 86)
    font_brand = ImageFont.truetype(FONT_BOLD, 24)
    font_flash = ImageFont.truetype(FONT_DISPLAY, 58)

    if t >= ACTION_DURATION:
        # Final engagement card — ZERO glow/blur/shadow on solid accent "YOU"!
        f_big = ImageFont.truetype(FONT_DISPLAY, 130)
        b1 = draw.textbbox((0, 0), "WHICH ONE", font=f_big)
        draw.text(((DESIGN_W - (b1[2] - b1[0])) // 2, 680), "WHICH ONE", font=f_big, fill=WHITE)

        wa = draw.textlength("ARE ", font=f_big)
        wb = draw.textlength("YOU", font=f_big)
        wc = draw.textlength("?", font=f_big)
        x_start = (DESIGN_W - (wa + wb + wc)) // 2
        draw.text((x_start, 825), "ARE ", font=f_big, fill=WHITE)
        draw.text((x_start + wa, 825), "YOU", font=f_big, fill=accent_rgb)  # SOLID, NO GLOW
        draw.text((x_start + wa + wb, 825), "?", font=f_big, fill=WHITE)

        bc = draw.textbbox((0, 0), "COMMENT YOURS BELOW", font=font_sub)
        draw.text(((DESIGN_W - (bc[2] - bc[0])) // 2, 1020), "COMMENT YOURS BELOW", font=font_sub, fill=MUTED_GRAY)

        pill_str = "   •   ".join(words)
        bp = draw.textbbox((0, 0), pill_str, font=font_sub)
        draw.text(((DESIGN_W - (bp[2] - bp[0])) // 2, 1100), pill_str, font=font_sub, fill=LIGHT_GRAY)

        lesson = plan.get("lesson", "")
        if lesson:
            f_les = ImageFont.truetype(FONT_BOLD, 30)
            bl = draw.textbbox((0, 0), lesson, font=f_les)
            draw.text(((DESIGN_W - (bl[2] - bl[0])) // 2, 1175), lesson, font=f_les, fill=accent_rgb)

        # Crisp SUBSCRIBE FOR MORE pill button
        sub_txt = "SUBSCRIBE FOR MORE"
        f_sub_btn = ImageFont.truetype(FONT_DISPLAY, 46)
        bs = draw.textbbox((0, 0), sub_txt, font=f_sub_btn)
        sw_btn = bs[2] - bs[0]
        bx0 = (DESIGN_W - sw_btn) // 2 - 48
        bx1 = (DESIGN_W + sw_btn) // 2 + 48
        by0, by1 = 1280, 1368
        draw.rounded_rectangle([bx0, by0, bx1, by1], radius=44, fill=accent_rgb)
        draw.text(((DESIGN_W - sw_btn) // 2, by0 + 18), sub_txt, font=f_sub_btn, fill=(10, 12, 16))
    else:
        day_num = continuous_day(t)
        day_lbl = f"DAY {day_num}"
        for ms in (100, 200, 300, 365):
            if abs(day_num - ms) <= 6:
                mp = clamp(1.0 - abs(day_num - ms) / 6.0)
                rr = int(58 + (1.0 - mp) * 70)
                draw.ellipse([DESIGN_W // 2 - rr, 108 - rr, DESIGN_W // 2 + rr, 108 + rr], outline=accent_rgb, width=max(2, int(6 * mp)))
                break
        bd = draw.textbbox((0, 0), day_lbl, font=font_hud)
        draw.text(((DESIGN_W - (bd[2] - bd[0])) // 2, 62), day_lbl, font=font_hud, fill=accent_rgb)

        # Progress bar Day 1 -> 365
        bar_x0, bar_x1, bar_y = 140, DESIGN_W - 140, 168
        draw.rounded_rectangle([bar_x0, bar_y, bar_x1, bar_y + 12], radius=6, fill=(40, 44, 56))
        fill_x = int(lerp(bar_x0, bar_x1, clamp((day_num - 1) / 364.0)))
        if fill_x > bar_x0 + 6:
            draw.rounded_rectangle([bar_x0, bar_y, fill_x, bar_y + 12], radius=6, fill=accent_rgb)

        header = "  vs  ".join(words)
        fh = ImageFont.truetype(FONT_DISPLAY, 68 if mode == 2 else 62)
        bh = draw.textbbox((0, 0), header, font=fh)
        draw.text(((DESIGN_W - (bh[2] - bh[0])) // 2, 198), header, font=fh, fill=WHITE)

        real_life = plan.get("real_life", "")
        if t < 3.2:
            thought = "WHO SURVIVES ALL 365 DAYS?"
        elif day_num < 140:
            thought = thoughts.get("day1", "Start moving.")
        elif day_num < 285 and real_life:
            thought = real_life
        else:
            thought = plan.get("lesson", thoughts.get("day365", "KEEP MOVING."))

        f_thought = ImageFont.truetype(FONT_BOLD, 26 if len(thought) > 36 else 32)
        bt = draw.textbbox((0, 0), thought, font=f_thought)
        draw.text(((DESIGN_W - (bt[2] - bt[0])) // 2, 284), thought, font=f_thought, fill=LIGHT_GRAY)
        draw.line([(60, 354), (DESIGN_W - 60, 354)], fill=tuple(theme["grid"]), width=3)

        # Impact callout banner right on eliminations & finish
        flash_text, flash_col = None, WHITE
        if mode == 2 and CHAR1_FAIL_T2 <= t < CHAR1_FAIL_T2 + 1.35:
            flash_text, flash_col = f"{words[0]} ELIMINATED!", (255, 165, 58)
        elif mode == 3 and CHAR1_FAIL_T3 <= t < CHAR1_FAIL_T3 + 1.25:
            flash_text, flash_col = f"{words[0]} OUT!", (255, 165, 58)
        elif mode == 3 and CHAR2_FAIL_T3 <= t < CHAR2_FAIL_T3 + 1.25:
            flash_text, flash_col = "ONLY 1 LEFT!", accent_rgb
        elif WINNER_FINISH_T <= t < ACTION_DURATION:
            flash_text, flash_col = f"{words[-1]} WINS!", accent_rgb

        if flash_text:
            bf = draw.textbbox((0, 0), flash_text, font=font_flash)
            draw.text(((DESIGN_W - (bf[2] - bf[0])) // 2, 386), flash_text, font=font_flash, fill=flash_col)

        lane_ys = LANE_YS_2 if mode == 2 else LANE_YS_3
        for idx in range(mode):
            cx, cy, cstate, cphase = compute_char_motion(idx, mode, scene_id, t)
            draw_scene_lane(
                img, draw, idx, mode, lane_ys[idx], scene_id, t, day_num,
                cx, cy, cstate, cphase, accent_rgb, words[idx],
                char_style, theme,
            )

    if t < ACTION_DURATION:
        ry = DESIGN_H - 132
        rx0, rx1 = 140, DESIGN_W - 140
        draw.line([(rx0, ry), (rx1, ry)], fill=(48, 54, 68), width=6)
        for ridx in range(mode):
            rcx, _, _, _ = compute_char_motion(ridx, mode, scene_id, t)
            u = clamp((rcx - LEFT_END) / SPAN)
            dot_x = int(lerp(rx0, rx1, u))
            dot_c = accent_rgb if ridx == mode - 1 else (160, 168, 184)
            dr = 11 if ridx == mode - 1 else 8
            draw.ellipse([dot_x - dr, ry - dr, dot_x + dr, ry + dr], fill=dot_c)

    bw = draw.textlength(brand, font=font_brand)
    draw.text(((DESIGN_W - bw) // 2, DESIGN_H - 68), brand, font=font_brand, fill=(95, 100, 112))

    # Subtle camera micro-shake on eliminations for punchy impact!
    rgb = img.convert("RGB")
    fail_times = [CHAR1_FAIL_T2] if mode == 2 else [CHAR1_FAIL_T3, CHAR2_FAIL_T3]
    for ft in fail_times:
        if ft <= t < ft + 0.30:
            amp = int((1.0 - (t - ft) / 0.30) * 14)
            dx = int(math.sin(t * 72.0) * amp)
            dy = int(math.cos(t * 64.0) * amp)
            canvas = Image.new("RGB", (DESIGN_W, DESIGN_H), tuple(theme["bg"]))
            canvas.paste(rgb, (dx, dy))
            rgb = canvas
            break

    if (out_w, out_h) != (DESIGN_W, DESIGN_H):
        rgb = rgb.resize((out_w, out_h), Image.Resampling.LANCZOS)
    return rgb


def render_video(plan_path: str, full_hd: bool = False) -> None:
    with open(plan_path, "r", encoding="utf-8") as f:
        plan = json.load(f)

    mode = len(plan["words"])
    out_dir = os.path.dirname(plan_path) or "out"
    os.makedirs(out_dir, exist_ok=True)
    wav_path = os.path.join(out_dir, "soundtrack.wav")
    mp4_path = os.path.join(out_dir, "short.mp4")
    preview_path = os.path.join(out_dir, "preview.jpg")

    out_w, out_h = (1080, 1920) if full_hd else (720, 1280)
    print(f"[render] {mode}-way | scene='{plan['scene']}' char='{plan.get('character_style', 'classic')}' theme='{(plan.get('theme') or {}).get('id', 'obsidian_grid')}'")
    build_soundtrack(wav_path, plan["scene"], mode)

    cmd = [
        "ffmpeg", "-y",
        "-f", "rawvideo", "-pix_fmt", "rgb24",
        "-s", f"{out_w}x{out_h}", "-r", str(FPS), "-i", "-",
        "-i", wav_path,
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
        "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k",
        "-shortest", "-movflags", "+faststart",
        mp4_path,
    ]
    print(f"[render] Encoding {TOTAL_FRAMES} frames ({out_w}x{out_h}) -> {mp4_path}")
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.DEVNULL)

    sample_times = {1.5, 6.0, 9.0, 14.8, 19.3, 22.8, 25.4, 28.5}
    sample_frames = []
    for fi in range(TOTAL_FRAMES):
        t = fi / FPS
        frame = render_frame(t, plan, out_w, out_h)
        proc.stdin.write(frame.tobytes())
        if any(abs(t - st) < (0.5 / FPS) for st in sample_times):
            sample_frames.append(frame.resize((270, 480), Image.Resampling.BILINEAR))

    proc.stdin.close()
    rc = proc.wait()
    if rc != 0:
        raise RuntimeError(f"ffmpeg failed with exit code {rc}")

    if sample_frames:
        sheet = Image.new("RGB", (270 * 4, 480 * 2), (7, 8, 11))
        for i, sf in enumerate(sample_frames[:8]):
            sheet.paste(sf, ((i % 4) * 270, (i // 4) * 480))
        sheet.save(preview_path, quality=88)

    print(f"[render] Done! Video: {mp4_path} | Preview: {preview_path}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--plan", required=True, help="Path to JSON plan file")
    ap.add_argument("--full", action="store_true", help="Render 1080x1920 Full HD")
    args = ap.parse_args()
    render_video(args.plan, full_hd=args.full)
