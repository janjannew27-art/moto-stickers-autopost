#!/usr/bin/env python3
"""
Unlimited Procedural Video Renderer for Moto Stickers.

Renders 6 completely distinct macro visual engines driven by DesignDNA:
  1. radial_arena    — Concentric radar arena; stickmen race inward to the glowing core
  2. isometric_stairs— Diagonal ascending 3D staircase; trailing steps crumble away
  3. bar_chart_race  — Editorial kinetic data-bar race with leaping stickmen on bars
  4. gate_sprint     — Vertical parallel lanes with sweeping laser/barrier gates
  5. gravity_drop    — Freefall sky-dive race through upward-rushing rings
  6. pendulum_bridge — Suspension bridge run dodging swinging pendulums

Every video pulls its palette, color mode (including light editorial!), backdrop
generator, typography, title chrome, HUD, border frame, stickman anatomy, trails,
and musical key/BPM directly from DesignDNA.
"""

import math
import os
import random
import subprocess
import wave

import numpy as np
from PIL import Image, ImageDraw, ImageFont

FPS = 30
SR = 44100


def _lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * max(0.0, min(1.0, t))


def _lerp_rgb(c1, c2, t: float) -> tuple[int, int, int]:
    t = max(0.0, min(1.0, t))
    return (
        int(c1[0] + (c2[0] - c1[0]) * t),
        int(c1[1] + (c2[1] - c1[1]) * t),
        int(c1[2] + (c2[2] - c1[2]) * t),
    )


def _mix_bg(bg, fg, alpha: float) -> tuple[int, int, int]:
    return _lerp_rgb(bg, fg, alpha)


def _font(path: str, size: int) -> ImageFont.FreeTypeFont:
    try:
        return ImageFont.truetype(path, max(10, int(size)))
    except Exception:
        return ImageFont.load_default()


def _text_size(draw: ImageDraw.ImageDraw, text: str, font) -> tuple[int, int]:
    bb = draw.textbbox((0, 0), text, font=font)
    return bb[2] - bb[0], bb[3] - bb[1]


# ---------------------------------------------------------------------------
# Background Gradient + 18 Procedural Backdrop Generators
# ---------------------------------------------------------------------------

def _make_base_gradient(w: int, h: int, bg_top, bg_bot, angle_deg: float) -> Image.Image:
    ang = math.radians(angle_deg)
    dx, dy = math.cos(ang), math.sin(ang)
    xs = np.linspace(-0.5, 0.5, w, dtype=np.float32)[None, :]
    ys = np.linspace(-0.5, 0.5, h, dtype=np.float32)[:, None]
    proj = xs * dx + ys * dy
    pmin, pmax = float(proj.min()), float(proj.max())
    t = np.clip((proj - pmin) / max(1e-5, pmax - pmin), 0.0, 1.0)
    top = np.array(bg_top, dtype=np.float32)
    bot = np.array(bg_bot, dtype=np.float32)
    arr = (top[None, None, :] * (1.0 - t[:, :, None]) + bot[None, None, :] * t[:, :, None]).astype(np.uint8)
    return Image.fromarray(arr, mode="RGB")


def _draw_backdrop_pattern(draw: ImageDraw.ImageDraw, w: int, h: int, t: float, dna: dict, particles: list):
    pal = dna["palette"]
    pat = dna["pattern"]
    pr = dna["params"]
    fg = tuple(pal["fg"])
    acc = tuple(pal["accent"])
    sec = tuple(pal["secondary"])
    bg_mid = _lerp_rgb(pal["bg_top"], pal["bg_bot"], 0.5)
    alpha = pal["pattern_alpha"]
    sp = max(24, int(pr["bg_spacing"] * (w / 720.0)))
    drift = t * pr["bg_drift_speed"] * 22.0
    col_soft = _mix_bg(bg_mid, fg, alpha)
    col_acc = _mix_bg(bg_mid, acc, min(0.42, alpha * 1.45))
    col_sec = _mix_bg(bg_mid, sec, min(0.35, alpha * 1.25))

    if pat == "dot_matrix":
        r = max(1, int(2.2 * (w / 720.0)))
        oy = int(drift) % sp
        for y in range(-sp + oy, h + sp, sp):
            for x in range(sp // 2, w, sp):
                c = col_acc if ((x // sp + y // sp) % 5 == 0) else col_soft
                draw.ellipse([x - r, y - r, x + r, y + r], fill=c)

    elif pat == "hex_lattice":
        rad = sp * 0.62
        dx = rad * 1.5
        dy = rad * math.sqrt(3)
        oy = drift % dy
        col_i = 0
        x = -rad
        while x < w + rad:
            y_off = (dy / 2) if (col_i % 2) else 0
            y = -dy + oy + y_off
            while y < h + dy:
                pts = [(x + rad * math.cos(math.radians(60 * k)), y + rad * math.sin(math.radians(60 * k))) for k in range(6)]
                draw.polygon(pts, outline=col_soft)
                y += dy
            x += dx
            col_i += 1

    elif pat == "architect_stripes":
        ang = math.radians(pr["bg_angle"] * 0.5 + 15)
        nx, ny = math.cos(ang), math.sin(ang)
        span = w + h
        oy = (drift * 1.3) % sp
        for d in range(-span, span, sp):
            p = d + oy
            x1, y1 = w / 2 + p * nx - span * ny, h / 2 + p * ny + span * nx
            x2, y2 = w / 2 + p * nx + span * ny, h / 2 + p * ny - span * nx
            lw = 2 if ((d // sp) % 4 == 0) else 1
            draw.line([x1, y1, x2, y2], fill=col_acc if lw == 2 else col_soft, width=lw)

    elif pat == "radar_waves":
        cx, cy = w * 0.5, h * 0.48
        max_r = math.hypot(w, h) * 0.65
        phase = (drift * 0.9) % sp
        rad = phase
        idx = 0
        while rad < max_r:
            c = col_acc if idx % 3 == 0 else col_soft
            draw.ellipse([cx - rad, cy - rad, cx + rad, cy + rad], outline=c, width=2 if idx % 3 == 0 else 1)
            rad += sp
            idx += 1

    elif pat == "aurora_ribbons":
        for band in range(4):
            pts = []
            by = h * (0.18 + band * 0.21)
            amp = h * (0.04 + 0.015 * band)
            freq = 0.005 + band * 0.0014
            for x in range(0, w + 24, 24):
                y = by + math.sin(x * freq + t * (0.9 + band * 0.2) + band) * amp
                pts.append((x, y))
            c = col_acc if band % 2 == 0 else col_sec
            draw.line(pts, fill=c, width=max(4, int(14 * (w / 720.0))))

    elif pat == "falling_embers":
        for px, py, sz, spd, kind in particles:
            yy = (py * h - drift * spd * 1.4) % (h + 40) - 20
            xx = (px * w + math.sin(t * spd + py * 10) * 18) % w
            rr = max(1.5, sz * (w / 720.0))
            c = col_acc if kind == 0 else col_sec if kind == 1 else col_soft
            draw.ellipse([xx - rr, yy - rr, xx + rr, yy + rr], fill=c)

    elif pat == "starfield_constellation":
        coords = []
        for px, py, sz, spd, kind in particles:
            xx = (px * w + math.sin(t * 0.35 + py * 7) * 8) % w
            yy = (py * h + math.cos(t * 0.30 + px * 5) * 6) % h
            coords.append((xx, yy))
            rr = max(1.5, sz * 0.85 * (w / 720.0))
            draw.ellipse([xx - rr, yy - rr, xx + rr, yy + rr], fill=col_acc if kind == 0 else col_soft)
        max_d = w * 0.24
        for i in range(len(coords)):
            for j in range(i + 1, min(i + 5, len(coords))):
                d = math.hypot(coords[i][0] - coords[j][0], coords[i][1] - coords[j][1])
                if d < max_d:
                    draw.line([coords[i], coords[j]], fill=col_soft, width=1)

    elif pat == "topo_contours":
        cx, cy = w * 0.5, h * 0.45
        for k in range(1, 14):
            rad = k * sp * 0.72 + math.sin(t * 0.7 + k) * 6
            pts = []
            for a_deg in range(0, 360, 14):
                a = math.radians(a_deg)
                wob = math.sin(a * 3 + k * 0.6 + t * 0.5) * 18 + math.cos(a * 2 - k * 0.4) * 12
                pts.append((cx + (rad + wob) * math.cos(a), cy + (rad + wob * 0.9) * math.sin(a)))
            draw.polygon(pts, outline=col_acc if k % 4 == 0 else col_soft)

    elif pat == "circuit_traces":
        for i, (px, py, sz, spd, kind) in enumerate(particles[:18]):
            x0 = int(px * w // sp) * sp
            y0 = int(((py * h + drift * spd * 0.6) % h) // sp) * sp
            seg = sp * (1 + (i % 3))
            c = col_acc if kind == 0 else col_soft
            draw.line([x0, y0, x0 + seg, y0], fill=c, width=2)
            draw.line([x0 + seg, y0, x0 + seg, y0 + sp], fill=c, width=2)
            draw.ellipse([x0 - 3, y0 - 3, x0 + 3, y0 + 3], fill=c)

    elif pat == "blueprint_grid":
        for x in range(0, w, sp):
            lw = 2 if (x // sp) % 4 == 0 else 1
            draw.line([x, 0, x, h], fill=col_acc if lw == 2 else col_soft, width=lw)
        for y in range(0, h, sp):
            lw = 2 if (y // sp) % 4 == 0 else 1
            draw.line([0, y, w, y], fill=col_acc if lw == 2 else col_soft, width=lw)

    elif pat == "halftone_dots":
        for y in range(0, h, sp):
            frac = y / max(1, h)
            rr = max(1, int((2.0 + 7.5 * abs(frac - 0.5)) * (w / 720.0)))
            for x in range(sp // 2 if (y // sp) % 2 else 0, w, sp):
                draw.ellipse([x - rr, y - rr, x + rr, y + rr], fill=col_soft)

    elif pat == "sunburst_rays":
        cx, cy = w * 0.5, h * 0.42
        rad = math.hypot(w, h)
        rays = 16
        rot = t * 6.0
        for i in range(rays):
            a1 = math.radians(rot + i * (360.0 / rays))
            a2 = math.radians(rot + (i + 0.45) * (360.0 / rays))
            pts = [(cx, cy), (cx + rad * math.cos(a1), cy + rad * math.sin(a1)), (cx + rad * math.cos(a2), cy + rad * math.sin(a2))]
            draw.polygon(pts, fill=col_soft if i % 2 == 0 else col_acc if i % 6 == 0 else bg_mid)

    elif pat == "floating_shards":
        for px, py, sz, spd, kind in particles[:20]:
            xx = (px * w + math.sin(t * spd * 0.7 + py * 9) * 20) % w
            yy = (py * h - drift * spd * 0.5) % (h + 60) - 30
            s = sz * 2.8 * (w / 720.0)
            rot = t * (0.4 + spd * 0.3) + px * 6
            pts = [(xx + s * math.cos(rot + k * 2.09), yy + s * math.sin(rot + k * 2.09)) for k in range(3)]
            draw.polygon(pts, outline=col_acc if kind == 0 else col_sec, width=2)

    elif pat == "perspective_floor":
        hy = h * 0.46
        vp_x = w * 0.5
        for i in range(-8, 9):
            bx = vp_x + i * (w * 0.22)
            draw.line([vp_x, hy, bx, h], fill=col_soft, width=1)
        for k in range(1, 12):
            p = ((k / 11.0) + (t * 0.22) % (1.0 / 11.0))
            yy = hy + (p ** 2.1) * (h - hy)
            draw.line([0, yy, w, yy], fill=col_acc if k % 3 == 0 else col_soft, width=2 if k % 3 == 0 else 1)

    elif pat == "drift_bokeh":
        for px, py, sz, spd, kind in particles[:16]:
            xx = (px * w + math.sin(t * 0.4 + py * 4) * 24) % w
            yy = (py * h - drift * spd * 0.35) % (h + 120) - 60
            rr = sz * 5.2 * (w / 720.0)
            c = col_acc if kind == 0 else col_sec if kind == 1 else col_soft
            draw.ellipse([xx - rr, yy - rr, xx + rr, yy + rr], outline=c, width=2)

    elif pat == "diagonal_blocks":
        bh = max(40, int(h * 0.14))
        for i in range(6):
            yy = (i * bh * 1.4 - drift * 0.5) % (h + bh) - bh
            pts = [(0, yy), (w, yy + bh * 0.45), (w, yy + bh * 1.05), (0, yy + bh * 0.6)]
            draw.polygon(pts, fill=col_soft if i % 2 == 0 else col_acc if i == 2 else _mix_bg(bg_mid, fg, alpha * 0.55))

    elif pat == "minimal_paper":
        # Crisp subtle margin guides & sparse specks
        m = int(w * 0.06)
        draw.line([m, 0, m, h], fill=col_soft, width=1)
        draw.line([w - m, 0, w - m, h], fill=col_soft, width=1)
        for px, py, sz, spd, kind in particles[:18]:
            xx, yy = px * w, py * h
            draw.point((xx, yy), fill=col_soft)

    elif pat == "vertical_rain":
        for px, py, sz, spd, kind in particles:
            xx = px * w
            yy = (py * h + drift * spd * 3.2) % (h + 60) - 30
            ln = sz * 5.0 * (w / 720.0)
            draw.line([xx, yy, xx, yy + ln], fill=col_acc if kind == 0 else col_soft, width=1)


# ---------------------------------------------------------------------------
# Procedural Stickman Renderer (12 head styles + continuous limb DNA)
# ---------------------------------------------------------------------------

def _draw_stickman(
    draw: ImageDraw.ImageDraw,
    cx: float,
    foot_y: float,
    scale: float,
    color: tuple[int, int, int],
    phase: float,
    dna: dict,
    is_hero: bool = False,
    running: bool = True,
    pose: str = "run",
):
    pr = dna["params"]
    lw = max(2, int(pr["limb_width"] * scale * 0.62))
    hr = 14.0 * scale * pr["head_scale"]
    torso = 34.0 * scale
    hip_y = foot_y - 30.0 * scale
    shoulder_y = hip_y - torso
    head_y = shoulder_y - hr - 3.0 * scale

    acc = tuple(dna["palette"]["accent"])
    bg_is_light = dna["palette"]["is_light"]
    draw_col = acc if is_hero else color

    # Optional subtle trail / afterimage
    if is_hero and running and dna["trail_style"] != "none":
        ts = dna["trail_style"]
        if ts == "speed_lines":
            for k in range(3):
                ly = shoulder_y + k * 14 * scale
                draw.line([cx - 38 * scale - k * 8 * scale, ly, cx - 12 * scale, ly], fill=acc, width=max(1, lw // 2))
        elif ts == "sparkle_dots":
            for k in range(4):
                sx = cx - (14 + k * 11) * scale
                sy = hip_y + math.sin(phase + k) * 14 * scale
                sr = max(1.5, (4.0 - k * 0.7) * scale)
                draw.ellipse([sx - sr, sy - sr, sx + sr, sy + sr], fill=acc)
        elif ts == "afterimage":
            ghost = _mix_bg(dna["palette"]["bg_bot"], acc, 0.35)
            draw.ellipse([cx - 18 * scale - hr, head_y - hr, cx - 18 * scale + hr, head_y + hr], outline=ghost, width=2)
            draw.line([cx - 18 * scale, shoulder_y, cx - 18 * scale, hip_y], fill=ghost, width=max(1, lw - 1))

    # Limb kinematics
    if pose == "fall":
        leg_a = math.sin(phase * 1.4) * 0.45
        arm_a = 0.8 + math.sin(phase * 1.6) * 0.25
        lx1, ly1 = cx - 14 * scale, foot_y - 8 * scale + math.sin(phase) * 5 * scale
        lx2, ly2 = cx + 14 * scale, foot_y - 10 * scale - math.sin(phase) * 5 * scale
        ax1, ay1 = cx - 22 * scale, shoulder_y - 18 * scale + math.cos(phase) * 5 * scale
        ax2, ay2 = cx + 22 * scale, shoulder_y - 18 * scale - math.cos(phase) * 5 * scale
    elif pose == "cheer":
        lx1, ly1 = cx - 12 * scale, foot_y
        lx2, ly2 = cx + 12 * scale, foot_y
        ax1, ay1 = cx - 20 * scale, shoulder_y - 26 * scale + math.sin(phase) * 4 * scale
        ax2, ay2 = cx + 20 * scale, shoulder_y - 26 * scale - math.sin(phase) * 4 * scale
    elif pose == "slump":
        lx1, ly1 = cx - 10 * scale, foot_y
        lx2, ly2 = cx + 10 * scale, foot_y
        ax1, ay1 = cx - 12 * scale, hip_y + 2 * scale
        ax2, ay2 = cx + 12 * scale, hip_y + 4 * scale
        head_y += 6 * scale
    else:  # run / climb
        s = math.sin(phase) if running else 0.15
        leg_spread = 17.0 * scale * s
        arm_spread = 18.0 * scale * -s
        lx1, ly1 = cx - leg_spread, foot_y - max(0.0, s) * 8 * scale
        lx2, ly2 = cx + leg_spread, foot_y - max(0.0, -s) * 8 * scale
        ax1, ay1 = cx + arm_spread, shoulder_y + 14 * scale
        ax2, ay2 = cx - arm_spread, shoulder_y + 14 * scale

    # Optional hero halo/aura
    if is_hero and pr["character_glow"] and not bg_is_light:
        aura_col = _mix_bg(dna["palette"]["bg_bot"], acc, 0.25)
        ar = hr * 1.9
        draw.ellipse([cx - ar, head_y - ar, cx + ar, head_y + ar], outline=aura_col, width=max(2, int(3 * scale)))

    # Torso & limbs
    draw.line([cx, shoulder_y, cx, hip_y], fill=draw_col, width=lw)
    draw.line([cx, shoulder_y + 4 * scale, ax1, ay1], fill=draw_col, width=lw)
    draw.line([cx, shoulder_y + 4 * scale, ax2, ay2], fill=draw_col, width=lw)
    draw.line([cx, hip_y, lx1, ly1], fill=draw_col, width=lw)
    draw.line([cx, hip_y, lx2, ly2], fill=draw_col, width=lw)

    # Head style (12 procedural archetypes)
    hs = dna["head_style"]
    if hs == "hollow_ring":
        draw.ellipse([cx - hr, head_y - hr, cx + hr, head_y + hr], outline=draw_col, width=max(2, lw))
    elif hs == "rounded_square":
        draw.rounded_rectangle([cx - hr, head_y - hr, cx + hr, head_y + hr], radius=max(3, int(hr * 0.45)), fill=draw_col)
    elif hs == "hex_head":
        pts = [(cx + hr * math.cos(math.radians(60 * k + 30)), head_y + hr * math.sin(math.radians(60 * k + 30))) for k in range(6)]
        draw.polygon(pts, fill=draw_col)
    elif hs == "halo_head":
        draw.ellipse([cx - hr, head_y - hr, cx + hr, head_y + hr], fill=draw_col)
        draw.ellipse([cx - hr * 0.9, head_y - hr * 1.6, cx + hr * 0.9, head_y - hr * 1.08], outline=acc if not is_hero else tuple(dna["palette"]["fg"]), width=max(2, int(3 * scale)))
    elif hs == "crowned":
        draw.ellipse([cx - hr, head_y - hr, cx + hr, head_y + hr], fill=draw_col)
        if is_hero:
            cy = head_y - hr + 2 * scale
            crown = [(cx - hr * 0.75, cy), (cx - hr * 0.45, cy - 10 * scale), (cx, cy - 4 * scale), (cx + hr * 0.45, cy - 11 * scale), (cx + hr * 0.75, cy)]
            draw.line(crown, fill=acc, width=max(2, int(3 * scale)))
    elif hs == "visor_head":
        draw.ellipse([cx - hr, head_y - hr, cx + hr, head_y + hr], fill=draw_col)
        vcol = tuple(dna["palette"]["bg_top"])
        draw.rounded_rectangle([cx - hr * 0.2, head_y - hr * 0.25, cx + hr * 0.9, head_y + hr * 0.2], radius=3, fill=vcol)
    elif hs == "cap_brim":
        draw.ellipse([cx - hr, head_y - hr, cx + hr, head_y + hr], fill=draw_col)
        draw.line([cx - hr * 0.9, head_y - hr * 0.45, cx + hr * 1.4, head_y - hr * 0.45], fill=draw_col, width=max(2, int(4 * scale)))
    elif hs == "scarf_flow":
        draw.ellipse([cx - hr, head_y - hr, cx + hr, head_y + hr], fill=draw_col)
        sw = math.sin(phase * 1.1) * 5 * scale
        draw.line([cx, shoulder_y + 2 * scale, cx - 18 * scale, shoulder_y + 6 * scale + sw, cx - 30 * scale, shoulder_y + 2 * scale - sw], fill=acc if is_hero else color, width=max(2, int(4 * scale)))
    elif hs == "cape_hero":
        draw.ellipse([cx - hr, head_y - hr, cx + hr, head_y + hr], fill=draw_col)
        if is_hero:
            sw = math.sin(phase) * 7 * scale
            cape = [(cx, shoulder_y + 2 * scale), (cx - 26 * scale, hip_y + 10 * scale + sw), (cx - 12 * scale, hip_y + 16 * scale - sw)]
            draw.polygon(cape, fill=_mix_bg(dna["palette"]["bg_bot"], acc, 0.72))
    elif hs == "aura_orb":
        draw.ellipse([cx - hr * 1.15, head_y - hr * 1.15, cx + hr * 1.15, head_y + hr * 1.15], outline=draw_col, width=2)
        draw.ellipse([cx - hr * 0.65, head_y - hr * 0.65, cx + hr * 0.65, head_y + hr * 0.65], fill=draw_col)
    elif hs == "minimal_dot":
        r2 = hr * 0.78
        draw.ellipse([cx - r2, head_y - r2, cx + r2, head_y + r2], fill=draw_col)
    else:
        draw.ellipse([cx - hr, head_y - hr, cx + hr, head_y + hr], fill=draw_col)


# ---------------------------------------------------------------------------
# Frame Border, Title Chrome, HUD Chrome & Brand Watermark
# ---------------------------------------------------------------------------

def _draw_frame_chrome(draw: ImageDraw.ImageDraw, w: int, h: int, dna: dict):
    fs = dna["frame_style"]
    pal = dna["palette"]
    acc = tuple(pal["accent"])
    fg_soft = _mix_bg(pal["bg_bot"], pal["fg"], 0.25)
    m = int(w * 0.035)
    if fs == "thin_inset":
        draw.rectangle([m, m, w - m, h - m], outline=fg_soft, width=2)
    elif fs == "corner_ticks":
        ln = int(w * 0.06)
        for (x, y, sx, sy) in [(m, m, 1, 1), (w - m, m, -1, 1), (m, h - m, 1, -1), (w - m, h - m, -1, -1)]:
            draw.line([x, y, x + sx * ln, y], fill=acc, width=3)
            draw.line([x, y, x, y + sy * ln], fill=acc, width=3)
    elif fs == "editorial_border":
        draw.rectangle([m, m, w - m, h - m], outline=acc, width=3)
        draw.rectangle([m + 7, m + 7, w - m - 7, h - m - 7], outline=fg_soft, width=1)
    elif fs == "film_ticks":
        step = int(h * 0.06)
        for y in range(step, h - step, step):
            draw.rectangle([m // 2, y, m // 2 + 10, y + 14], fill=fg_soft)
            draw.rectangle([w - m // 2 - 10, y, w - m // 2, y + 14], fill=fg_soft)


def _draw_title_header(draw: ImageDraw.ImageDraw, w: int, h: int, title_text: str, sub_text: str, dna: dict):
    pal = dna["palette"]
    acc = tuple(pal["accent"])
    fg = tuple(pal["fg"])
    muted = tuple(pal["muted"])
    panel = tuple(pal["panel"])
    rad = dna["params"]["accent_corner_radius"]
    ts = dna["title_style"]
    s = w / 720.0

    f_title = _font(dna["font_path"], int(38 * s))
    f_sub = _font(dna["font_path"], int(19 * s))
    tw, th = _text_size(draw, title_text, f_title)
    sw, sh = _text_size(draw, sub_text, f_sub)
    if tw > w * 0.84:
        f_title = _font(dna["font_path"], int(30 * s))
        tw, th = _text_size(draw, title_text, f_title)

    cy = int(h * 0.095)
    cx = w // 2

    if ts == "pill_badge":
        px, py = int(28 * s), int(14 * s)
        pill_r = min((th + py * 2) // 2, int(22 * s))
        draw.rounded_rectangle([cx - tw // 2 - px, cy - th // 2 - py, cx + tw // 2 + px, cy + th // 2 + py], radius=pill_r, fill=panel, outline=acc, width=3)
        draw.text((cx - tw // 2, cy - th // 2 - 2), title_text, font=f_title, fill=fg)
    elif ts == "bracket_frame":
        bw = tw // 2 + int(24 * s)
        bh = th // 2 + int(14 * s)
        bl = int(22 * s)
        draw.line([cx - bw, cy - bh, cx - bw + bl, cy - bh], fill=acc, width=4)
        draw.line([cx - bw, cy - bh, cx - bw, cy + bh], fill=acc, width=4)
        draw.line([cx - bw, cy + bh, cx - bw + bl, cy + bh], fill=acc, width=4)
        draw.line([cx + bw, cy - bh, cx + bw - bl, cy - bh], fill=acc, width=4)
        draw.line([cx + bw, cy - bh, cx + bw, cy + bh], fill=acc, width=4)
        draw.line([cx + bw, cy + bh, cx + bw - bl, cy + bh], fill=acc, width=4)
        draw.text((cx - tw // 2, cy - th // 2), title_text, font=f_title, fill=fg)
    elif ts == "underline_bar":
        draw.text((cx - tw // 2, cy - th // 2), title_text, font=f_title, fill=fg)
        draw.rounded_rectangle([cx - tw // 2, cy + th // 2 + 8, cx + tw // 2, cy + th // 2 + 14], radius=4, fill=acc)
    elif ts == "editorial_left":
        lx = int(w * 0.08)
        draw.rectangle([lx, cy - th // 2 - 4, lx + int(8 * s), cy + th // 2 + 8], fill=acc)
        draw.text((lx + int(20 * s), cy - th // 2), title_text, font=f_title, fill=fg)
        draw.text((lx + int(20 * s), cy + th // 2 + 12), sub_text, font=f_sub, fill=muted)
        return
    elif ts == "diagonal_banner":
        pts = [(int(w * 0.06), cy - th // 2 - 8), (int(w * 0.94), cy - th // 2 - 18), (int(w * 0.92), cy + th // 2 + 14), (int(w * 0.08), cy + th // 2 + 22)]
        draw.polygon(pts, fill=acc)
        txt_col = (15, 18, 22) if sum(acc) > 360 else (250, 250, 252)
        draw.text((cx - tw // 2, cy - th // 2), title_text, font=f_title, fill=txt_col)
    elif ts == "boxed_stamp":
        px, py = int(22 * s), int(12 * s)
        draw.rectangle([cx - tw // 2 - px, cy - th // 2 - py, cx + tw // 2 + px, cy + th // 2 + py], fill=acc)
        txt_col = (15, 18, 22) if sum(acc) > 360 else (250, 250, 252)
        draw.text((cx - tw // 2, cy - th // 2), title_text, font=f_title, fill=txt_col)
    elif ts == "top_ticker":
        draw.rectangle([0, int(h * 0.055), w, int(h * 0.125)], fill=panel)
        draw.line([0, int(h * 0.125), w, int(h * 0.125)], fill=acc, width=3)
        draw.text((cx - tw // 2, int(h * 0.095) - th // 2), title_text, font=f_title, fill=fg)
    else:  # floating_clean
        draw.text((cx - tw // 2, cy - th // 2), title_text, font=f_title, fill=fg)

    draw.text((cx - sw // 2, cy + th // 2 + int(34 * s)), sub_text, font=f_sub, fill=muted)


def _draw_hud(draw: ImageDraw.ImageDraw, w: int, h: int, prog: float, day_num: int, dna: dict):
    pal = dna["palette"]
    acc = tuple(pal["accent"])
    fg = tuple(pal["fg"])
    muted = tuple(pal["muted"])
    hs = dna["hud_style"]
    s = w / 720.0
    f_hud = _font(dna["font_path"], int(20 * s))
    label = f"DAY {day_num}"

    if hs == "top_bar":
        bx1, bx2 = int(w * 0.12), int(w * 0.88)
        by = int(h * 0.175)
        draw.rounded_rectangle([bx1, by, bx2, by + int(8 * s)], radius=4, fill=_mix_bg(pal["bg_bot"], fg, 0.18))
        draw.rounded_rectangle([bx1, by, int(_lerp(bx1, bx2, prog)), by + int(8 * s)], radius=4, fill=acc)
    elif hs == "side_ruler":
        rx = int(w * 0.94)
        ry1, ry2 = int(h * 0.24), int(h * 0.78)
        draw.line([rx, ry1, rx, ry2], fill=_mix_bg(pal["bg_bot"], fg, 0.22), width=3)
        cy = int(_lerp(ry2, ry1, prog))
        draw.line([rx, ry2, rx, cy], fill=acc, width=4)
        draw.ellipse([rx - 6, cy - 6, rx + 6, cy + 6], fill=acc)
    elif hs == "step_dots":
        by = int(h * 0.178)
        n = 10
        for i in range(n):
            dx = w * 0.22 + i * (w * 0.56 / (n - 1))
            rr = 5 * s
            filled = (i / (n - 1)) <= prog
            draw.ellipse([dx - rr, by - rr, dx + rr, by + rr], fill=acc if filled else _mix_bg(pal["bg_bot"], fg, 0.2))
    elif hs == "ticker_ribbon":
        by = int(h * 0.845)
        draw.rectangle([int(w * 0.08), by, int(w * 0.92), by + int(34 * s)], fill=tuple(pal["panel"]), outline=_mix_bg(pal["bg_bot"], acc, 0.55), width=2)
        txt = f"{label}  •  {int(prog * 100)}% COMPLETE"
        tw, th = _text_size(draw, txt, f_hud)
        draw.text((w // 2 - tw // 2, by + int(17 * s) - th // 2), txt, font=f_hud, fill=fg)
    elif hs == "corner_brackets":
        draw.text((int(w * 0.07), int(h * 0.165)), label, font=f_hud, fill=acc)
        pct = f"{int(prog * 100)}%"
        pw, _ = _text_size(draw, pct, f_hud)
        draw.text((int(w * 0.93) - pw, int(h * 0.165)), pct, font=f_hud, fill=muted)
    else:  # floating_counter
        tw, th = _text_size(draw, label, f_hud)
        draw.text((w // 2 - tw // 2, int(h * 0.168)), label, font=f_hud, fill=acc)


def _draw_watermark(draw: ImageDraw.ImageDraw, w: int, h: int, dna: dict):
    pal = dna["palette"]
    s = w / 720.0
    f_wm = _font(dna["font_path"], int(16 * s))
    txt = "MOTO STICKERS"
    tw, th = _text_size(draw, txt, f_wm)
    col = _mix_bg(pal["bg_bot"], pal["fg"], 0.34)
    draw.text((w // 2 - tw // 2, int(h * 0.945)), txt, font=f_wm, fill=col)


# ---------------------------------------------------------------------------
# Brand-Compliant End Card ("YOU" ALWAYS solid accent, zero glow/shadow!)
# ---------------------------------------------------------------------------

def _draw_end_card(draw: ImageDraw.ImageDraw, w: int, h: int, plan: dict, dna: dict, local_t: float):
    pal = dna["palette"]
    acc = tuple(pal["accent"])
    fg = tuple(pal["fg"])
    muted = tuple(pal["muted"])
    s = w / 720.0
    winner = plan["words"][-1]

    f_tag = _font(dna["font_path"], int(22 * s))
    f_big = _font(dna["font_path"], int(54 * s))
    f_sub = _font(dna["font_path"], int(24 * s))
    f_cta = _font(dna["font_path"], int(24 * s))

    # Small label above
    t_win = f"WINNER: {winner}"
    ww, wh = _text_size(draw, t_win, f_tag)
    draw.text((w // 2 - ww // 2, int(h * 0.25)), t_win, font=f_tag, fill=acc)

    # Celebratory hero stickman in center
    bounce = abs(math.sin(local_t * 5.0)) * 12 * s
    _draw_stickman(draw, w * 0.5, h * 0.45 - bounce, 1.55 * s, fg, local_t * 6.0, dna, is_hero=True, running=False, pose="cheer")

    # "WHICH ONE ARE YOU?" — final "YOU" MUST be solid accent color with ZERO glow/blur/shadow/outline
    line1 = "WHICH ONE ARE"
    l1w, l1h = _text_size(draw, line1, f_big)
    draw.text((w // 2 - l1w // 2, int(h * 0.51)), line1, font=f_big, fill=fg)

    you_txt = "YOU?"
    yw, yh = _text_size(draw, you_txt, f_big)
    # Drawn cleanly once, solid color only — NO outline, NO shadow, NO glow!
    draw.text((w // 2 - yw // 2, int(h * 0.51) + l1h + int(10 * s)), you_txt, font=f_big, fill=acc)

    # Short takeaway lesson if present
    lesson = (plan.get("lesson") or "Consistency beats talent when talent quits.").strip()
    if len(lesson) > 48:
        lesson = lesson[:45].rstrip() + "..."
    lw2, _ = _text_size(draw, lesson, f_sub)
    if lw2 > w * 0.86:
        f_sub = _font(dna["font_path"], int(19 * s))
        lw2, _ = _text_size(draw, lesson, f_sub)
    draw.text((w // 2 - lw2 // 2, int(h * 0.67)), lesson, font=f_sub, fill=muted)

    # SUBSCRIBE FOR MORE pill button
    cta = "SUBSCRIBE FOR MORE"
    cw, ch = _text_size(draw, cta, f_cta)
    bx1, bx2 = w // 2 - cw // 2 - int(32 * s), w // 2 + cw // 2 + int(32 * s)
    by1, by2 = int(h * 0.77), int(h * 0.77) + ch + int(28 * s)
    draw.rounded_rectangle([bx1, by1, bx2, by2], radius=999, fill=acc)
    cta_fg = (15, 18, 22) if sum(acc) > 360 else (250, 250, 252)
    draw.text((w // 2 - cw // 2, by1 + int(14 * s)), cta, font=f_cta, fill=cta_fg)


# ---------------------------------------------------------------------------
# 6 Brand-New Macro Procedural Visual Engines
# ---------------------------------------------------------------------------

def _scene_radial_arena(draw, w, h, prog, t, words, dna):
    pal = dna["palette"]
    fg, acc, sec, muted = tuple(pal["fg"]), tuple(pal["accent"]), tuple(pal["secondary"]), tuple(pal["muted"])
    s = w / 720.0
    cx, cy = w * 0.5, h * 0.51
    outer_r = w * 0.39
    f_lbl = _font(dna["font_path"], int(18 * s))

    # Concentric rings
    for k in range(5, 0, -1):
        rr = outer_r * (k / 5.0)
        draw.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], outline=_mix_bg(pal["bg_bot"], fg, 0.22), width=2)
    # Glowing core goal
    core_r = outer_r * 0.14 * (1.0 + 0.08 * math.sin(t * 5.0))
    draw.ellipse([cx - core_r, cy - core_r, cx + core_r, cy + core_r], fill=acc)

    # Orbiting hazard sweeps
    for b in range(2):
        ang = t * (1.5 if b == 0 else -1.1) + b * math.pi
        hr = outer_r * (0.48 + b * 0.24)
        hx, hy = cx + hr * math.cos(ang), cy + hr * math.sin(ang)
        draw.ellipse([hx - 14 * s, hy - 14 * s, hx + 14 * s, hy + 14 * s], outline=sec, width=4)

    n = len(words)
    for i, word in enumerate(words):
        is_hero = (i == n - 1)
        base_ang = math.radians(-90 + i * (360.0 / n) + t * 8.0)
        if is_hero:
            p = min(0.96, prog ** 1.15)
        elif n == 3 and i == 1:
            p = min(0.70, math.sin(prog * math.pi * 0.8) * 0.72)
        else:
            p = min(0.42, prog * 0.45)
        rr = _lerp(outer_r, outer_r * 0.19, p)
        sx, sy = cx + rr * math.cos(base_ang), cy + rr * math.sin(base_ang)
        col = acc if is_hero else (sec if i == 1 else muted)
        # Path guide
        draw.line([cx + outer_r * math.cos(base_ang), cy + outer_r * math.sin(base_ang), sx, sy], fill=_mix_bg(pal["bg_bot"], col, 0.45), width=3)
        _draw_stickman(draw, sx, sy + 20 * s, 0.92 * s, col, t * (9.0 if is_hero else 5.0), dna, is_hero=is_hero, running=True, pose="run" if (is_hero or prog < 0.7) else "slump")
        tw, _ = _text_size(draw, word, f_lbl)
        draw.text((sx - tw / 2, sy - 86 * s), word, font=f_lbl, fill=col)


def _scene_isometric_stairs(draw, w, h, prog, t, words, dna):
    pal = dna["palette"]
    fg, acc, sec, muted = tuple(pal["fg"]), tuple(pal["accent"]), tuple(pal["secondary"]), tuple(pal["muted"])
    s = w / 720.0
    f_lbl = _font(dna["font_path"], int(18 * s))

    steps = 9
    sx0, sy0 = w * 0.12, h * 0.76
    step_dx = (w * 0.74) / steps
    step_dy = (h * 0.46) / steps
    sw_block = step_dx * 1.15
    sh_block = 28 * s

    crumble_idx = int(prog * (steps - 2))
    for k in range(steps):
        if k < crumble_idx - 1:
            continue
        bx = sx0 + k * step_dx
        by = sy0 - k * step_dy
        drop = 0.0
        if k < crumble_idx:
            drop = ((prog * (steps - 2)) - k) * 90 * s
        by += drop
        top_c = acc if k == steps - 1 else _mix_bg(pal["bg_bot"], fg, 0.25 if k % 2 == 0 else 0.16)
        side_c = _mix_bg(pal["bg_bot"], fg, 0.09)
        draw.rectangle([bx, by, bx + sw_block, by + sh_block], fill=top_c, outline=acc if k == steps - 1 else _mix_bg(pal["bg_bot"], fg, 0.35), width=2)
        draw.polygon([(bx, by + sh_block), (bx + sw_block, by + sh_block), (bx + sw_block, by + sh_block + 18 * s), (bx, by + sh_block + 18 * s)], fill=side_c)

    # Stickmen climbing steps
    n = len(words)
    for i, word in enumerate(words):
        is_hero = (i == n - 1)
        if is_hero:
            pos = _lerp(0.5, steps - 0.6, prog)
        elif n == 3 and i == 1:
            pos = _lerp(0.5, steps * 0.56, min(1.0, prog * 1.2))
        else:
            pos = _lerp(0.5, steps * 0.28, min(1.0, prog * 1.1))
        lane_off = (i - (n - 1) / 2.0) * 18 * s
        cx = sx0 + pos * step_dx + sw_block * 0.45 + lane_off
        cy = sy0 - pos * step_dy + abs(math.sin(t * 10 + i)) * -8 * s
        col = acc if is_hero else (sec if i == 1 else muted)
        _draw_stickman(draw, cx, cy, 0.92 * s, col, t * (10 if is_hero else 5.5), dna, is_hero=is_hero, running=True, pose="run")
        tw, _ = _text_size(draw, word, f_lbl)
        draw.text((cx - tw / 2, cy - 102 * s), word, font=f_lbl, fill=col)


def _scene_bar_chart_race(draw, w, h, prog, t, words, dna):
    pal = dna["palette"]
    fg, acc, sec, muted = tuple(pal["fg"]), tuple(pal["accent"]), tuple(pal["secondary"]), tuple(pal["muted"])
    s = w / 720.0
    f_lbl = _font(dna["font_path"], int(20 * s))
    f_pct = _font(dna["font_path"], int(28 * s))

    base_y = h * 0.78
    max_h = h * 0.46
    n = len(words)
    bar_w = int(w * (0.19 if n == 3 else 0.25))
    gap = int(w * 0.08)
    total_w = n * bar_w + (n - 1) * gap
    start_x = (w - total_w) // 2

    # Grid lines
    for k in range(5):
        gy = base_y - max_h * (k / 4.0)
        draw.line([w * 0.08, gy, w * 0.92, gy], fill=_mix_bg(pal["bg_bot"], fg, 0.14), width=1)

    for i, word in enumerate(words):
        is_hero = (i == n - 1)
        if is_hero:
            val = min(1.0, 0.12 + 0.88 * (prog ** 1.35))
        elif n == 3 and i == 1:
            val = min(0.74, 0.30 + 0.42 * math.sin(prog * math.pi * 0.75))
        else:
            val = max(0.16, 0.62 * (1.0 - prog * 0.58) + 0.04 * math.sin(t * 4.0))

        bx1 = start_x + i * (bar_w + gap)
        bx2 = bx1 + bar_w
        bh = max(24 * s, val * max_h)
        by1 = base_y - bh
        col = acc if is_hero else (sec if i == 1 else muted)
        draw.rounded_rectangle([bx1, by1, bx2, base_y], radius=12, fill=col)

        pct_txt = f"{int(val * 100)}%"
        pw, _ = _text_size(draw, pct_txt, f_pct)
        draw.text(((bx1 + bx2) / 2 - pw / 2, by1 + 14 * s if bh > 60 * s else by1 - 36 * s), pct_txt, font=f_pct, fill=(15, 18, 22) if (bh > 60 * s and sum(col) > 360) else fg)

        hop = abs(math.sin(t * (9 if is_hero else 4.5) + i)) * (14 * s if is_hero else 4 * s)
        _draw_stickman(draw, (bx1 + bx2) / 2, by1 - hop, 0.95 * s, fg if not is_hero else acc, t * 8 + i, dna, is_hero=is_hero, running=is_hero, pose="cheer" if (is_hero and prog > 0.78) else "run")

        lw2, _ = _text_size(draw, word, f_lbl)
        draw.text(((bx1 + bx2) / 2 - lw2 / 2, base_y + 18 * s), word, font=f_lbl, fill=col)


def _scene_gate_sprint(draw, w, h, prog, t, words, dna):
    pal = dna["palette"]
    fg, acc, sec, muted = tuple(pal["fg"]), tuple(pal["accent"]), tuple(pal["secondary"]), tuple(pal["muted"])
    s = w / 720.0
    f_lbl = _font(dna["font_path"], int(18 * s))

    top_y, bot_y = h * 0.24, h * 0.80
    n = len(words)
    lane_w = (w * 0.80) / n
    left_x = w * 0.10

    # Finish arch
    draw.rectangle([left_x, top_y - 10 * s, left_x + w * 0.80, top_y + 4 * s], fill=acc)

    for i, word in enumerate(words):
        is_hero = (i == n - 1)
        lx1 = left_x + i * lane_w
        lx2 = lx1 + lane_w
        cx = (lx1 + lx2) / 2
        draw.line([lx1, top_y, lx1, bot_y], fill=_mix_bg(pal["bg_bot"], fg, 0.18), width=2)
        if i == n - 1:
            draw.line([lx2, top_y, lx2, bot_y], fill=_mix_bg(pal["bg_bot"], fg, 0.18), width=2)

        col = acc if is_hero else (sec if i == 1 else muted)
        # Moving barrier gates
        for g in range(3):
            gy = top_y + (g + 1) * (bot_y - top_y) * 0.24
            open_w = (0.45 + 0.35 * math.sin(t * (2.6 + g * 0.4) + i * 1.4)) * lane_w
            draw.line([lx1 + 6, gy, lx1 + open_w, gy], fill=col if is_hero else _mix_bg(pal["bg_bot"], fg, 0.45), width=6)

        if is_hero:
            p = min(0.95, prog ** 1.15)
        elif n == 3 and i == 1:
            p = min(0.65, prog * 0.72)
        else:
            p = min(0.36, prog * 0.42)
        cy = _lerp(bot_y - 10 * s, top_y + 72 * s, p)
        _draw_stickman(draw, cx, cy, 0.92 * s, col, t * (10 if is_hero else 5.0), dna, is_hero=is_hero, running=True, pose="run")
        tw, _ = _text_size(draw, word, f_lbl)
        draw.text((cx - tw / 2, bot_y + 16 * s), word, font=f_lbl, fill=col)


def _scene_gravity_drop(draw, w, h, prog, t, words, dna):
    pal = dna["palette"]
    fg, acc, sec, muted = tuple(pal["fg"]), tuple(pal["accent"]), tuple(pal["secondary"]), tuple(pal["muted"])
    s = w / 720.0
    f_lbl = _font(dna["font_path"], int(18 * s))

    # Upward rushing sky rings
    for k in range(6):
        ry = h - ((t * 280 * s + k * h * 0.19) % (h * 1.05))
        if h * 0.20 < ry < h * 0.86:
            draw.ellipse([w * 0.12, ry - 12 * s, w * 0.88, ry + 12 * s], outline=_mix_bg(pal["bg_bot"], acc if k % 2 == 0 else fg, 0.24), width=2)

    n = len(words)
    for i, word in enumerate(words):
        is_hero = (i == n - 1)
        cx = w * (0.20 + i * (0.60 / max(1, n - 1))) if n > 1 else w * 0.5
        if is_hero:
            p = min(0.95, prog ** 1.1)
        elif n == 3 and i == 1:
            p = min(0.60, prog * 0.65)
        else:
            p = min(0.32, prog * 0.36)
        cy = _lerp(h * 0.28, h * 0.78, p) + math.sin(t * 4.5 + i) * 10 * s
        col = acc if is_hero else (sec if i == 1 else muted)

        # Speed streaks above diver
        for k in range(3):
            ox = (k - 1) * 16 * s
            draw.line([cx + ox, cy - 82 * s, cx + ox, cy - 130 * s], fill=_mix_bg(pal["bg_bot"], col, 0.5), width=2)

        # Parachute opens near bottom for hero
        if is_hero and prog > 0.72:
            draw.pieslice([cx - 56 * s, cy - 150 * s, cx + 56 * s, cy - 80 * s], 180, 360, fill=acc)
            draw.line([cx - 50 * s, cy - 115 * s, cx, cy - 66 * s], fill=fg, width=2)
            draw.line([cx + 50 * s, cy - 115 * s, cx, cy - 66 * s], fill=fg, width=2)

        _draw_stickman(draw, cx, cy, 0.96 * s, col, t * 8.0 + i, dna, is_hero=is_hero, running=False, pose="fall")
        tw, _ = _text_size(draw, word, f_lbl)
        draw.text((cx - tw / 2, cy + 16 * s), word, font=f_lbl, fill=col)


def _scene_pendulum_bridge(draw, w, h, prog, t, words, dna):
    pal = dna["palette"]
    fg, acc, sec, muted = tuple(pal["fg"]), tuple(pal["accent"]), tuple(pal["secondary"]), tuple(pal["muted"])
    s = w / 720.0
    f_lbl = _font(dna["font_path"], int(18 * s))

    n = len(words)
    lane_ys = [h * (0.34 + i * (0.40 / max(1, n - 1))) for i in range(n)] if n > 1 else [h * 0.52]

    for i, word in enumerate(words):
        is_hero = (i == n - 1)
        by = lane_ys[i]
        col = acc if is_hero else (sec if i == 1 else muted)

        # Bridge deck
        draw.line([w * 0.06, by, w * 0.94, by], fill=_mix_bg(pal["bg_bot"], col if is_hero else fg, 0.45), width=6)

        # Swinging pendulums
        for p_idx in range(2):
            pivot_x = w * (0.38 + p_idx * 0.30)
            pivot_y = by - 95 * s
            ang = math.sin(t * (2.6 + p_idx * 0.5) + i * 1.1) * 0.55
            bob_x = pivot_x + math.sin(ang) * 76 * s
            bob_y = pivot_y + math.cos(ang) * 76 * s
            draw.line([pivot_x, pivot_y, bob_x, bob_y], fill=_mix_bg(pal["bg_bot"], fg, 0.4), width=2)
            draw.ellipse([bob_x - 13 * s, bob_y - 13 * s, bob_x + 13 * s, bob_y + 13 * s], fill=sec if not is_hero else fg)

        if is_hero:
            p = min(0.95, prog ** 1.1)
        elif n == 3 and i == 1:
            p = min(0.62, prog * 0.68)
        else:
            p = min(0.32, prog * 0.36)
        cx = _lerp(w * 0.12, w * 0.88, p)
        _draw_stickman(draw, cx, by - 4 * s, 0.92 * s, col, t * (10 if is_hero else 5.5), dna, is_hero=is_hero, running=True, pose="run")
        draw.text((w * 0.07, by - 88 * s), word, font=f_lbl, fill=col)


SCENE_ENGINES = {
    "radial_arena": _scene_radial_arena,
    "isometric_stairs": _scene_isometric_stairs,
    "bar_chart_race": _scene_bar_chart_race,
    "gate_sprint": _scene_gate_sprint,
    "gravity_drop": _scene_gravity_drop,
    "pendulum_bridge": _scene_pendulum_bridge,
}


# ---------------------------------------------------------------------------
# Unique Boosted Procedural Audio Engine (key, scale, BPM from DesignDNA)
# ---------------------------------------------------------------------------

def _build_procedural_audio(wav_path: str, duration: float, dna: dict):
    aud = dna["audio"]
    bpm = aud["bpm"]
    root = aud["root_hz"]
    semis = aud["semitones"]
    pulse_style = aud["pulse_style"]

    n = int(SR * duration)
    t = np.arange(n, dtype=np.float32) / SR
    beat = t * (bpm / 60.0)

    # Evolving chord pad across 4 bars
    sig = np.zeros(n, dtype=np.float32)
    bar_idx = (beat / 4.0).astype(np.int32)
    prog_steps = [0, 3 % len(semis), 4 % len(semis), 2 % len(semis)]
    chord_freq = np.array([root * (2.0 ** (semis[prog_steps[b % 4]] / 12.0)) for b in range(int(duration * 4) + 8)], dtype=np.float32)
    f_arr = chord_freq[np.clip(bar_idx, 0, len(chord_freq) - 1)]
    phase = np.cumsum(2.0 * np.pi * f_arr / SR, dtype=np.float64).astype(np.float32)
    pad = 0.24 * np.sin(phase) + 0.14 * np.sin(phase * 1.5) + 0.10 * np.sin(phase * 2.0)

    # Rhythmic bass pulse
    if pulse_style == "four_on_floor":
        env = np.exp(-((beat % 1.0) * 5.2))
    elif pulse_style == "syncopated":
        env = np.exp(-(((beat * 1.5) % 1.0) * 6.0))
    elif pulse_style == "heartbeat":
        env = np.exp(-((beat % 1.0) * 8.0)) + 0.65 * np.exp(-(((beat + 0.72) % 1.0) * 9.0))
    else:
        env = 0.55 + 0.45 * np.sin(2.0 * np.pi * beat * 0.25)

    kick = env * 0.45 * np.sin(2.0 * np.pi * (48.0 + 38.0 * env) * t)

    # Arpeggio sparkle
    arp_idx = (beat * 2.0).astype(np.int32) % len(semis)
    arp_f = root * 4.0 * np.array([2.0 ** (semis[k] / 12.0) for k in range(len(semis))], dtype=np.float32)[arp_idx]
    arp_phase = np.cumsum(2.0 * np.pi * arp_f / SR, dtype=np.float64).astype(np.float32)
    arp_env = np.exp(-(((beat * 2.0) % 1.0) * 4.8))
    arp = 0.18 * arp_env * np.sin(arp_phase)

    sig = pad + kick + arp
    # Fade in/out
    fade = np.minimum(1.0, np.minimum(t / 0.4, (duration - t) / 0.8))
    sig *= fade
    sig = np.tanh(sig * 1.45)
    peak = float(np.max(np.abs(sig)))
    if peak > 1e-6:
        sig = sig * (0.92 / peak)

    pcm = (sig * 32767.0).astype(np.int16)
    with wave.open(wav_path, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())


# ---------------------------------------------------------------------------
# Main Video Render Function
# ---------------------------------------------------------------------------

def render_procedural_video(plan: dict, dna: dict, out_dir: str, full_hd: bool = False) -> tuple[str, str]:
    os.makedirs(out_dir, exist_ok=True)
    w, h = (1080, 1920) if full_hd else (720, 1280)
    duration = float(dna["params"]["duration_sec"])
    total_frames = int(duration * FPS)
    end_card_sec = 4.2
    action_sec = duration - end_card_sec

    fmt = dna["format"]
    scene_fn = SCENE_ENGINES.get(fmt, _scene_radial_arena)
    pal = dna["palette"]
    rng = random.Random(dna["seed"])
    particles = [
        (rng.random(), rng.random(), rng.uniform(1.6, 5.2), rng.uniform(0.5, 1.8), rng.randint(0, 2))
        for _ in range(dna["params"]["particle_count"])
    ]

    base_bg = _make_base_gradient(w, h, pal["bg_top"], pal["bg_bot"], dna["params"]["gradient_angle"])

    video_path = os.path.join(out_dir, "short.mp4")
    preview_path = os.path.join(out_dir, "preview.jpg")
    audio_path = os.path.join(out_dir, "audio.wav")

    _build_procedural_audio(audio_path, duration, dna)

    words = plan["words"]
    title_text = " vs ".join(words)
    sub_text = plan.get("hook") or f"{fmt.replace('_', ' ').upper()}"
    if len(sub_text) > 42:
        sub_text = sub_text[:39].rstrip() + "..."

    cmd = [
        "ffmpeg", "-y", "-loglevel", "error",
        "-f", "rawvideo", "-vcodec", "rawvideo",
        "-s", f"{w}x{h}", "-pix_fmt", "rgb24", "-r", str(FPS),
        "-i", "-",
        "-i", audio_path,
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "128k", "-shortest",
        video_path,
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    mid_idx = int(total_frames * 0.56)

    try:
        for fi in range(total_frames):
            t = fi / FPS
            frame = base_bg.copy()
            draw = ImageDraw.Draw(frame)

            _draw_backdrop_pattern(draw, w, h, t, dna, particles)
            _draw_frame_chrome(draw, w, h, dna)

            if t < action_sec:
                prog = min(1.0, t / action_sec)
                day_num = 1 + int(prog * 364)
                _draw_title_header(draw, w, h, title_text, sub_text, dna)
                _draw_hud(draw, w, h, prog, day_num, dna)
                scene_fn(draw, w, h, prog, t, words, dna)
            else:
                _draw_end_card(draw, w, h, plan, dna, t - action_sec)

            _draw_watermark(draw, w, h, dna)

            if fi == mid_idx:
                frame.save(preview_path, quality=90)

            proc.stdin.write(frame.tobytes())
    finally:
        proc.stdin.close()
        proc.wait()

    if os.path.exists(audio_path):
        os.remove(audio_path)

    print(f"[procedural] Done! fmt={fmt} mode={pal['mode']} pat={dna['pattern']} head={dna['head_style']} dna={dna['fingerprint']} -> {video_path}")
    return video_path, preview_path


def render_single_preview_frame(plan: dict, dna: dict, size: tuple[int, int] = (360, 640), prog: float = 0.62) -> Image.Image:
    """Utility for quick visual inspection of procedural DNA designs."""
    w, h = size
    pal = dna["palette"]
    rng = random.Random(dna["seed"])
    particles = [
        (rng.random(), rng.random(), rng.uniform(1.6, 5.2), rng.uniform(0.5, 1.8), rng.randint(0, 2))
        for _ in range(dna["params"]["particle_count"])
    ]
    frame = _make_base_gradient(w, h, pal["bg_top"], pal["bg_bot"], dna["params"]["gradient_angle"])
    draw = ImageDraw.Draw(frame)
    _draw_backdrop_pattern(draw, w, h, prog * 15.0, dna, particles)
    _draw_frame_chrome(draw, w, h, dna)
    words = plan["words"]
    title_text = " vs ".join(words)
    sub_text = f"{dna['format'].replace('_', ' ').upper()} • {pal['mode'].replace('_', ' ').upper()}"
    _draw_title_header(draw, w, h, title_text, sub_text, dna)
    _draw_hud(draw, w, h, prog, 1 + int(prog * 364), dna)
    scene_fn = SCENE_ENGINES.get(dna["format"], _scene_radial_arena)
    scene_fn(draw, w, h, prog, prog * 15.0, words, dna)
    _draw_watermark(draw, w, h, dna)
    return frame
