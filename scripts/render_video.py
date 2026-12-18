#!/usr/bin/env python3
"""
Multi-scene vertical 9:16 stickman Short renderer for Moto Stickers.
Supports 12 distinct visual scene archetypes driven by a JSON plan:
  falling_floor, burning_rope, rising_water, steep_climb, breaking_bridge,
  wall_breaker, laser_gates, moving_trains, collapsing_bridge, spike_pit,
  rolling_boulder, moving_platforms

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
TOTAL_DURATION = 36.0
TOTAL_FRAMES = int(round(TOTAL_DURATION * FPS))
SAMPLE_RATE = 44100

BG_COLOR = (7, 8, 11)
WHITE = (248, 248, 246)
LIGHT_GRAY = (210, 212, 216)
MUTED_GRAY = (145, 148, 155)
LEDGE_TOP = (74, 78, 90)
LEDGE_BODY = (24, 26, 32)
TILE_TOP = (102, 108, 122)
TILE_BODY = (46, 50, 58)

# Timeline segments (36.0 s — snappy YouTube Shorts pacing)
SEGMENTS = [
    (0.0, 10.0, "scene", "DAY 1", 1),
    (10.0, 11.4, "card", "30 DAYS LATER", 30),
    (11.4, 18.0, "scene", "DAY 30", 30),
    (18.0, 19.4, "card", "100 DAYS LATER", 100),
    (19.4, 26.0, "scene", "DAY 100", 100),
    (26.0, 27.4, "card", "365 DAYS LATER", 365),
    (27.4, 33.0, "scene", "DAY 365", 365),
    (33.0, 36.0, "end", "WHICH ONE ARE YOU?", 365),
]

LANE_YS = [760.0, 1140.0, 1520.0]
LEFT_END = 160.0
RIGHT_START = 920.0
SPAN = RIGHT_START - LEFT_END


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


def get_segment(t):
    for s0, s1, kind, label, day in SEGMENTS:
        if s0 <= t < s1:
            return s0, s1, kind, label, day
    return SEGMENTS[-1]


# ---------------------------------------------------------------------------
# AUDIO SYNTHESIS (fast, clean procedural SFX)
# ---------------------------------------------------------------------------
def build_soundtrack(wav_path: str, scene_id: str) -> None:
    os.makedirs(os.path.dirname(wav_path), exist_ok=True)
    n = int(TOTAL_DURATION * SAMPLE_RATE)
    buf = np.zeros(n, dtype=np.float32)
    rng = np.random.default_rng(abs(hash(scene_id)) % (2**31))

    def add_tone(t0, dur, freq0, freq1=None, amp=0.18, decay=4.0):
        i0 = max(0, int(t0 * SAMPLE_RATE))
        length = int(dur * SAMPLE_RATE)
        i1 = min(n, i0 + length)
        if i1 <= i0:
            return
        ts = np.arange(i1 - i0, dtype=np.float32) / SAMPLE_RATE
        if freq1 is None:
            phase = 2.0 * math.pi * freq0 * ts
        else:
            freqs = np.linspace(freq0, freq1, i1 - i0, dtype=np.float32)
            phase = 2.0 * math.pi * np.cumsum(freqs) / SAMPLE_RATE
        env = np.exp(-decay * ts) * np.minimum(1.0, ts / 0.01)
        buf[i0:i1] += amp * np.sin(phase) * env

    def add_noise_burst(t0, dur, amp=0.14, decay=8.0):
        i0 = max(0, int(t0 * SAMPLE_RATE))
        length = int(dur * SAMPLE_RATE)
        i1 = min(n, i0 + length)
        if i1 <= i0:
            return
        ts = np.arange(i1 - i0, dtype=np.float32) / SAMPLE_RATE
        noise = rng.standard_normal(i1 - i0).astype(np.float32)
        env = np.exp(-decay * ts)
        buf[i0:i1] += amp * noise * env

    # Subtle pulsing ambient tick through scenes
    for step in range(int(TOTAL_DURATION * 2)):
        t = step * 0.5
        _, _, kind, _, _ = get_segment(t)
        if kind == "scene":
            add_tone(t, 0.06, 95 if step % 2 == 0 else 72, None, amp=0.055, decay=32.0)

    # Time-jump card whooshes & deep bass hit
    for ct in (10.0, 18.0, 26.0):
        add_noise_burst(ct, 0.45, amp=0.16, decay=5.5)
        add_tone(ct + 0.02, 0.7, 130, 52, amp=0.22, decay=3.5)

    # Char 1 fails (~8.4s), Char 2 fails (~19.8s), Char 3 wins (~31.2s)
    add_tone(8.4, 0.65, 320, 75, amp=0.22, decay=3.2)
    add_noise_burst(8.4, 0.35, amp=0.16, decay=6.0)

    add_tone(19.8, 0.7, 290, 68, amp=0.24, decay=3.0)
    add_noise_burst(19.8, 0.4, amp=0.18, decay=5.0)

    # Victory golden chord
    for freq in (261.63, 329.63, 392.0, 523.25):
        add_tone(31.2, 1.8, freq, freq * 1.002, amp=0.11, decay=1.4)

    # End card ping
    add_tone(33.0, 1.2, 523.25, 261.63, amp=0.16, decay=2.2)

    peak = float(np.max(np.abs(buf)))
    if peak > 0.85:
        buf *= 0.82 / peak
    pcm = (buf * 32767.0).astype(np.int16)
    with wave.open(wav_path, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(pcm.tobytes())


# ---------------------------------------------------------------------------
# DRAWING HELPERS
# ---------------------------------------------------------------------------
def draw_stickman(draw, x, y, phase=0.0, scale=1.0, state="run",
                  color=WHITE, stroke=9, tilt=0.0):
    """Draw a crisp bold 2D stick figure with feet anchored at (x, y)."""
    hr = 17 * scale
    torso = 50 * scale
    leg = 44 * scale
    arm = 38 * scale

    if state == "idle":
        bob = math.sin(phase * 2.2) * 2.0 * scale
        hip_y = y - leg + bob
        sh_y = hip_y - torso
        head_y = sh_y - hr - 3 * scale
        hip = (x, hip_y)
        sh = (x + tilt * 12 * scale, sh_y)
        l_foot = (x - 13 * scale, y)
        r_foot = (x + 13 * scale, y)
        l_hand = (sh[0] - 18 * scale, sh[1] + 28 * scale)
        r_hand = (sh[0] + 18 * scale, sh[1] + 28 * scale)
    elif state == "celebrate":
        bob = abs(math.sin(phase * 5.0)) * 12 * scale
        hip_y = y - leg - bob
        sh_y = hip_y - torso
        head_y = sh_y - hr - 3 * scale
        hip = (x, hip_y)
        sh = (x, sh_y)
        l_foot = (x - 14 * scale, y - bob * 0.4)
        r_foot = (x + 14 * scale, y - bob * 0.4)
        l_hand = (x - 28 * scale, sh_y - 30 * scale)
        r_hand = (x + 28 * scale, sh_y - 30 * scale)
    elif state == "fall":
        hip_y = y - leg * 0.7
        sh_y = hip_y - torso * 0.85
        head_y = sh_y - hr - 2 * scale
        hip = (x, hip_y)
        sh = (x - 18 * scale, sh_y)
        w = math.sin(phase * 14.0) * 14 * scale
        l_foot = (x + 20 * scale, y + w * 0.4)
        r_foot = (x - 12 * scale, y - w * 0.4)
        l_hand = (sh[0] - 24 * scale, sh_y - 26 * scale + w * 0.3)
        r_hand = (sh[0] + 24 * scale, sh_y - 28 * scale - w * 0.3)
    else:  # run / climb
        s = math.sin(phase * 9.5)
        bob = abs(s) * 9 * scale
        lean = 14 * scale + tilt * 12 * scale
        hip_y = y - leg * 0.94 - bob
        sh_y = hip_y - torso
        head_y = sh_y - hr - 3 * scale
        hip = (x, hip_y)
        sh = (x + lean, sh_y)
        l_foot = (x + s * 28 * scale, y - max(0.0, s) * 14 * scale)
        r_foot = (x - s * 28 * scale, y - max(0.0, -s) * 14 * scale)
        l_hand = (sh[0] - s * 26 * scale, sh[1] + 26 * scale)
        r_hand = (sh[0] + s * 26 * scale, sh[1] + 26 * scale)

    lw = max(2, int(stroke * scale))
    # Limbs
    draw.line([hip, l_foot], fill=color, width=lw)
    draw.line([hip, r_foot], fill=color, width=lw)
    draw.line([hip, sh], fill=color, width=lw)
    draw.line([sh, l_hand], fill=color, width=lw)
    draw.line([sh, r_hand], fill=color, width=lw)
    hx = sh[0] + (3 * scale if state == "run" else 0)
    draw.ellipse([hx - hr, head_y - hr, hx + hr, head_y + hr], fill=color)


def draw_glow_disc(base_img, cx, cy, radius, color_rgb, alpha_strength):
    """Draw a soft radial glow behind the 3rd extreme stickman."""
    if alpha_strength <= 0.02:
        return
    r = int(radius)
    pad = int(r * 0.5)
    size = (r + pad) * 2
    overlay = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    c = size // 2
    a = int(clamp(alpha_strength, 0.0, 1.0) * 175)
    od.ellipse([c - r, c - r, c + r, c + r], fill=(color_rgb[0], color_rgb[1], color_rgb[2], a))
    overlay = overlay.filter(ImageFilter.GaussianBlur(radius=max(6, int(r * 0.45))))
    base_img.alpha_composite(overlay, (int(cx - c), int(cy - c)))


def draw_scene_lane(img, draw, lane_idx, y, scene_id, t, seg_day,
                    char_x, char_y, char_state, phase, accent_rgb, label):
    """Render one horizontal lane tailored to the active scene archetype."""
    # Start & end ledges
    y_left = y if scene_id != "steep_climb" else y + 36
    y_right = y if scene_id != "steep_climb" else y - 82

    draw.rectangle([0, y_left, LEFT_END, y_left + 120], fill=LEDGE_BODY)
    draw.rectangle([0, y_left, LEFT_END, y_left + 10], fill=LEDGE_TOP)

    end_top = accent_rgb if lane_idx == 2 else LEDGE_TOP
    draw.rectangle([RIGHT_START, y_right, DESIGN_W, y_right + 140], fill=LEDGE_BODY)
    draw.rectangle([RIGHT_START, y_right, DESIGN_W, y_right + 12], fill=end_top)

    if scene_id == "falling_floor":
        n_tiles = 10
        tw = SPAN / n_tiles
        for i in range(n_tiles):
            tx = LEFT_END + i * tw + 3
            frac = i / max(1, n_tiles - 1)
            progress = clamp((char_x - LEFT_END) / SPAN)
            dropped = max(0.0, progress - frac - 0.06) * 420.0 if lane_idx == 2 else 0.0
            if lane_idx == 0 and t > 8.4 and i in (3, 4):
                dropped = (t - 8.4) * 320.0
            if lane_idx == 1 and t > 19.8 and i in (4, 5, 6):
                dropped = (t - 19.8) * 300.0
            if dropped < 180:
                tc = (46, 215, 110) if (lane_idx == 0 and i == 3 and t < 8.4) else TILE_TOP
                draw.rectangle([tx, y + dropped, tx + tw - 6, y + dropped + 22], fill=TILE_BODY)
                draw.rectangle([tx, y + dropped, tx + tw - 6, y + dropped + 6], fill=tc)

    elif scene_id == "burning_rope":
        burn_frac = clamp(t / 32.0) * 0.88 if lane_idx != 2 else clamp((t - 26.5) / 8.0) * 0.72
        burn_x = LEFT_END + SPAN * burn_frac
        pts = []
        for s in range(25):
            u = s / 24.0
            px = LEFT_END + SPAN * u
            sag = math.sin(u * math.pi) * 26.0
            pts.append((px, y + sag))
        # Draw remaining rope
        remaining = [p for p in pts if p[0] >= burn_x]
        if len(remaining) >= 2:
            draw.line(remaining, fill=(198, 152, 86), width=9)
        # Burning ember tip
        if LEFT_END < burn_x < RIGHT_START:
            ey = y + math.sin(burn_frac * math.pi) * 26.0
            draw.ellipse([burn_x - 16, ey - 18, burn_x + 16, ey + 14], fill=(255, 128, 22))
            draw.ellipse([burn_x - 8, ey - 11, burn_x + 8, ey + 6], fill=(255, 228, 84))

    elif scene_id == "rising_water":
        water_rise = clamp((t % 10.0) / 10.0) * 58.0 + (seg_day / 365.0) * 22.0
        wy = y + 60 - water_rise
        draw.rectangle([LEFT_END, wy, RIGHT_START, y + 115], fill=(24, 96, 155))
        # Animated wave crest
        for wx in range(int(LEFT_END), int(RIGHT_START), 28):
            off = math.sin(t * 5.0 + wx * 0.06) * 4.0
            draw.ellipse([wx - 16, wy - 5 + off, wx + 16, wy + 7 + off], fill=(64, 172, 232))
        # Stepping pillars
        for i in range(6):
            px = LEFT_END + 35 + i * 124
            ph = 32 + i * 8
            draw.rectangle([px, y + 60 - ph, px + 56, y + 115], fill=TILE_BODY)
            draw.rectangle([px, y + 60 - ph, px + 56, y + 60 - ph + 7], fill=TILE_TOP)

    elif scene_id == "steep_climb":
        poly = [(LEFT_END, y_left), (RIGHT_START, y_right), (RIGHT_START, y_left + 120), (LEFT_END, y_left + 120)]
        draw.polygon(poly, fill=(28, 30, 38))
        draw.line([(LEFT_END, y_left), (RIGHT_START, y_right)], fill=TILE_TOP, width=10)
        # Wind streaks
        for k in range(5):
            wx = RIGHT_START - ((t * 320 + k * 190) % SPAN)
            wy = y - 140 + (k % 3) * 48
            draw.line([(wx, wy), (wx + 52, wy + 12)], fill=(120, 130, 148), width=3)

    elif scene_id == "breaking_bridge":
        n_panels = 8
        pw = SPAN / n_panels
        for i in range(n_panels):
            px = LEFT_END + i * pw + 4
            frac = i / max(1, n_panels - 1)
            shattered = (
                (lane_idx == 0 and t > 8.4 and i in (2, 3))
                or (lane_idx == 1 and t > 19.8 and i in (4, 5))
            )
            if not shattered:
                fill_c = (48, 128, 152) if i % 2 == 0 else (38, 102, 128)
                draw.rectangle([px, y, px + pw - 8, y + 16], fill=fill_c)
                draw.rectangle([px, y, px + pw - 8, y + 4], fill=(150, 232, 250))
            else:
                fall_y = (t - (8.4 if lane_idx == 0 else 19.8)) * 310.0
                if fall_y < 180:
                    draw.rectangle([px + 6, y + fall_y, px + pw * 0.48, y + fall_y + 14], fill=(120, 210, 235))
                    draw.rectangle([px + pw * 0.55, y + fall_y * 1.15, px + pw - 8, y + fall_y * 1.15 + 12], fill=(95, 185, 215))

    elif scene_id == "wall_breaker":
        draw.rectangle([LEFT_END, y, RIGHT_START, y + 20], fill=TILE_TOP)
        for wi, wx in enumerate((340, 560, 770)):
            broken = (char_x > wx + 18)
            if not broken:
                draw.rectangle([wx - 18, y - 138, wx + 18, y], fill=(74, 78, 92))
                draw.rectangle([wx - 18, y - 138, wx + 18, y - 130], fill=(120, 126, 144))
            else:
                # Rubble chunks on floor
                draw.rectangle([wx - 10, y - 14, wx + 12, y], fill=(82, 86, 102))
                draw.rectangle([wx + 16, y - 10, wx + 32, y], fill=(64, 68, 82))

    elif scene_id == "laser_gates":
        draw.rectangle([LEFT_END, y, RIGHT_START, y + 18], fill=TILE_TOP)
        beam_col = (255, 168, 36) if lane_idx != 2 else (56, 224, 255)
        for gi, gx in enumerate((300, 460, 620, 780)):
            # Emitter housing top & bottom
            draw.rectangle([gx - 16, y - 164, gx + 16, y - 144], fill=(64, 70, 84))
            draw.rectangle([gx - 16, y - 10, gx + 16, y], fill=(64, 70, 84))
            cycle = math.sin(t * 3.2 + gi * 1.4)
            active = cycle > -0.15 if lane_idx != 2 else cycle > 0.25
            if active:
                draw.line([(gx, y - 144), (gx, y - 10)], fill=beam_col, width=7)
                draw.line([(gx, y - 144), (gx, y - 10)], fill=WHITE, width=2)
            else:
                # Dim pulsing warning dots when gate is open
                draw.ellipse([gx - 5, y - 140, gx + 5, y - 130], fill=beam_col)

    elif scene_id == "moving_trains":
        # Railroad ties & steel track bed
        draw.rectangle([LEFT_END, y, RIGHT_START, y + 16], fill=(38, 42, 52))
        for rx in range(int(LEFT_END), int(RIGHT_START), 34):
            draw.rectangle([rx, y + 4, rx + 18, y + 16], fill=(78, 84, 98))
        draw.line([(LEFT_END, y + 2), (RIGHT_START, y + 2)], fill=(170, 178, 195), width=4)
        # Moving express train car speeding right -> left in background
        period = SPAN + 460.0
        tx = RIGHT_START + 120.0 - ((t * (260.0 + lane_idx * 35.0) + lane_idx * 240.0) % period)
        tw, th = 220, 86
        ty = y - th - 6
        if tx + tw > LEFT_END and tx < RIGHT_START:
            draw.rounded_rectangle([tx, ty, tx + tw, y - 6], radius=10, fill=(44, 52, 68), outline=(110, 122, 145), width=3)
            # Glowing passenger windows
            for wi in range(4):
                wx = tx + 24 + wi * 46
                draw.rectangle([wx, ty + 18, wx + 30, ty + 46], fill=(255, 212, 92))
            # Headlight beam on leading left nose
            draw.polygon([(tx, ty + 52), (tx - 90, ty + 20), (tx - 90, y - 8)], fill=(95, 86, 52))
            # Wheels
            for woff in (38, 80, tw - 80, tw - 38):
                draw.ellipse([tx + woff - 9, y - 15, tx + woff + 9, y + 3], fill=(22, 24, 30), outline=LIGHT_GRAY, width=2)

    elif scene_id == "collapsing_bridge":
        # Suspension towers
        for sx in (LEFT_END - 8, RIGHT_START + 8):
            draw.rectangle([sx - 8, y - 150, sx + 8, y], fill=(78, 84, 98))
        # Main suspension cable
        cable_pts = [(LEFT_END, y - 144 + math.sin((i / 20.0) * math.pi) * 98.0) for i in range(21)]
        draw.line(cable_pts, fill=(130, 138, 154), width=4)
        # Wooden planks collapsing one-by-one behind runner
        n_planks = 12
        pw = SPAN / n_planks
        for i in range(n_planks):
            px = LEFT_END + i * pw + 3
            frac = i / max(1, n_planks - 1)
            prog = clamp((char_x - LEFT_END) / SPAN)
            drop = 0.0
            if lane_idx == 2 and prog > frac + 0.08:
                drop = (prog - frac - 0.08) * 340.0
            elif lane_idx == 0 and t > 8.4 and i in (2, 3, 4):
                drop = (t - 8.4) * 300.0
            elif lane_idx == 1 and t > 19.8 and i in (5, 6, 7):
                drop = (t - 19.8) * 300.0
            if drop < 160:
                # Vertical hanger rope when intact
                if drop < 10:
                    hy = y - 144 + math.sin(frac * math.pi) * 98.0
                    draw.line([(px + pw * 0.5, hy), (px + pw * 0.5, y)], fill=(96, 102, 118), width=2)
                draw.rectangle([px, y + drop, px + pw - 6, y + drop + 18], fill=(138, 96, 58))
                draw.rectangle([px, y + drop, px + pw - 6, y + drop + 5], fill=(182, 132, 82))

    elif scene_id == "spike_pit":
        # Pit floor + sharp metallic spikes below
        pit_y = y + 88
        draw.rectangle([LEFT_END, pit_y, RIGHT_START, pit_y + 26], fill=(30, 34, 42))
        sw = 32
        for sx in range(int(LEFT_END), int(RIGHT_START) - 10, sw):
            draw.polygon([(sx, pit_y), (sx + sw // 2, pit_y - 46), (sx + sw, pit_y)], fill=(185, 192, 206))
        # Narrow floating stepping ledges over the spikes
        for i in range(6):
            lx = LEFT_END + 24 + i * 126
            draw.rectangle([lx, y, lx + 78, y + 16], fill=TILE_BODY)
            draw.rectangle([lx, y, lx + 78, y + 5], fill=accent_rgb if lane_idx == 2 else TILE_TOP)

    elif scene_id == "rolling_boulder":
        draw.rectangle([LEFT_END, y, RIGHT_START, y + 20], fill=TILE_TOP)
        # Giant rolling stone boulder chasing behind character
        b_rad = 56
        bx = clamp(char_x - 165.0 + math.sin(t * 2.0) * 14.0, LEFT_END - 40.0, RIGHT_START - 120.0)
        by = y - b_rad
        draw.ellipse([bx - b_rad, by - b_rad, bx + b_rad, by + b_rad], fill=(92, 96, 108), outline=(145, 152, 168), width=4)
        # Rotating crack lines to sell rolling motion
        ang = t * 4.5
        for k in range(3):
            a = ang + k * (2.0 * math.pi / 3.0)
            p1 = (bx + math.cos(a) * b_rad * 0.25, by + math.sin(a) * b_rad * 0.25)
            p2 = (bx + math.cos(a) * b_rad * 0.85, by + math.sin(a) * b_rad * 0.85)
            draw.line([p1, p2], fill=(54, 58, 68), width=5)

    elif scene_id == "moving_platforms":
        # Floating sky platforms oscillating vertically
        for i in range(5):
            px = LEFT_END + 28 + i * 148
            drift = math.sin(t * (2.1 + i * 0.35) + i * 1.2) * 34.0
            py = y + drift
            draw.rectangle([px, py, px + 104, py + 18], fill=(52, 58, 72))
            draw.rectangle([px, py, px + 104, py + 6], fill=accent_rgb if lane_idx == 2 else (130, 198, 250))
            # Subtle thruster glow below each platform
            draw.rectangle([px + 22, py + 18, px + 82, py + 24], fill=(64, 156, 224))

    # Glow aura behind 3rd extreme stickman (intensifies across Day 1 -> Day 365)
    if lane_idx == 2:
        strength = lerp(0.28, 0.92, clamp((seg_day - 1) / 364.0))
        rad = lerp(52.0, 96.0, clamp((seg_day - 1) / 364.0))
        draw_glow_disc(img, char_x, char_y - 52, rad, accent_rgb, strength)

    draw_stickman(draw, char_x, char_y, phase=phase, scale=1.0, state=char_state, color=WHITE, stroke=9)

    # Lane label badge (left top of lane)
    font_lbl = ImageFont.truetype(FONT_BOLD, 34)
    lbl_col = accent_rgb if lane_idx == 2 else LIGHT_GRAY
    draw.text((48, y - 196), label, font=font_lbl, fill=lbl_col)


def compute_char_motion(lane_idx, scene_id, t, seg_day):
    """Return (x, y, state, phase) for each of the 3 characters."""
    base_y = LANE_YS[lane_idx]

    def ground_y(px):
        if scene_id == "steep_climb":
            u = clamp((px - LEFT_END) / SPAN)
            return lerp(base_y + 36, base_y - 82, u)
        elif scene_id == "burning_rope":
            u = clamp((px - LEFT_END) / SPAN)
            if LEFT_END < px < RIGHT_START:
                return base_y + math.sin(u * math.pi) * 26.0
        return base_y

    if lane_idx == 0:
        if t < 6.0:
            x = lerp(95, 390, ease_out_cubic(t / 6.0))
            return x, ground_y(x), "run", t
        elif t < 8.4:
            return 390, ground_y(390), "celebrate", t
        else:
            dy = (t - 8.4) * 320.0
            return 390, ground_y(390) + min(dy, 130.0), "fall", t

    if lane_idx == 1:
        if t < 11.4:
            x = lerp(95, 310, smoothstep(t / 11.4))
            return x, ground_y(x), "run", t * 0.9
        elif t < 19.8:
            x = lerp(310, 580, smoothstep((t - 11.4) / 8.4))
            return x, ground_y(x), "run", t * 0.95
        else:
            dy = (t - 19.8) * 310.0
            return 580, ground_y(580) + min(dy, 130.0), "fall", t

    # Lane 2 (extreme winning mindset)
    if t < 10.0:
        x = lerp(95, 330, smoothstep(t / 10.0))
        return x, ground_y(x), "run", t * 1.1
    elif t < 18.0:
        x = lerp(330, 540, smoothstep((t - 11.4) / 6.6))
        return x, ground_y(x), "run", t * 1.2
    elif t < 26.0:
        x = lerp(540, 760, smoothstep((t - 19.4) / 6.6))
        return x, ground_y(x), "run", t * 1.3
    elif t < 31.2:
        x = lerp(760, 995, smoothstep((t - 27.4) / 3.8))
        return x, ground_y(x), "run", t * 1.45
    else:
        return 995, ground_y(995), "celebrate", t


def render_frame(t, plan, out_w, out_h):
    accent_rgb = tuple(plan["accent_rgb"])
    words = plan["words"]
    scene_id = plan["scene"]
    thoughts = plan["thoughts"]
    brand = os.environ.get("CHANNEL_BRAND", "MOTO STICKERS")

    img = Image.new("RGBA", (DESIGN_W, DESIGN_H), BG_COLOR + (255,))
    draw = ImageDraw.Draw(img)

    s0, s1, kind, label, seg_day = get_segment(t)

    font_title = ImageFont.truetype(FONT_DISPLAY, 92)
    font_sub = ImageFont.truetype(FONT_BOLD, 34)
    font_card = ImageFont.truetype(FONT_DISPLAY, 118)
    font_hud = ImageFont.truetype(FONT_DISPLAY, 66)
    font_brand = ImageFont.truetype(FONT_BOLD, 24)

    if kind == "card":
        bbox = draw.textbbox((0, 0), label, font=font_card)
        tw = bbox[2] - bbox[0]
        draw.text(((DESIGN_W - tw) // 2, DESIGN_H // 2 - 80), label, font=font_card, fill=WHITE)
    elif kind == "end":
        # "WHICH ONE ARE YOU?" — YOU MUST be solid accent color with ZERO glow/blur/shadow!
        line1 = "WHICH ONE"
        line2_a = "ARE "
        line2_b = "YOU"
        line2_c = "?"

        f_big = ImageFont.truetype(FONT_DISPLAY, 126)
        b1 = draw.textbbox((0, 0), line1, font=f_big)
        draw.text(((DESIGN_W - (b1[2] - b1[0])) // 2, 690), line1, font=f_big, fill=WHITE)

        wa = draw.textlength(line2_a, font=f_big)
        wb = draw.textlength(line2_b, font=f_big)
        wc = draw.textlength(line2_c, font=f_big)
        x_start = (DESIGN_W - (wa + wb + wc)) // 2
        y_l2 = 835
        draw.text((x_start, y_l2), line2_a, font=f_big, fill=WHITE)
        draw.text((x_start + wa, y_l2), line2_b, font=f_big, fill=accent_rgb)  # NO GLOW!
        draw.text((x_start + wa + wb, y_l2), line2_c, font=f_big, fill=WHITE)

        cta = "COMMENT YOURS BELOW"
        bc = draw.textbbox((0, 0), cta, font=font_sub)
        draw.text(((DESIGN_W - (bc[2] - bc[0])) // 2, 1020), cta, font=font_sub, fill=MUTED_GRAY)

        # Summary pills of the 3 words
        pill_str = f"{words[0]}   •   {words[1]}   •   {words[2]}"
        bp = draw.textbbox((0, 0), pill_str, font=font_sub)
        draw.text(((DESIGN_W - (bp[2] - bp[0])) // 2, 1110), pill_str, font=font_sub, fill=LIGHT_GRAY)
    else:
        # Top Header HUD
        day_lbl = f"DAY {seg_day}"
        bd = draw.textbbox((0, 0), day_lbl, font=font_hud)
        draw.text(((DESIGN_W - (bd[2] - bd[0])) // 2, 72), day_lbl, font=font_hud, fill=accent_rgb)

        header = f"{words[0]}  vs  {words[1]}  vs  {words[2]}"
        fh = ImageFont.truetype(FONT_DISPLAY, 62)
        bh = draw.textbbox((0, 0), header, font=fh)
        draw.text(((DESIGN_W - (bh[2] - bh[0])) // 2, 165), header, font=fh, fill=WHITE)

        # Thought line synced to segment
        tkey = {1: "day1", 30: "day30", 100: "day100", 365: "day365"}.get(seg_day, "day1")
        thought = thoughts.get(tkey, "")
        bt = draw.textbbox((0, 0), thought, font=font_sub)
        draw.text(((DESIGN_W - (bt[2] - bt[0])) // 2, 260), thought, font=font_sub, fill=LIGHT_GRAY)

        # Divider line
        draw.line([(60, 340), (DESIGN_W - 60, 340)], fill=(38, 42, 52), width=3)

        # Draw 3 lanes
        for idx in range(3):
            cx, cy, cstate, cphase = compute_char_motion(idx, scene_id, t, seg_day)
            draw_scene_lane(
                img, draw, idx, LANE_YS[idx], scene_id, t, seg_day,
                cx, cy, cstate, cphase, accent_rgb, words[idx],
            )

    # Bottom Moto Stickers watermark
    bw = draw.textlength(brand, font=font_brand)
    draw.text(((DESIGN_W - bw) // 2, DESIGN_H - 68), brand, font=font_brand, fill=(95, 100, 112))

    rgb = img.convert("RGB")
    if (out_w, out_h) != (DESIGN_W, DESIGN_H):
        rgb = rgb.resize((out_w, out_h), Image.Resampling.LANCZOS)
    return rgb


def render_video(plan_path: str, full_hd: bool = False) -> None:
    with open(plan_path, "r", encoding="utf-8") as f:
        plan = json.load(f)

    out_dir = os.path.dirname(plan_path) or "out"
    os.makedirs(out_dir, exist_ok=True)
    wav_path = os.path.join(out_dir, "soundtrack.wav")
    mp4_path = os.path.join(out_dir, "short.mp4")
    preview_path = os.path.join(out_dir, "preview.jpg")

    out_w, out_h = (1080, 1920) if full_hd else (720, 1280)
    print(f"[render] Building audio for scene '{plan['scene']}'...")
    build_soundtrack(wav_path, plan["scene"])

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

    sample_times = {2.0, 8.8, 10.6, 15.0, 20.5, 24.5, 31.6, 34.5}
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

    # Save 4x2 contact sheet preview
    if sample_frames:
        sheet = Image.new("RGB", (270 * 4, 480 * 2), BG_COLOR)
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
