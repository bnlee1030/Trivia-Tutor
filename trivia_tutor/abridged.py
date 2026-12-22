"""Build the Abridged shelf: overviews of TV shows, for answering trivia about things you'll never watch.

Everything is written by hand in abridged/tv/ (see abridged/README.md for the formats). Big shows have a file each and
a ten-clue quiz in quizzes.json. The rest are short entries in medium.md and brief/*.md. This turns them into
docs/data/abridged/ for the app. Free: no API calls.
"""

from __future__ import annotations

import json
import re

from . import archive

SRC = archive.ROOT / "abridged" / "tv"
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


def build() -> dict:
    big, short = load()
    quizzes = json.loads((SRC / "quizzes.json").read_text(encoding="utf-8"))
    index = [{
        "title": curl(e["title"]), "about": curl(e["about"]), "kind": kind(e["about"], e["file"]), "key": sort_key(e["title"]),
        "text": [curl(p) for p in e["text"]],
        "cast": [[curl(c[0]), curl(", ".join(c[1:]))] for c in e["cast"]],
        "clues": [[curl(x) for x in c] for c in e["clues"]],
    } for e in short]
    dump = lambda x: json.dumps(x, ensure_ascii=False, separators=(",", ":")) + "\n"
    (OUT / "shows").mkdir(parents=True, exist_ok=True)
    for s in big:
        extra = quizzes[s["id"]]
        words = " ".join(re.sub(r"[*#|]", " ", s["quick"] + " " + s["deep"]).split())
        index.append({"title": curl(s["title"]), "about": curl(s["about"].rstrip(".")), "key": sort_key(s["title"]), "id": s["id"],
                      "kind": kind(s["about"], ""), "search": curl(words).lower()})
        page = {k: curl(s[k]) for k in ("title", "about", "quick", "deep")} | {"id": s["id"]} | extra
        (OUT / "shows" / f"{s['id']}.json").write_text(dump(page), encoding="utf-8")
    index.sort(key=lambda e: e["key"])
    keys = [e["key"] for e in index]
    if twice := {k for k in keys if keys.count(k) > 1}:
        raise ValueError(f"Written up twice: {', '.join(sorted(twice))}")
    (OUT / "index.json").write_text(dump({"kinds": KINDS, "shows": index}), encoding="utf-8")
    return {"shows": len(index), "in_depth": len(big)}
