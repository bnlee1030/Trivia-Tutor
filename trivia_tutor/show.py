"""The show around the script: settings, weekly schedule, curation and listener data.

Settings live in podcast/show.json (hosts, weekly schedule, formats, tunable knobs).
Listener data comes from the app, via the repo's `library` branch:
  library/user/study.json     flashcard review state (for "From your deck")
  library/user/feedback.json  episode ratings and notes (for curation and weekly tuning)
  library/user/mailbag.json   questions for the hosts (for the Mailbag segment)
"""

from __future__ import annotations

import json
import math
import re
import subprocess
from collections import Counter
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from . import analyze, archive
from .config import ROOT

PODCAST_DIR = ROOT / "podcast"
SHOW_JSON = PODCAST_DIR / "show.json"
WEEKDAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]


def load_show() -> dict:
    return json.loads(SHOW_JSON.read_text())


def knob(show: dict, name: str):
    k = show["knobs"][name]
    return type(k["min"])(min(max(k["value"], k["min"]), k["max"]))


def todays_format(show: dict, today: date | None = None) -> str:
    today = today or datetime.now(timezone.utc).date()
    return show["schedule"][WEEKDAYS[today.weekday()]]


def read_text(name: str) -> str:
    p = PODCAST_DIR / name
    return p.read_text() if p.exists() else ""


# ------------------------------------------------------------------ the listener's data (library branch)


def library_json(path: str):
    """Read library/<path> from the `library` branch (fetched by the workflow). None if unavailable."""
    for ref in ("origin/library", "library"):
        try:
            out = subprocess.run(["git", "show", f"{ref}:library/{path}"], cwd=ROOT, capture_output=True, text=True, check=True)
            return json.loads(out.stdout)
        except (subprocess.CalledProcessError, json.JSONDecodeError, FileNotFoundError):
            continue
    return None


@dataclass
class ListenerData:
    study: dict = field(default_factory=dict)
    feedback: dict = field(default_factory=dict)
    mailbag: list = field(default_factory=list)

    @classmethod
    def load(cls) -> "ListenerData":
        return cls(study=library_json("user/study.json") or {},
                   feedback=library_json("user/feedback.json") or {},
                   mailbag=(library_json("user/mailbag.json") or {}).get("questions", []))


def weak_cards(study: dict, n: int, now: datetime | None = None) -> list[dict]:
    """Flashcards the listener keeps missing: lapses, low ease, or an "Again" in the last two weeks."""
    now_ms = (now or datetime.now(timezone.utc)).timestamp() * 1000
    scored = []
    for cid, st in (study.get("cards") or {}).items():
        card = st.get("card")
        if not card or not card.get("front") or not card.get("back"):
            continue
        recent = now_ms - (st.get("last") or 0) < 14 * 86400e3
        struggling = st.get("lapses", 0) > 0 or st.get("ease", 2.5) < 2.2 or (st.get("step", -1) >= 0 and st.get("reps", 0) > 1)
        if not struggling:
            continue
        score = st.get("lapses", 0) * 2 + (2.5 - st.get("ease", 2.5)) * 4 + (1.5 if recent else 0)
        scored.append((score, {"id": cid, "front": card["front"], "back": card["back"],
                               "category": (card.get("meta") or {}).get("category", "")}))
    scored.sort(key=lambda x: x[0], reverse=True)
    return [c for _, c in scored[:n]]


def open_questions(mailbag: list, answered: set[str], n: int) -> list[dict]:
    qs = [q for q in mailbag if q.get("id") and q.get("question") and q["id"] not in answered]
    qs.sort(key=lambda q: q.get("asked", ""))
    return qs[:n]


# ------------------------------------------------------------------ curation (Study Hall)


def subject_weakness(study: dict) -> Counter:
    """Lapses per study-guide topic, from the subjects attached to clue cards."""
    mapping = analyze._load(analyze.CATEGORY_TOPICS_JSON, {})
    weak = Counter()
    for st in (study.get("cards") or {}).values():
        meta = (st.get("card") or {}).get("meta") or {}
        topic = meta.get("subject") or mapping.get(analyze.norm_category(meta.get("category", "")), "")
        if topic and st.get("lapses", 0):
            weak[topic] += st["lapses"]
    return weak


def pick_study_topic(episodes: list, listener: ListenerData, today: date | None = None) -> tuple[dict | None, str]:
    """Choose the Study Hall topic. Returns (topic, why).

    Score = study-guide importance, boosted by the listener's weak subjects and by liked past
    topics, and pushed down for topics covered in the last 60 days or rated down.
    """
    topics = analyze._load(analyze.STATS_DIR / "topics.json", [])
    if not topics:
        return None, "the study guide isn't built yet"
    today = today or date.today()
    recent = {}
    for e in episodes:
        tid = e.get("topic_id")
        if tid and e.get("published"):
            days = (today - datetime.fromisoformat(e["published"]).date()).days
            recent[tid] = min(days, recent.get(tid, 9999))
    ratings = Counter()
    for e in episodes:
        fb = listener.feedback.get(e["id"]) if isinstance(listener.feedback, dict) else None
        if e.get("topic_id") and fb:
            ratings[e["topic_id"]] += fb.get("rating", 0)
    weak = subject_weakness(listener.study)
    best, best_score, why = None, -1e9, ""
    for t in topics:
        score = math.log(1 + t["score"] * 1000)
        reasons = [f"ranks #{topics.index(t) + 1} in the study guide"]
        if weak[t["id"]]:
            score += min(2.0, 0.4 * weak[t["id"]])
            reasons.append(f"you've missed {weak[t['id']]} flashcard{'s' if weak[t['id']] != 1 else ''} in it")
        if ratings[t["id"]]:
            score += 0.5 * ratings[t["id"]]
            reasons.append("you rated it up before" if ratings[t["id"]] > 0 else "you rated it down before")
        if t["id"] in recent:
            score -= 5 if recent[t["id"]] < 60 else 1
            reasons.append(f"covered {recent[t['id']]} days ago")
        if score > best_score:
            best, best_score, why = t, score, "; ".join(reasons)
    return best, why


# ------------------------------------------------------------------ material for the segments


def pavlovs_for_answers(answers: list[str], n: int) -> list[dict]:
    """Strong trigger words for the given answers, from the study-guide data."""
    if n <= 0:
        return []
    wanted = {analyze.norm_answer(a) for a in answers}
    out = []
    for p in analyze._load(analyze.STATS_DIR / "pavlovs.json", []):
        if analyze.norm_answer(p["answer"]) in wanted:
            out.append(p)
    for a in analyze._load(analyze.STATS_DIR / "answers.json", []):
        if a["key"] in wanted:
            out += [{"trigger": w, "answer": a["answer"], "count": c, "precision": pr} for w, c, pr in a.get("triggers", [])[:2]]
    seen, uniq = set(), []
    for p in sorted(out, key=lambda p: p["count"] * p["precision"], reverse=True):
        if (p["trigger"], p["answer"]) not in seen:
            seen.add((p["trigger"], p["answer"]))
            uniq.append(p)
    return uniq[:n]


def topic_pavlovs(topic_id: str, n: int) -> list[dict]:
    path = analyze.STATS_DIR / "topics" / f"{analyze.topic_file(topic_id)}.json"
    if not path.exists() or n <= 0:
        return []
    return json.loads(path.read_text()).get("pavlovs", [])[:n]


def play_along_from_game(game, n: int) -> list[dict]:
    """A spread of the game's clues for the quiz: across rounds, harder rows preferred, Final last."""
    pool = []
    for cat in game.categories:
        for c in cat.clues:
            if c.answer:
                value = int(re.sub(r"[^\d]", "", c.value) or 0)
                pool.append({"category": cat.name, "clue": c.clue, "answer": c.answer, "round": cat.round, "weight": value + (800 if c.daily_double else 0)})
    final = [p for p in pool if p["round"] == "Final Jeopardy!"]
    rest = sorted((p for p in pool if p["round"] != "Final Jeopardy!"), key=lambda p: -p["weight"])
    picked, used = [], set()
    for p in rest:  # at most one clue per category, so the quiz ranges over the whole board
        if p["category"] not in used and len(picked) < max(0, n - len(final[:1])):
            picked.append(p)
            used.add(p["category"])
    return picked + final[:1]


def play_along_from_archive(query: str, n: int) -> list[dict]:
    hits = archive.search(query, limit=n * 3)
    seen, out = set(), []
    for r in hits:
        if analyze.norm_answer(r.answer) not in seen:
            seen.add(analyze.norm_answer(r.answer))
            out.append({"category": r.category, "clue": r.clue, "answer": r.answer, "round": r.round})
        if len(out) == n:
            break
    return out


def week_material(episodes: list, today: date | None = None) -> list[dict]:
    today = today or date.today()
    week_ago = today - timedelta(days=7)
    return [e for e in episodes if e.get("published") and datetime.fromisoformat(e["published"]).date() > week_ago]
