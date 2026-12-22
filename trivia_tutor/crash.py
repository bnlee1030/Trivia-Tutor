"""Build the crash course pages: what each underlined answer in a lesson is, and every past clue it answered.

Written by hand in crash/<lesson id>/*.md (see crash/README.md for the format). This adds the real clues from the
archive and writes docs/data/crash/ for the app. Free: no API calls.
"""

from __future__ import annotations

import json
import re

from . import analyze, archive, sorter, trainer
from .abridged import curl

SRC = archive.ROOT / "crash"
OUT = archive.ROOT / "docs" / "data" / "crash"
HEADERS = {"title", "about", "related", "only", "not"}


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", analyze.norm_answer(text).replace("á", "a").replace("é", "e")).strip("-")


def parse(text: str, file: str) -> list[dict]:
    pages = []
    for chunk in re.split(r"^# ", text, flags=re.M)[1:]:
        head, _, body = chunk.partition("\n\n")
        term, *lines = head.splitlines()
        meta = dict(x.split(": ", 1) for x in lines)
        page = {"term": term.strip(), "body": body.strip(), **meta}
        if not page["body"] or "about" not in meta or set(meta) - HEADERS:
            raise ValueError(f"{file}: {term}: needs an about line, a blank line, then the text")
        for x in page["body"].splitlines():
            if x.replace("***", "**").count("**") % 2 or (x.startswith("- ") and x.count(" | ") != 1):
                raise ValueError(f"{file}: {term}: can't read this line: {x}")
        page["related"] = [x.strip() for x in meta.get("related", "").split(";") if x.strip()]
        pages.append(page)
    return pages


def load() -> dict[str, list[dict]]:
    """Pages by lesson id."""
    return {d.name: [p for f in sorted(d.glob("*.md")) for p in parse(f.read_text(encoding="utf-8"), f.name)]
            for d in sorted(SRC.iterdir()) if d.is_dir()}


def wanted(page: dict, r: archive.Row) -> bool:
    """Drops clues that share the answer but mean something else, by the page's own only: and not: patterns."""
    text = f"{r.clue} [{r.answer}]"
    return bool(re.search(page.get("only", ""), text)) and not ("not" in page and re.search(page["not"], text))


def names_in(page: dict) -> list[str]:
    """Names and titles the page teaches, so that looking up Becky Thatcher finds Tom Sawyer."""
    text = re.sub(r"^\*\*[^*]+[.:,?!]\*\*", "", page["body"], flags=re.M)  # labels that open a paragraph aren't names
    found = re.findall(r"\*\*\*?(.+?)\*\*", text) + re.findall(r"^- .* \| (.+)$", page["body"], flags=re.M)
    clean = (re.sub(r"[*\"]", "", x).strip(" ,.") for x in found)
    return sorted({x for x in clean if re.match(r"(the |a |an )?[^\W\d_a-z]", x) and len(x.split()) < 9} - {page["term"]})


def build() -> dict:
    written = load()
    lessons = {x.id: x for x in trainer.load_lessons()}
    rows = list(archive.iter_rows())
    find = trainer.ClueFinder(rows, sorter.load_topics())
    (OUT / "pages").mkdir(parents=True, exist_ok=True)
    titles, by_lesson, find_list, n_clues = {}, {}, [], 0
    for lesson_id, pages in written.items():
        lesson = lessons[lesson_id]
        if stray := {p["term"] for p in pages} - set(lesson.terms):
            raise ValueError(f"{lesson_id}: not underlined in the lesson: {', '.join(sorted(stray))}")
        clues: dict[str, list[archive.Row]] = {}
        for i, term in find(lesson):
            clues.setdefault(term, []).append(rows[i])
        names = {p["term"]: curl(p.get("title", p["term"])) for p in pages}
        for p in pages:
            s = slug(p["term"])
            if s in titles:
                raise ValueError(f"Written up twice: {p['term']}")
            if missing := set(p["related"]) - set(names):
                raise ValueError(f"{p['term']}: no page for related {', '.join(missing)}")
            mine = sorted((r for r in clues.get(p["term"], []) if wanted(p, r)), key=lambda r: r.air_date, reverse=True)
            titles[s] = names[p["term"]]
            n_clues += len(mine)
            find_list.append([s, names[p["term"]], curl(p["about"]).replace("*", ""), len(mine), [curl(x) for x in names_in(p)]])
            page = {"id": s, "title": names[p["term"]], "about": curl(p["about"]), "body": curl(p["body"]),
                    "lesson": [lesson.id, lesson.title], "area": lesson.area or analyze.subtopics()[lesson.topics[0]][0],
                    "related": [[slug(x), names[x]] for x in p["related"]],
                    "clues": [[r.clue, r.category, r.air_date, r.value] for r in mine]}
            trainer._write(OUT / "pages" / f"{s}.json", page)
        by_lesson[lesson_id] = {analyze.norm_answer(t): slug(t) for t in names}
    for f in (OUT / "pages").glob("*.json"):
        if f.stem not in titles:
            f.unlink()
    trainer._write(OUT / "find.json", find_list)
    trainer._write(OUT / "index.json", {"titles": titles, "lessons": by_lesson})
    return {"pages": len(titles), "lessons": len(by_lesson), "clues": n_clues}
