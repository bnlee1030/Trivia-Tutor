"""Build the trainer: lessons tied to real clues, and practice clues for every topic.

Lessons are written by hand in lessons/*.md. Each starts with "# Title", then "key: value" lines, then the text.
Every **bold** term is an answer the lesson teaches. This step looks those answers up in the archive, so the app can
say how many real clues a lesson covers, order lessons by how often they pay off, and quiz you on real clues straight
after reading. It also writes a small set of practice clues per topic, so quizzes work without the full archive.

Everything here is free: no API calls.
"""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import unicodedata
from collections import Counter, defaultdict
from dataclasses import dataclass, field

from . import analyze, archive, sorter

LESSONS_SRC = archive.ROOT / "lessons"
PRACTICE_PER_LESSON = 60
PRACTICE_PER_TOPIC = 60
MIN_PRACTICE = 20
WANTED_LEVELS = (1, 2, 3, 1, 4, 2, 5, 3)  # difficulty to aim for, cycling through the answers
WORDS_PER_MINUTE = 130  # lessons are dense: nearly every line has something to remember
MIN_ANSWER_LEN = 2

_BOLD = re.compile(r"\*\*\*(.+?)\*\*\*|\*\*(.+?)\*\*")
# Clues that only work with the picture, clip or host in front of you.
_NEEDS_MEDIA = re.compile(
    r"\b(seen|heard|shown|pictured|played|sung|performed|highlighted|depicted|indicated)\s+(here|at right|at left|on the monitor|on the map)\b"
    r"|clue crew|\bthis (clip|excerpt|video|audio)\b|\[|https?:|^\s*\(|\b(on|from) (the|this) (monitor|map)\b|listen to|^audio|here'?s a (clip|picture|video|look)", re.I)


@dataclass
class Lesson:
    id: str
    title: str
    about: str
    topics: list[str]
    body: str
    area: str = ""
    terms: list[str] = field(default_factory=list)  # as written, in reading order

    @property
    def minutes(self) -> int:
        return max(1, round(len(self.body.split()) / WORDS_PER_MINUTE))


def _unescape(s: str) -> str:
    return re.sub(r"\\([*_])", r"\1", s)


def parse_lessons(text: str) -> list[Lesson]:
    out = []
    for block in re.split(r"(?m)^# ", text)[1:]:
        title, _, rest = block.partition("\n")
        meta = {}
        while m := re.match(r"(id|topics|about|area): *(.*)\n", rest):
            meta[m[1]] = m[2].strip()
            rest = rest[m.end():]
        body = rest.strip() + "\n"
        terms: dict[str, str] = {}  # first spelling of each answer, so "Tungsten" and "tungsten" count once
        for a, b in _BOLD.findall(body.replace(r"\*", "\0")):
            t = _unescape((a or b).replace("\0", "*")).strip()
            terms.setdefault(analyze.norm_answer(t), t)
        out.append(Lesson(meta["id"], title.strip(), meta["about"], [t.strip() for t in meta["topics"].split(",")],
                          body, meta.get("area", ""), list(terms.values())))
    return out


def load_lessons() -> list[Lesson]:
    return [x for p in sorted(LESSONS_SRC.glob("*.md")) for x in parse_lessons(p.read_text(encoding="utf-8"))]


# ------------------------------------------------------------------ matching terms to answers


class Matcher:
    """Which taught term, if any, a clue's answer is.

    Exact match after normalizing, or a surname standing in for the full name either way round
    ("Lincoln" for "Abraham Lincoln"), as long as only one term in the lesson could be meant.
    """

    def __init__(self, terms: list[str]):
        self.exact = {}
        for t in terms:
            self.exact.setdefault(analyze.norm_answer(t), t)
        self.exact.pop("", None)
        last = defaultdict(set)
        for key, t in self.exact.items():
            words = key.split()
            if len(words) in (2, 3) and t[:1].isupper():
                last[words[-1]].add(t)
        self.by_surname = {w: next(iter(ts)) for w, ts in last.items() if len(ts) == 1 and len(w) > 3}

    def candidates(self, surname_index: dict[str, set[str]]) -> set[str]:
        """Every answer key worth testing against this lesson."""
        full = {k for w in self.exact if " " not in w for k in surname_index.get(w, ())}
        return set(self.exact) | set(self.by_surname) | full

    def __call__(self, key: str, same_topic: bool = True, same_area: bool = True) -> str | None:
        """Outside the lesson's own topics only unmistakable names count: "Guy Fawkes" anywhere,
        "Agincourt" within the same area, "horse" not at all."""
        if key in self.exact:
            t = self.exact[key]
            name = re.sub(r"^(the|an?)\s+", "", t, flags=re.I)[:1].isupper()
            return t if same_topic or (" " in key and name) or (same_area and name) else None
        if not same_topic:
            return None
        if " " not in key:
            return self.by_surname.get(key)
        words = key.split()
        surname = self.exact.get(words[-1])
        return surname if surname and surname[:1].isupper() and len(words) <= 3 and len(words[-1]) > 4 else None


RANKS = set("president king queen prince princess captain capt general sir lord lady saint st dr mr mrs pope emperor mount mt".split())
NICKNAMES = [{"james", "jimmy", "jim"}, {"william", "bill", "will"}, {"robert", "bob", "rabbie"}, {"joseph", "joe"}, {"carl", "karl"}, {"edvard", "edward"}, {"stephen", "grover"}, {"albert", "al"}]


def _plain_words(text: str) -> list[str]:
    ascii_only = unicodedata.normalize("NFD", text.lower()).encode("ascii", "ignore").decode()
    return re.findall(r"[a-z]+", ascii_only)


def someone_else(answer: str, term: str) -> bool:
    """The archive writes an optional first name as "(John) Irving". Is it a different first name from the term's?"""
    m = re.match(r"\(([^)]+)\)\s*[\w'’-]+$", answer.strip())
    words = _plain_words(term)
    # Only for a person's plain "First Last": not pairs, things, titles or hyphenated names.
    if not m or len(words) < 2 or not term[0].isupper() or re.search(r"[&-]| and |^(The|A|An) ", term) or words[0] in RANKS:
        return False
    names = [w for w in _plain_words(m[1]) if w not in RANKS]
    if not names or not re.search("[A-Z]", m[1]) or set(names) & set(words):
        return False
    given, first = names[0], words[0]
    size = 3 if min(len(given), len(first)) > 2 else 1  # "Alexander" for Alexandre, "J." for James
    return given[:size] != first[:size] and not any({given, first} <= n for n in NICKNAMES)


class ClueFinder:
    """Every past clue whose answer is one of a lesson's terms."""

    def __init__(self, rows: list[archive.Row], topics: list[str]):
        self.rows, self.topics = rows, topics
        self.keys = [analyze.norm_answer(r.answer) for r in rows]
        self.by_answer: dict[str, list[int]] = defaultdict(list)
        for i, k in enumerate(self.keys):
            self.by_answer[k].append(i)
        self.surnames: dict[str, set[str]] = defaultdict(set)
        for k in self.by_answer:
            if 1 < len(k.split()) <= 3:
                self.surnames[k.split()[-1]].add(k)

    def __call__(self, lesson: Lesson):
        """Pairs of (row number, term)."""
        match = Matcher(lesson.terms)
        areas = {t.split("/")[0] for t in lesson.topics}
        for key in match.candidates(self.surnames):
            for i in self.by_answer.get(key, ()):
                term = match(key, self.topics[i] in lesson.topics, self.topics[i].split("/")[0] in areas)
                if term and not someone_else(self.rows[i].answer, term):
                    yield i, term


# ------------------------------------------------------------------ choosing practice clues


def clue_level(r: archive.Row) -> int:
    """1 (easy) to 5 (hard) from the board position. Same rule as clueLevel in docs/js/decks.js."""
    if r.round in ("FJ", "TB"):
        return 5
    if r.dd or not r.value.isdigit():
        return 3
    base = (100 if r.air_date < "2001-11-26" else 200) * (2 if r.round == "DJ" else 1)
    row = min(5, max(1, int(int(r.value) / base + 0.5)))
    return min(5, row + 1) if r.round == "DJ" else row


def text_only(r: archive.Row) -> bool:
    return 25 <= len(r.clue) <= 260 and len(r.answer) >= MIN_ANSWER_LEN and not _NEEDS_MEDIA.search(r.clue)


def _shuffle_key(r: archive.Row) -> str:
    return hashlib.md5(f"{r.air_date}{r.clue}".encode()).hexdigest()  # stable, so daily rebuilds change little


def pick_practice(groups: dict[str, list[archive.Row]], limit: int, recent_from: int) -> list[archive.Row]:
    """Take one clue per answer, most-asked answers first, going round again until full, with mixed difficulty."""
    order = sorted(groups, key=lambda k: (-sum(2 if r.season >= recent_from else 1 for r in groups[k]), k))
    queues = []
    for n, k in enumerate(order):
        want = WANTED_LEVELS[n % len(WANTED_LEVELS)]
        rows = sorted((r for r in groups[k] if text_only(r)), key=lambda r: (r.season < recent_from, _shuffle_key(r)))[:12]
        if rows:
            queues.append(sorted(rows, key=lambda r: abs(clue_level(r) - want)))
    out: list[archive.Row] = []
    depth = 0
    while len(out) < limit and any(depth < len(q) for q in queues):
        out += [q[depth] for q in queues if depth < len(q)]
        depth += 1
    return out[:limit]


def _pack(r: archive.Row) -> list:
    return [r.clue, r.answer, r.category, r.air_date, r.round, r.value, int(r.dd)]


# ------------------------------------------------------------------ build


def build() -> dict:
    out_lessons, out_practice = analyze.DATA / "lessons", analyze.DATA / "practice"
    rows = list(archive.iter_rows())
    topics = sorter.load_topics()
    if not rows or topics is None:
        raise SystemExit("Sort the archive first: trivia-tutor archive sort")
    names = analyze.subtopics()
    lessons = load_lessons()
    check_lessons(lessons, names)

    recent_from = max(r.season for r in rows) - analyze.RECENT_SEASONS + 1
    find = ClueFinder(rows, topics)
    keys = find.keys
    by_topic: dict[str, list[int]] = defaultdict(list)
    for i, t in enumerate(topics):
        if t and keys[i]:
            by_topic[t].append(i)

    def topic_groups(t: str) -> dict[str, list[archive.Row]]:
        groups = defaultdict(list)
        for i in by_topic[t]:
            groups[keys[i]].append(rows[i])
        # An answer that has come up only once in a topic isn't worth drilling, unless that's all there is.
        return {k: v for k, v in groups.items() if len(v) > 1} or groups

    for d in (out_lessons, out_practice):
        shutil.rmtree(d, ignore_errors=True)
        d.mkdir(parents=True)

    topic_of = {id(r): t for r, t in zip(rows, topics)}
    index, covered = [], set()
    unmatched: dict[str, list[str]] = {}
    for x in lessons:
        groups: dict[str, list[archive.Row]] = defaultdict(list)
        n_clues: Counter = Counter()
        n_recent = 0
        for i, term in find(x):
            n_clues[term] += 1
            if topics[i] in x.topics:  # quiz on the subject itself, not the same name in another setting
                groups[term].append(rows[i])
            covered.add(i)
            n_recent += rows[i].season >= recent_from
        counts = {t: n_clues[t] for t in x.terms if n_clues[t]}
        unmatched[x.id] = [t for t in x.terms if not n_clues[t]]
        area = x.area or names[x.topics[0]][0]
        entry = {"id": x.id, "title": x.title, "about": x.about, "area": area, "topics": x.topics, "minutes": x.minutes,
                 "answers": len(counts), "clues": sum(counts.values()), "recent": n_recent}
        index.append(entry)
        practice = pick_practice(groups, PRACTICE_PER_LESSON, recent_from)
        if len(practice) < MIN_PRACTICE:  # a lesson about skills, not answers: practise on its topics instead
            extra = {k: v for t in x.topics for k, v in topic_groups(t).items()}
            practice += pick_practice(extra, PRACTICE_PER_LESSON - len(practice), recent_from)
        _write(out_lessons / f"{x.id}.json", {**entry, "body": x.body, "counts": counts, "practice": [_pack(r) + [x.topics.index(topic_of[id(r)])] for r in practice]})
    # Best payoff first: recent clues matter most, as in the topic ranking.
    index.sort(key=lambda e: (-(e["clues"] + 2 * e["recent"]), e["id"]))
    _write(out_lessons / "index.json", {"lessons": index, "clues": len(rows), "covered": len(covered)})

    for t in by_topic:
        practice = pick_practice(topic_groups(t), PRACTICE_PER_TOPIC, recent_from)
        _write(out_practice / f"{analyze.topic_file(t)}.json", [_pack(r) for r in practice])

    total_terms = sum(len(x.terms) for x in lessons)
    return {"lessons": len(lessons), "answers_taught": total_terms, "never_asked": sum(map(len, unmatched.values())),
            "clues_covered": len(covered), "share_of_archive": round(len(covered) / len(rows), 3),
            "topics_with_practice": len(by_topic), "unmatched": unmatched}


def check_lessons(lessons: list[Lesson], topic_names: dict) -> None:
    seen = Counter(x.id for x in lessons)
    problems = [f"duplicate lesson id {i}" for i, n in seen.items() if n > 1]
    problems += [f"{x.id}: unknown topic {t}" for x in lessons for t in x.topics if t not in topic_names]
    problems += [f"{x.id}: no bold answers" for x in lessons if not x.terms]
    if problems:
        raise SystemExit("Lesson problems:\n" + "\n".join(problems))


def _write(path, obj) -> None:
    path.write_text(json.dumps(obj, separators=(",", ":"), ensure_ascii=False) + "\n", encoding="utf-8")
