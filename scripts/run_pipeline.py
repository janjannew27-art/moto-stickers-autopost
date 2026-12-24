#!/usr/bin/env python3
"""
End-to-end Moto Stickers Auto-Post Pipeline:
Alternates automatically between TWO viral formats:
  1. 'story'  — 8-shot cinematic wordless motivational story (like Look Up)
  2. 'battle' — Continuous DAY 1 -> 365 battle (12 scenes, 120 themes, 2-way & 3-way)
"""

import argparse
import datetime
import json
import os
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(SCRIPT_DIR)
sys.path.insert(0, SCRIPT_DIR)

from render_story import pick_story, render_story_video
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
    ap.add_argument("--format", choices=["auto", "story", "battle"], default="auto")
    args = ap.parse_args()

    dry_run = args.dry_run or os.environ.get("DRY_RUN", "false").lower() == "true"
    os.makedirs(OUT_DIR, exist_ok=True)
    history = load_history(HISTORY_PATH)

    # Alternate cleanly between cinematic wordless story and DAY 1-365 battle!
    if args.format == "auto":
        last_fmt = history.get("last_format", "battle")
        fmt = "story" if last_fmt == "battle" else "battle"
    else:
        fmt = args.format

    if fmt == "story":
        story = pick_story(history.get("recent_stories", []))
        print(f"[pipeline] Format: STORY | id={story['id']}")
        print(f"[pipeline] Title : {story['title']}")
        render_story_video(story, OUT_DIR, full_hd=args.full)
        meta_title = story["title"]
        meta_desc = story["desc"]
        meta_tags = story["tags"]
        topic_key = f"story:{story['id']}"
        plan_meta = {"format": "story", "story_id": story["id"]}
    else:
        plan = generate_content_plan(HISTORY_PATH)
        with open(PLAN_PATH, "w", encoding="utf-8") as f:
            json.dump(plan, f, indent=2)
        print(f"[pipeline] Format: BATTLE | Topic: {plan['topic_key']} ({plan['source']})")
        print(f"[pipeline] Scene : {plan['scene']} | Accent: {plan['accent_name']} | Char: {plan.get('character_style')} | Theme: {(plan.get('theme') or {}).get('id')}")
        if plan.get("trending_topic"):
            print(f"[pipeline] Trend : {plan['trending_topic']}")
        print(f"[pipeline] Title : {plan['seo_title']}")
        render_video(PLAN_PATH, full_hd=args.full)
        meta_title = plan["seo_title"]
        meta_desc = plan["seo_description"]
        meta_tags = plan["seo_tags"]
        topic_key = plan["topic_key"]
        plan_meta = {"format": "battle", "plan": plan}

    result = {
        "timestamp_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "format": fmt,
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
        history["last_format"] = fmt
        if fmt == "story":
            sid = plan_meta["story_id"]
            history.setdefault("recent_stories", []).append(sid)
            history["recent_stories"] = history["recent_stories"][-3:]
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
            "topic": topic_key,
            "youtube": result["youtube"],
            "facebook": result["facebook"],
        })
        save_history(HISTORY_PATH, history)
        print("[pipeline] Updated data/history.json")


if __name__ == "__main__":
    main()
