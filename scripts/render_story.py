#!/usr/bin/env python3
"""
Multi-Shot Cinematic Wordless Stickman Story Renderer for Moto Stickers.
Generates viral silent 8-shot motivational stories (perspective corridor,
crowd lit by glowing screens, dramatic close-up turning point, rejection,
high-speed sprint, giant wall crack & shatter, warm sunrise reveal, punchline).

Supports multiple rotating story themes so every video is fresh!
"""

import json
import math
import os
import random
import subprocess
import wave

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

DESIGN_W, DESIGN_H = 1080, 1920
FPS = 30
TOTAL_DURATION = 42.0
TOTAL_FRAMES = int(round(TOTAL_DURATION * FPS))
SAMPLE_RATE = 44100

BG_DARK = (7, 8, 13)
HERO_WHITE = (248, 248, 246)
CROWD_GRAY = (112, 118, 132)
CROWD_DARK = (62, 66, 78)
CROWD_MID = (86, 92, 106)
OUTLINE = (14, 16, 22)
SUNRISE_GOLD = (255, 212, 92)
SUNRISE_PEACH = (255, 146, 92)

STORIES = [
    {
        "id": "look_up",
        "title": "What If You Were the Only One Who Looked Up? #Shorts",
        "badge": "0%",
        "line1": "LOOK UP.",
        "line2": "LIVE YOUR LIFE.",
        "wall_rgb": [245, 44, 68],
        "wall_deep": [135, 16, 32],
        "desc": "Everyone kept scrolling until one phone hit 0% and everything changed.\n\nWhat would you see if you looked up right now?\n\n#Shorts #PhoneAddiction #StickmanAnimation #Mindset #Discipline #MotoStickers",
        "tags": ["phone addiction", "look up", "stickman animation", "wordless story", "motivation", "mindset", "discipline", "shorts", "moto stickers"],
    },
    {
        "id": "break_the_loop",
        "title": "Everyone Stayed Trapped Until One Person Stopped #Shorts",
        "badge": "STOP",
        "line1": "BREAK THE LOOP.",
        "line2": "BUILD YOUR FUTURE.",
        "wall_rgb": [255, 148, 36],
        "wall_deep": [132, 64, 14],
        "desc": "Same routine. Same scroll. Same tomorrow — until one person chose to stop and walk forward.\n\n#Shorts #Discipline #Habits #StickmanAnimation #Motivation #Mindset #MotoStickers",
        "tags": ["break the loop", "habits", "discipline", "stickman animation", "motivation", "self improvement", "shorts", "moto stickers"],
    },
    {
        "id": "wake_up_early",
        "title": "While Everyone Slept, One Person Woke Up #Shorts",
        "badge": "5 AM",
        "line1": "WAKE UP.",
        "line2": "OWN YOUR DAY.",
        "wall_rgb": [56, 178, 255],
        "wall_deep": [18, 62, 128],
        "desc": "Most people hit snooze and repeat yesterday. One person stood up and changed everything.\n\n#Shorts #MorningRoutine #Discipline #StickmanAnimation #Motivation #MotoStickers",
        "tags": ["morning routine", "wake up early", "discipline", "stickman animation", "motivation", "success habits", "shorts", "moto stickers"],
    },
    {
        "id": "escape_the_noise",
        "title": "What Happens When You Silence the Noise? #Shorts",
        "badge": "MUTE",
        "line1": "CUT THE NOISE.",
        "line2": "FIND YOUR FOCUS.",
        "wall_rgb": [182, 92, 255],
        "wall_deep": [74, 24, 128],
        "desc": "Everyone chased distraction while one person silenced it and built a real life.\n\n#Shorts #Focus #DeepWork #StickmanAnimation #Motivation #Mindset #MotoStickers",
        "tags": ["focus", "silence the noise", "deep work", "stickman animation", "motivation", "mindset", "shorts", "moto stickers"],
    },
    {
        "id": "chase_the_light",
        "title": "Everyone Walked in Circles Until One Chased the Light #Shorts",
        "badge": "NOW",
        "line1": "STOP CIRCLING.",
        "line2": "CHASE THE LIGHT.",
        "wall_rgb": [46, 224, 148],
        "wall_deep": [12, 68, 48],
        "desc": "Everyone repeated yesterday on autopilot until one person broke out and chased the light.\n\n#Shorts #GrowthMindset #StickmanAnimation #Motivation #Discipline #MotoStickers",
        "tags": ["chase the light", "comfort zone", "stickman animation", "motivation", "mindset", "discipline", "shorts", "moto stickers"],
    },
    {
        "id": "drop_the_weight",
        "title": "They Carried Yesterday Until One Let It Go #Shorts",
        "badge": "FREE",
        "line1": "LET IT GO.",
        "line2": "MOVE FORWARD.",
        "wall_rgb": [255, 198, 52],
        "wall_deep": [98, 72, 16],
        "desc": "Past mistakes slow down everyone who refuses to drop them. One person finally let go.\n\n#Shorts #LetGo #MentalStrength #StickmanAnimation #Motivation #MotoStickers",
        "tags": ["let go", "move forward", "mental strength", "stickman animation", "motivation", "mindset", "shorts", "moto stickers"],
    },
]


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


def mix_color(c1, c2, t):
    t = clamp(t)
    return (
        int(lerp(c1[0], c2[0], t)),
        int(lerp(c1[1], c2[1], t)),
        int(lerp(c1[2], c2[2], t)),
    )


def add_glow(img, cx, cy, rad, color_rgb, strength):
    if strength <= 0.02:
        return
    r = max(4, int(rad))
    size = r * 3
    ov = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    od = ImageDraw.Draw(ov)
    c = size // 2
    od.ellipse([c - r, c - r, c + r, c + r], fill=tuple(color_rgb) + (int(clamp(strength) * 195),))
    ov = ov.filter(ImageFilter.GaussianBlur(radius=max(8, int(r * 0.45))))
    img.alpha_composite(ov, (int(cx - c), int(cy - c)))


def pick_story(recent_stories):
    used = set(recent_stories or [])
    avail = [s for s in STORIES if s["id"] not in used]
    return random.choice(avail or STORIES)


# ---------------------------------------------------------------------------
# LOUD, FULL, CINEMATIC BACKGROUND MUSIC + SFX
# ---------------------------------------------------------------------------
def build_soundtrack(wav_path: str, story_id: str) -> None:
    os.makedirs(os.path.dirname(wav_path), exist_ok=True)
    n = int(TOTAL_DURATION * SAMPLE_RATE)
    buf = np.zeros(n, dtype=np.float32)
    rng = np.random.default_rng(abs(hash(story_id)) % (2**31))

    def add_tone(t0, dur, f0, f1=None, amp=0.18, decay=2.0, harmonics=False):
        i0 = max(0, int(t0 * SAMPLE_RATE))
        i1 = min(n, i0 + int(dur * SAMPLE_RATE))
        if i1 <= i0:
            return
        ts = np.arange(i1 - i0, dtype=np.float32) / SAMPLE_RATE
        ph = (
            2.0 * math.pi * f0 * ts
            if f1 is None
            else 2.0 * math.pi * np.cumsum(np.linspace(f0, f1, i1 - i0, dtype=np.float32)) / SAMPLE_RATE
        )
        sig = np.sin(ph)
        if harmonics:
            sig = 0.65 * sig + 0.24 * np.sin(2.0 * ph) + 0.11 * np.sin(3.0 * ph)
        env = np.exp(-decay * ts) * np.minimum(1.0, ts / 0.015)
        buf[i0:i1] += amp * sig * env

    def add_noise(t0, dur, amp=0.16, decay=5.0, rise=False):
        i0 = max(0, int(t0 * SAMPLE_RATE))
        i1 = min(n, i0 + int(dur * SAMPLE_RATE))
        if i1 <= i0:
            return
        ts = np.arange(i1 - i0, dtype=np.float32) / SAMPLE_RATE
        env = (ts / max(dur, 1e-4)) ** 2.0 if rise else np.exp(-decay * ts)
        buf[i0:i1] += amp * rng.standard_normal(i1 - i0).astype(np.float32) * env

    # Rich, louder emotional background synth pad + bass throughout the whole video!
    prog_bars = [
        (0.0,  [110.0, 164.81, 220.0]),   # A minor
        (4.0,  [87.31, 130.81, 174.61]),  # F
        (8.0,  [98.00, 146.83, 196.00]),  # G
        (12.0, [110.0, 164.81, 220.0]),   # Am
        (16.0, [87.31, 130.81, 174.61]),  # F
        (20.0, [130.81, 196.00, 261.63]), # C rising
        (24.0, [146.83, 220.00, 293.66]), # Dm tension
        (28.0, [164.81, 246.94, 329.63]), # E peak
    ]
    for bt, chord in prog_bars:
        for idx, f in enumerate(chord):
            add_tone(bt, 4.1, f, f * 1.001, amp=0.12 if idx == 0 else 0.08, decay=0.45, harmonics=True)

    # Punchy heartbeat pulse
    t = 0.0
    while t < 9.0:
        add_tone(t, 0.42, 60.0, 48.0, amp=0.22, decay=4.5, harmonics=True)
        add_noise(t, 0.08, amp=0.06, decay=18.0)
        t += 0.56

    for ct in (5.0, 9.0, 14.0, 20.0, 26.0, 32.0):
        add_noise(ct - 0.15, 0.30, amp=0.16, decay=7.5)

    # Turning point badge chime (9.6s)
    add_tone(9.6, 0.32, 720, 240, amp=0.24, decay=3.5, harmonics=True)
    add_tone(9.92, 0.55, 240, 82, amp=0.26, decay=2.8)

    # Rejection swoosh (16.4s)
    add_noise(16.4, 0.28, amp=0.22, decay=7.0)
    add_tone(16.4, 0.35, 190, 95, amp=0.24, decay=4.0)

    # Accelerating sprint drums (20..26s)
    ts_run = 20.0
    while ts_run < 26.0:
        prog = (ts_run - 20.0) / 6.0
        add_tone(ts_run, 0.18, 76 + prog * 46, 52, amp=0.19 + prog * 0.08, decay=9.0, harmonics=True)
        ts_run += lerp(0.32, 0.16, prog)

    # Glass crack (28.2s) + shatter boom (30.5s)
    add_noise(26.5, 1.7, amp=0.19, rise=True)
    add_tone(28.2, 0.55, 140, 42, amp=0.36, decay=2.8, harmonics=True)
    for k in range(8):
        add_tone(28.25 + k * 0.08, 0.25, 1400 + k * 210, 920, amp=0.09, decay=10.5)

    add_tone(30.5, 1.6, 160, 36, amp=0.45, decay=2.0, harmonics=True)
    add_noise(30.5, 1.2, amp=0.34, decay=3.6)
    for k in range(18):
        add_tone(30.55 + k * 0.05, 0.44, 1050 + (k % 6) * 320, 740, amp=0.09, decay=8.0)

    # Louder, soaring sunrise emotional chords (32..42s)
    chords = [
        (32.0, [261.63, 329.63, 392.00, 523.25]),
        (35.0, [220.00, 261.63, 329.63, 440.00]),
        (38.0, [293.66, 369.99, 440.00, 587.33]),
    ]
    for ct, notes in chords:
        for f in notes:
            add_tone(ct, 3.8, f, f * 1.002, amp=0.16, decay=0.65, harmonics=True)

    # Normalize louder for mobile speakers (clean soft ceiling)
    buf = np.tanh(buf * 1.35)
    peak = float(np.max(np.abs(buf)))
    if peak > 0.01:
        buf *= 0.92 / peak
    pcm = (buf * 32767.0).astype(np.int16)
    with wave.open(wav_path, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(pcm.tobytes())


def draw_stickman(draw, img, x, y, scale=1.0, phase=0.0, fill=HERO_WHITE,
                  slouch=0.0, head_tilt=0.0, pose="walk",
                  phone=True, screen_on=True, screen_col=(245, 44, 68),
                  facing=1, face_glow=False):
    lw_fill = max(3, int(22 * scale))
    lw_out = lw_fill + max(2, int(6 * scale))
    hr = 36 * scale
    leg_len = 98 * scale
    torso_len = 108 * scale

    if pose == "stand":
        s, bob = 0.0, math.sin(phase * 2.0) * 3 * scale
    elif pose == "run":
        s = math.sin(phase * 13.0)
        bob = abs(s) * 16 * scale
    elif pose == "reach":
        s, bob = 0.15, 4 * scale
    elif pose == "brush":
        s, bob = 0.1, 2 * scale
    elif pose == "punch":
        s, bob = 0.9, 10 * scale
    else:
        s = math.sin(phase * 5.2)
        bob = abs(s) * 7 * scale

    hip_x = x
    hip_y = y - leg_len + bob
    lean = (18 * slouch + (30 if pose == "run" else (42 if pose == "punch" else 6))) * scale * facing
    sh_x = hip_x + lean
    sh_y = hip_y - torso_len + 14 * slouch * scale
    head_x = sh_x + (18 * slouch + 3 * head_tilt) * scale * facing
    head_y = sh_y - hr - (4 if slouch > 0.3 else 12) * scale

    if face_glow and screen_on:
        add_glow(img, head_x + 34 * scale * facing, head_y + 24 * scale, 58 * scale, screen_col, 0.55)

    def limb(p0, p1, bx=0.0, by=0.0):
        mx = (p0[0] + p1[0]) * 0.5 + bx * scale * facing
        my = (p0[1] + p1[1]) * 0.5 + by * scale
        draw.line([p0, (mx, my), p1], fill=OUTLINE, width=lw_out, joint="curve")
        draw.line([p0, (mx, my), p1], fill=fill, width=lw_fill, joint="curve")

    lf = (hip_x + s * 48 * scale * facing, y - max(0.0, s) * 20 * scale)
    rf = (hip_x - s * 48 * scale * facing, y - max(0.0, -s) * 20 * scale)
    limb((hip_x, hip_y), lf, bx=14)
    limb((hip_x, hip_y), rf, bx=14)
    draw.line([(hip_x, hip_y), (sh_x, sh_y)], fill=OUTLINE, width=lw_out)
    draw.line([(hip_x, hip_y), (sh_x, sh_y)], fill=fill, width=lw_fill)

    if pose == "punch":
        limb((sh_x, sh_y), (sh_x - 32 * scale * facing, sh_y + 26 * scale), bx=-10)
        limb((sh_x, sh_y), (sh_x + 106 * scale * facing, sh_y - 16 * scale), bx=14)
    elif pose == "reach":
        limb((sh_x, sh_y), (sh_x - 20 * scale * facing, sh_y + 42 * scale), bx=-8)
        limb((sh_x, sh_y), (sh_x + 88 * scale * facing, sh_y - 10 * scale), bx=16)
    elif pose == "brush":
        limb((sh_x, sh_y), (sh_x + 76 * scale * facing, sh_y - 28 * scale), bx=-12, by=-8)
        limb((sh_x, sh_y), (sh_x + 56 * scale * facing, sh_y + 38 * scale), bx=12)
    elif phone:
        lh = (sh_x + 54 * scale * facing, sh_y + 42 * scale)
        rh = (sh_x + 64 * scale * facing, sh_y + 36 * scale)
        limb((sh_x, sh_y), lh, bx=16, by=12)
        limb((sh_x, sh_y), rh, bx=18, by=10)
        px = rh[0] + (6 * scale if facing == 1 else -30 * scale)
        py = rh[1] - 28 * scale
        pw, ph = 24 * scale, 52 * scale
        bc = tuple(screen_col) if screen_on else (34, 38, 46)
        draw.rounded_rectangle([px - 3, py - 3, px + pw + 3, py + ph + 3], radius=5, fill=OUTLINE)
        draw.rounded_rectangle([px, py, px + pw, py + ph], radius=4, fill=bc)
    else:
        swing = -s * 44 * scale if pose in ("run", "walk") else 10 * scale
        limb((sh_x, sh_y), (sh_x + swing * facing, sh_y + 52 * scale), bx=-10)
        limb((sh_x, sh_y), (sh_x - swing * facing, sh_y + 52 * scale), bx=-10)

    draw.ellipse([head_x - hr - 3, head_y - hr - 3, head_x + hr + 3, head_y + hr + 3], fill=OUTLINE)
    draw.ellipse([head_x - hr, head_y - hr, head_x + hr, head_y + hr], fill=fill)
    eye_dx = 17 * scale * facing
    eye_dy = (8 * slouch - 12 * head_tilt) * scale
    er = max(3, int(5 * scale))
    draw.ellipse([head_x + eye_dx - er, head_y + eye_dy - er, head_x + eye_dx + er, head_y + eye_dy + er], fill=OUTLINE)


def render_story_frame(t: float, story: dict, out_w: int, out_h: int) -> Image.Image:
    wall_rgb = tuple(story["wall_rgb"])
    wall_deep = tuple(story["wall_deep"])
    brand = os.environ.get("CHANNEL_BRAND", "MOTO STICKERS")

    if t >= 38.0:
        img = Image.new("RGBA", (DESIGN_W, DESIGN_H), (22, 26, 38, 255))
        draw = ImageDraw.Draw(img)
        add_glow(img, DESIGN_W // 2, 820, 360, SUNRISE_GOLD, 0.25)
        f_big = ImageFont.truetype(FONT_DISPLAY, 114)
        f_sub = ImageFont.truetype(FONT_BOLD, 30)
        f_wm = ImageFont.truetype(FONT_BOLD, 24)
        for text, y, col in [(story["line1"], 730, HERO_WHITE), (story["line2"], 868, SUNRISE_GOLD)]:
            bb = draw.textbbox((0, 0), text, font=f_big)
            draw.text(((DESIGN_W - (bb[2] - bb[0])) // 2, y), text, font=f_big, fill=col)
        cta = "SUBSCRIBE FOR MORE"
        bc = draw.textbbox((0, 0), cta, font=f_sub)
        cw = bc[2] - bc[0]
        draw.rounded_rectangle([(DESIGN_W - cw) // 2 - 42, 1090, (DESIGN_W + cw) // 2 + 42, 1164], radius=37, fill=SUNRISE_GOLD)
        draw.text(((DESIGN_W - cw) // 2, 1108), cta, font=f_sub, fill=(14, 16, 20))
        bw = draw.textlength(brand, font=f_wm)
        draw.text(((DESIGN_W - bw) // 2, DESIGN_H - 72), brand, font=f_wm, fill=(148, 154, 168))
        out = img.convert("RGB")
        return out.resize((out_w, out_h), Image.Resampling.LANCZOS) if (out_w, out_h) != (DESIGN_W, DESIGN_H) else out

    bg = mix_color(BG_DARK, (34, 42, 64), smoothstep((t - 32.0) / 3.0)) if t >= 32.0 else BG_DARK
    img = Image.new("RGBA", (DESIGN_W, DESIGN_H), bg + (255,))
    draw = ImageDraw.Draw(img)

    if t < 5.0:
        vx, vy = DESIGN_W // 2, 560
        for k in range(8):
            u = k / 7.0
            y_top = lerp(180, vy - 10, u)
            w = lerp(260, 24, u)
            draw.rectangle([vx - w // 2, y_top, vx + w // 2, y_top + max(4, int(18 * (1 - u)))], fill=mix_color((170, 178, 198), (38, 42, 54), u))
        for k in range(9):
            u = k / 8.0
            ax, ay, s = lerp(740, vx + 30, u), lerp(420, vy + 18, u), lerp(1.0, 0.2, u)
            draw.line([(ax, 0), (ax, ay)], fill=(54, 58, 70), width=max(2, int(8 * s)))
            r = max(3, int(18 * s))
            add_glow(img, ax, ay, r * 2.8, wall_rgb, 0.45 * (1 - u * 0.5))
            draw.ellipse([ax - r, ay - r, ax + r, ay + r], fill=wall_rgb, outline=OUTLINE, width=2)
            pw, ph = int(28 * s), int(54 * s)
            draw.rectangle([ax - pw // 2, ay + r + 4, ax + pw // 2, ay + r + 4 + ph], fill=wall_rgb)
        belt_y = 1480
        draw.rectangle([0, belt_y, DESIGN_W, DESIGN_H], fill=(20, 22, 28))
        draw.line([(0, belt_y), (DESIGN_W, belt_y)], fill=(96, 102, 118), width=7)
        for rx in range(80, DESIGN_W, 210):
            draw.ellipse([rx - 44, belt_y + 72, rx + 44, belt_y + 160], fill=(12, 14, 18), outline=(66, 72, 86), width=5)
        for ci in range(8):
            bx = ((ci * 175 + int(t * 78)) % (DESIGN_W + 220)) - 110
            draw_stickman(draw, img, bx, belt_y - 40, scale=0.88, phase=t + ci, fill=CROWD_DARK, slouch=0.92, phone=True, screen_on=True, screen_col=wall_rgb, face_glow=True)
        add_glow(img, 420, 960, 240, HERO_WHITE, 0.14)
        has_phone = t > 1.8
        draw_stickman(draw, img, 420, belt_y, scale=1.42, phase=t, fill=HERO_WHITE, slouch=0.8 if has_phone else 0.0, phone=has_phone, screen_on=True, screen_col=wall_rgb, face_glow=has_phone)

    elif t < 9.0:
        add_glow(img, 760, 560, 480, wall_rgb, 0.55)
        draw.rectangle([0, 0, DESIGN_W, 740], fill=wall_deep)
        draw.rectangle([72, 110, DESIGN_W - 72, 620], fill=mix_color(wall_deep, wall_rgb, 0.45), outline=wall_rgb, width=6)
        for bi in range(4):
            by = 170 + bi * 105
            draw.rounded_rectangle([128, by, DESIGN_W - 180, by + 48], radius=14, fill=wall_rgb)
        belt_y = 1420
        draw.rectangle([0, belt_y, DESIGN_W, DESIGN_H], fill=(18, 20, 26))
        draw.line([(0, belt_y), (DESIGN_W, belt_y)], fill=(96, 102, 118), width=6)
        for row, (ry, sc, col) in enumerate([(belt_y - 160, 0.62, (52, 56, 68)), (belt_y - 80, 0.78, CROWD_DARK), (belt_y, 0.94, CROWD_MID)]):
            for ci in range(7):
                bx = ((ci * 175 + int(t * (55 + row * 18)) + row * 70) % (DESIGN_W + 200)) - 100
                draw_stickman(draw, img, bx, ry, scale=sc, phase=t + ci + row, fill=col, slouch=0.95, phone=True, screen_on=True, screen_col=wall_rgb, face_glow=True)
        draw_stickman(draw, img, lerp(280, 560, smoothstep((t - 5.0) / 4.0)), belt_y + 10, scale=1.08, phase=t, fill=HERO_WHITE, slouch=0.88, phone=True, screen_on=True, screen_col=wall_rgb, face_glow=True)

    elif t < 14.0:
        for ci in range(4):
            bx = ((ci * 310 + int(t * 60)) % (DESIGN_W + 260)) - 130
            draw_stickman(draw, img, bx, 1520, scale=1.25, phase=t + ci, fill=(46, 50, 62), slouch=0.95, phone=True, screen_on=True, screen_col=wall_rgb, face_glow=True)
        died = t >= 9.6
        look_up = smoothstep((t - 10.6) / 1.9)
        add_glow(img, 460, 860, 260, HERO_WHITE, 0.16 * look_up)
        draw_stickman(draw, img, 430, 1680, scale=2.15, phase=t, fill=HERO_WHITE, slouch=lerp(0.85, 0.0, look_up), head_tilt=look_up * 1.15, pose="stand", phone=True, screen_on=not died, screen_col=wall_rgb, face_glow=not died)
        if 9.6 <= t < 11.8:
            f_bat = ImageFont.truetype(FONT_DISPLAY, 90)
            bb = draw.textbbox((0, 0), story["badge"], font=f_bat)
            tw = bb[2] - bb[0]
            draw.rounded_rectangle([660, 740, 720 + tw, 868], radius=22, fill=(28, 30, 38), outline=wall_rgb, width=5)
            draw.text((690, 760), story["badge"], font=f_bat, fill=wall_rgb)

    elif t < 20.0:
        for ci in range(3):
            bx = ((ci * 380 + int(t * 50)) % (DESIGN_W + 280)) - 140
            draw_stickman(draw, img, bx, 1480, scale=1.15, phase=t + ci, fill=(42, 46, 56), slouch=0.95, phone=True, screen_on=True, screen_col=wall_rgb, face_glow=True)
        belt_y = 1600
        draw.rectangle([0, belt_y, DESIGN_W, DESIGN_H], fill=(18, 20, 26))
        draw.line([(0, belt_y), (DESIGN_W, belt_y)], fill=(96, 102, 118), width=6)
        brushed = t >= 16.4
        draw_stickman(draw, img, 340, belt_y, scale=1.82, phase=t, fill=CROWD_GRAY, slouch=0.45 if brushed else 0.92, pose="brush" if brushed else "walk", phone=True, screen_on=True, screen_col=wall_rgb, facing=1, face_glow=True)
        hx = lerp(740, 795, smoothstep((t - 16.4) / 0.8)) if brushed else 740
        draw_stickman(draw, img, hx, belt_y, scale=1.85, phase=t, fill=HERO_WHITE, slouch=0.0, head_tilt=0.15, pose="stand" if brushed else "reach", phone=False, facing=-1)

    elif t < 26.0:
        for k in range(18):
            sx = DESIGN_W - ((int(t * 1400) + k * 210) % (DESIGN_W + 360))
            sy = 240 + (k * 94) % 1260
            draw.line([(sx, sy), (sx + 180, sy)], fill=(70, 78, 96), width=4)
        add_glow(img, 960, 760, 420, wall_rgb, 0.55)
        belt_y = 1480
        draw.rectangle([0, belt_y, DESIGN_W, DESIGN_H], fill=(18, 20, 26))
        draw.line([(0, belt_y), (DESIGN_W, belt_y)], fill=(118, 126, 144), width=7)
        for ci in range(6):
            bx = ((ci * 200 + int(t * 95)) % (DESIGN_W + 240)) - 120
            draw_stickman(draw, img, bx, belt_y - 30, scale=0.95, phase=t + ci, fill=CROWD_DARK, slouch=0.95, phone=True, screen_on=True, screen_col=wall_rgb, face_glow=True)
        hx = lerp(190, 820, smoothstep((t - 20.0) / 6.0))
        for tr in (1, 2, 3):
            draw_stickman(draw, img, hx - tr * 38, belt_y, scale=1.36, phase=t * 1.4 - tr * 0.14, fill=(92, 98, 118), pose="run", phone=False)
        draw_stickman(draw, img, hx, belt_y, scale=1.38, phase=t * 1.4, fill=HERO_WHITE, pose="run", phone=False)

    elif t < 32.0:
        shatter_t = 30.5
        cracked = t >= 28.2
        if t < shatter_t:
            add_glow(img, DESIGN_W // 2, 760, 520, wall_rgb, 0.65)
            draw.rounded_rectangle([120, 140, DESIGN_W - 120, 1440], radius=56, fill=wall_deep, outline=wall_rgb, width=10)
            ex, ey = DESIGN_W // 2, 760
            draw.ellipse([ex - 260, ey - 155, ex + 260, ey + 155], fill=HERO_WHITE, outline=OUTLINE, width=10)
            draw.ellipse([ex - 110, ey - 110, ex + 110, ey + 110], fill=wall_rgb)
            draw.ellipse([ex - 52, ey - 52, ex + 52, ey + 52], fill=OUTLINE)
            if cracked:
                p = clamp((t - 28.2) / 1.8)
                for k in range(14):
                    ang = (k / 14.0) * 2.0 * math.pi + 0.2
                    r_max = lerp(40, 480, p)
                    pts = [(ex, ey)] + [
                        (ex + math.cos(ang) * r_max * (s / 4.0) + math.cos(ang + 1.57) * math.sin(k * 7.3 + s * 4.1) * 32.0,
                         ey + math.sin(ang) * r_max * (s / 4.0) + math.sin(ang + 1.57) * math.sin(k * 7.3 + s * 4.1) * 32.0)
                        for s in range(1, 5)
                    ]
                    draw.line(pts, fill=HERO_WHITE, width=9)
                    draw.line(pts, fill=(160, 232, 255), width=3)
            draw_stickman(draw, img, 340, 1560, scale=1.22, phase=t, fill=HERO_WHITE, pose="punch" if cracked else "run", phone=False)
        else:
            dt = t - shatter_t
            if dt < 0.45:
                add_glow(img, DESIGN_W // 2, 780, 560, HERO_WHITE, (1.0 - dt / 0.45) * 0.95)
            for si in range(42):
                ang = (si / 42.0) * 2.0 * math.pi
                spd = 360 + (si % 6) * 140
                sx = DESIGN_W // 2 + math.cos(ang) * spd * dt
                sy = 780 + math.sin(ang) * spd * dt + 220 * dt * dt
                sz = max(8, int(44 * (1.0 - dt / 1.8)))
                draw.polygon([(sx, sy - sz), (sx + sz, sy), (sx, sy + sz), (sx - sz * 0.6, sy + sz * 0.5)], fill=HERO_WHITE if si % 2 == 0 else wall_rgb)

    else:
        dawn = smoothstep((t - 32.0) / 3.0)
        add_glow(img, DESIGN_W // 2, 620, 480, SUNRISE_PEACH, 0.48 * dawn)
        add_glow(img, DESIGN_W // 2, 620, 280, SUNRISE_GOLD, 0.85 * dawn)
        draw.ellipse([DESIGN_W // 2 - 140, lerp(840, 580, dawn) - 140, DESIGN_W // 2 + 140, lerp(840, 580, dawn) + 140], fill=SUNRISE_GOLD)
        b_col = mix_color((18, 22, 34), (34, 42, 64), dawn)
        for bx, bh, bw in [(0, 480, 140), (145, 620, 120), (275, 440, 130), (420, 660, 150), (585, 510, 135), (735, 420, 145), (890, 560, 190)]:
            by = 1360 - bh
            draw.rectangle([bx, by, bx + bw, 1360], fill=b_col)
            for wy in range(by + 30, 1290, 48):
                for wx in range(bx + 20, bx + bw - 20, 32):
                    if ((wx + wy) // 16) % 3 == 0:
                        draw.rectangle([wx, wy, wx + 12, wy + 18], fill=mix_color(b_col, SUNRISE_GOLD, 0.72 * dawn))
        belt_y = 1360
        draw.rectangle([0, belt_y, DESIGN_W, DESIGN_H], fill=(24, 28, 38))
        draw.line([(0, belt_y), (DESIGN_W, belt_y)], fill=SUNRISE_GOLD, width=5)
        for ci, cx in enumerate((160, 330, 740, 910)):
            draw_stickman(draw, img, cx, belt_y, scale=1.08, phase=t * 0.5 + ci, fill=mix_color(CROWD_GRAY, HERO_WHITE, 0.65 * dawn), slouch=0.0, head_tilt=0.95, pose="stand", phone=False)
        add_glow(img, DESIGN_W // 2, belt_y - 140, 190, SUNRISE_GOLD, 0.42 * dawn)
        draw_stickman(draw, img, DESIGN_W // 2, belt_y + 20, scale=1.34, phase=t * 0.5, fill=HERO_WHITE, slouch=0.0, head_tilt=1.0, pose="stand", phone=False)

    # Floating cinematic atmosphere motes (crimson/accent embers -> golden sunrise motes)
    mote_col = SUNRISE_GOLD if t >= 32.0 else wall_rgb
    for mk in range(18):
        mx = (mk * 173 + int(math.sin(t * 0.9 + mk) * 28)) % DESIGN_W
        my = int(((mk * 271 + 90) - t * (34 + (mk % 4) * 14)) % DESIGN_H)
        mr = 3 if mk % 3 == 0 else 2
        draw.ellipse([mx - mr, my - mr, mx + mr, my + mr], fill=mote_col)

    # Crisp minimal story captions for instant silent retention!
    cap = None
    if 0.6 <= t < 4.5:
        cap = "EVERYONE LOOKED DOWN."
    elif 9.6 <= t < 13.6:
        cap = "ONE MOMENT CHANGED EVERYTHING."
    elif 14.5 <= t < 19.2:
        cap = "NOBODY ELSE LISTENED."
    elif 20.5 <= t < 25.5:
        cap = "SO THEY BROKE FREE."
    elif 32.8 <= t < 37.5:
        cap = "AND EVERYONE WOKE UP."

    if cap:
        f_cap = ImageFont.truetype(FONT_DISPLAY, 58)
        bc = draw.textbbox((0, 0), cap, font=f_cap)
        cw = bc[2] - bc[0]
        cx = (DESIGN_W - cw) // 2
        # Subtle dark backdrop pill for crystal-clear phone readability
        draw.rounded_rectangle([cx - 28, 126, cx + cw + 28, 206], radius=24, fill=(10, 12, 18, 195))
        draw.text((cx, 134), cap, font=f_cap, fill=SUNRISE_GOLD if t >= 32.0 else HERO_WHITE)

    f_wm = ImageFont.truetype(FONT_BOLD, 24)
    bw = draw.textlength(brand, font=f_wm)
    draw.text(((DESIGN_W - bw) // 2, DESIGN_H - 68), brand, font=f_wm, fill=(130, 136, 150))

    rgb = img.convert("RGB")
    for st, dur, mag in ((28.2, 0.35, 16), (30.5, 0.45, 22)):
        if st <= t < st + dur:
            amp = int((1.0 - (t - st) / dur) * mag)
            canvas = Image.new("RGB", (DESIGN_W, DESIGN_H), bg)
            canvas.paste(rgb, (int(math.sin(t * 82) * amp), int(math.cos(t * 72) * amp)))
            rgb = canvas
            break

    return rgb.resize((out_w, out_h), Image.Resampling.LANCZOS) if (out_w, out_h) != (DESIGN_W, DESIGN_H) else rgb


def render_story_video(story: dict, out_dir: str, full_hd: bool = False) -> None:
    os.makedirs(out_dir, exist_ok=True)
    wav_path = os.path.join(out_dir, "soundtrack.wav")
    mp4_path = os.path.join(out_dir, "short.mp4")
    preview_path = os.path.join(out_dir, "preview.jpg")
    out_w, out_h = (1080, 1920) if full_hd else (720, 1280)

    print(f"[story] Building louder cinematic soundtrack for '{story['id']}'...")
    build_soundtrack(wav_path, story["id"])

    cmd = [
        "ffmpeg", "-y",
        "-f", "rawvideo", "-pix_fmt", "rgb24",
        "-s", f"{out_w}x{out_h}", "-r", str(FPS), "-i", "-",
        "-i", wav_path,
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "22",
        "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k",
        "-shortest", "-movflags", "+faststart",
        mp4_path,
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.DEVNULL)
    sample_times = {2.5, 7.0, 10.2, 17.0, 23.0, 29.2, 34.5, 39.5}
    samples = []
    for fi in range(TOTAL_FRAMES):
        t = fi / FPS
        frame = render_story_frame(t, story, out_w, out_h)
        proc.stdin.write(frame.tobytes())
        if any(abs(t - st) < (0.5 / FPS) for st in sample_times):
            samples.append(frame.resize((270, 480), Image.Resampling.BILINEAR))
    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError("ffmpeg failed")
    if samples:
        sheet = Image.new("RGB", (270 * 4, 480 * 2), BG_DARK)
        for i, sf in enumerate(samples[:8]):
            sheet.paste(sf, ((i % 4) * 270, (i // 4) * 480))
        sheet.save(preview_path, quality=90)
    print(f"[story] Done! Video: {mp4_path} | Preview: {preview_path}")
