"""Turn the clue archive into a study guide.

1. classify      Claude sorts every distinct category name into the topic taxonomy (docs/data/taxonomy.json).
2. build_stats   Counts everything and writes JSON for the app under docs/data/stats/, including
                 "Pavlovs": clue words that reliably point to one answer (Mercutio -> Romeo and Juliet).
3. guides        Claude writes a study guide per topic from those stats (docs/data/stats/guides/).

Steps 1 and 3 use the Message Batches API (half price, asynchronous). Each call advances the job one
step: submit a batch, or collect it once it has finished. So a scheduled workflow can just call them
every run, and they only ever send work that hasn't been done yet.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
from collections import Counter, defaultdict
from datetime import date
from typing import Callable

import anthropic

from . import archive
from .config import Settings

DATA = archive.DATA_DIR
TAXONOMY_JSON = DATA / "taxonomy.json"
CATEGORY_TOPICS_JSON = DATA / "category_topics.json"
STATE_JSON = DATA / "classify_state.json"
STATS_DIR = DATA / "stats"

BATCH_SIZE = 100  # category names per classification request
RECENT_SEASONS = 10
MIN_ANSWER_COUNT = 4  # answers asked fewer times than this don't get Pavlovs
GUIDE_MIN_CLUES = 30
GUIDE_MAX_AGE_DAYS = 90


def load_taxonomy() -> dict:
    return json.loads(TAXONOMY_JSON.read_text())


def subtopics() -> dict[str, tuple[str, str]]:
    """{'history/royalty-and-monarchs': ('History', 'Royalty & Monarchs'), ...}"""
    out = {}
    for top in load_taxonomy()["topics"]:
        for child in top["children"]:
            out[child["id"]] = (top["name"], child["name"])
    return out


def topic_file(tid: str) -> str:
    return tid.replace("/", "--")


def norm_category(name: str) -> str:
    return re.sub(r"\s+", " ", name.strip().upper())


_ARTICLE = re.compile(r"^(the|a|an)\s+", re.I)


def norm_answer(ans: str) -> str:
    """'(Abraham) Lincoln' -> 'lincoln', 'the Nile River' -> 'nile river', '"Hamlet"' -> 'hamlet'."""
    s = re.sub(r"\([^)]*\)", " ", ans).replace("&", " and ")
    s = re.sub(r"[\"'“”‘’.,!?]", "", s)
    s = _ARTICLE.sub("", s.strip())
    return re.sub(r"\s+", " ", s).strip().lower()


def display_answer(ans: str) -> str:
    s = re.sub(r"\s+", " ", re.sub(r"\([^)]*\)", " ", ans)).strip()
    return s.strip('"') or ans


# ------------------------------------------------------------------ tokens for Pavlovs

STOPWORDS = set("""
a about above after again against all also am an and any are as at be because been before being below between
both but by can could did do does doing down during each few for from further had has have having he her here
hers herself him himself his how i if in into is it its itself just me more most my no nor not now of off on
once one only or other our ours out over own same she should so some such than that the their theirs them then
there these they this those through to too under until up very was we were what when where which while who whom
why will with would you your yours
this these name named called known seen shown clue crew one's first last new old two three four five many much
like became become later made make makes used use once took take famous famously well type kind sort part
here's it's he's she's they're often may might must still even back way
""".split())
_WORD = re.compile(r"[a-z][a-z'\-]+")


def clue_tokens(clue: str, answer_key: str) -> set[str]:
    """Distinctive words and two-word phrases in a clue, minus words that give away the answer itself."""
    words = [w.strip("'-") for w in _WORD.findall(clue.lower())]
    banned = set(answer_key.split())
    keep = [w if (len(w) > 2 and w not in STOPWORDS and w not in banned) else None for w in words]
    out = {w for w in keep if w}
    out |= {f"{a} {b}" for a, b in zip(keep, keep[1:]) if a and b}
    return out


def compute_pavlovs(pairs: list[tuple[str, str]], ans_count: Counter) -> dict[str, list[list]]:
    """For each frequent answer: [[trigger, clues_with_both, precision], ...] strongest first.

    precision = of all clues containing the trigger, the share whose answer is this one.
    """
    frequent = {a for a, n in ans_count.items() if n >= MIN_ANSWER_COUNT}
    per_answer: dict[str, Counter] = defaultdict(Counter)
    for clue, a in pairs:
        if a in frequent:
            per_answer[a].update(clue_tokens(clue, a))
    candidates = {w for c in per_answer.values() for w, n in c.items() if n >= 2}
    df: Counter = Counter()
    for clue, a in pairs:
        df.update(t for t in clue_tokens(clue, a) if t in candidates)

    total = max(len(pairs), 1)
    out = {}
    for a, counts in per_answer.items():
        base_rate = ans_count[a] / total  # how often this answer comes up anyway
        scored = []
        for w, n in counts.items():
            if n < 2:
                continue
            precision = n / df[w]
            if precision >= 0.25 and precision >= 3 * base_rate:
                scored.append((precision * math.log2(1 + n), w, n, round(precision, 2)))
        scored.sort(reverse=True)
        # A phrase only earns its place if it's clearly more telling than its own words:
        # keep "tennis court oath" over "oath", but "mercutio" over "play mercutio".
        words = {w: (n, p) for _, w, n, p in scored if " " not in w}
        scored = [s for s in scored if " " not in s[1] or not any(
            part in words and words[part][0] >= s[2] and words[part][1] >= s[3] - 0.1 for part in s[1].split())]
        # Then drop a single word when a phrase containing it ranks higher.
        chosen: list[tuple] = []
        for s in scored:
            if not any(s[1] in c[1].split() for c in chosen if " " in c[1]):
                chosen.append(s)
            if len(chosen) == 6:
                break
        if chosen:
            out[a] = [[w, n, p] for _, w, n, p in chosen]
    return out


# ------------------------------------------------------------------ batch jobs


def _load(path, default):
    return json.loads(path.read_text()) if path.exists() else default


def _save(path, obj, compact=False):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, separators=(",", ":") if compact else None, indent=None if compact else 1,
                               sort_keys=True, ensure_ascii=False) + "\n")


def _batch_step(client, state_path, build: Callable[[], tuple[list[dict], dict]],
                apply: Callable[[str, str, dict], bool], label: str) -> str:
    """Advance a batch job by one step. build() -> (requests, meta); apply(custom_id, text, meta) -> ok."""
    state = _load(state_path, {})
    if state.get("batch_id"):
        batch = client.messages.batches.retrieve(state["batch_id"])
        if batch.processing_status != "ended":
            return f"{label}: batch {batch.id} still {batch.processing_status}; will check next run"
        ok = failed = 0
        for result in client.messages.batches.results(batch.id):
            if result.result.type == "succeeded":
                text = next((b.text for b in result.result.message.content if b.type == "text"), "")
                if apply(result.custom_id, text, state.get("meta", {})):
                    ok += 1
                    continue
            failed += 1
        state_path.unlink(missing_ok=True)
        return f"{label}: batch {batch.id} done, {ok} succeeded, {failed} failed (failures retry next run)"
    requests, meta = build()
    if not requests:
        return f"{label}: nothing to do"
    batch = client.messages.batches.create(requests=requests)
    _save(state_path, {"batch_id": batch.id, "meta": meta, "submitted": date.today().isoformat()})
    return f"{label}: submitted batch {batch.id} with {len(requests)} requests"


# ------------------------------------------------------------------ 1. classification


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


def _classify_schema(topic_ids: list[str]) -> dict:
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
    client = anthropic.Anthropic()
    topic_ids = list(subtopics())
    mapping: dict[str, str] = _load(CATEGORY_TOPICS_JSON, {})

    def build():
        samples = _category_samples()
        todo = [name for name in samples if name not in mapping][:max_new]
        chunks = {f"c{i // BATCH_SIZE}": todo[i:i + BATCH_SIZE] for i in range(0, len(todo), BATCH_SIZE)}
        requests = [{
            "custom_id": cid,
            "params": {
                "model": s.claude_model,
                "max_tokens": 16000,
                "output_config": {"effort": "low", "format": {"type": "json_schema", "schema": _classify_schema(topic_ids)}},
                "messages": [{"role": "user", "content": _classify_prompt([(n, samples[n]) for n in names], topic_ids)}],
            },
        } for cid, names in chunks.items()]
        return requests, {"chunks": chunks}

    def apply(cid, text, meta):
        names = meta["chunks"].get(cid, [])
        try:
            for item in json.loads(text)["results"]:
                if 0 <= item["n"] < len(names) and item["topic"] in topic_ids:
                    mapping[names[item["n"]]] = item["topic"]
        except (json.JSONDecodeError, KeyError, TypeError):
            return False
        _save(CATEGORY_TOPICS_JSON, mapping, compact=True)
        return True

    msg = _batch_step(client, STATE_JSON, build, apply, "classify")
    return f"{msg} ({len(mapping)} categories classified so far)"


# ------------------------------------------------------------------ 2. statistics


def _sample(r: archive.Row) -> list:
    return [r.clue, r.answer, r.category, r.air_date, r.round]


def build_stats() -> dict:
    mapping: dict[str, str] = _load(CATEGORY_TOPICS_JSON, {})
    names = subtopics()
    rows = list(archive.iter_rows())
    if not rows:
        return {}
    rows.sort(key=lambda r: r.air_date, reverse=True)  # newest first so examples are recent
    latest_season = rows[0].season
    recent_from = latest_season - RECENT_SEASONS + 1

    cat_count, cat_recent = Counter(), Counter()
    cat_span: dict[str, list[str]] = {}
    ans_count, ans_recent = Counter(), Counter()
    ans_display: dict[str, Counter] = defaultdict(Counter)
    ans_samples: dict[str, list] = defaultdict(list)
    ans_topics: dict[str, Counter] = defaultdict(Counter)
    topic_clues, topic_recent = Counter(), Counter()
    topic_ans: dict[str, Counter] = defaultdict(Counter)
    topic_ans_recent: dict[str, Counter] = defaultdict(Counter)
    topic_cats: dict[str, Counter] = defaultdict(Counter)
    topic_samples: dict[tuple[str, str], list] = defaultdict(list)
    pairs: list[tuple[str, str]] = []
    games = set()

    for r in rows:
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
        pairs.append((r.clue, a))
        ans_count[a] += 1
        ans_recent[a] += recent
        ans_display[a][display_answer(r.answer)] += 1
        if len(ans_samples[a]) < 4:
            ans_samples[a].append(_sample(r))
        if topic:
            ans_topics[a][topic] += 1
            topic_clues[topic] += 1
            topic_recent[topic] += recent
            topic_ans[topic][a] += 1
            topic_ans_recent[topic][a] += recent
            topic_cats[topic][cat] += 1
            if len(topic_samples[(topic, a)]) < 3:
                topic_samples[(topic, a)].append(_sample(r))

    pavlovs = compute_pavlovs(pairs, ans_count)
    del pairs

    def disp(a):
        return ans_display[a].most_common(1)[0][0]

    total = len(rows)
    recent_total = sum(1 for r in rows if r.season >= recent_from) or 1
    classified = sum(topic_clues.values())

    overview = {
        "clues": total, "games": len(games),
        "first": rows[-1].air_date, "last": rows[0].air_date,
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
        {"answer": disp(a), "key": a, "count": n, "recent": ans_recent[a], "samples": ans_samples[a],
         "triggers": pavlovs.get(a, []),
         "topic": ans_topics[a].most_common(1)[0][0] if ans_topics[a] else ""}
        for a, n in ans_count.most_common(500)
    ]

    # The Pavlov list: triggers that point to one answer at least half the time, seen in 3+ clues.
    pavlov_list = sorted(
        ({"trigger": w, "answer": disp(a), "count": n, "precision": p,
          "topic": ans_topics[a].most_common(1)[0][0] if ans_topics[a] else ""}
         for a, trig in pavlovs.items() for w, n, p in trig if n >= 3 and p >= 0.5),
        key=lambda x: (x["count"] * x["precision"], x["count"]), reverse=True,
    )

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
        answers = [
            {"answer": disp(a), "count": topic_ans[tid][a], "recent": topic_ans_recent[tid][a],
             "samples": topic_samples[(tid, a)], "triggers": pavlovs.get(a, [])}
            for a in ranked[:150] if topic_ans[tid][a] >= 2
        ]
        topic_pavlovs = sorted(
            ({"trigger": w, "answer": x["answer"], "count": c, "precision": p}
             for x in answers for w, c, p in x["triggers"] if p >= 0.4),
            key=lambda t: (t["count"] * t["precision"]), reverse=True,
        )[:60]
        _save(STATS_DIR / "topics" / f"{topic_file(tid)}.json", {
            "id": tid, "parent": parent, "name": name, "clues": n, "recent": topic_recent[tid],
            "categories": [{"name": c, "count": k} for c, k in topic_cats[tid].most_common(40)],
            "answers": answers, "pavlovs": topic_pavlovs,
        }, compact=True)
    topics.sort(key=lambda t: t["score"], reverse=True)

    _save(STATS_DIR / "overview.json", overview)
    _save(STATS_DIR / "topics.json", topics, compact=True)
    _save(STATS_DIR / "categories.json", top_categories, compact=True)
    _save(STATS_DIR / "answers.json", top_answers, compact=True)
    _save(STATS_DIR / "pavlovs.json", pavlov_list[:5000], compact=True)
    return overview


# ------------------------------------------------------------------ 3. topic study guides

GUIDES_DIR = STATS_DIR / "guides"
GUIDES_STATE = DATA / "guides_state.json"

GUIDE_SYSTEM = """You write study guides for someone preparing to be a Jeopardy! contestant. You are given real statistics from the full J-Archive for one topic: the most frequent correct responses, real example clues, the categories it appears in, and "Pavlovs" (clue words that, statistically, almost always point to one answer).

Write for a smart adult who wants the highest-yield knowledge per minute. Be concrete and accurate; draw on your own knowledge to explain and connect the answers, but don't invent statistics. Markdown only: ## headings, "- " bullets, **bold** for answers and trigger words. No tables, no links, no emojis."""


def _guide_prompt(detail: dict) -> str:
    lines = []
    for a in detail["answers"][:60]:
        trig = ", ".join(f"{w} ({n}×)" for w, n, _ in a["triggers"][:4])
        ex = " | ".join(f"[{s[2]}] {s[0]}" for s in a["samples"][:2])
        lines.append(f"- {a['answer']}: {a['count']} clues ({a['recent']} recent)" + (f"; triggers: {trig}" if trig else "") + f"; e.g. {ex}")
    pav = "\n".join(f"- {p['trigger']} -> {p['answer']} ({p['count']} clues, {int(p['precision'] * 100)}% of the time)"
                    for p in detail.get("pavlovs", [])[:40])
    cats = ", ".join(f"{c['name']} ({c['count']})" for c in detail["categories"][:25])
    return f"""Topic: {detail['parent']} > {detail['name']}
{detail['clues']} clues in the archive, {detail['recent']} of them in the last ten seasons.

Most frequent correct responses, recent seasons weighted higher:
{chr(10).join(lines)}

Statistical Pavlovs for this topic:
{pav or "(none strong enough)"}

Categories this topic appears under: {cats}

Write the study guide with exactly these sections:
## The short version
Three or four sentences: what Jeopardy! asks about in this topic and where to focus.
## Know these cold
The 15-25 highest-yield answers, grouped sensibly (for Shakespeare: tragedies, comedies, histories, characters; for monarchs: by country). For each: one line on what it is and the angle clues take.
## Pavlovs: if you see this, think that
12-25 bullets of the form "**trigger** → **answer**", mixing the statistical Pavlovs above with classic ones you know. Briefly note why when it isn't obvious.
## How the clues are worded
How this topic gets asked: common phrasings, wordplay, what kind of detail the clue gives (a quote, a character, a date, a plot point) and how to work backwards from it. Quote two or three of the real clues as examples.
## Study checklist
5-8 concrete actions, smallest first (e.g. "Memorize the 10 tragedies and one character from each").

Keep it under 900 words."""


def _fingerprint(detail: dict) -> str:
    return hashlib.sha1("|".join(a["answer"] for a in detail["answers"][:30]).encode()).hexdigest()[:10]


def guides(s: Settings, limit: int = 200) -> str:
    """Write or refresh per-topic study guides (Claude, via the Batches API)."""
    client = anthropic.Anthropic()
    index: dict = _load(GUIDES_DIR / "index.json", {})

    def build():
        requests = []
        today = date.today()
        for p in sorted((STATS_DIR / "topics").glob("*.json")):
            detail = json.loads(p.read_text())
            if detail["clues"] < GUIDE_MIN_CLUES or len(requests) >= limit:
                continue
            have = index.get(detail["id"])
            fp = _fingerprint(detail)
            if have and (have["fp"] == fp or (today - date.fromisoformat(have["built"])).days < GUIDE_MAX_AGE_DAYS):
                continue
            requests.append({
                "custom_id": topic_file(detail["id"]),
                "params": {
                    "model": s.claude_model,
                    "max_tokens": 32000,
                    "thinking": {"type": "adaptive"},
                    "output_config": {"effort": "medium"},
                    "system": GUIDE_SYSTEM,
                    "messages": [{"role": "user", "content": _guide_prompt(detail)}],
                },
            })
            index.setdefault("_pending", {})[detail["id"]] = fp
        return requests, {"fps": index.pop("_pending", {})}

    def apply(cid, text, meta):
        tid = cid.replace("--", "/")
        if "## " not in text:
            return False
        GUIDES_DIR.mkdir(parents=True, exist_ok=True)
        (GUIDES_DIR / f"{cid}.md").write_text(text.strip() + "\n")
        index[tid] = {"built": date.today().isoformat(), "fp": meta["fps"].get(tid, "")}
        _save(GUIDES_DIR / "index.json", index)
        return True

    return _batch_step(client, GUIDES_STATE, build, apply, "guides")
