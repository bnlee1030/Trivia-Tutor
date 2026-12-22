"""One-time import of Jeopardy! history from a downloaded dataset.

Fan-made dumps of J-Archive come in a few shapes. This reads any of them:

- CSV / TSV with a header row (e.g. "Show Number, Air Date, Round, Category, Value, Question, Answer",
  or "round, clue_value, daily_double_value, category, comments, answer, question, air_date, notes")
- JSON: a list of objects, or one object per line
- any of the above inside .gz or .zip files

Datasets disagree about which column is the "question": in Jeopardy! terms the clue is the answer
and the response is the question. When a file has both `question` and `answer` columns, whichever
is longer on average is treated as the clue.

Imported games have no J-Archive game id. They get a stand-in id of -YYYYMMDD (their air date),
and the app asks for podcasts of them by date.
"""

from __future__ import annotations

import csv
import gzip
import html
import io
import json
import re
import zipfile
from collections import defaultdict
from datetime import date, datetime
from pathlib import Path
from typing import Iterable, Iterator

from . import archive, jarchive

csv.field_size_limit(10_000_000)

ALIASES = {
    "date": ["air_date", "airdate", "date", "aired"],
    "category": ["category", "category_name"],
    "round": ["round", "round_name"],
    "value": ["value", "clue_value", "dollar_value"],
    "dd_value": ["daily_double_value", "dd_value"],
    "dd": ["daily_double", "is_daily_double", "dd"],
    "show": ["show_number", "show", "show_no", "episode", "episode_number"],
    "game_id": ["game_id", "gameid", "jarchive_id"],
    "clue": ["clue", "clue_text", "clue_question"],
    "response": ["response", "correct_response", "correct_answer"],
}


def _key(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", str(name).strip().lower()).strip("_")


# ------------------------------------------------------------------ reading files


def _records_from_bytes(name: str, data: bytes) -> Iterator[dict]:
    lower = name.lower()
    if lower.endswith(".gz"):
        yield from _records_from_bytes(name[:-3], gzip.decompress(data))
        return
    if lower.endswith(".zip"):
        with zipfile.ZipFile(io.BytesIO(data)) as zf:
            for member in sorted(zf.namelist()):
                if not member.endswith("/") and not Path(member).name.startswith("."):
                    yield from _records_from_bytes(member, zf.read(member))
        return
    text = data.decode("utf-8-sig", errors="replace")
    if lower.endswith((".json", ".jsonl", ".ndjson")):
        stripped = text.lstrip()
        if stripped.startswith("["):
            yield from json.loads(stripped)
        else:
            for line in text.splitlines():
                if line.strip():
                    yield json.loads(line)
        return
    if lower.endswith((".csv", ".tsv", ".txt")):
        sample = text[:20000]
        delim = "\t" if lower.endswith(".tsv") or sample.count("\t") > sample.count(",") else ","
        # Tab-separated dumps don't quote fields, and clues often start with a quote mark: read quotes literally.
        quoting = csv.QUOTE_NONE if delim == "\t" else csv.QUOTE_MINIMAL
        yield from csv.DictReader(io.StringIO(text), delimiter=delim, quoting=quoting)
        return
    print(f"  skipping {name}: unknown file type")


def read_records(paths: Iterable[Path]) -> Iterator[dict]:
    for p in paths:
        p = Path(p)
        files = sorted(x for x in p.rglob("*") if x.is_file()) if p.is_dir() else [p]
        for f in files:
            print(f"  reading {f}")
            yield from _records_from_bytes(f.name, f.read_bytes())


# ------------------------------------------------------------------ normalizing


def _clean(s) -> str:
    s = html.unescape(str(s or ""))
    s = re.sub(r"<[^>]+>", " ", s)  # links around media clues, <i>, <br>
    s = s.replace("\\'", "'").replace('\\"', '"')
    s = re.sub(r"\s+", " ", s).strip()
    if len(s) >= 2 and s[0] == s[-1] == "'":  # one well-known dump wraps every clue in single quotes
        s = s[1:-1].strip()
    return s


def _date(s) -> str:
    s = str(s or "").strip()
    for fmt in ("%Y-%m-%d", "%m/%d/%Y", "%m/%d/%y", "%Y/%m/%d", "%B %d, %Y", "%A, %B %d, %Y"):
        try:
            return datetime.strptime(s[:30].split("T")[0].strip(), fmt).date().isoformat()
        except ValueError:
            continue
    m = re.search(r"\d{4}-\d{2}-\d{2}", s)
    return m.group(0) if m else ""


def _round(s) -> str:
    s = _key(s)
    if s in {"1", "j", "jeopardy", "single_jeopardy", "jeopardy_round"}:
        return "J"
    if s in {"2", "dj", "double_jeopardy", "double_jeopardy_round"}:
        return "DJ"
    if s in {"3", "fj", "final_jeopardy", "final_jeopardy_round"}:
        return "FJ"
    if "tie" in s:
        return "TB"
    if "final" in s:
        return "FJ"
    if "double" in s:
        return "DJ"
    return "J"


def _money(s) -> str:
    digits = re.sub(r"[^\d]", "", str(s or ""))
    return str(int(digits)) if digits else ""


class Mapper:
    """Works out which source field means what, from the first records it sees."""

    def __init__(self, sample: list[dict]):
        keys = {_key(k): k for rec in sample for k in rec}
        self.field = {}
        for target, names in ALIASES.items():
            for n in names:
                if n in keys:
                    self.field[target] = keys[n]
                    break
        if "clue" not in self.field or "response" not in self.field:
            q, a = keys.get("question"), keys.get("answer")
            if q and a:
                avg = lambda f: sum(len(str(r.get(f) or "")) for r in sample) / max(len(sample), 1)  # noqa: E731
                clue, resp = (q, a) if avg(q) >= avg(a) else (a, q)
                self.field.setdefault("clue", clue)
                self.field.setdefault("response", resp)
        missing = [f for f in ("date", "category", "clue", "response") if f not in self.field]
        if missing:
            raise ValueError(f"Can't find column(s) {missing} in the dataset. Columns seen: {sorted(keys)}")
        print("  column mapping: " + ", ".join(f"{k}<-{v}" for k, v in self.field.items()))

    def get(self, rec: dict, name: str):
        f = self.field.get(name)
        return rec.get(f) if f else None


# ------------------------------------------------------------------ import


def import_records(records: Iterable[dict]) -> dict:
    """Add clues to the archive. Dates already in the archive are left alone (safe to re-run)."""
    it = iter(records)
    sample = []
    for rec in it:
        sample.append(rec)
        if len(sample) >= 500:
            break
    if not sample:
        return {"games": 0, "clues": 0}
    m = Mapper(sample)

    games: dict[str, list[tuple[str, list[str]]]] = defaultdict(list)  # date -> [(round, row)]
    shows: dict[str, str] = {}
    ids: dict[str, int] = {}
    bad = 0
    for rec in [*sample, *it]:
        aired = _date(m.get(rec, "date"))
        clue, resp = _clean(m.get(rec, "clue")), _clean(m.get(rec, "response"))
        if not aired or not clue or not resp or clue in {"=", "[audio clue]"}:
            bad += 1
            continue
        dd_val = _money(m.get(rec, "dd_value"))
        dd_flag = str(m.get(rec, "dd") or "").strip().lower() in {"1", "true", "yes", "y"}
        rnd = _round(m.get(rec, "round"))
        board = _money(m.get(rec, "value"))  # the board position; a Daily Double's wager is not a difficulty
        value = "" if rnd in {"FJ", "TB"} else (board if board and board != "0" else (dd_val if dd_val != "0" else ""))
        show = re.sub(r"[^\d]", "", str(m.get(rec, "show") or ""))
        gid_raw = re.sub(r"[^\d]", "", str(m.get(rec, "game_id") or ""))
        if show:
            shows.setdefault(aired, show)
        if gid_raw:
            ids.setdefault(aired, int(gid_raw))
        row = [aired, rnd, archive._clean(_clean(m.get(rec, "category"))) or "UNKNOWN", value,
               "1" if (dd_flag or (dd_val and dd_val != "0")) else "0", archive._clean(clue), archive._clean(resp)]
        games[aired].append((rnd, row))

    index = archive.load_index()
    have_dates = {g[1] for gs in index["seasons"].values() for g in gs}
    order = {"J": 0, "DJ": 1, "FJ": 2, "TB": 3}
    per_season: dict[int, list[str]] = defaultdict(list)
    added_games = added_clues = 0
    for aired in sorted(games):
        if aired in have_dates:
            continue
        gid = ids.get(aired) or -int(aired.replace("-", ""))
        season = jarchive.season_for_date(date.fromisoformat(aired))
        rows = sorted(games[aired], key=lambda x: order[x[0]])  # stable: keeps the dataset's order in a round
        per_season[season] += ["\t".join([str(gid), *r]) for _, r in rows]
        index["seasons"].setdefault(str(season), []).append([gid, aired, shows.get(aired, "")])
        added_games += 1
        added_clues += len(rows)

    for season, rows in per_season.items():
        archive.merge_rows(season, rows)
    archive.save_index(index)
    archive.write_manifest()
    return {"games": added_games, "clues": added_clues, "skipped_rows": bad,
            "dates": f"{min(games)} to {max(games)}" if games else ""}
