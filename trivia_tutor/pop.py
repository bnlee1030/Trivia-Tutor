"""Build the Pop tab: pop culture and bar trivia, separate from the Jeopardy! material.

Everything is written by hand in pop/*.md. Each category starts with "# Title" and "key: value" lines, then a cheat
sheet, then questions under "### Easy", "### Medium" and "### Hard", one per line:

    - Question | Answer | optional extra fact

This turns them into docs/data/pop.json for the app. Free: no API calls.
"""

from __future__ import annotations

import json
import re

from . import analyze, archive

SRC = archive.ROOT / "pop"
LEVELS = {"Easy": 1, "Medium": 2, "Hard": 3}


def parse(text: str) -> list[dict]:
    out = []
    for block in re.split(r"(?m)^# ", text)[1:]:
        title, _, rest = block.partition("\n")
        cat = {"title": title.strip()}
        while m := re.match(r"(id|group|icon|about|ask): *(.*)\n", rest):
            cat[m[1]] = m[2].strip()
            rest = rest[m.end():]
        notes, *parts = re.split(r"(?m)^### ", rest)
        cat["notes"] = notes.strip()
        cat["questions"] = []
        for part in parts:
            level, _, lines = part.partition("\n")
            for line in filter(str.strip, lines.splitlines()):
                fields = [f.strip() for f in line.removeprefix("- ").split(" | ")]
                if not line.startswith("- ") or not 2 <= len(fields) <= 3 or not all(fields):
                    raise ValueError(f"{cat['title']}: expected '- Question | Answer | extra', got: {line}")
                cat["questions"].append([fields[0], fields[1], LEVELS[level.strip()], *fields[2:]])
        out.append(cat)
    return out


def load() -> list[dict]:
    return [c for p in sorted(SRC.glob("*.md")) for c in parse(p.read_text(encoding="utf-8"))]


def check(cats: list[dict]) -> None:
    """Catch the mistakes that are easy to make when adding questions."""
    problems, ids, seen = [], set(), {}
    for c in cats:
        missing = [k for k in ("id", "group", "icon", "about", "notes") if not c.get(k)]
        if missing:
            problems.append(f"{c['title']}: missing {', '.join(missing)}")
        if c.get("id") in ids:
            problems.append(f"{c['title']}: id used twice")
        ids.add(c.get("id"))
        for q, a, *_ in c["questions"]:
            if q in seen:
                problems.append(f"{c['title']}: also asked in {seen[q]}: {q}")
            seen[q] = c["title"]
            key = analyze.norm_answer(a)
            if len(key) > 3 and re.search(rf"\b{re.escape(key)}\b", analyze.norm_answer(q)):
                problems.append(f"{c['title']}: the question gives away the answer: {q} | {a}")
            if not q.rstrip('"').endswith(("?", ".")) and not c.get("ask"):
                problems.append(f"{c['title']}: not a question, and the category has no 'ask:' line: {q}")
    if problems:
        raise ValueError("Problems in pop/*.md:\n" + "\n".join(problems))


def build() -> dict:
    cats = load()
    check(cats)
    path = analyze.DATA / "pop.json"
    path.write_text(json.dumps({"categories": cats}, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    return {"categories": len(cats), "questions": sum(len(c["questions"]) for c in cats)}
