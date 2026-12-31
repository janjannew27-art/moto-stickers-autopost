#!/usr/bin/env python3
"""
Format 1: VERTICAL TOWER CLIMB (Completely different vertical layout!)
2 or 3 climbers race UPWARD up glowing sky towers from 0m -> 1000m (DAY 1 -> 365)
while a rising storm/darkness climbs below them.
"""

import json
import math
import os
import subprocess
import wave

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

DESIGN_W, DESIGN_H = 1080, 1920
FPS = 30
ACTION_DURATION = 26.0
TOTAL_DURATION = 29.0
TOTAL_FRAMES = int(round(TOTAL_DURATION * FPS))
SAMPLE_RATE = 44100

WHITE = (248, 248, 246)
LIGHT_GRAY = (212, 218, 226)
MUTED_GRAY = (142, 148, 160)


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


def build_soundtrack(wav_path: str, seed_str: str) -> None:
    os.makedirs(os.path.dirname(wav_path), exist_ok=True)
    n = int(TOTAL_DURATION * SAMPLE_RATE)
    buf = np.zeros(n, dtype=np.float32)

    def add_tone(t0, dur, f0, f1=None, amp=0.18, decay=2.2, harm=True):
        i0 = max(0, int(t0 * SAMPLE_RATE))
        i1 = min(n, i0 + int(dur * SAMPLE_RATE))
        if i1 <= i0:
            return
        ts = np.arange(i1 - i0, dtype=np.float32) / SAMPLE_RATE
        ph = 2.0 * math.pi * f0 * ts if f1 is None else 2.0 * math.pi * np.cumsum(np.linspace(f0, f1, i1 - i0, dtype=np.float32)) / SAMPLE_RATE
        sig = np.sin(ph)
        if harm:
            sig = 0.65 * sig + 0.25 * np.sin(2.0 * ph) + 0.10 * np.sin(3.0 * ph)
        buf[i0:i1] += amp * sig * np.exp(-decay * ts) * np.minimum(1.0, ts / 0.01)

    # Uplifting ascending synth bass & sky arpeggio
    arp = [130.81, 164.81, 196.0, 261.63, 196.0, 246.94, 293.66, 392.0]
    t = 0.0
    step = 0
    while t < ACTION_DURATION:
        f = arp[step % len(arp)] * (1.0 + 0.25 * (t / ACTION_DURATION))
        add_tone(t, 0.28, f, None, amp=0.11, decay=4.0)
        if step % 4 == 0:
            add_tone(t, 0.75, arp[step % 4] * 0.5, None, amp=0.18, decay=1.8)
        t += lerp(0.38, 0.22, t / ACTION_DURATION)
        step += 1

    # Drop hits + bright summit fanfare
    add_tone(9.5, 0.6, 280, 72, amp=0.28, decay=3.2)
    add_tone(17.5, 0.65, 250, 62, amp=0.30, decay=3.0)
    for idx, f in enumerate((261.63, 329.63, 392.0, 523.25, 659.25)):
        add_tone(24.0 + idx * 0.09, 1.8, f, f * 1.002, amp=0.16, decay=1.1)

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


def draw_climber(draw, x, y, phase, color=WHITE, is_win=False, accent=(255, 208, 43)):
    s = math.sin(phase * 10.0)
    draw.ellipse([x - 16, y - 92, x + 16, y - 60], fill=color)
    draw.line([(x, y - 60), (x, y - 16)], fill=color, width=10)
    draw.line([(x, y - 50), (x - 26, y - 66 + s * 14)], fill=color, width=8)
    draw.line([(x, y - 50), (x + 26, y - 66 - s * 14)], fill=color, width=8)
    draw.line([(x, y - 16), (x - 18, y + 18 - s * 16)], fill=color, width=8)
    draw.line([(x, y - 16), (x + 18, y + 18 + s * 16)], fill=color, width=8)
    if is_win:
        crown = [(x - 14, y - 96), (x - 14, y - 110), (x - 4, y - 102), (x, y - 116), (x + 4, y - 102), (x + 14, y - 110), (x + 14, y - 96)]
        draw.polygon(crown, fill=accent)


def render_tower_frame(t: float, plan: dict, out_w: int, out_h: int) -> Image.Image:
    accent = tuple(plan["accent_rgb"])
    words = plan["words"]
    mode = len(words)
    theme = plan.get("theme") or {"bg": [8, 12, 22], "grid": [22, 34, 54], "ledge": [20, 28, 40], "top": [72, 102, 138]}
    brand = os.environ.get("CHANNEL_BRAND", "MOTO STICKERS")

    img = Image.new("RGBA", (DESIGN_W, DESIGN_H), tuple(theme["bg"]) + (255,))
    draw = ImageDraw.Draw(img)

    # Vertical rising starfield
    for k in range(34):
        sx = (k * 181 + 37) % DESIGN_W
        sy = int(((k * 263) + t * (45 + (k % 5) * 18)) % DESIGN_H)
        r = 3 if k % 4 == 0 else 2
        draw.ellipse([sx - r, sy - r, sx + r, sy + r], fill=accent if k % 9 == 0 else tuple(theme["grid"]))

    if t >= ACTION_DURATION:
        add_glow(img, DESIGN_W // 2, 820, 340, accent, 0.24)
        f_big = ImageFont.truetype(FONT_DISPLAY, 128)
        f_sub = ImageFont.truetype(FONT_BOLD, 30)
        b1 = draw.textbbox((0, 0), "WHICH ONE", font=f_big)
        draw.text(((DESIGN_W - (b1[2] - b1[0])) // 2, 690), "WHICH ONE", font=f_big, fill=WHITE)
        wa = draw.textlength("ARE ", font=f_big)
        wb = draw.textlength("YOU", font=f_big)
        wc = draw.textlength("?", font=f_big)
        xs = (DESIGN_W - (wa + wb + wc)) // 2
        draw.text((xs, 835), "ARE ", font=f_big, fill=WHITE)
        draw.text((xs + wa, 835), "YOU", font=f_big, fill=accent)  # ZERO GLOW!
        draw.text((xs + wa + wb, 835), "?", font=f_big, fill=WHITE)
        lesson = plan.get("lesson", "Keep climbing every day.")
        bl = draw.textbbox((0, 0), lesson, font=f_sub)
        draw.text(((DESIGN_W - (bl[2] - bl[0])) // 2, 1020), lesson, font=f_sub, fill=accent)
        cta = "SUBSCRIBE FOR MORE"
        bc = draw.textbbox((0, 0), cta, font=f_sub)
        cw = bc[2] - bc[0]
        draw.rounded_rectangle([(DESIGN_W - cw) // 2 - 42, 1110, (DESIGN_W + cw) // 2 + 42, 1184], radius=37, fill=accent)
        draw.text(((DESIGN_W - cw) // 2, 1128), cta, font=f_sub, fill=(10, 12, 16))
    else:
        day_num = 1 + int(round(clamp(t / (ACTION_DURATION - 0.5)) * 364.0))
        f_hud = ImageFont.truetype(FONT_DISPLAY, 84)
        f_title = ImageFont.truetype(FONT_DISPLAY, 58)
        f_lbl = ImageFont.truetype(FONT_BOLD, 30)

        # Summit glow at top of towers
        add_glow(img, DESIGN_W // 2, 330, 320, accent, 0.28)
        dl = f"DAY {day_num}  •  CLIMB TO 1000M"
        bd = draw.textbbox((0, 0), dl, font=ImageFont.truetype(FONT_DISPLAY, 62))
        draw.text(((DESIGN_W - (bd[2] - bd[0])) // 2, 68), dl, font=ImageFont.truetype(FONT_DISPLAY, 62), fill=accent)
        hd = "  vs  ".join(words)
        bh = draw.textbbox((0, 0), hd, font=f_title)
        draw.text(((DESIGN_W - (bh[2] - bh[0])) // 2, 150), hd, font=f_title, fill=WHITE)

        sub_txt = plan.get("real_life", "WHO REACHES THE TOP?") if t > 3.0 else "WHO REACHES THE SUMMIT?"
        fs = ImageFont.truetype(FONT_BOLD, 24 if len(sub_txt) > 38 else 30)
        bs = draw.textbbox((0, 0), sub_txt, font=fs)
        draw.text(((DESIGN_W - (bs[2] - bs[0])) // 2, 232), sub_txt, font=fs, fill=LIGHT_GRAY)

        # Vertical tower columns
        xs = [290, 790] if mode == 2 else [210, 540, 870]
        top_y, bot_y = 380, 1660
        for i, cx in enumerate(xs):
            is_win = (i == mode - 1)
            col_top = accent if is_win else tuple(theme["top"])
            draw.rectangle([cx - 72, top_y, cx + 72, bot_y], fill=tuple(theme["ledge"]), outline=col_top, width=4)
            # Moving ladder/floor rungs
            for ry in range(top_y + 40, bot_y, 70):
                draw.line([(cx - 58, ry), (cx + 58, ry)], fill=tuple(theme["grid"]), width=3)
            # Summit goal bar
            draw.rectangle([cx - 82, top_y - 14, cx + 82, top_y + 6], fill=col_top)

            # Climber height motion
            if mode == 2:
                if i == 0:
                    prog = lerp(0.05, 0.56, smoothstep(min(t, 10.5) / 10.5)) if t < 12.0 else max(0.05, 0.56 - (t - 12.0) * 0.16)
                    fallen = t >= 12.0
                else:
                    prog = lerp(0.05, 0.99, smoothstep(min(t, 24.0) / 24.0))
                    fallen = False
            else:
                if i == 0:
                    prog = lerp(0.05, 0.36, smoothstep(min(t, 8.0) / 8.0)) if t < 9.5 else max(0.04, 0.36 - (t - 9.5) * 0.14)
                    fallen = t >= 9.5
                elif i == 1:
                    prog = lerp(0.05, 0.66, smoothstep(min(t, 16.0) / 16.0)) if t < 17.5 else max(0.04, 0.66 - (t - 17.5) * 0.16)
                    fallen = t >= 17.5
                else:
                    prog = lerp(0.05, 0.99, smoothstep(min(t, 24.0) / 24.0))
                    fallen = False

            cy = lerp(bot_y - 30, top_y + 40, prog)
            if is_win:
                add_glow(img, cx, cy - 42, 84, accent, lerp(0.35, 0.95, prog))
            draw_climber(draw, cx, cy, phase=t * (0.4 if fallen else 1.25), color=WHITE, is_win=is_win, accent=accent)

            # Altitude meter & label below tower
            bl = draw.textbbox((0, 0), words[i], font=f_lbl)
            draw.text((cx - (bl[2] - bl[0]) // 2, bot_y + 24), words[i], font=f_lbl, fill=accent if is_win else LIGHT_GRAY)
            alt = f"{int(prog * 1000)}m" if not fallen else "DROPPED"
            ba = draw.textbbox((0, 0), alt, font=f_lbl)
            draw.text((cx - (ba[2] - ba[0]) // 2, bot_y + 66), alt, font=f_lbl, fill=accent if is_win else (255, 165, 58) if fallen else MUTED_GRAY)

        # Rising storm fog line creeping up from bottom
        storm_y = lerp(bot_y, 760, clamp(t / ACTION_DURATION))
        draw.line([(40, storm_y), (DESIGN_W - 40, storm_y)], fill=(255, 128, 42), width=4)

    f_wm = ImageFont.truetype(FONT_BOLD, 24)
    bw = draw.textlength(brand, font=f_wm)
    draw.text(((DESIGN_W - bw) // 2, DESIGN_H - 68), brand, font=f_wm, fill=(110, 118, 132))
    out = img.convert("RGB")
    return out.resize((out_w, out_h), Image.Resampling.LANCZOS) if (out_w, out_h) != (DESIGN_W, DESIGN_H) else out


def render_tower_video(plan: dict, out_dir: str, full_hd: bool = False) -> None:
    os.makedirs(out_dir, exist_ok=True)
    wav_path = os.path.join(out_dir, "soundtrack.wav")
    mp4_path = os.path.join(out_dir, "short.mp4")
    prev_path = os.path.join(out_dir, "preview.jpg")
    out_w, out_h = (1080, 1920) if full_hd else (720, 1280)

    build_soundtrack(wav_path, plan["topic_key"])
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
        frame = render_tower_frame(t, plan, out_w, out_h)
        proc.stdin.write(frame.tobytes())
        if any(abs(t - st) < (0.5 / FPS) for st in (2.0, 11.0, 19.0, 27.5)):
            samples.append(frame.resize((270, 480), Image.Resampling.BILINEAR))
    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError("ffmpeg failed")
    if samples:
        sheet = Image.new("RGB", (270 * 4, 480), (8, 12, 22))
        for i, sf in enumerate(samples[:4]):
            sheet.paste(sf, (i * 270, 0))
        sheet.save(prev_path, quality=90)
    print(f"[tower] Done! Video: {mp4_path}")
