"""
Topic, Scene & SEO Metadata Engine for Moto Stickers Auto-Post.

Features:
- Generates a fresh "X vs Y vs Z" mindset topic every run (no repeats).
- Rotates across 6 distinct visual scene archetypes so every video looks new.
- Optional free Gemini API integration (set GEMINI_API_KEY in GitHub Secrets)
  for infinite unique topics and high-converting SEO titles, descriptions, and tags.
- Zero-dependency fallback bank (36 unique topics) when no API key is set.
"""

import json
import os
import random
import urllib.error
import urllib.request
from typing import Any, Dict, List

ACCENT_COLORS = {
    "Gold":   [255, 208, 43],
    "Green":  [46, 224, 110],
    "Blue":   [56, 165, 255],
    "Purple": [178, 92, 255],
    "Orange": [255, 145, 36],
    "Cyan":   [36, 225, 235],
}

SCENE_TYPES = [
    {
        "id": "falling_floor",
        "title_hook": "Who Survives the Falling Floor?",
        "short_desc": "collapsing tiles over the void",
    },
    {
        "id": "burning_rope",
        "title_hook": "Who Crosses the Burning Rope?",
        "short_desc": "a burning rope bridge disappearing behind them",
    },
    {
        "id": "rising_water",
        "title_hook": "Who Escapes the Rising Water?",
        "short_desc": "rising water flooding the chamber",
    },
    {
        "id": "steep_climb",
        "title_hook": "Who Reaches the Summit First?",
        "short_desc": "a brutal steep mountain climb against wind",
    },
    {
        "id": "breaking_bridge",
        "title_hook": "Who Crosses the Cracking Glass?",
        "short_desc": "a fragile glass bridge cracking beneath every step",
    },
    {
        "id": "wall_breaker",
        "title_hook": "Who Breaks Through the Wall?",
        "short_desc": "massive stone walls blocking the finish line",
    },
    {
        "id": "laser_gates",
        "title_hook": "Who Beats the Laser Gates?",
        "short_desc": "pulsing security laser gates sweeping the corridor",
    },
    {
        "id": "moving_trains",
        "title_hook": "Who Outruns the Speeding Train?",
        "short_desc": "high-speed trains tearing through the tunnel tracks",
    },
    {
        "id": "collapsing_bridge",
        "title_hook": "Who Crosses the Collapsing Bridge?",
        "short_desc": "a suspension bridge snapping plank by plank",
    },
    {
        "id": "spike_pit",
        "title_hook": "Who Survives the Spike Pit?",
        "short_desc": "narrow ledges stretching over razor-sharp spikes",
    },
    {
        "id": "rolling_boulder",
        "title_hook": "Who Outruns the Giant Boulder?",
        "short_desc": "a massive rolling boulder chasing them down the track",
    },
    {
        "id": "moving_platforms",
        "title_hook": "Who Masters the Moving Platforms?",
        "short_desc": "drifting sky platforms rising and falling over an abyss",
    },
]

# 36 built-in "X vs Y vs Z" mindset topics (3rd word = extreme mindset)
FALLBACK_TOPICS = [
    ("DOUBT", "PLAN", "ACTION", "Overthinking keeps you stuck while action saves you."),
    ("LUCK", "MONEY", "DISCIPLINE", "Shortcuts break under pressure. Discipline carries you."),
    ("FEAR", "PRIDE", "GRIT", "Pride looks strong until the pressure actually hits."),
    ("LAZY", "BUSY", "LOCKED-IN", "Being busy is not the same as moving forward."),
    ("EXCUSES", "EFFORT", "EXECUTION", "Excuses feel safe today and cost you everything tomorrow."),
    ("QUIT", "TRY", "OBSESS", "Most people quit right before the breakthrough."),
    ("COMFORT", "HUSTLE", "MASTERY", "Comfort slowly steals the life you wanted."),
    ("WAIT", "HOPE", "BUILD", "Waiting for the right moment steals every moment."),
    ("FOLLOW", "LEAD", "UNSTOPPABLE", "Followers wait for permission. Unstoppable minds move."),
    ("WISH", "WORK", "WIN", "Wishes never beat daily execution."),
    ("TALK", "SHOW", "DOMINATE", "Big talk fades fast when real work begins."),
    ("SCROLL", "STUDY", "SHIP", "Learning means nothing until you build something real."),
    ("SLEEP", "GRIND", "CONQUER", "How you spend your mornings decides your year."),
    ("BLAME", "LEARN", "OWN IT", "Responsibility is the fastest shortcut to growth."),
    ("START", "STOP", "FINISH", "Everyone loves day one. Few finish day 365."),
    ("REACT", "THINK", "CONTROL", "Control your reaction and nobody controls you."),
    ("CHEAT", "SAVE", "INVEST", "Short-term tricks never beat long-term compounding."),
    ("ENVY", "ADMIRE", "OUTWORK", "Jealousy wastes energy that effort turns into results."),
    ("DREAM", "DARE", "DEDICATE", "Dedication turns distant dreams into daily habits."),
    ("PANIC", "PAUSE", "PERSIST", "Calm persistence wins every long battle."),
    ("FAKE", "FLEX", "FOUNDATION", "Real foundations survive storms that break every flex."),
    ("MOOD", "MOTIVATION", "ROUTINE", "Motivation disappears. Routine keeps you moving."),
    ("EASY", "HARD", "RELENTLESS", "Easy choices build a hard life later."),
    ("NOISE", "SILENCE", "FOCUS", "One hour of deep focus beats ten hours of noise."),
    ("CRASH", "COAST", "CLIMB", "Coasting only works when you are going downhill."),
    ("LATE", "READY", "EARLY", "Showing up early buys calm under pressure."),
    ("STRESS", "BREATHE", "EXECUTE", "Clarity arrives the second you take the first step."),
    ("SPEND", "BUDGET", "BUILD", "Wealth grows from what you build, not what you show."),
    ("HYPE", "HABIT", "LEGACY", "Hype lasts a weekend. Habits build a lifetime."),
    ("DRIFT", "AIM", "STRIKE", "A clear target turns wasted effort into momentum."),
    ("SHY", "BOLD", "FEARLESS", "Confidence is built after the scary step, not before."),
    ("RUSH", "PACE", "ENDURE", "Endurance beats speed when the road gets long."),
    ("COPY", "CREATE", "INNOVATE", "Copies always arrive second to the original."),
    ("FORGET", "FORGIVE", "FORWARD", "Moving forward beats replaying yesterday."),
    ("BREAK", "BEND", "UNBREAKABLE", "Pressure reveals who bends and who breaks."),
    ("ZERO", "ONE", "ONE HUNDRED", "Day one builds the bridge to day 365."),
]

THOUGHT_BANKS = {
    "day1": [
        "Maybe tomorrow...",
        "Too risky today.",
        "I'll wait for a sign.",
        "Not ready yet.",
    ],
    "day30": [
        "Good enough for now.",
        "Trying to look smart.",
        "Just one shortcut.",
        "Almost had it.",
    ],
    "day100": [
        "Halfway hurts.",
        "Don't stop now.",
        "One step at a time.",
        "Stay steady.",
    ],
    "day365": [
        "KEEP MOVING.",
        "NO EXCUSES.",
        "LOCKED IN.",
        "ALL IN.",
    ],
}


def load_history(path: str) -> Dict[str, Any]:
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    return {"used_topics": [], "recent_scenes": [], "uploads": []}


def save_history(path: str, history: Dict[str, Any]) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(history, f, indent=2)


def _call_gemini(prompt: str, api_key: str) -> str:
    url = (
        "https://generativelanguage.googleapis.com/v1beta/models/"
        f"gemini-2.0-flash:generateContent?key={api_key}"
    )
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.95, "responseMimeType": "application/json"},
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    return data["candidates"][0]["content"]["parts"][0]["text"]


def pick_scene(history: Dict[str, Any]) -> Dict[str, str]:
    recent = history.get("recent_scenes", [])[-11:]
    candidates = [s for s in SCENE_TYPES if s["id"] not in recent]
    if not candidates:
        candidates = SCENE_TYPES
    return random.choice(candidates)


def pick_color() -> Dict[str, Any]:
    name = random.choice(list(ACCENT_COLORS.keys()))
    return {"name": name, "rgb": ACCENT_COLORS[name]}


def generate_content_plan(history_path: str) -> Dict[str, Any]:
    history = load_history(history_path)
    used_topics: List[str] = history.get("used_topics", [])
    scene = pick_scene(history)
    color = pick_color()
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()

    if api_key:
        try:
            recent_str = ", ".join(used_topics[-25:]) or "none"
            prompt = (
                "Generate ONE viral stickman YouTube Short concept in the 'X vs Y vs Z' format.\n"
                f"Avoid these already used topics: {recent_str}\n"
                f"The visual scene is: {scene['title_hook']} ({scene['short_desc']}).\n"
                "Rules:\n"
                "- words: array of 3 punchy UPPERCASE mindset words/short phrases (max 11 chars each).\n"
                "  3rd word is the winning extreme mindset.\n"
                "- hook: 1 short emotional sentence (max 12 words).\n"
                "- thoughts: object with keys day1, day30, day100, day365 (each max 4 words).\n"
                "- seo_title: viral YouTube Shorts title under 75 chars, include 'vs' and '#Shorts'.\n"
                "- seo_description: engaging 3-4 line description ending with a comment question + 5 hashtags.\n"
                "- seo_tags: array of 12-15 high-volume YouTube search tags (strings).\n"
                "Return valid JSON only."
            )
            raw = _call_gemini(prompt, api_key)
            ai = json.loads(raw)
            words = [str(w).strip().upper()[:12] for w in ai["words"][:3]]
            if len(words) == 3 and " vs ".join(words) not in used_topics:
                plan = {
                    "topic_key": " vs ".join(words),
                    "words": words,
                    "hook": str(ai["hook"]).strip(),
                    "scene": scene["id"],
                    "scene_hook": scene["title_hook"],
                    "accent_name": color["name"],
                    "accent_rgb": color["rgb"],
                    "thoughts": {
                        "day1": str(ai["thoughts"]["day1"])[:26],
                        "day30": str(ai["thoughts"]["day30"])[:26],
                        "day100": str(ai["thoughts"]["day100"])[:26],
                        "day365": str(ai["thoughts"]["day365"])[:22].upper(),
                    },
                    "seo_title": str(ai["seo_title"]).strip()[:95],
                    "seo_description": str(ai["seo_description"]).strip(),
                    "seo_tags": [str(t).strip() for t in ai.get("seo_tags", [])][:18],
                    "source": "gemini",
                }
                return plan
        except (urllib.error.URLError, KeyError, ValueError, json.JSONDecodeError) as e:
            print(f"[topic_engine] Gemini fallback triggered: {e}")

    # Deterministic fallback bank (no API key required)
    available = [
        t for t in FALLBACK_TOPICS
        if f"{t[0]} vs {t[1]} vs {t[2]}" not in used_topics
    ]
    if not available:
        # Cycle cleanly if all 36 topics have been used
        available = FALLBACK_TOPICS

    w1, w2, w3, hook = random.choice(available)
    topic_key = f"{w1} vs {w2} vs {w3}"
    title_base = f"{w1.title()} vs {w2.title()} vs {w3.title()}: {scene['title_hook']}"
    seo_title = f"{title_base} #Shorts"
    if len(seo_title) > 95:
        seo_title = f"{w1.title()} vs {w2.title()} vs {w3.title()} | 365 Days #Shorts"

    seo_description = (
        f"{w1.title()} vs {w2.title()} vs {w3.title()} — facing {scene['short_desc']} over 365 days.\n\n"
        f"{hook}\n\n"
        f"Which one are you: {w1}, {w2}, or {w3}? Comment below!\n\n"
        "#Shorts #Mindset #Discipline #Stickman #Motivation #SelfImprovement #MotoStickers"
    )
    seo_tags = [
        f"{w1.lower()} vs {w2.lower()} vs {w3.lower()}",
        w3.lower(),
        "mindset",
        "discipline",
        "stickman animation",
        "youtube shorts",
        "motivation",
        "self improvement",
        "365 days challenge",
        "success mindset",
        "consistency",
        "daily habits",
        "moto stickers",
    ]

    return {
        "topic_key": topic_key,
        "words": [w1, w2, w3],
        "hook": hook,
        "scene": scene["id"],
        "scene_hook": scene["title_hook"],
        "accent_name": color["name"],
        "accent_rgb": color["rgb"],
        "thoughts": {
            "day1": random.choice(THOUGHT_BANKS["day1"]),
            "day30": random.choice(THOUGHT_BANKS["day30"]),
            "day100": random.choice(THOUGHT_BANKS["day100"]),
            "day365": random.choice(THOUGHT_BANKS["day365"]),
        },
        "seo_title": seo_title,
        "seo_description": seo_description,
        "seo_tags": seo_tags,
        "source": "builtin",
    }
