"""Turn the clue archive into a study guide.

Two steps:
1. classify: Claude sorts every distinct category name into the topic taxonomy
   (docs/data/taxonomy.json). Uses the Message Batches API (half price, asynchronous),
   and only ever sends category names it hasn't seen before.
2. build_stats: counts everything and writes JSON for the app under docs/data/stats/.
"""

from __future__ import annotations

import json
import re
from collections import Counter, defaultdict
from datetime import date

import anthropic

from . import archive
from .config import Settings

DATA = archive.DATA_DIR
TAXONOMY_JSON = DATA / "taxonomy.json"
CATEGORY_TOPICS_JSON = DATA / "category_topics.json"
STATE_JSON = DATA / "classify_state.json"
STATS_DIR = DATA / "stats"

BATCH_SIZE = 100  # category names per request
RECENT_SEASONS = 10


def load_taxonomy() -> dict:
    return json.loads(TAXONOMY_JSON.read_text())


def subtopics() -> dict[str, tuple[str, str]]:
    """{'history/royalty-and-monarchs': ('History', 'Royalty & Monarchs'), ...}"""
    out = {}
    for top in load_taxonomy()["topics"]:
        for child in top["children"]:
            out[child["id"]] = (top["name"], child["name"])
    return out


def norm_category(name: str) -> str:
    return re.sub(r"\s+", " ", name.strip().upper())


_ARTICLE = re.compile(r"^(the|a|an)\s+", re.I)


def norm_answer(ans: str) -> str:
    """'(Abraham) Lincoln' -> 'lincoln', 'the Nile River' -> 'nile river', '"Hamlet"' -> 'hamlet'."""
    s = re.sub(r"\([^)]*\)", " ", ans)
    s = re.sub(r"[\"'“”‘’.,!?]", "", s)
    s = _ARTICLE.sub("", s.strip())
    return re.sub(r"\s+", " ", s).strip().lower()


def display_answer(ans: str) -> str:
    s = re.sub(r"\s+", " ", re.sub(r"\([^)]*\)", " ", ans)).strip()
    return s.strip('"') or ans


# ------------------------------------------------------------------ classification


def _load(path, default):
    return json.loads(path.read_text()) if path.exists() else default


def _save(path, obj, compact=False):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, separators=(",", ":") if compact else None, indent=None if compact else 1,
                               sort_keys=True) + "\n")


def _category_samples() -> dict[str, list[str]]:
    samples: dict[str, list[str]] = defaultdict(list)
    for r in archive.iter_rows():
        key = norm_category(r.category)
        if len(samples[key]) < 3 and r.answer:
            samples[key].append(r.answer)
    return samples


def _classify_prompt(items: list[tuple[str, list[str]]], topic_ids: list[str]) -> str:
    lines = "\n".join(f"{i}. {name} (sample answers: {'; '.join(ans)})" for i, (name, ans) in enumerate(items))
    return f"""Sort these Jeopardy! category names into trivia topics. The sample answers show what each category was really about; use them, because many category names are puns.

Topic ids:
{chr(10).join(topic_ids)}

Rules:
- Pick the single best topic id for each category, based on the subject matter of its answers.
- Pure wordplay categories (rhymes, anagrams, "before & after", letter games) go to words-and-language/wordplay-and-puns or words-and-language/rhymes-and-letter-games, unless the answers clearly share one subject.
- Use other/miscellaneous only as a last resort.

Categories:
{lines}

Return one entry per category, using the category's number."""


def _schema(topic_ids: list[str]) -> dict:
    return {
        "type": "object",
        "properties": {
            "results": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {"n": {"type": "integer"}, "topic": {"type": "string", "enum": topic_ids}},
                    "required": ["n", "topic"],
                    "additionalProperties": False,
                },
            }
        },
        "required": ["results"],
        "additionalProperties": False,
    }


def classify(s: Settings, max_new: int = 60000) -> str:
    """Advance classification by one step. Safe to call every run; returns a status message.

    - If a batch is in flight: collect its results if it's done, otherwise leave it.
    - Otherwise: submit one batch with every unclassified category name (up to max_new).
    """
    client = anthropic.Anthropic()
    mapping: dict[str, str] = _load(CATEGORY_TOPICS_JSON, {})
    state = _load(STATE_JSON, {})
    topic_ids = list(subtopics())

    if state.get("batch_id"):
        batch = client.messages.batches.retrieve(state["batch_id"])
        if batch.processing_status != "ended":
            return f"batch {batch.id} still {batch.processing_status}; will check next run"
        chunks: dict[str, list[str]] = state["chunks"]
        ok = 0
        for result in client.messages.batches.results(batch.id):
            names = chunks.get(result.custom_id, [])
            if result.result.type != "succeeded":
                continue
            msg = result.result.message
            text = next((b.text for b in msg.content if b.type == "text"), "")
            try:
                for item in json.loads(text)["results"]:
                    if 0 <= item["n"] < len(names) and item["topic"] in topic_ids:
                        mapping[names[item["n"]]] = item["topic"]
                        ok += 1
            except (json.JSONDecodeError, KeyError, TypeError):
                continue
        _save(CATEGORY_TOPICS_JSON, mapping, compact=True)
        _save(STATE_JSON, {})
        return f"batch {batch.id} done: {ok} categories classified ({len(mapping)} total)"

    samples = _category_samples()
    todo = [name for name in samples if name not in mapping][:max_new]
    if not todo:
        return f"all {len(mapping)} categories classified"

    chunks = {f"c{i // BATCH_SIZE}": todo[i:i + BATCH_SIZE] for i in range(0, len(todo), BATCH_SIZE)}
    requests = [
        {
            "custom_id": cid,
            "params": {
                "model": s.claude_model,
                "max_tokens": 16000,
                "output_config": {"effort": "low", "format": {"type": "json_schema", "schema": _schema(topic_ids)}},
                "messages": [{"role": "user", "content": _classify_prompt([(n, samples[n]) for n in names], topic_ids)}],
            },
        }
        for cid, names in chunks.items()
    ]
    batch = client.messages.batches.create(requests=requests)
    _save(STATE_JSON, {"batch_id": batch.id, "chunks": chunks, "submitted": date.today().isoformat()})
    return f"submitted batch {batch.id}: {len(todo)} categories in {len(requests)} requests"


# ------------------------------------------------------------------ statistics


def _sample(r: archive.Row) -> list:
    return [r.clue, r.answer, r.category, r.air_date, r.round]


def build_stats() -> dict:
    mapping: dict[str, str] = _load(CATEGORY_TOPICS_JSON, {})
    names = subtopics()
    rows = list(archive.iter_rows())
    if not rows:
        return {}
    latest_season = max(r.season for r in rows)
    recent_from = latest_season - RECENT_SEASONS + 1

    cat_count, cat_recent = Counter(), Counter()
    cat_span: dict[str, list[str]] = {}
    ans_count, ans_recent = Counter(), Counter()
    ans_display: dict[str, Counter] = defaultdict(Counter)
    ans_samples: dict[str, list] = defaultdict(list)
    topic_clues, topic_recent = Counter(), Counter()
    topic_ans: dict[str, Counter] = defaultdict(Counter)
    topic_ans_recent: dict[str, Counter] = defaultdict(Counter)
    topic_cats: dict[str, Counter] = defaultdict(Counter)
    topic_samples: dict[tuple[str, str], list] = defaultdict(list)
    games = set()

    for r in sorted(rows, key=lambda r: r.air_date, reverse=True):  # newest first so samples are recent
        games.add(r.game_id)
        recent = r.season >= recent_from
        cat = norm_category(r.category)
        topic = mapping.get(cat, "")
        cat_count[cat] += 1
        cat_recent[cat] += recent
        span = cat_span.setdefault(cat, [r.air_date, r.air_date])
        span[0] = min(span[0], r.air_date)
        a = norm_answer(r.answer)
        if not a:
            continue
        ans_count[a] += 1
        ans_recent[a] += recent
        ans_display[a][display_answer(r.answer)] += 1
        if len(ans_samples[a]) < 4:
            ans_samples[a].append(_sample(r))
        if topic:
            topic_clues[topic] += 1
            topic_recent[topic] += recent
            topic_ans[topic][a] += 1
            topic_ans_recent[topic][a] += recent
            topic_cats[topic][cat] += 1
            if len(topic_samples[(topic, a)]) < 3:
                topic_samples[(topic, a)].append(_sample(r))

    def disp(a):
        return ans_display[a].most_common(1)[0][0]

    total = len(rows)
    recent_total = sum(1 for r in rows if r.season >= recent_from) or 1
    classified = sum(topic_clues.values())

    overview = {
        "clues": total, "games": len(games),
        "first": min(r.air_date for r in rows), "last": max(r.air_date for r in rows),
        "recent_seasons": f"{recent_from}-{latest_season}",
        "classified_share": round(classified / total, 3),
        "built": date.today().isoformat(),
    }
    top_categories = [
        {"name": c, "count": n, "recent": cat_recent[c], "first": cat_span[c][0], "last": cat_span[c][1],
         "topic": mapping.get(c, "")}
        for c, n in cat_count.most_common(300)
    ]
    top_answers = [
        {"answer": disp(a), "key": a, "count": n, "recent": ans_recent[a], "samples": ans_samples[a]}
        for a, n in ans_count.most_common(500)
    ]
    topics = []
    for tid, (parent, name) in names.items():
        n = topic_clues[tid]
        if not n:
            continue
        # "Importance" leans on the last ten seasons: today's writers matter more than 1990s ones.
        score = 0.35 * (n / max(classified, 1)) + 0.65 * (topic_recent[tid] / recent_total)
        topics.append({"id": tid, "parent": parent, "name": name, "clues": n, "recent": topic_recent[tid],
                       "share": round(n / max(classified, 1), 4), "score": round(score, 5)})
        ranked = sorted(topic_ans[tid], key=lambda a: (topic_ans_recent[tid][a] * 2 + topic_ans[tid][a]), reverse=True)
        detail = {
            "id": tid, "parent": parent, "name": name, "clues": n, "recent": topic_recent[tid],
            "categories": [{"name": c, "count": k} for c, k in topic_cats[tid].most_common(40)],
            "answers": [
                {"answer": disp(a), "count": topic_ans[tid][a], "recent": topic_ans_recent[tid][a],
                 "samples": topic_samples[(tid, a)]}
                for a in ranked[:150] if topic_ans[tid][a] >= 2
            ],
        }
        _save(STATS_DIR / "topics" / f"{tid.replace('/', '--')}.json", detail, compact=True)
    topics.sort(key=lambda t: t["score"], reverse=True)

    _save(STATS_DIR / "overview.json", overview)
    _save(STATS_DIR / "topics.json", topics, compact=True)
    _save(STATS_DIR / "categories.json", top_categories, compact=True)
    _save(STATS_DIR / "answers.json", top_answers, compact=True)
    return overview
