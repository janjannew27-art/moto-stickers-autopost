"""
Free Live Trend Finder for Moto Stickers Auto-Post.
Zero extra API keys & zero YouTube upload quota required!

Sources (checked in order with clean fallbacks):
1. Google Trends Daily RSS (live trending topics right now)
2. YouTube Search Autocomplete (live trending mindset/self-improvement queries)
3. Optional YouTube Data API v3 mostPopular (only if YOUTUBE_API_KEY secret is set)
"""

import json
import os
import random
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from typing import List, Optional

MINDSET_SEEDS = [
    "discipline mindset",
    "money habits",
    "stop procrastinating",
    "success habits",
    "self improvement",
    "study motivation",
    "fitness discipline",
    "productivity tips",
    "rich vs poor",
    "ai productivity",
]

# Keywords mapped to high-retention stickman battle formats (fallback when no Gemini key)
KEYWORD_TO_BATTLE = {
    ("money", "rich", "salary", "cash", "stock", "crypto", "market", "invest", "bank", "price", "tax"): (
        ("SPEND", "SAVE", "INVEST"),
        "Real life: Buying status keeps you broke. Investing builds freedom.",
        "Build assets, not bills.",
    ),
    ("ai", "chatgpt", "gemini", "robot", "tech", "code", "coding", "app"): (
        ("IGNORE AI", "USE AI", "BUILD WITH AI"),
        "Real life: Fear slows you down. Learning tools multiplies your speed.",
        "Adapt faster than fear.",
    ),
    ("gym", "workout", "fitness", "health", "run", "diet", "weight", "protein", "sleep"): (
        ("EXCUSES", "DIET", "DISCIPLINE"),
        "Real life: 30 min daily beats 1 intense week then quitting.",
        "Health compounds daily.",
    ),
    ("exam", "study", "school", "college", "student", "university", "job", "interview", "resume"): (
        ("CRAM", "READ", "PRACTICE"),
        "Real life: Active practice beats re-reading notes for 5 hours.",
        "Practice beats panic.",
    ),
    ("viral", "youtube", "video", "creator", "tiktok", "channel", "content", "social", "phone"): (
        ("SCROLL", "CONSUME", "CREATE"),
        "Real life: 1 hour creating beats 3 hours watching others win.",
        "Create before consuming.",
    ),
    ("time", "morning", "habit", "focus", "lazy", "procrastinat", "productiv"): (
        ("WAIT", "PLAN", "EXECUTE"),
        "Real life: Starting imperfect beats waiting all week to start.",
        "Action beats overthinking.",
    ),
}


def _fetch_google_trends(geo: str = "US") -> List[str]:
    url = f"https://trends.google.com/trending/rss?geo={geo}"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=12) as resp:
        xml_bytes = resp.read()
    root = ET.fromstring(xml_bytes)
    titles: List[str] = []
    for item in root.findall("./channel/item"):
        t = item.findtext("title")
        if t and 3 <= len(t.strip()) <= 60:
            titles.append(t.strip())
    return titles


def _fetch_youtube_suggestions(seed: str) -> List[str]:
    q = urllib.parse.quote(seed)
    url = f"https://suggestqueries.google.com/complete/search?client=youtube&ds=yt&q={q}"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=10) as resp:
        raw = resp.read().decode("utf-8", errors="ignore")
    # Response is JSONP: window.google.ac.h(...)
    start = raw.find("[")
    end = raw.rfind("]")
    if start == -1 or end == -1:
        return []
    data = json.loads(raw[start : end + 1])
    if len(data) < 2:
        return []
    return [str(entry[0]).strip() for entry in data[1] if entry and len(str(entry[0]).strip()) >= 4]


def _fetch_yt_trending_api(api_key: str) -> List[str]:
    region = os.environ.get("TREND_REGION", "US").strip() or "US"
    url = (
        "https://www.googleapis.com/youtube/v3/videos"
        f"?part=snippet&chart=mostPopular&maxResults=15&regionCode={region}&key={api_key}"
    )
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=12) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    return [
        str(item["snippet"]["title"]).strip()
        for item in data.get("items", [])
        if item.get("snippet", {}).get("title")
    ]


def get_trending_topic(recent_trends: Optional[List[str]] = None) -> Optional[str]:
    """Return one fresh live trending topic string (or None if offline)."""
    used = {t.lower() for t in (recent_trends or [])}
    candidates: List[str] = []

    # 1. Optional YouTube API mostPopular (1 quota unit)
    yt_key = os.environ.get("YOUTUBE_API_KEY", "").strip()
    if yt_key:
        try:
            candidates.extend(_fetch_yt_trending_api(yt_key))
        except Exception as e:
            print(f"[trend_finder] YT API skipped: {e}")

    # 2. Free YouTube Search Autocomplete (live niche trends)
    seed = random.choice(MINDSET_SEEDS)
    try:
        candidates.extend(_fetch_youtube_suggestions(seed))
    except Exception as e:
        print(f"[trend_finder] YT suggestions skipped: {e}")

    # 3. Free Google Trends Daily RSS
    geo = os.environ.get("TREND_REGION", "US").strip() or "US"
    try:
        candidates.extend(_fetch_google_trends(geo))
    except Exception as e:
        print(f"[trend_finder] Google Trends skipped: {e}")

    fresh = [c for c in candidates if c.lower() not in used]
    if not fresh:
        return None
    choice = random.choice(fresh[:12])
    print(f"[trend_finder] Live trending topic picked: '{choice}'")
    return choice


def map_trend_to_battle(trend_text: str, mode: int):
    """Map a live trend string into a relevant battle + real-life lesson (no AI key needed)."""
    low = trend_text.lower()
    for keys, (words3, real_life, lesson) in KEYWORD_TO_BATTLE.items():
        if any(k in low for k in keys):
            words = list(words3) if mode == 3 else [words3[0], words3[2]]
            return words, real_life, lesson
    return None
