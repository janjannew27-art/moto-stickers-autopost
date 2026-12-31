#!/usr/bin/env python3
"""
Format 4: SPLIT-SCREEN POWER DUEL (Completely different 50/50 split layout!)
Left side (dim cool tone): bad habit draining down to 0%.
Right side (bright accent glow): winning habit leveling up to 100% over DAY 1 -> 365.
"""

import math
import os
import subprocess
import wave

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

DESIGN_W, DESIGN_H = 1080, 1920
FPS = 30
ACTION_DURATION = 24.0
TOTAL_DURATION = 27.0
TOTAL_FRAMES = int(round(TOTAL_DURATION * FPS))
SAMPLE_RATE = 44100

WHITE = (248, 248, 246)
LIGHT_GRAY = (212, 218, 226)
MUTED_GRAY = (130, 138, 152)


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


def add_glow(img, cx, cy, rad, color_rgb, strength):
    if strength <= 0.02:
        return
    r = max(4, int(rad))
    size = r * 3
    ov = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    od = ImageDraw.Draw(ov)
    c = size // 2
    od.ellipse([c - r, c - r, c + r, c + r], fill=tuple(color_rgb) + (int(clamp(strength) * 185),))
    ov = ov.filter(ImageFilter.GaussianBlur(radius=max(6, int(r * 0.45))))
    img.alpha_composite(ov, (int(cx - c), int(cy - c)))


def build_soundtrack(wav_path: str) -> None:
    os.makedirs(os.path.dirname(wav_path), exist_ok=True)
    n = int(TOTAL_DURATION * SAMPLE_RATE)
    buf = np.zeros(n, dtype=np.float32)

    def add_tone(t0, dur, f0, f1=None, amp=0.20, decay=2.0):
        i0 = max(0, int(t0 * SAMPLE_RATE))
        i1 = min(n, i0 + int(dur * SAMPLE_RATE))
        if i1 <= i0:
            return
        ts = np.arange(i1 - i0, dtype=np.float32) / SAMPLE_RATE
        ph = 2.0 * math.pi * f0 * ts if f1 is None else 2.0 * math.pi * np.cumsum(np.linspace(f0, f1, i1 - i0, dtype=np.float32)) / SAMPLE_RATE
        sig = 0.65 * np.sin(ph) + 0.25 * np.sin(2.0 * ph) + 0.10 * np.sin(3.0 * ph)
        buf[i0:i1] += amp * sig * np.exp(-decay * ts) * np.minimum(1.0, ts / 0.01)

    t = 0.0
    i = 0
    bass = [98.0, 110.0, 130.81, 146.83]
    while t < ACTION_DURATION:
        b = bass[(i // 4) % len(bass)]
        add_tone(t, 0.35, b, None, amp=0.19, decay=3.2)
        if i % 2 == 0:
            add_tone(t, 0.14, b * 3.0, b * 3.05, amp=0.09, decay=9.0)
        t += 0.36
        i += 1

    for idx, f in enumerate((261.63, 329.63, 392.0, 523.25)):
        add_tone(ACTION_DURATION + idx * 0.08, 2.0, f, f * 1.002, amp=0.17, decay=1.1)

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


def render_split_frame(t: float, plan: dict, out_w: int, out_h: int) -> Image.Image:
    accent = tuple(plan["accent_rgb"])
    words = plan["words"]
    left_w = words[0]
    right_w = words[-1]
    brand = os.environ.get("CHANNEL_BRAND", "MOTO STICKERS")

    img = Image.new("RGBA", (DESIGN_W, DESIGN_H), (9, 11, 16, 255))
    draw = ImageDraw.Draw(img)

    if t >= ACTION_DURATION:
        add_glow(img, DESIGN_W // 2, 820, 360, accent, 0.28)
        f_big = ImageFont.truetype(FONT_DISPLAY, 130)
        f_sub = ImageFont.truetype(FONT_BOLD, 30)
        b1 = draw.textbbox((0, 0), "CHOOSE YOUR", font=f_big)
        draw.text(((DESIGN_W - (b1[2] - b1[0])) // 2, 680), "CHOOSE YOUR", font=f_big, fill=WHITE)
        wa = draw.textlength("FUTURE ", font=f_big)
        wb = draw.textlength("YOU", font=f_big)
        xs = (DESIGN_W - (wa + wb)) // 2
        draw.text((xs, 825), "FUTURE ", font=f_big, fill=WHITE)
        draw.text((xs + wa, 825), "YOU", font=f_big, fill=accent)  # ZERO GLOW!
        lesson = plan.get("lesson", "Small daily choices compound.")
        bl = draw.textbbox((0, 0), lesson, font=f_sub)
        draw.text(((DESIGN_W - (bl[2] - bl[0])) // 2, 1020), lesson, font=f_sub, fill=accent)
        cta = "SUBSCRIBE FOR MORE"
        bc = draw.textbbox((0, 0), cta, font=f_sub)
        cw = bc[2] - bc[0]
        draw.rounded_rectangle([(DESIGN_W - cw) // 2 - 42, 1110, (DESIGN_W + cw) // 2 + 42, 1184], radius=37, fill=accent)
        draw.text(((DESIGN_W - cw) // 2, 1128), cta, font=f_sub, fill=(10, 12, 16))
    else:
        u = clamp(t / (ACTION_DURATION - 0.5))
        day_num = 1 + int(round(u * 364.0))

        # 50/50 split backgrounds
        draw.rectangle([0, 0, DESIGN_W // 2, DESIGN_H], fill=(16, 18, 26))
        draw.rectangle([DESIGN_W // 2, 0, DESIGN_W, DESIGN_H], fill=(10, 16, 22))
        add_glow(img, 810, 1020, 340, accent, 0.22 + 0.35 * u)
        draw.line([(DESIGN_W // 2, 0), (DESIGN_W // 2, DESIGN_H)], fill=accent, width=6)

        # Top Day badge pill crossing center line
        f_day = ImageFont.truetype(FONT_DISPLAY, 78)
        dtxt = f"DAY {day_num}"
        bd = draw.textbbox((0, 0), dtxt, font=f_day)
        dw = bd[2] - bd[0]
        draw.rounded_rectangle([(DESIGN_W - dw) // 2 - 40, 82, (DESIGN_W + dw) // 2 + 40, 184], radius=32, fill=(14, 16, 22), outline=accent, width=4)
        draw.text(((DESIGN_W - dw) // 2, 94), dtxt, font=f_day, fill=accent)

        # Giant power bars on left (draining!) vs right (leveling up!)
        left_pct = int(lerp(72, 6, smoothstep(u)))
        right_pct = int(lerp(18, 100, smoothstep(u)))

        bar_bot, bar_max = 1480, 920
        lh = int(bar_max * (left_pct / 100.0))
        rh = int(bar_max * (right_pct / 100.0))

        # Left (draining) bar & word
        draw.rounded_rectangle([140, bar_bot - bar_max, 400, bar_bot], radius=24, fill=(28, 32, 42))
        if lh > 12:
            draw.rounded_rectangle([140, bar_bot - lh, 400, bar_bot], radius=24, fill=(92, 98, 114))
        f_side = ImageFont.truetype(FONT_DISPLAY, 64)
        blw = draw.textbbox((0, 0), left_w, font=f_side)
        draw.text((270 - (blw[2] - blw[0]) // 2, 340), left_w, font=f_side, fill=MUTED_GRAY)
        f_pct = ImageFont.truetype(FONT_DISPLAY, 92)
        lp_txt = f"{left_pct}%"
        blp = draw.textbbox((0, 0), lp_txt, font=f_pct)
        draw.text((270 - (blp[2] - blp[0]) // 2, 430), lp_txt, font=f_pct, fill=LIGHT_GRAY)

        # Right (winning glowing!) bar & word
        draw.rounded_rectangle([680, bar_bot - bar_max, 940, bar_bot], radius=24, fill=(20, 28, 36))
        if rh > 12:
            draw.rounded_rectangle([680, bar_bot - rh, 940, bar_bot], radius=24, fill=accent)
        brw = draw.textbbox((0, 0), right_w, font=f_side)
        draw.text((810 - (brw[2] - brw[0]) // 2, 340), right_w, font=f_side, fill=accent)
        rp_txt = f"{right_pct}%"
        brp = draw.textbbox((0, 0), rp_txt, font=f_pct)
        draw.text((810 - (brp[2] - brp[0]) // 2, 430), rp_txt, font=f_pct, fill=WHITE)

        # Real-life comparison strip at bottom
        rl = plan.get("real_life", "Your daily habits decide your year.")
        frl = ImageFont.truetype(FONT_BOLD, 25 if len(rl) > 36 else 30)
        brl = draw.textbbox((0, 0), rl, font=frl)
        draw.rounded_rectangle([54, 1580, DESIGN_W - 54, 1664], radius=22, fill=(14, 16, 22), outline=(44, 52, 64), width=2)
        draw.text(((DESIGN_W - (brl[2] - brl[0])) // 2, 1606), rl, font=frl, fill=LIGHT_GRAY)

    f_wm = ImageFont.truetype(FONT_BOLD, 24)
    bw = draw.textlength(brand, font=f_wm)
    draw.text(((DESIGN_W - bw) // 2, DESIGN_H - 68), brand, font=f_wm, fill=(110, 118, 132))
    out = img.convert("RGB")
    return out.resize((out_w, out_h), Image.Resampling.LANCZOS) if (out_w, out_h) != (DESIGN_W, DESIGN_H) else out


def render_split_video(plan: dict, out_dir: str, full_hd: bool = False) -> None:
    os.makedirs(out_dir, exist_ok=True)
    wav_path = os.path.join(out_dir, "soundtrack.wav")
    mp4_path = os.path.join(out_dir, "short.mp4")
    prev_path = os.path.join(out_dir, "preview.jpg")
    out_w, out_h = (1080, 1920) if full_hd else (720, 1280)

    build_soundtrack(wav_path)
    cmd = [
        "ffmpeg", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
        "-s", f"{out_w}x{out_h}", "-r", str(FPS), "-i", "-",
        "-i", wav_path, "-c:v", "libx264", "-preset", "veryfast", "-crf", "22",
        "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k",
        "-shortest", "-movflags", "+faststart", mp4_path,
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.DEVNULL)
    samples = []
    for fi in range(TOTAL_FRAMES):
        t = fi / FPS
        frame = render_split_frame(t, plan, out_w, out_h)
        proc.stdin.write(frame.tobytes())
        if any(abs(t - st) < (0.5 / FPS) for st in (2.0, 11.0, 21.0, 25.5)):
            samples.append(frame.resize((270, 480), Image.Resampling.BILINEAR))
    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError("ffmpeg failed")
    if samples:
        sheet = Image.new("RGB", (270 * 4, 480), (9, 11, 16))
        for i, sf in enumerate(samples[:4]):
            sheet.paste(sf, (i * 270, 0))
        sheet.save(prev_path, quality=90)
    print(f"[split] Done! Video: {mp4_path}")
