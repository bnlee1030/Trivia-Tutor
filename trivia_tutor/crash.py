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
HEADERS = {"id", "title", "about", "related", "only", "not", "any", "nolink", "namesake"}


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
        for k in ("related", "nolink"):
            page[k] = [x.strip() for x in meta.get(k, "").split(";") if x.strip()]
        page["id"] = meta.get("id") or slug(page["term"])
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


def area_of(lesson: trainer.Lesson) -> str:
    return lesson.area or analyze.subtopics()[lesson.topics[0]][0]


def build() -> dict:
    """An answer taught in two lessons of one subject is written up once, and both lessons open that page.
    If it means something else in the second lesson, write a page there too and give it an id: line."""
    written = load()
    norm = analyze.norm_answer
    lessons = {x.id: x for x in trainer.load_lessons()}
    area = {k: area_of(x) for k, x in lessons.items()}
    by_id: dict[str, dict] = {}
    own: dict[str, dict[str, str]] = {}  # lesson -> name -> page written for that lesson
    shared: dict[str, dict[str, str]] = {}  # subject -> name -> page, first lesson wins
    exact: dict[tuple, str] = {}  # (subject, name as written) -> page, so that Ohio isn't the Ohio outside the rivers lesson
    for lesson_id, pages in written.items():
        if stray := {p["term"] for p in pages} - set(lessons[lesson_id].terms):
            raise ValueError(f"{lesson_id}: not underlined in the lesson: {', '.join(sorted(stray))}")
        for p in pages:
            if p["id"] in by_id:
                raise ValueError(f"Written up twice: {p['term']} ({p['id']})")
            by_id[p["id"]] = {**p, "lesson": lesson_id, "name": curl(p.get("title", p["term"]))}
            own.setdefault(lesson_id, {})[norm(p["term"])] = p["id"]
            shared.setdefault(area[lesson_id], {}).setdefault(norm(p["term"]), p["id"])
            if "title" not in p:  # "Lake Michigan" isn't what Michigan means in another lesson
                exact.setdefault((area[lesson_id], p["term"]), p["id"])
    used = {k: {norm(t): x for t in lesson.terms if (x := own.get(k, {}).get(norm(t)) or shared.get(area[k], {}).get(norm(t)))}
            for k, lesson in lessons.items()}

    rows = list(archive.iter_rows())
    find = trainer.ClueFinder(rows, sorter.load_topics())
    clues: dict[str, set[int]] = {x: set() for x in by_id}
    for lesson_id, pages_here in used.items():
        if pages_here:
            for i, term in find(lessons[lesson_id]):
                if (x := pages_here.get(norm(term))) and wanted(by_id[x], rows[i]):
                    clues[x].add(i)
    for x, p in by_id.items():  # the sorter files a one-word answer under all kinds of topics
        if "any" in p:
            clues[x] |= {i for i in find.by_answer.get(norm(p["term"]), ()) if re.search(p["any"], rows[i].clue) and wanted(p, rows[i])}

    (OUT / "pages").mkdir(parents=True, exist_ok=True)
    find_list, n_clues = [], 0
    for x, p in by_id.items():
        lesson = lessons[p["lesson"]]
        near = {**shared[area[lesson.id]], **used[lesson.id]}
        if missing := [t for t in p["related"] if t not in by_id and norm(t) not in near]:
            raise ValueError(f"{p['term']}: no page for related {', '.join(missing)}")
        related = [t if t in by_id else near[norm(t)] for t in p["related"]]
        skip = {norm(t) for t in p["nolink"]}
        keys: dict[str, bool] = {}  # bold words, and whether any of them is a name
        for t in re.findall(r"\*\*\*?(.+?)\*\*", p["body"]):
            t = t.replace("*", "")
            keys[norm(t)] = keys.get(norm(t), False) or not t.islower()
            if norm(t) not in used[lesson.id] and (to := exact.get((area[lesson.id], t))):
                near[norm(t)] = to
        links = {k: near[k] for k, name in sorted(keys.items()) if k in near and k not in skip and near[k] != x
                 # "cat" or "a train" in bold is mostly just a word, and Gertrude is lots of people, so those link only between related pages
                 and (name and "namesake" not in by_id[near[k]] or near[k] in related or norm(by_id[near[k]]["term"]) in {norm(t) for t in p["related"]}
                      or norm(p["term"]) in {norm(t) for t in by_id[near[k]]["related"]})}
        mine = sorted((rows[i] for i in clues[x]), key=lambda r: (r.air_date, r.clue), reverse=True)
        n_clues += len(mine)
        find_list.append([x, p["name"], curl(p["about"]).replace("*", ""), len(mine), [curl(t) for t in names_in(p)]])
        trainer._write(OUT / "pages" / f"{x}.json", {
            "id": x, "title": p["name"], "about": curl(p["about"]), "body": curl(p["body"]),
            "lesson": [lesson.id, lesson.title], "area": area[lesson.id],
            "related": [[t, by_id[t]["name"]] for t in related], "links": links,
            "clues": [[r.clue, r.category, r.air_date, r.value] for r in mine]})
    for f in (OUT / "pages").glob("*.json"):
        if f.stem not in by_id:
            f.unlink()
    trainer._write(OUT / "find.json", find_list)
    trainer._write(OUT / "index.json", {"titles": {x: p["name"] for x, p in by_id.items()}, "lessons": {k: v for k, v in used.items() if v}})
    return {"pages": len(by_id), "lessons": len(written), "clues": n_clues}
