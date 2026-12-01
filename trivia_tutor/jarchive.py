"""Fetch and parse Jeopardy! games from J-Archive (https://j-archive.com).

J-Archive is a fan-run site. Be polite: this module makes a handful of requests per
run, sends an honest User-Agent, and caches pages on disk so re-runs don't refetch.
"""

from __future__ import annotations

import hashlib
import re
import time
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path

import requests
from bs4 import BeautifulSoup

BASE = "https://j-archive.com"
USER_AGENT = "TriviaTutor/0.1 (personal study podcast; one request at a time)"
CACHE_DIR = Path(__file__).resolve().parent.parent / ".cache" / "jarchive"

ROUNDS = [
    ("J", "Jeopardy!", "jeopardy_round"),
    ("DJ", "Double Jeopardy!", "double_jeopardy_round"),
]


@dataclass
class Clue:
    value: str  # "$400", "DD: $2,000", or "" for Final
    clue: str
    answer: str
    daily_double: bool = False


@dataclass
class Category:
    round: str  # "Jeopardy!", "Double Jeopardy!", "Final Jeopardy!", "Tiebreaker"
    name: str
    comments: str = ""
    clues: list[Clue] = field(default_factory=list)


@dataclass
class Game:
    game_id: int
    title: str  # e.g. "Show #9420 - Friday, November 28, 2025"
    air_date: str  # ISO date, "" if unknown
    url: str
    categories: list[Category]

    @property
    def show_number(self) -> str:
        m = re.search(r"#(\d+)", self.title)
        return m.group(1) if m else str(self.game_id)

    def clue_count(self) -> int:
        return sum(len(c.clues) for c in self.categories)

    def to_prompt_text(self) -> str:
        """Render the game as plain text for the script-writing prompt."""
        lines = [self.title, ""]
        current_round = None
        for cat in self.categories:
            if cat.round != current_round:
                current_round = cat.round
                lines += [f"=== {current_round} ===", ""]
            header = f"CATEGORY: {cat.name}"
            if cat.comments:
                header += f"  (host note: {cat.comments})"
            lines.append(header)
            for c in cat.clues:
                label = " ".join(p for p in (c.value, "[DAILY DOUBLE]" if c.daily_double else "") if p)
                lines.append(f"  - ({label}) Clue: {c.clue}" if label else f"  - Clue: {c.clue}")
                lines.append(f"    Correct response: {c.answer}")
            lines.append("")
        return "\n".join(lines)


# ---------------------------------------------------------------- fetching


def _get(url: str, use_cache: bool = True, max_age_s: float | None = None) -> str:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    key = CACHE_DIR / (hashlib.sha1(url.encode()).hexdigest() + ".html")
    if use_cache and key.exists():
        if max_age_s is None or time.time() - key.stat().st_mtime < max_age_s:
            return key.read_text(encoding="utf-8")
    resp = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=30)
    resp.raise_for_status()
    resp.encoding = resp.encoding or "utf-8"
    key.write_text(resp.text, encoding="utf-8")
    return resp.text


def fetch_game(game_id: int) -> Game:
    url = f"{BASE}/showgame.php?game_id={game_id}"
    return parse_game(_get(url), game_id=game_id, url=url)


def list_season_games(season: str, max_age_s: float | None = 3 * 3600) -> list[tuple[int, str, str]]:
    """Return [(game_id, iso_air_date, show_number)] for a season, newest first."""
    html = _get(f"{BASE}/showseason.php?season={season}", max_age_s=max_age_s)
    return parse_season(html)


def list_seasons() -> list[str]:
    """Numbered regular seasons, newest first (skips specials like 'goattournament')."""
    html = _get(f"{BASE}/listseasons.php", max_age_s=24 * 3600)
    soup = BeautifulSoup(html, "html.parser")
    seasons = []
    for a in soup.select('a[href*="showseason.php?season="]'):
        season = a["href"].split("season=")[-1]
        if season.isdigit() and season not in seasons:
            seasons.append(season)
    if not seasons:
        raise RuntimeError("Could not find any seasons on J-Archive's season list.")
    return sorted(seasons, key=int, reverse=True)


def latest_season() -> str:
    return list_seasons()[0]


def season_for_date(d: date) -> int:
    """Jeopardy! seasons start in September; season 1 premiered September 1984."""
    return d.year - 1983 if d.month >= 9 else d.year - 1984


def find_game(on_date: date | None = None) -> int:
    """Game id for a given air date, or the most recent archived game when no date is given."""
    from . import archive  # local index first: instant, and no extra requests to J-Archive

    if on_date is not None:
        hit = archive.game_for_date(on_date.isoformat())
        if hit:
            return hit
        guess = season_for_date(on_date)
        candidates = []
        for season in (guess, guess + 1, guess - 1):
            if season >= 1:
                try:
                    candidates += list_season_games(str(season))
                except requests.HTTPError:
                    pass
        for gid, aired, _ in candidates:
            if aired == on_date.isoformat():
                return gid
        raise LookupError(
            f"No J-Archive game found for {on_date.isoformat()}. Jeopardy! airs weekdays; "
            "and fans usually archive games within a day or two of airing."
        )

    seasons = list_seasons()
    candidates = list_season_games(seasons[0])
    if not candidates and len(seasons) > 1:
        candidates = list_season_games(seasons[1])
    if not candidates:
        raise RuntimeError("J-Archive returned no games for the current season.")
    return max(candidates, key=lambda g: g[1])[0]


# ---------------------------------------------------------------- parsing


def parse_season(html: str) -> list[tuple[int, str, str]]:
    """[(game_id, iso_air_date, show_number)] newest first."""
    soup = BeautifulSoup(html, "html.parser")
    games: list[tuple[int, str, str]] = []
    seen = set()
    for a in soup.select('a[href*="showgame.php?game_id="]'):
        m_id = re.search(r"game_id=(\d+)", a["href"])
        label = a.get_text(" ", strip=True)
        m_date = re.search(r"(\d{4}-\d{2}-\d{2})", label)
        if m_id and m_date and int(m_id.group(1)) not in seen:
            seen.add(int(m_id.group(1)))
            m_show = re.search(r"#(\d+)", label)
            games.append((int(m_id.group(1)), m_date.group(1), m_show.group(1) if m_show else ""))
    games.sort(key=lambda g: g[1], reverse=True)
    return games


def _text(el) -> str:
    if el is None:
        return ""
    return re.sub(r"\s+", " ", el.get_text(" ", strip=True)).strip()


def _response_for(soup: BeautifulSoup, clue_id: str) -> str:
    """Correct response for a clue.

    Current J-Archive markup has a hidden <td id="clue_J_1_1_r"> holding <em class="correct_response">.
    Older markup stuffed that HTML into an onmouseover attribute instead; support both.
    """
    resp_td = soup.find(id=f"{clue_id}_r")
    if resp_td is not None:
        em = resp_td.find(class_="correct_response")
        if em is not None:
            return _text(em)
    for div in soup.find_all(attrs={"onmouseover": True}):
        attr = div["onmouseover"]
        if f"'{clue_id}'" in attr or f'"{clue_id}"' in attr:
            frag = BeautifulSoup(attr, "html.parser")
            em = frag.find(class_="correct_response")
            if em is not None:
                return _text(em)
    return ""


def _value_for(clue_td) -> tuple[str, bool]:
    dd = clue_td.find(class_="clue_value_daily_double")
    if dd is not None:
        return _text(dd), True
    v = clue_td.find(class_="clue_value")
    return (_text(v), False) if v is not None else ("", False)


def parse_game(html: str, game_id: int = 0, url: str = "") -> Game:
    soup = BeautifulSoup(html, "html.parser")
    title = _text(soup.select_one("#game_title")) or f"J-Archive game {game_id}"
    air_date = ""
    m = re.search(r"([A-Z][a-z]+day), ([A-Z][a-z]+ \d{1,2}, \d{4})", title)
    if m:
        air_date = datetime.strptime(m.group(2), "%B %d, %Y").date().isoformat()

    categories: list[Category] = []
    for prefix, round_name, div_id in ROUNDS:
        rnd = soup.find(id=div_id)
        if rnd is None:
            continue
        cat_tds = rnd.find_all("td", class_="category")
        cats = [
            Category(
                round=round_name,
                name=_text(td.find(class_="category_name")),
                comments=_text(td.find(class_="category_comments")),
            )
            for td in cat_tds
        ]
        for clue_td in rnd.find_all("td", class_="clue"):
            text_td = clue_td.find(id=re.compile(rf"^clue_{prefix}_\d+_\d+$"))
            if text_td is None:
                continue  # clue never revealed on air
            _, _, col, _row = text_td["id"].split("_")
            col_i = int(col) - 1
            if not 0 <= col_i < len(cats):
                continue
            value, dd = _value_for(clue_td)
            cats[col_i].clues.append(
                Clue(value=value, clue=_text(text_td), answer=_response_for(soup, text_td["id"]), daily_double=dd)
            )
        categories += [c for c in cats if c.clues]

    for div_id, round_name, clue_id in (
        ("final_jeopardy_round", "Final Jeopardy!", "clue_FJ"),
        ("final_jeopardy_round", "Tiebreaker", "clue_TB"),
    ):
        rnd = soup.find(id=div_id)
        if rnd is None:
            continue
        text_td = rnd.find(id=clue_id)
        if text_td is None:
            continue
        names = rnd.find_all(class_="category_name")
        idx = 0 if clue_id == "clue_FJ" else min(1, len(names) - 1)
        name = _text(names[idx]) if names else round_name
        categories.append(
            Category(
                round=round_name,
                name=name,
                clues=[Clue(value="", clue=_text(text_td), answer=_response_for(soup, clue_id))],
            )
        )

    return Game(game_id=game_id, title=title, air_date=air_date, url=url, categories=categories)
