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



CHARACTER_STYLES = [
    "classic",
    "headband",
    "cape",
    "visor",
    "crowned",
    "hooded",
]

_THEME_PALETTES = [
    ("obsidian",  [7, 8, 11],   [22, 26, 36],  [24, 26, 32], [74, 78, 90]),
    ("midnight",  [9, 14, 22],  [22, 36, 54],  [19, 28, 40], [68, 96, 128]),
    ("dusk",      [16, 11, 15], [38, 26, 34],  [28, 22, 28], [98, 76, 90]),
    ("emerald",   [6, 16, 14],  [18, 42, 36],  [14, 28, 24], [58, 112, 96]),
    ("indigo",    [11, 8, 22],  [32, 24, 58],  [22, 18, 38], [92, 78, 142]),
    ("steel",     [13, 16, 21], [30, 38, 48],  [24, 29, 36], [88, 102, 118]),
    ("cobalt",    [7, 13, 26],  [20, 36, 68],  [16, 24, 46], [64, 104, 168]),
    ("teal",      [6, 18, 20],  [18, 48, 52],  [14, 30, 34], [58, 124, 132]),
    ("bronze",    [17, 13, 9],  [44, 34, 22],  [30, 24, 18], [116, 94, 64]),
    ("plum",      [18, 9, 20],  [46, 24, 52],  [30, 18, 34], [118, 72, 128]),
    ("slate",     [11, 13, 15], [28, 33, 39],  [22, 26, 30], [82, 92, 104]),
    ("pine",      [8, 15, 11],  [22, 40, 28],  [16, 26, 20], [64, 108, 78]),
]

_THEME_PATTERNS = [
    "grid",
    "dots",
    "stars",
    "speedlines",
    "scanlines",
    "chevrons",
    "hex_mist",
    "radar",
    "pillars",
    "horizon",
]

# 12 palettes x 10 distinct patterns = 120 unique background themes
VISUAL_THEMES = [
    {
        "id": f"{pname}_{pat}",
        "pattern": pat,
        "bg": bg,
        "grid": gr,
        "ledge": ld,
        "top": tp,
    }
    for pname, bg, gr, ld, tp in _THEME_PALETTES
    for pat in _THEME_PATTERNS
]

# 24 built-in 2-person "X vs Y" duels (2nd word = winning mindset)
FALLBACK_DUELS = [
    ("MONEY", "HARD WORK", "Shortcuts fade. Hard work stays."),
    ("TALENT", "DISCIPLINE", "Talent starts fast. Discipline finishes."),
    ("TALK", "ACTION", "Silence and action beat loud promises."),
    ("LUCK", "CONSISTENCY", "Luck visits once. Consistency stays every day."),
    ("FEAR", "COURAGE", "Feel the fear and move forward anyway."),
    ("COMFORT", "GROWTH", "Everything you want lives outside comfort."),
    ("EXCUSES", "RESULTS", "You can make excuses or you can make progress."),
    ("LAZY", "LOCKED-IN", "One focused hour beats a wasted week."),
    ("DOUBT", "BELIEF", "Self-belief keeps walking when the path fades."),
    ("WISH", "WORK", "Wishing costs nothing and pays nothing."),
    ("QUIT", "ENDURE", "Most losses happen one step before the win."),
    ("RUSH", "PATIENCE", "Fast shortcuts break. Patient builders last."),
    ("EGO", "HUMBLE", "Ego stops learning. Humble keeps climbing."),
    ("NOISE", "FOCUS", "Cut the noise and watch your speed double."),
    ("BLAME", "OWNERSHIP", "The day you own it is the day you win it."),
    ("SLEEP", "GRIND", "Your morning sets the tone for the whole year."),
    ("FAKE", "REAL", "Real foundations survive every storm."),
    ("SCROLL", "BUILD", "Trade scrolling time for building time."),
    ("DRIFT", "AIM", "Effort without direction burns out fast."),
    ("WEAK", "STRONG", "Strength is built on the days you feel tired."),
    ("STOP", "KEEP GOING", "Momentum multiplies every single day."),
    ("HOPE", "PLAN", "Hope feels good. A plan gets it done."),
    ("WATCH", "PLAY", "Watching winners never turns you into one."),
    ("ZERO", "ONE", "Day one separates dreamers from doers."),
]


REAL_LIFE_LESSONS = {
    "DOUBT vs PLAN vs ACTION": ("Real life: Applying today beats fixing your resume for 6 months.", "Action kills fear."),
    "LUCK vs MONEY vs DISCIPLINE": ("Real life: Shortcuts fade fast. Daily habits never break.", "Discipline outlasts luck."),
    "FEAR vs PRIDE vs GRIT": ("Real life: Showing off fades when hard days actually hit.", "Stay humble. Stay steady."),
    "LAZY vs BUSY vs LOCKED-IN": ("Real life: Checking 50 messages isn't doing 1 real task.", "Focus beats busyness."),
    "EXCUSES vs EFFORT vs EXECUTION": ("Real life: Starting at 70% beats waiting forever for 100%.", "Done beats perfect."),
    "QUIT vs TRY vs OBSESS": ("Real life: Most people stop 2 weeks before results show up.", "Time rewards persistence."),
    "COMFORT vs HUSTLE vs MASTERY": ("Real life: Easy nights today create stressful years later.", "Mastery buys freedom."),
    "WAIT vs HOPE vs BUILD": ("Real life: Waiting for the perfect year wastes this year.", "Build while you learn."),
    "FOLLOW vs LEAD vs UNSTOPPABLE": ("Real life: Copycats chase trends. Builders set the pace.", "Create your own lane."),
    "MONEY vs HARD WORK": ("Real life: A head start runs out without daily effort.", "Skills never expire."),
    "TALENT vs DISCIPLINE": ("Real life: 20 minutes daily beats cramming the night before.", "Consistency compounds."),
    "TALK vs ACTION": ("Real life: Telling everyone your goal isn't achieving it.", "Let results speak."),
    "LUCK vs CONSISTENCY": ("Real life: One viral post fades. Showing up builds a career.", "Show up every day."),
    "FEAR vs COURAGE": ("Real life: Confidence arrives after the scary first step.", "Move while scared."),
    "COMFORT vs GROWTH": ("Real life: Every upgrade starts feeling slightly uncomfortable.", "Discomfort is growth."),
    "EXCUSES vs RESULTS": ("Real life: Nobody sees your excuses—only what you finished.", "Own the outcome."),
    "LAZY vs LOCKED-IN": ("Real life: 1 focused hour beats 4 distracted hours scrolling.", "Guard your attention."),
    "DOUBT vs BELIEF": ("Real life: Doubting yourself stops you before the world can.", "Back yourself first."),
    "SCROLL vs BUILD": ("Real life: 1 hour creating beats 3 hours watching others win.", "Create before consuming."),
    "NOISE vs FOCUS": ("Real life: Closing extra tabs doubles how fast you finish.", "One goal at a time."),
    "STOP vs KEEP GOING": ("Real life: Bad days only lose when you quit permanently.", "Never miss twice."),
    "SLEEP vs GRIND": ("Real life: Winning the first hour wins the rest of the day.", "Control your morning."),
    "BLAME vs OWNERSHIP": ("Real life: Blaming others keeps you stuck. Owning it gives control.", "Take full ownership."),
    "ZERO vs ONE": ("Real life: One small rep today beats zero perfect plans.", "Start small. Start now."),
}

def get_lesson(topic_key: str, hook: str, mode: int, words):
    if topic_key in REAL_LIFE_LESSONS:
        return REAL_LIFE_LESSONS[topic_key]
    w_first, w_last = words[0].title(), words[-1].title()
    return (
        f"Real life: In work & life, {w_last} beats {w_first} over 365 days.",
        hook if len(hook) <= 44 else f"{w_last} wins long term.",
    )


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


def pick_rotating(items, recent_list):
    candidates = [x for x in items if (x["id"] if isinstance(x, dict) else x) not in recent_list]
    return random.choice(candidates or items)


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
    char_style = pick_rotating(CHARACTER_STYLES, history.get("recent_characters", [])[-5:])
    theme = pick_rotating(VISUAL_THEMES, history.get("recent_themes", [])[-40:])
    # Fetch live YouTube / Google trending topic (free, zero extra API keys!)
    trending_topic = None
    if os.environ.get("USE_TRENDS", "true").lower() == "true":
        try:
            from trend_finder import get_trending_topic, map_trend_to_battle
            trending_topic = get_trending_topic(history.get("recent_trends", []))
        except Exception as e:
            print(f"[topic_engine] Trend lookup skipped: {e}")

    # Alternate between 2-way and 3-way battles so videos always feel fresh
    recent_modes = history.get("recent_modes", [])
    if len(recent_modes) >= 2 and recent_modes[-1] == recent_modes[-2]:
        mode = 2 if recent_modes[-1] == 3 else 3
    else:
        mode = random.choice([2, 3])
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()

    if api_key:
        try:
            recent_str = ", ".join(used_topics[-25:]) or "none"
            trend_line = (
                f"INSPIRE THIS VIDEO FROM THIS LIVE TRENDING YOUTUBE TOPIC: '{trending_topic}'. Connect the mindset battle directly to what viewers are searching for right now!\n"
                if trending_topic else ""
            )
            prompt = (
                f"Generate ONE viral stickman YouTube Short concept in the {'X vs Y' if mode == 2 else 'X vs Y vs Z'} format.\n"
                f"Avoid these already used topics: {recent_str}\n"
                f"{trend_line}"
                f"The visual scene is: {scene['title_hook']} ({scene['short_desc']}).\n"
                "Rules:\n"
                f"- words: array of {mode} punchy UPPERCASE mindset words/short phrases (max 11 chars each).\n"
                f"  The last word (#{mode}) is the winning extreme mindset.\n"
                "- hook: 1 short emotional sentence (max 12 words).\n"
                "- thoughts: object with keys day1, day30, day100, day365 (each max 4 words).\n"
                "- real_life: 1 relatable real-life comparison starting with 'Real life:' (max 11 words).\n"
                "- lesson: 1 crisp takeaway lesson (max 5 words).\n"
                "- seo_title: viral YouTube Shorts title under 75 chars, include 'vs' and '#Shorts'.\n"
                "- seo_description: engaging 3-4 line description ending with a comment question + 5 hashtags.\n"
                "- seo_tags: array of 12-15 high-volume YouTube search tags (strings).\n"
                "Return valid JSON only."
            )
            raw = _call_gemini(prompt, api_key)
            ai = json.loads(raw)
            words = [str(w).strip().upper()[:12] for w in ai["words"][:mode]]
            if len(words) == mode and " vs ".join(words) not in used_topics:
                plan = {
                    "topic_key": " vs ".join(words),
                    "words": words,
                    "mode": mode,
                    "hook": str(ai["hook"]).strip(),
                    "scene": scene["id"],
                    "scene_hook": scene["title_hook"],
                    "accent_name": color["name"],
                    "accent_rgb": color["rgb"],
                    "character_style": char_style,
                    "theme": theme,
                    "thoughts": {
                        "day1": str(ai["thoughts"]["day1"])[:26],
                        "day30": str(ai["thoughts"]["day30"])[:26],
                        "day100": str(ai["thoughts"]["day100"])[:26],
                        "day365": str(ai["thoughts"]["day365"])[:22].upper(),
                    },
                    "seo_title": str(ai["seo_title"]).strip()[:95],
                    "seo_description": str(ai["seo_description"]).strip(),
                    "seo_tags": [str(t).strip() for t in ai.get("seo_tags", [])][:18],
                    "real_life": str(ai.get("real_life", f"Real life: {words[-1].title()} wins over 365 days."))[:66],
                    "lesson": str(ai.get("lesson", "Consistency beats shortcuts."))[:42],
                    "trending_topic": trending_topic,
                    "source": "gemini_trending" if trending_topic else "gemini",
                }
                return plan
        except (urllib.error.URLError, KeyError, ValueError, json.JSONDecodeError) as e:
            print(f"[topic_engine] Gemini fallback triggered: {e}")

    # Deterministic fallback bank (uses live trend mapping if available!)
    trend_mapped = None
    if trending_topic:
        try:
            from trend_finder import map_trend_to_battle
            trend_mapped = map_trend_to_battle(trending_topic, mode)
        except Exception:
            trend_mapped = None

    if trend_mapped:
        words, real_life_override, lesson_override = trend_mapped
        topic_key = " vs ".join(words)
        pretty = " vs ".join(w.title() for w in words)
        q_choices = f"{words[0]} or {words[1]}" if mode == 2 else f"{words[0]}, {words[1]}, or {words[2]}"
        winner_word = words[-1]
        hook = lesson_override
    elif mode == 2:
        available = [t for t in FALLBACK_DUELS if f"{t[0]} vs {t[1]}" not in used_topics]
        if not available:
            available = FALLBACK_DUELS
        w1, w2, hook = random.choice(available)
        words = [w1, w2]
        topic_key = f"{w1} vs {w2}"
        pretty = f"{w1.title()} vs {w2.title()}"
        q_choices = f"{w1} or {w2}"
        winner_word = w2
    else:
        available = [t for t in FALLBACK_TOPICS if f"{t[0]} vs {t[1]} vs {t[2]}" not in used_topics]
        if not available:
            available = FALLBACK_TOPICS
        w1, w2, w3, hook = random.choice(available)
        words = [w1, w2, w3]
        topic_key = f"{w1} vs {w2} vs {w3}"
        pretty = f"{w1.title()} vs {w2.title()} vs {w3.title()}"
        q_choices = f"{w1}, {w2}, or {w3}"
        winner_word = w3

    if trending_topic:
        seo_title = f"{pretty} ({trending_topic[:28]}) #Shorts"
    else:
        seo_title = f"{pretty}: {scene['title_hook']} #Shorts"
    if len(seo_title) > 95:
        seo_title = f"{pretty} | 365 Days #Shorts"

    real_life_txt, lesson_txt = get_lesson(topic_key, hook, mode, words)
    if trend_mapped:
        real_life_txt, lesson_txt = trend_mapped[1], trend_mapped[2]
    seo_description = (
        f"{pretty} — facing {scene['short_desc']} over 365 days.\n\n"
        f"{real_life_txt}\n"
        f"Lesson: {lesson_txt}\n\n"
        f"Which one are you: {q_choices}? Comment below & SUBSCRIBE for more!\n\n"
        "#Shorts #Mindset #Discipline #Stickman #Motivation #SelfImprovement #MotoStickers"
    )
    seo_tags = [
        topic_key.lower(),
        winner_word.lower(),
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
    ] + ([trending_topic.lower()[:35]] if trending_topic else [])

    return {
        "topic_key": topic_key,
        "mode": mode,
        "words": words,
        "hook": hook,
        "scene": scene["id"],
        "scene_hook": scene["title_hook"],
        "accent_name": color["name"],
        "accent_rgb": color["rgb"],
        "character_style": char_style,
        "theme": theme,
        "thoughts": {
            "day1": random.choice(THOUGHT_BANKS["day1"]),
            "day30": random.choice(THOUGHT_BANKS["day30"]),
            "day100": random.choice(THOUGHT_BANKS["day100"]),
            "day365": random.choice(THOUGHT_BANKS["day365"]),
        },
        "real_life": real_life_txt,
        "lesson": lesson_txt,
        "seo_title": seo_title,
        "seo_description": seo_description,
        "seo_tags": seo_tags,
        "trending_topic": trending_topic,
        "source": "builtin_trending" if trending_topic else "builtin",
    }
