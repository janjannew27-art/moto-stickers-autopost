#!/usr/bin/env python3
"""
End-to-end Moto Stickers Auto-Post Pipeline:
1. Pick a fresh 'X vs Y vs Z' topic + distinct visual scene + accent color
2. Generate SEO title, description, and tags
3. Render vertical 9:16 MP4 video + audio + preview image
4. Upload to YouTube Shorts (if credentials are configured & not dry-run)
5. Upload to Facebook Page Reels (if credentials are configured & not dry-run)
6. Update data/history.json so no topic repeats
"""

import argparse
import datetime
import json
import os
import sys

# Ensure sibling imports work regardless of CWD
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(SCRIPT_DIR)
sys.path.insert(0, SCRIPT_DIR)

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
    args = ap.parse_args()

    dry_run = args.dry_run or os.environ.get("DRY_RUN", "false").lower() == "true"
    os.makedirs(OUT_DIR, exist_ok=True)

    # 1. Pick fresh topic + scene + SEO metadata
    plan = generate_content_plan(HISTORY_PATH)
    with open(PLAN_PATH, "w", encoding="utf-8") as f:
        json.dump(plan, f, indent=2)

    print(f"[pipeline] Topic : {plan['topic_key']} ({plan['source']})")
    print(f"[pipeline] Scene : {plan['scene']} | Accent: {plan['accent_name']} | Char: {plan.get('character_style')} | Theme: {(plan.get('theme') or {}).get('id')}")
    if plan.get("trending_topic"):
        print(f"[pipeline] Trend : {plan['trending_topic']}")
    print(f"[pipeline] Title : {plan['seo_title']}")

    # 2. Render video
    render_video(PLAN_PATH, full_hd=args.full)

    result = {
        "timestamp_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "topic_key": plan["topic_key"],
        "scene": plan["scene"],
        "accent_name": plan["accent_name"],
        "seo_title": plan["seo_title"],
        "seo_description": plan["seo_description"],
        "seo_tags": plan["seo_tags"],
        "dry_run": dry_run,
        "youtube": None,
        "facebook": None,
    }

    # 3. Upload to YouTube
    if not dry_run and os.environ.get("YOUTUBE_REFRESH_TOKEN"):
        try:
            result["youtube"] = upload_to_youtube(
                VIDEO_PATH,
                plan["seo_title"],
                plan["seo_description"],
                plan["seo_tags"],
            )
        except Exception as e:
            print(f"[pipeline] YouTube upload error: {e}")
            result["youtube"] = {"error": str(e)}
    else:
        print("[pipeline] Skipping YouTube upload (dry-run or missing secrets).")

    # 4. Upload to Facebook Page
    if not dry_run and os.environ.get("FB_PAGE_ACCESS_TOKEN"):
        try:
            result["facebook"] = upload_to_facebook_reel(
                VIDEO_PATH,
                plan["seo_title"],
                plan["seo_description"],
            )
        except Exception as e:
            print(f"[pipeline] Facebook upload error: {e}")
            result["facebook"] = {"error": str(e)}
    else:
        print("[pipeline] Skipping Facebook upload (dry-run or missing secrets).")

    with open(META_PATH, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2)

    # 5. Update history (even in dry-run? No, only when live OR when requested)
    if not dry_run:
        history = load_history(HISTORY_PATH)
        if plan["topic_key"] not in history["used_topics"]:
            history["used_topics"].append(plan["topic_key"])
        history["recent_scenes"].append(plan["scene"])
        history["recent_scenes"] = history["recent_scenes"][-11:]
        history.setdefault("recent_characters", []).append(plan.get("character_style", "classic"))
        history["recent_characters"] = history["recent_characters"][-5:]
        history.setdefault("recent_themes", []).append((plan.get("theme") or {}).get("id", "obsidian_night"))
        history["recent_themes"] = history["recent_themes"][-40:]
        history.setdefault("recent_modes", []).append(plan.get("mode", len(plan["words"])))
        history["recent_modes"] = history["recent_modes"][-6:]
        if plan.get("trending_topic"):
            history.setdefault("recent_trends", []).append(plan["trending_topic"])
            history["recent_trends"] = history["recent_trends"][-40:]
        history["uploads"].append({
            "timestamp_utc": result["timestamp_utc"],
            "topic": plan["topic_key"],
            "scene": plan["scene"],
            "accent": plan["accent_name"],
            "youtube": result["youtube"],
            "facebook": result["facebook"],
        })
        save_history(HISTORY_PATH, history)
        print("[pipeline] Updated data/history.json")


if __name__ == "__main__":
    main()
