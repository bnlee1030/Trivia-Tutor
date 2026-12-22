"""Sort every clue in the archive into a trivia topic. Free: no AI service, just this machine.

1. Hand-written rules (topic_seeds.py) label the categories whose subject is plain from the name:
   WORLD CAPITALS, THE BIBLE, OPERA... That's over half of all clues.
2. A text classifier learns from those clues which words and answers belong to which topic.
3. It then sorts everything else clue by clue, so each POTPOURRI clue lands in its real subject.
   Clues from the same category in the same game vote together, since they usually share a subject.

Output:
  docs/data/clue_topics.json      topic of every clue: two characters per archive line, per season file
  docs/data/category_topics.json  the usual topic of each category name (for labels in the app)

New games are cheap to add, but the whole archive is re-sorted each time: it takes a few minutes and
keeps the result independent of the order things were imported in.
"""

from __future__ import annotations

import json
import re
from collections import Counter, defaultdict
from itertools import groupby

from . import archive
from .topic_seeds import RHYMES, SEEDS, WORDPLAY

ALPHABET = "0123456789abcdefghijklmnopqrstuvwxyz"
WORD_GAMES = (WORDPLAY, RHYMES)  # a kind of game, not a subject: never guessed from clue text
OWN_WEIGHT = 0.25  # how much a clue's own text counts against the average of its category-mates
MIXED_BAG = re.compile(r"POTPOURRI|POT-?POURRI|HODGEPODGE|ODDS & ENDS|GRAB BAG|LEFTOVERS|MISCELLAN|THIS & THAT|POT LUCK|MIXED BAG|GENERAL KNOWLEDGE|"
                       r"GOULASH|SMORGASBORD|ALPHABET|STARTS WITH|ENDS (IN|WITH)|\"[A-Z]{1,3}\"|\b[1-9]\d{3}\b|\d0S\b|NUMBER|COLOR")

_RULES = [(t, re.compile(r)) for t, r in SEEDS]


def clue_topics_path():
    return archive.DATA_DIR / "clue_topics.json"


def norm_category(name: str) -> str:
    return re.sub(r"\s+", " ", name.strip().upper())


def seed_topic(category: str) -> str:
    """The topic a category name gives away ('' if it doesn't); 'area/*' means somewhere in that area."""
    return next((t for t, rx in _RULES if rx.fullmatch(category)), "")


def encode(i: int) -> str:
    return ALPHABET[i // 36] + ALPHABET[i % 36]


def decode(s: str) -> int:
    return ALPHABET.index(s[0]) * 36 + ALPHABET.index(s[1])


# ------------------------------------------------------------------ the classifier


_TOKEN = re.compile(r"[a-z0-9][a-z0-9'\-]*")


def _features(clue: str, answer: str) -> str:
    """Clue words, the answer's words, and the whole answer as one token."""
    a = _TOKEN.findall(answer.lower())
    return " ".join(_TOKEN.findall(clue.lower()) + a + ["A=" + "_".join(a)] + ["a:" + w for w in a])


class Model:
    def __init__(self):
        from sklearn.feature_extraction.text import TfidfVectorizer
        from sklearn.linear_model import SGDClassifier
        self.vec = TfidfVectorizer(token_pattern=r"\S+", ngram_range=(1, 2), min_df=3, max_df=0.3, sublinear_tf=True, lowercase=False)
        self.clf = SGDClassifier(loss="modified_huber", alpha=3e-6, max_iter=12, tol=None, n_jobs=-1, random_state=0)

    def fit(self, texts: list[str], labels: list[str]) -> "Model":
        import numpy as np
        counts = Counter(labels)
        # Square-root balancing: small topics get heard without drowning out the big ones.
        w = np.array([(1000 / counts[y]) ** 0.5 for y in labels])
        self.clf.fit(self.vec.fit_transform(texts), labels, sample_weight=w)
        return self

    def scores(self, texts: list[str]):
        """Margin of every topic for every clue, squashed so one loud word can't outvote its neighbours."""
        import numpy as np
        return np.tanh(self.clf.decision_function(self.vec.transform(texts)).astype("float32"))


def _decide(scores, groups: list[tuple[int, int]], seeds: list[str], cats: list[str], classes: list[str]) -> list[str]:
    import numpy as np
    out = [""] * len(seeds)
    area_mask = {}
    for c in {s[:-1] for s in seeds if s.endswith("/*")}:
        area_mask[c] = np.array([0.0 if k.startswith(c) else -9.0 for k in classes])
    for a, b in groups:
        seed = seeds[a]
        if seed and not seed.endswith("/*"):
            out[a:b] = [seed] * (b - a)
            continue
        block = scores[a:b]
        own = 0.95 if MIXED_BAG.search(cats[a]) else OWN_WEIGHT
        total = own * block + (1 - own) * block.mean(axis=0, keepdims=True)
        if seed:
            total = total + area_mask[seed[:-1]]
        for i, k in enumerate(total.argmax(axis=1)):
            out[a + i] = classes[k]
    return out


def _groups(rows) -> list[tuple[int, int]]:
    out, i = [], 0
    for _, g in groupby(rows, key=lambda r: (r.air_date, r.game_id, r.round, r.category)):
        n = len(list(g))
        out.append((i, i + n))
        i += n
    return out


def sort_rows(rows) -> list[str]:
    """The topic of each clue, in order."""
    cats = [norm_category(r.category) for r in rows]
    seen = {c: seed_topic(c) for c in set(cats)}
    seeds = [seen[c] for c in cats]
    texts = [_features(r.clue, r.answer) for r in rows]
    known = [i for i, s in enumerate(seeds) if s and not s.endswith("/*") and s not in WORD_GAMES]
    if len({seeds[i] for i in known}) < 2:  # too little to learn from (a tiny archive): rules only
        return [s if not s.endswith("/*") else "" for s in seeds]
    model = Model().fit([texts[i] for i in known], [seeds[i] for i in known])
    # The category title is also a clue to the subject, read as ordinary words.
    full = [t + " " + " ".join(_TOKEN.findall(c.lower())) for t, c in zip(texts, cats)]
    return _decide(model.scores(full), _groups(rows), seeds, cats, list(model.clf.classes_))


# ------------------------------------------------------------------ files


def sort_archive() -> str:
    rows = list(archive.iter_rows())
    if not rows:
        return "sort: the archive is empty"
    topics = sort_rows(rows)
    ids = sorted(set(topics) - {""})
    code = {t: encode(i) for i, t in enumerate(ids)} | {"": "zz"}

    seasons, by_cat = {}, defaultdict(Counter)
    start = 0
    manifest = json.loads((archive.ARCHIVE_DIR / "manifest.json").read_text())["files"]
    hashes = {f["file"]: f["hash"] for f in manifest}
    for p in sorted(archive.ARCHIVE_DIR.glob("s*.tsv")):
        n = sum(1 for line in p.open(encoding="utf-8") if line.count("\t") == 7)
        seasons[p.name] = {"hash": hashes.get(p.name, ""), "topics": "".join(code[t] for t in topics[start:start + n])}
        start += n
    clue_topics_path().write_text(json.dumps({"ids": ids, "seasons": seasons}, separators=(",", ":")) + "\n")

    for r, t in zip(rows, topics):
        if t:
            by_cat[norm_category(r.category)][t] += 1
    # Only label a category when most of its clues agree; POTPOURRI stays unlabelled.
    cats = {c: k.most_common(1)[0][0] for c, k in sorted(by_cat.items()) if k.most_common(1)[0][1] * 2 > sum(k.values())}
    (archive.DATA_DIR / "category_topics.json").write_text(json.dumps(cats, separators=(",", ":"), ensure_ascii=False) + "\n")
    return f"sort: {len(rows)} clues into {len(ids)} topics; {len(cats)} of {len(by_cat)} category names have one clear topic"


def load_topics() -> list[str] | None:
    """The topic of each clue in archive.iter_rows() order, or None if the sort is missing or out of date."""
    p = clue_topics_path()
    if not p.exists():
        return None
    data = json.loads(p.read_text())
    ids = data["ids"]
    out: list[str] = []
    for f in sorted(archive.ARCHIVE_DIR.glob("s*.tsv")):
        season = data["seasons"].get(f.name)
        n = sum(1 for line in f.open(encoding="utf-8") if line.count("\t") == 7)
        if not season or len(season["topics"]) != 2 * n:
            return None
        s = season["topics"]
        out += [ids[decode(s[i:i + 2])] if s[i:i + 2] != "zz" else "" for i in range(0, len(s), 2)]
    return out
