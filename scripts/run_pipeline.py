#!/usr/bin/env python3
"""
End-to-end Moto Stickers Auto-Post Pipeline — UNLIMITED Procedural Design Engine.

Every single video receives a cryptographically seeded, collision-checked
DesignDNA signature combining:
  - 10 macro visual layout engines (6 procedural + 4 classic)
  - 6 color modes (including light editorial paper themes!)
  - Continuous HSL harmonic color generation (infinite palettes; NO red accent)
  - 18 procedural backdrop generators with continuous angle/spacing/drift params
  - 4 font families x 8 title box geometries x 6 HUD styles x 5 border frames
  - 12 procedural stickman anatomy styles + 5 motion trail styles
  - Unique procedural musical key, scale, and BPM per video

Fingerprints are saved permanently in data/history.json["used_dna"] so NO
two videos ever repeat the same design.
"""

import argparse
import datetime
import json
import os
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(SCRIPT_DIR)
sys.path.insert(0, SCRIPT_DIR)

from design_dna import ALL_FORMATS, PROCEDURAL_FORMATS, generate_unique_dna, record_dna_history
from render_procedural import render_procedural_video
from render_split import render_split_video
from render_story import pick_story, render_story_video
from render_tower import render_tower_video
from render_video import render_video
from topic_engine import generate_content_plan, load_history, save_history
from upload_facebook import upload_to_facebook_reel
from upload_youtube import upload_to_youtube

HISTORY_PATH = os.path.join(REPO_ROOT, "data", "history.json")
OUT_DIR = os.path.join(REPO_ROOT, "out")
PLAN_PATH = os.path.join(OUT_DIR, "plan.json")
META_PATH = os.path.join(OUT_DIR, "metadata.json")
VIDEO_PATH = os.path.join(OUT_DIR, "short.mp4")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true", help="Generate only, skip uploads")
    ap.add_argument("--full", action="store_true", help="Render 1080x1920 Full HD")
    ap.add_argument("--format", choices=["auto"] + ALL_FORMATS, default="auto")
    ap.add_argument("--seed", default=None, help="Optional explicit seed for reproducible design")
    args = ap.parse_args()

    dry_run = args.dry_run or os.environ.get("DRY_RUN", "false").lower() == "true"
    os.makedirs(OUT_DIR, exist_ok=True)
    history = load_history(HISTORY_PATH)

    forced_fmt = None if args.format == "auto" else args.format
    dna = generate_unique_dna(history, seed=args.seed, forced_format=forced_fmt)
    fmt = dna["format"]
    pal = dna["palette"]

    print(
        f"[pipeline] Unique DNA {dna['fingerprint']} | Format: {fmt.upper()} | "
        f"Mode: {pal['mode']} | Pattern: {dna['pattern']} | Accent: {pal['accent_name']} | "
        f"Head: {dna['head_style']} | Font: {dna['font_family']} | "
        f"Audio: {dna['audio']['bpm']} BPM ({dna['audio']['scale']})"
    )

    if fmt == "story":
        story = pick_story(history.get("recent_stories", []))
        print(f"[pipeline] Story : {story['id']} | {story['title']}")
        render_story_video(story, OUT_DIR, full_hd=args.full)
        meta_title = story["title"]
        meta_desc = story["desc"]
        meta_tags = story["tags"]
        topic_key = f"story:{story['id']}"
        plan_meta = {"format": fmt, "story_id": story["id"]}
    else:
        plan = generate_content_plan(HISTORY_PATH)
        # Inject unlimited DNA accent color into classic renderers so they also vary endlessly
        plan["accent_rgb"] = pal["accent"]
        plan["accent_name"] = pal["accent_name"]
        plan["design_dna"] = {
            "fingerprint": dna["fingerprint"],
            "mode": pal["mode"],
            "pattern": dna["pattern"],
            "title_style": dna["title_style"],
            "head_style": dna["head_style"],
        }
        with open(PLAN_PATH, "w", encoding="utf-8") as f:
            json.dump(plan, f, indent=2)
        print(f"[pipeline] Topic : {plan['topic_key']} | Accent: {plan['accent_name']}")
        print(f"[pipeline] Title : {plan['seo_title']}")

        if fmt in PROCEDURAL_FORMATS:
            render_procedural_video(plan, dna, OUT_DIR, full_hd=args.full)
        elif fmt == "vertical_tower":
            render_tower_video(plan, OUT_DIR, full_hd=args.full)
        elif fmt == "split_versus":
            render_split_video(plan, OUT_DIR, full_hd=args.full)
        else:
            render_video(PLAN_PATH, full_hd=args.full)

        meta_title = plan["seo_title"]
        meta_desc = plan["seo_description"]
        meta_tags = plan["seo_tags"]
        topic_key = plan["topic_key"]
        plan_meta = {"format": fmt, "plan": plan}

    result = {
        "timestamp_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "format": fmt,
        "dna_fingerprint": dna["fingerprint"],
        "color_mode": pal["mode"],
        "pattern": dna["pattern"],
        "topic_key": topic_key,
        "seo_title": meta_title,
        "seo_description": meta_desc,
        "seo_tags": meta_tags,
        "dry_run": dry_run,
        "youtube": None,
        "facebook": None,
    }

    if not dry_run and os.environ.get("YOUTUBE_REFRESH_TOKEN"):
        try:
            result["youtube"] = upload_to_youtube(VIDEO_PATH, meta_title, meta_desc, meta_tags)
        except Exception as e:
            print(f"[pipeline] YouTube upload error: {e}")
            result["youtube"] = {"error": str(e)}
    else:
        print("[pipeline] Skipping YouTube upload (dry-run or missing secrets).")

    if not dry_run and os.environ.get("FB_PAGE_ACCESS_TOKEN"):
        try:
            result["facebook"] = upload_to_facebook_reel(VIDEO_PATH, meta_title, meta_desc)
        except Exception as e:
            print(f"[pipeline] Facebook upload error: {e}")
            result["facebook"] = {"error": str(e)}
    else:
        print("[pipeline] Skipping Facebook upload (dry-run or missing secrets).")

    with open(META_PATH, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2)

    if not dry_run:
        record_dna_history(history, dna)
        if fmt == "story":
            sid = plan_meta["story_id"]
            history.setdefault("recent_stories", []).append(sid)
            history["recent_stories"] = history["recent_stories"][-5:]
        else:
            plan = plan_meta["plan"]
            if plan["topic_key"] not in history["used_topics"]:
                history["used_topics"].append(plan["topic_key"])
            history["recent_scenes"].append(plan["scene"])
            history["recent_scenes"] = history["recent_scenes"][-11:]
            history.setdefault("recent_characters", []).append(plan.get("character_style", "classic"))
            history["recent_characters"] = history["recent_characters"][-5:]
            history.setdefault("recent_themes", []).append((plan.get("theme") or {}).get("id", "obsidian_grid"))
            history["recent_themes"] = history["recent_themes"][-40:]
            history.setdefault("recent_modes", []).append(plan.get("mode", len(plan["words"])))
            history["recent_modes"] = history["recent_modes"][-6:]
            if plan.get("trending_topic"):
                history.setdefault("recent_trends", []).append(plan["trending_topic"])
                history["recent_trends"] = history["recent_trends"][-40:]
        history["uploads"].append({
            "timestamp_utc": result["timestamp_utc"],
            "format": fmt,
            "dna_fingerprint": dna["fingerprint"],
            "topic": topic_key,
            "youtube": result["youtube"],
            "facebook": result["facebook"],
        })
        save_history(HISTORY_PATH, history)
        print("[pipeline] Updated data/history.json")


if __name__ == "__main__":
    main()
