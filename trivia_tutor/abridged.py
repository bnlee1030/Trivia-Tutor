"""Build the Abridged shelf: overviews of TV shows and movies, for answering trivia about things you'll never watch.

Everything is written by hand in abridged/ (see abridged/README.md for the formats). In tv/, big shows have a file each and
a ten-clue quiz in quizzes.json, and the rest are short entries in medium.md and brief/*.md. In film/, every movie is a
short entry under its year. This turns them into docs/data/abridged/ for the app. Free: no API calls.
"""

from __future__ import annotations

import json
import re
import unicodedata
from collections import Counter

from . import archive

SRC = archive.ROOT / "abridged" / "tv"
FILMS = archive.ROOT / "abridged" / "film"
OUT = archive.ROOT / "docs" / "data" / "abridged"
KINDS = ["Comedy", "Drama", "Cartoons & kids", "Reality & talk", "Miniseries & British"]


def curl(t: str) -> str:
    """Straight quotes to typographic ones."""
    t = re.sub(r'(^|[\s(\u2014])(\**)"', r"\1\2“", t).replace('"', "”")
    t = re.sub(r"(^|[\s(“])(\**)'(?=\w)", r"\1\2‘", t)
    return re.sub(r"‘(?=\d|em\b|bout\b)", "’", t).replace("'", "’")


def parse_short(text: str, file: str) -> list[dict]:
    out: list[dict] = []
    for line in filter(None, map(str.rstrip, text.splitlines())):
        if line.startswith("# "):
            title, _, about = line[2:].partition(" | ")
            out.append({"title": title, "about": about, "text": [], "cast": [], "clues": [], "file": file})
            continue
        cur = out[-1]
        if line.startswith("* "):
            cur["cast"].append([f.strip() for f in line[2:].split(" | ")])
        elif line.startswith("@ "):
            cur["cast"] += [x.split(" = ") for x in line[2:].split("; ")]
        elif line.startswith("- "):
            cur["clues"].append(line[2:].split(" | "))
        else:
            cur["text"].append(line)
        rows = cur["cast"][-1:] + cur["clues"][-1:]
        if line.count("**") % 2 or any(len(r) not in (2, 3) or not all(r) for r in rows):
            raise ValueError(f"{file}: {cur['title']}: can't read this line: {line}")
    return out


def parse_big(text: str) -> dict:
    head, _, body = text.partition("\n\n")
    title, *meta = head.splitlines()
    show = dict(m.split(": ", 1) for m in meta) | {"title": title.removeprefix("# ")}
    quick, deep = body.split("# Going deeper\n")
    return show | {"quick": quick.strip(), "deep": deep.strip()}


def kind(about: str, file: str) -> int:
    m = about.lower()
    british = file.startswith("anthology")
    if file.startswith("variety") or re.search("reality|sketch", m):
        return 4 if british else 3
    if file.startswith("animation") or re.search("animat|cartoon|children", m):
        return 2
    if british or "miniseries" in m:
        return 4
    return 0 if re.search("sitcom|comedy|satire|spoof", m) else 1


def sort_key(title: str) -> str:
    return re.sub(r"^(the|a) ", "", re.sub(r"[\"'“”‘’$.\\*]", "", title.lower()))


def load() -> tuple[list[dict], list[dict]]:
    big = [parse_big(p.read_text(encoding="utf-8")) for p in sorted(SRC.glob("*.md")) if p.name != "medium.md"]
    short = []
    for p in [SRC / "medium.md", *sorted((SRC / "brief").glob("*.md"))]:
        short += parse_short(p.read_text(encoding="utf-8"), p.name)
    return big, short


def load_films() -> list[dict]:
    films = []
    for p in sorted(FILMS.glob("*.md")):
        for part in re.split(r"^## ", p.read_text(encoding="utf-8"), flags=re.M)[1:]:
            year, _, text = part.partition("\n")
            for f in parse_short(text, f"{p.name} {year}"):
                genre, _, director = f["about"].partition(" | ")
                if not director:
                    raise ValueError(f"{p.name}: {f['title']} ({year}) needs a genre and a director")
                films.append(f | {"year": int(year), "about": film_about(genre, director), "key": film_key(f["title"], year)})
    return films


def film_about(genre: str, director: str) -> str:
    """"Drama, French" and "Jean Renoir" become "French drama by Jean Renoir"."""
    kind_, _, place = genre.partition(", ")
    if place:
        kind_ = f"{place} {kind_ if kind_[:7] in ('Western', 'Christm') else kind_[0].lower() + kind_[1:]}"
    return f"{kind_[0].upper()}{kind_[1:]} by {director}"


def film_key(title: str, year: str) -> str:
    plain = unicodedata.normalize("NFD", title.lower().replace("&", " and "))
    return re.sub(r"[^a-z0-9]+", "-", re.sub(r"[\u0300-\u036f'’.*\\]", "", plain)).strip("-") + f"-{year}"


def film_terms() -> dict[str, str]:
    """Movies that also have a crash course: title -> its page."""
    p = OUT.parent / "crash" / "find.json"
    pages = json.loads(p.read_text(encoding="utf-8")) if p.exists() else []
    return {sort_key(title): id_ for id_, title, about, *_ in pages if re.search(r"\b(film|movie)\b", about)}


def lines(e: dict) -> dict:
    return {
        "text": [curl(p) for p in e["text"]],
        "cast": [[curl(c[0]), curl(", ".join(c[1:]))] for c in e["cast"]],
        "clues": [[curl(x) for x in c] for c in e["clues"]],
    }


def dump(x) -> str:
    return json.dumps(x, ensure_ascii=False, separators=(",", ":")) + "\n"


def unique(entries: list[dict]) -> None:
    keys = Counter(e["key"] for e in entries)
    if twice := [k for k, n in keys.items() if n > 1]:
        raise ValueError(f"Written up twice: {', '.join(sorted(twice))}")


def build_films() -> int:
    terms = film_terms()
    films = [{"title": curl(f["title"]), "year": f["year"], "about": curl(f["about"]), "key": f["key"]} | lines(f)
             | ({"term": terms[sort_key(f["title"])]} if sort_key(f["title"]) in terms else {}) for f in load_films()]
    unique(films)
    (OUT / "films.json").write_text(dump({"films": films}), encoding="utf-8")
    return len(films)


def build() -> dict:
    big, short = load()
    quizzes = json.loads((SRC / "quizzes.json").read_text(encoding="utf-8"))
    index = [{
        "title": curl(e["title"]), "about": curl(e["about"]), "kind": kind(e["about"], e["file"]), "key": sort_key(e["title"]),
    } | lines(e) for e in short]
    (OUT / "shows").mkdir(parents=True, exist_ok=True)
    for s in big:
        extra = quizzes[s["id"]]
        words = " ".join(re.sub(r"[*#|]", " ", s["quick"] + " " + s["deep"]).split())
        index.append({"title": curl(s["title"]), "about": curl(s["about"].rstrip(".")), "key": sort_key(s["title"]), "id": s["id"],
                      "kind": kind(s["about"], ""), "search": curl(words).lower()})
        page = {k: curl(s[k]) for k in ("title", "about", "quick", "deep")} | {"id": s["id"]} | extra
        (OUT / "shows" / f"{s['id']}.json").write_text(dump(page), encoding="utf-8")
    index.sort(key=lambda e: e["key"])
    unique(index)
    (OUT / "index.json").write_text(dump({"kinds": KINDS, "shows": index}), encoding="utf-8")
    return {"shows": len(index), "in_depth": len(big), "films": build_films()}
