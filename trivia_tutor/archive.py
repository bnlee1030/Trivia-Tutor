"""A local copy of every J-Archive clue, kept as one TSV file per season under docs/data/archive/.

The files are plain text so the phone app can download and search them, and so git stores
each day's update as a small diff. Columns (tab-separated, no header):

    game_id  air_date  round  category  value  daily_double  clue  answer

round is J, DJ, FJ or TB (tiebreaker). value is dollars as an integer ("" for Final).
"""

from __future__ import annotations

import hashlib
import json
import re
import time
import unicodedata
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path
from typing import Iterator

from . import jarchive
from .config import ROOT

DATA_DIR = ROOT / "docs" / "data"
ARCHIVE_DIR = DATA_DIR / "archive"
GAMES_JSON = DATA_DIR / "games.json"

ROUND_CODES = {"Jeopardy!": "J", "Double Jeopardy!": "DJ", "Final Jeopardy!": "FJ", "Tiebreaker": "TB"}
REQUEST_DELAY_S = 1.5  # be gentle with a volunteer-run site


@dataclass
class Row:
    game_id: int
    air_date: str
    round: str
    category: str
    value: str
    dd: bool
    clue: str
    answer: str

    @property
    def season(self) -> int:
        return jarchive.season_for_date(date.fromisoformat(self.air_date))


def _clean(s: str) -> str:
    return re.sub(r"[\t\r\n]+", " ", s).strip()


def _season_file(season: int | str) -> Path:
    return ARCHIVE_DIR / f"s{int(season):02d}.tsv"


def game_rows(game: jarchive.Game) -> list[str]:
    rows = []
    for cat in game.categories:
        for c in cat.clues:
            value = re.sub(r"[^\d]", "", c.value)
            rows.append("\t".join([
                str(game.game_id), game.air_date, ROUND_CODES.get(cat.round, "J"), _clean(cat.name),
                value, "1" if c.daily_double else "0", _clean(c.clue), _clean(c.answer),
            ]))
    return rows


# ------------------------------------------------------------------ index of games


def load_index() -> dict:
    if GAMES_JSON.exists():
        return json.loads(GAMES_JSON.read_text())
    return {"seasons": {}, "complete": [], "skipped": {}}


def save_index(index: dict) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    for games in index["seasons"].values():
        games.sort(key=lambda g: g[1], reverse=True)
    index["seasons"] = dict(sorted(index["seasons"].items(), key=lambda kv: int(kv[0]), reverse=True))
    GAMES_JSON.write_text(json.dumps(index, separators=(",", ":")) + "\n")


def game_for_date(iso: str) -> int | None:
    for games in load_index()["seasons"].values():
        for gid, aired, *_ in games:
            if aired == iso:
                return gid
    return None


def write_manifest() -> None:
    """docs/data/archive/manifest.json: file list + content hashes, so the app knows what to (re)download."""
    files = []
    for p in sorted(ARCHIVE_DIR.glob("s*.tsv")):
        data = p.read_bytes()
        files.append({"file": p.name, "bytes": len(data), "rows": data.count(b"\n"),
                      "hash": hashlib.sha1(data).hexdigest()[:12]})
    (ARCHIVE_DIR / "manifest.json").write_text(json.dumps({"files": files}, indent=1) + "\n")


# ------------------------------------------------------------------ sync


def merge_rows(season: int | str, new_rows: list[str]) -> None:
    """Merge clue rows into a season file: newest game first, clue order kept within each game."""
    path = _season_file(season)
    existing = path.read_text().splitlines() if path.exists() else []
    by_game: dict[tuple[str, str], list[str]] = {}
    for line in existing + new_rows:
        gid, aired, _ = line.split("\t", 2)
        by_game.setdefault((aired, gid), []).append(line)
    ordered = sorted(by_game.items(), key=lambda kv: kv[0], reverse=True)
    ARCHIVE_DIR.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(l + "\n" for _, lines in ordered for l in lines))


def sync(max_games: int = 300, time_budget_s: float = 40 * 60, seasons_back: int | None = 2) -> int:
    """Download games that aren't in the archive yet. Returns how many were added.

    By default only the current and previous season are checked: that's all a daily run needs once
    the history has been imported. seasons_back=None walks every season (a full backfill).
    A game counts as present if its game id *or* its air date is already archived, so games that
    came from an imported dataset (which has no J-Archive ids) aren't downloaded again.
    """
    ARCHIVE_DIR.mkdir(parents=True, exist_ok=True)
    index = load_index()
    have = {g[0] for games in index["seasons"].values() for g in games}
    have_dates = {g[1] for games in index["seasons"].values() for g in games}
    skipped = index.setdefault("skipped", {})
    complete = set(index.setdefault("complete", []))
    started = time.monotonic()
    added = 0
    out_of_budget = lambda: added >= max_games or time.monotonic() - started > time_budget_s  # noqa: E731

    seasons = jarchive.list_seasons()
    latest = seasons[0]
    for season in seasons[:seasons_back] if seasons_back else seasons:
        if season in complete:
            continue
        listing = jarchive.list_season_games(season, max_age_s=3 * 3600 if season == latest else None)
        time.sleep(REQUEST_DELAY_S)
        missing = lambda: [g for g in listing  # noqa: E731
                           if g[0] not in have and g[1] not in have_dates and str(g[0]) not in skipped]
        recent_cutoff = (date.today() - timedelta(days=45)).isoformat()

        new_rows: list[str] = []
        for gid, aired, show in missing():
            if out_of_budget():
                break
            try:
                game = jarchive.fetch_game(gid)
            except Exception as e:  # one bad page shouldn't stop the run
                print(f"  game {gid}: {e}")
                time.sleep(REQUEST_DELAY_S)
                continue
            time.sleep(REQUEST_DELAY_S)
            game.air_date = game.air_date or aired
            if game.clue_count() < 30 and aired >= recent_cutoff:
                print(f"  game {gid} ({aired}) only has {game.clue_count()} clues so far; will retry later")
                continue
            if game.clue_count() == 0:
                skipped[str(gid)] = aired
                continue
            new_rows += game_rows(game)
            index["seasons"].setdefault(season, []).append([gid, game.air_date, show or game.show_number])
            have.add(gid)
            have_dates.add(game.air_date)
            added += 1

        if new_rows:
            merge_rows(season, new_rows)
            print(f"  season {season}: +{len({r.split(chr(9))[0] for r in new_rows})} games")
        if season != latest and listing and not missing():
            complete.add(season)
        index["complete"] = sorted(complete, key=int, reverse=True)
        save_index(index)
        if out_of_budget():
            break

    write_manifest()
    return added


# ------------------------------------------------------------------ reading


def iter_rows() -> Iterator[Row]:
    for p in sorted(ARCHIVE_DIR.glob("s*.tsv")):
        with p.open(encoding="utf-8") as f:
            for line in f:
                parts = line.rstrip("\n").split("\t")
                if len(parts) != 8:
                    continue
                gid, aired, rnd, cat, value, dd, clue, answer = parts
                yield Row(int(gid), aired, rnd, cat, value, dd == "1", clue, answer)


_SMALL = set("a an as at by in is it of on or to".split())


def _plain(text: str) -> str:
    text = text.lower()
    return text if text.isascii() else re.sub(r"[\u0300-\u036f]", "", unicodedata.normalize("NFD", text)).replace("‘", "'").replace("’", "'")


def search_words(query: str) -> list[str]:
    """The words to look for, as in docs/js/archive.js: little ones like "of" don't count, unless that's all there is."""
    words = re.findall(r"[a-z0-9']+", _plain(query))
    return [w for w in words if len(w) > 2 or (len(w) == 2 and w not in _SMALL)] or words


def search(query: str, limit: int = 40) -> list[Row]:
    """Clues whose text, answer or category mention every word of the query (newest first)."""
    words = search_words(query)
    if not words:
        return []
    pats = [re.compile(rf"\b{re.escape(w)}" + (r"\b" if len(w) < 3 else "")) for w in words]
    hits = [r for r in iter_rows() if all(p.search(t) for t in [_plain(f"{r.clue} {r.answer} {r.category}")] for p in pats)]
    hits.sort(key=lambda r: r.air_date, reverse=True)
    return hits[:limit]
