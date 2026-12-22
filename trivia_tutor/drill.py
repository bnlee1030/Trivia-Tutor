"""The Daily Drill: a short, single-narrator audio quiz, made fresh every morning.

    Intro
    Your flashcards        cards due today in the app (clue, pause, answer)
    Last night's game      a spread of clues from the newest game
    Topic of the day       answers Jeopardy! repeats most in one high-value topic
    Remember these?        clues from the drills 1, 3, 7, 14 and 30 days ago (spaced repetition, no tapping)
    Pavlov of the day      a trigger word and the answer it points to
    Recap                  today's answers, rapid-fire

The clues and answers come straight from J-Archive and your decks, so no AI is needed to write it.
Optionally, Claude Haiku adds a one-line memory hook per answer (about a cent a day).
Every drill is saved to docs/drills/<date>.json; that's what "Remember these?" draws on.
"""

from __future__ import annotations

import dataclasses
import json
import random
import re
from dataclasses import asdict, dataclass, field
from datetime import date, datetime, timedelta, timezone

import anthropic

from . import analyze, audio, feed, jarchive
from . import show as showmod
from .config import Settings
from .cost import Ledger
from .script import SEGMENT_TITLES, Line, Script

CALLBACK_DAYS = (1, 3, 7, 14, 30)

SEGMENT_TITLES.update({
    "intro": "Intro", "deck": "Your flashcards", "game": "Last night's game", "topic": "Topic of the day",
    "callbacks": "Remember these?", "pavlov": "Pavlov of the day", "recap": "Recap", "signoff": "See you tomorrow",
})

# Clues that only work with a picture, video or sound.
MEDIA = re.compile(r"\b(seen|shown|pictured|heard|displayed) (here|in this|on the|at the)|\bthis (photo|picture|image|map|video|clip)\b"
                   r"|clue crew|\[(audio|video)|\(video|\(audio|\bhere\b.*\bon the monitor", re.I)


@dataclass
class Item:
    kind: str  # deck | game | topic | callback
    prompt: str
    answer: str
    category: str = ""
    hook: str = ""
    origin: str = ""  # e.g. the date a callback first aired in a drill

    def key(self) -> str:
        return analyze.norm_answer(self.answer) + "|" + self.prompt[:40].lower()


@dataclass
class Drill:
    day: str
    items: list[Item] = field(default_factory=list)
    game_id: int = 0
    game_title: str = ""
    topic: dict = field(default_factory=dict)
    pavlov: dict = field(default_factory=dict)


def drills_dir(s: Settings):
    return s.docs_dir / "drills"


def speakable(text: str) -> str:
    """Make a clue friendlier to a text-to-speech voice."""
    t = re.sub(r"_{2,}", " blank ", text)
    t = re.sub(r"\s*\((?:[^)]*\b(?:Clue Crew|reports|delivers the clue)\b[^)]*)\)\s*", " ", t, flags=re.I)
    t = t.replace("&", " and ").replace("/", " or ").replace('"', "").replace("(", "").replace(")", "")
    return re.sub(r"\s+", " ", t).strip()


def audio_friendly(clue: str, answer: str) -> bool:
    return bool(clue and answer) and not MEDIA.search(clue) and len(clue) < 400


# ------------------------------------------------------------------ choosing the material


def due_cards(study: dict, n: int, today: date) -> list[Item]:
    """Flashcards due by the end of today, soonest first, plus your weakest if there's room."""
    end = datetime.combine(today + timedelta(days=1), datetime.min.time(), tzinfo=timezone.utc).timestamp() * 1000
    due = []
    for st in (study.get("cards") or {}).values():
        card = st.get("card") or {}
        if card.get("front") and card.get("back") and (st.get("due") or 0) <= end:
            due.append((st.get("due") or 0, card))
    due.sort(key=lambda x: x[0])
    items = [Item("deck", c["front"], c["back"], (c.get("meta") or {}).get("category", "")) for _, c in due[:n]]
    if len(items) < n:
        have = {i.prompt for i in items}
        for c in showmod.weak_cards(study, n):
            if c["front"] not in have and len(items) < n:
                items.append(Item("deck", c["front"], c["back"], c.get("category", "")))
    return items


def game_items(game: jarchive.Game, n: int) -> list[Item]:
    picks = [p for p in showmod.play_along_from_game(game, n * 2) if audio_friendly(p["clue"], p["answer"])]
    final = [p for p in picks if p["round"] == "Final Jeopardy!"][:1]
    rest = [p for p in picks if p["round"] != "Final Jeopardy!"][: max(0, n - len(final))]
    # Easiest first (the quiz builds), Final Jeopardy! last.
    rest.sort(key=lambda p: p.get("weight", 0))
    return [Item("game", p["clue"], p["answer"], p["category"]) for p in rest + final]


def topic_items(listener: showmod.ListenerData, episodes: list, n: int, today: date, recent_topics: set[str]) -> tuple[dict, list[Item]]:
    topics = analyze._load(analyze.STATS_DIR / "topics.json", [])
    if not topics or n <= 0:
        return {}, []
    topic, why = showmod.pick_study_topic(episodes + [{"id": "", "topic_id": t, "published": today.isoformat() + "T00:00:00+00:00"} for t in recent_topics],
                                          listener, today)
    if not topic:
        return {}, []
    path = analyze.STATS_DIR / "topics" / f"{analyze.topic_file(topic['id'])}.json"
    detail = json.loads(path.read_text()) if path.exists() else {"answers": []}
    items = []
    for a in detail["answers"]:
        sample = next((s for s in a.get("samples", []) if audio_friendly(s[0], s[1])), None)
        if sample:
            items.append(Item("topic", sample[0], sample[1], sample[2]))
        if len(items) == n:
            break
    return {"id": topic["id"], "name": topic["name"], "parent": topic["parent"], "why": why}, items


def callback_items(s: Settings, today: date, per_day: int, cap: int) -> list[Item]:
    """Expanding-interval review: a few clues from the drills 1, 3, 7, 14 and 30 days ago."""
    out = []
    for days in CALLBACK_DAYS:
        p = drills_dir(s) / f"{(today - timedelta(days=days)).isoformat()}.json"
        if not p.exists():
            continue
        old = json.loads(p.read_text())
        pool = [i for i in old.get("items", []) if i["kind"] in ("game", "topic")]
        rng = random.Random(f"{today}-{days}")  # stable for a given day
        for i in rng.sample(pool, min(per_day, len(pool))):
            out.append(Item("callback", i["prompt"], i["answer"], i.get("category", ""), i.get("hook", ""), origin=old["day"]))
    return out[:cap]


def pavlov_for(answers: list[str], today: date) -> dict:
    hits = showmod.pavlovs_for_answers(answers, 3)
    if hits:
        return hits[0]
    pool = analyze._load(analyze.STATS_DIR / "pavlovs.json", [])[:300]
    return random.Random(str(today)).choice(pool) if pool else {}


# ------------------------------------------------------------------ memory hooks (optional, Claude Haiku)


HOOK_SCHEMA = {
    "type": "object",
    "properties": {"hooks": {"type": "array", "items": {"type": "string"}}},
    "required": ["hooks"], "additionalProperties": False,
}


def add_hooks(s: Settings, items: list[Item], ledger: Ledger) -> None:
    todo = [i for i in items if not i.hook]
    if not todo:
        return
    listing = "\n".join(f"{n}. [{i.category}] {i.prompt} -> {i.answer}" for n, i in enumerate(todo))
    client = anthropic.Anthropic()
    msg = client.messages.create(
        model=s.drill_hooks_model, max_tokens=8000,
        output_config={"effort": "low", "format": {"type": "json_schema", "schema": HOOK_SCHEMA}},
        messages=[{"role": "user", "content": f"""For each trivia clue and answer below, write one short spoken sentence (at most 15 words) that helps the answer stick: a memorable fact, a connection, or a mnemonic.
It will be read aloud right after the answer, so don't repeat the answer word for word and don't start with "Remember".
Only include facts you are certain of; return "" for any item where you aren't.
Return exactly {len(todo)} hooks, in order.

{listing}"""}],
    )
    ledger.add_claude("memory hooks", s.drill_hooks_model, msg.usage)
    if msg.stop_reason == "refusal":
        return
    hooks = json.loads(next(b.text for b in msg.content if b.type == "text")).get("hooks", [])
    for item, hook in zip(todo, hooks):
        item.hook = hook.strip()


# ------------------------------------------------------------------ narration


def _ordinal_day(d: date) -> str:
    n = d.day
    suffix = "th" if 10 <= n % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"{d.strftime('%A, %B')} {n}{suffix}"


def narrate(drill: Drill, today: date) -> Script:
    lines: list[Line] = []
    say = lambda seg, text, pause=False: lines.append(Line("A", speakable(text), seg, pause))  # noqa: E731
    by = {k: [i for i in drill.items if i.kind == k] for k in ("deck", "game", "topic", "callback")}

    parts = []
    if by["deck"]:
        parts.append(f"{len(by['deck'])} of your flashcards")
    if by["game"]:
        parts.append(f"{len(by['game'])} clues from last night's game")
    if by["topic"]:
        parts.append(f"a few minutes on {drill.topic['name']}")
    if by["callback"]:
        parts.append("some clues from earlier drills")
    say("intro", f"Good morning. This is your Trivia Tutor daily drill for {_ordinal_day(today)}.")
    if parts:
        say("intro", "Today: " + (", ".join(parts[:-1]) + " and " + parts[-1] if len(parts) > 1 else parts[0]) + ".")
    say("intro", "When you hear the ticking, answer out loud before the reveal.")

    def quiz(seg: str, items: list[Item], with_category: bool):
        for n, i in enumerate(items):
            lead = f"In {i.category.title()}: " if with_category and i.category else ""
            say(seg, f"{lead}{i.prompt}", pause=True)
            say(seg, f"{i.answer}." + (f" {i.hook}" if i.hook else ""))

    if by["deck"]:
        say("deck", "First, the flashcards due today in your deck.")
        quiz("deck", by["deck"], with_category=False)
    if by["game"]:
        say("game", f"Now, last night's game: {drill.game_title or 'the newest show'}. Easiest first, Final Jeopardy last.")
        quiz("game", by["game"], with_category=True)
    if by["topic"]:
        say("topic", f"Topic of the day: {drill.topic['name']}. These are answers Jeopardy keeps coming back to.")
        quiz("topic", by["topic"], with_category=True)
    if by["callback"]:
        say("callbacks", "Remember these? A few clues from earlier drills.")
        quiz("callbacks", by["callback"], with_category=True)
    if drill.pavlov:
        p = drill.pavlov
        say("pavlov", f"Pavlov of the day. When a clue mentions {p['trigger']}, think {p['answer']}. "
                      f"Across {p['count']} past clues, that's been the answer {round(p['precision'] * 100)} percent of the time.")
    recap = [i.answer for i in by["game"] + by["topic"]][:12]
    if recap:
        say("recap", "Quick recap of today's answers: " + ", ".join(recap) + ".")
    say("signoff", "That's your drill. See you tomorrow.")
    title = f"Daily drill: {_ordinal_day(today)}"
    desc_bits = [b for b in (drill.game_title, drill.topic.get("name")) if b]
    return Script(title=title, description=("Today: " + " and ".join(desc_bits) + ". " if desc_bits else "") +
                  "A short audio quiz from J-Archive clues and your flashcards.", lines=lines)


# ------------------------------------------------------------------ build and publish


def build(s: Settings, show: dict, today: date | None = None, *, fetch_game: bool = True,
          listener: showmod.ListenerData | None = None) -> Drill:
    today = today or datetime.now(timezone.utc).date()
    listener = listener or showmod.ListenerData.load()
    k = lambda name: showmod.knob(show, name)  # noqa: E731
    drill = Drill(day=today.isoformat())
    drill.items += due_cards(listener.study, k("drill_cards"), today)

    used_games, recent_topics = set(), set()
    for p in sorted(drills_dir(s).glob("*.json"))[-14:]:
        old = json.loads(p.read_text())
        used_games.add(old.get("game_id"))
        if old.get("topic", {}).get("id"):
            recent_topics.add(old["topic"]["id"])
    if fetch_game:
        try:
            gid = jarchive.find_game(None)
            if gid not in used_games:  # weekends: no new game, so more topic and review instead
                game = jarchive.fetch_game(gid)
                if game.clue_count() >= 20:
                    drill.items += game_items(game, k("drill_game"))
                    drill.game_id, drill.game_title = gid, game.title.split(" - ")[0]
        except Exception as e:  # J-Archive down or not updated yet: the drill still goes out
            print(f"  (no game today: {e})")

    n_topic = k("drill_topic") + (0 if drill.game_id else k("drill_game") // 2)
    drill.topic, topic_items_ = topic_items(listener, [vars(e) for e in feed.load_episodes(s)], n_topic, today, recent_topics)
    drill.items += topic_items_
    drill.items += callback_items(s, today, per_day=2, cap=k("drill_callbacks"))

    seen, unique = set(), []
    for i in drill.items:  # the same answer twice in one drill is wasted time
        if i.key() not in seen:
            seen.add(i.key())
            unique.append(i)
    drill.items = unique
    drill.pavlov = pavlov_for([i.answer for i in drill.items], today)
    return drill


def produce(s: Settings, show: dict, *, today: date | None = None, publish: bool = True, tts=None) -> Drill:
    today = today or datetime.now(timezone.utc).date()
    ledger = Ledger()
    print(f"Building the daily drill for {today}...")
    drill = build(s, show, today)
    counts = {k: sum(1 for i in drill.items if i.kind == k) for k in ("deck", "game", "topic", "callback")}
    print(f"  {counts}; topic: {drill.topic.get('name', '-')}; pavlov: {drill.pavlov.get('trigger', '-')}")
    if not drill.items:
        print("  Nothing to drill yet (no flashcards, game or study guide).")
        return drill
    if s.drill_hooks:
        try:
            add_hooks(s, drill.items, ledger)
        except Exception as e:  # hooks are a nice-to-have; the drill goes out without them
            print(f"  (skipping memory hooks: {e})")
    script = narrate(drill, today)
    episode_id = f"drill-{today:%Y%m%d}"
    out = s.output_dir
    out.mkdir(parents=True, exist_ok=True)
    (out / f"{episode_id}.txt").write_text(script.to_text({"A": "Narrator"}))
    voice_settings = dataclasses.replace(s, tts_provider=s.drill_tts, voice_a=s.drill_voice or s.voice_a)
    rendered = audio.render(voice_settings, show, script, out / f"{episode_id}.mp3", {"A": "Narrator"},
                            tts=tts or audio._tts(voice_settings, show))
    ledger.add_tts(s.drill_tts, rendered.speech_s)
    print(f"  audio: {rendered.mp3} ({rendered.duration_s / 60:.1f} min), estimated cost ${ledger.total:.3f}")
    if not publish:
        return drill

    drills_dir(s).mkdir(parents=True, exist_ok=True)
    (drills_dir(s) / f"{today.isoformat()}.json").write_text(
        json.dumps({**asdict(drill), "items": [asdict(i) for i in drill.items]}, indent=1, ensure_ascii=False) + "\n")
    ep_dir = s.docs_dir / "episodes"
    ep_dir.mkdir(parents=True, exist_ok=True)
    (ep_dir / f"{episode_id}.vtt").write_text(rendered.vtt)
    (ep_dir / f"{episode_id}.chapters.json").write_text(json.dumps(rendered.chapters, indent=1, ensure_ascii=False))
    url = feed.publish_audio(s, rendered.mp3, episode_id, script.title)
    feed.add_episode(s, feed.Episode(
        id=episode_id, kind="drill", title=script.title, description=script.description,
        published=datetime.now(timezone.utc).isoformat(timespec="seconds"), audio_url=url,
        audio_bytes=rendered.mp3.stat().st_size, duration_s=round(rendered.duration_s), format="drill",
        transcript=f"episodes/{episode_id}.vtt", chapters=f"episodes/{episode_id}.chapters.json",
        segments=script.segments(), cost=ledger.summary(), game_id=drill.game_id if drill.game_id > 0 else 0,
        topic_id=drill.topic.get("id", ""), why=drill.topic.get("why", ""),
    ))
    print(f"  published: {url}")
    return drill
