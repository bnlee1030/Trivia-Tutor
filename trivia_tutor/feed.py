"""Episode bookkeeping, the podcast RSS feed, and the GitHub Pages site."""

from __future__ import annotations

import html
import json
import os
import shutil
import subprocess
from dataclasses import asdict, dataclass, field, fields
from datetime import datetime, timezone
from email.utils import format_datetime
from pathlib import Path
from xml.sax.saxutils import escape

from .config import Settings
from .jarchive import Game


@dataclass
class Episode:
    id: str  # stable slug, also the GUID
    kind: str  # "jeopardy" | "topic" | "drill"
    title: str
    description: str
    published: str  # ISO 8601 UTC
    audio_url: str
    audio_bytes: int
    duration_s: int
    page: str = ""  # relative path of the show-notes page, e.g. "episodes/jeopardy-9420.html"
    game_id: int = 0  # J-Archive game, for Jeopardy! episodes
    air_date: str = ""  # air date of that game
    topic: str = ""  # what was asked for, for topic episodes
    format: str = ""  # jeopardy | study-hall | topic | weekly-review
    topic_id: str = ""  # study-guide topic, for Study Hall / topic episodes (curation avoids repeats)
    transcript: str = ""  # relative path of the WebVTT captions
    chapters: str = ""  # relative path of the Podcasting 2.0 chapters JSON
    segments: list = field(default_factory=list)
    cost: dict = field(default_factory=dict)  # estimate: {"total_usd": ..., "parts": {...}}
    review: dict = field(default_factory=dict)  # {"average": 4.3, "scores": {...}}
    fact_check: dict = field(default_factory=dict)  # {"fixes": 2, "summary": "..."}
    mailbag_ids: list = field(default_factory=list)  # listener questions answered in this episode
    why: str = ""  # why the curator picked this episode's topic


def load_episodes(s: Settings) -> list[Episode]:
    if not s.episodes_json.exists():
        return []
    known = {f.name for f in fields(Episode)}
    return [Episode(**{k: v for k, v in e.items() if k in known}) for e in json.loads(s.episodes_json.read_text())]


def save_episodes(s: Settings, episodes: list[Episode]) -> None:
    s.docs_dir.mkdir(parents=True, exist_ok=True)
    episodes = sorted(episodes, key=lambda e: e.published, reverse=True)
    s.episodes_json.write_text(json.dumps([asdict(e) for e in episodes], indent=2) + "\n")


def has_episode(s: Settings, episode_id: str) -> bool:
    return any(e.id == episode_id for e in load_episodes(s))


def add_episode(s: Settings, ep: Episode) -> None:
    episodes = [e for e in load_episodes(s) if e.id != ep.id] + [ep]
    save_episodes(s, episodes)
    write_feed(s)


# ------------------------------------------------------------------ hosting audio


def publish_audio(s: Settings, mp3: Path, episode_id: str, title: str) -> str:
    """Put the MP3 somewhere public and return its URL.

    AUDIO_STORAGE=github-release (default): one GitHub Release per episode (needs the `gh` CLI and a token,
        which GitHub Actions provides). Keeps large files out of git history.
    AUDIO_STORAGE=pages: copy into docs/audio/ and serve it from GitHub Pages (simple, but the repo grows
        by ~15-25 MB per episode and Pages sites are capped at 1 GB).
    """
    storage = os.environ.get("AUDIO_STORAGE", "github-release")
    if storage == "pages":
        dest = s.docs_dir / "audio" / mp3.name
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(mp3, dest)
        return f"{_site(s)}/audio/{mp3.name}"
    if storage == "github-release":
        repo = os.environ.get("GITHUB_REPOSITORY")
        if not repo:
            raise RuntimeError("Set GITHUB_REPOSITORY=owner/name (set automatically in GitHub Actions).")
        tag = f"ep-{episode_id}"
        subprocess.run(
            ["gh", "release", "create", tag, str(mp3), "--repo", repo, "--title", title,
             "--notes", "Audio for a Trivia Tutor episode.", "--latest=false"],
            check=True,
        )
        return f"https://github.com/{repo}/releases/download/{tag}/{mp3.name}"
    raise ValueError(f"Unknown AUDIO_STORAGE {storage!r}")


# ------------------------------------------------------------------ RSS


def _site(s: Settings) -> str:
    if s.site_url:
        return s.site_url
    repo = os.environ.get("GITHUB_REPOSITORY", "")
    if "/" in repo:
        owner, name = repo.split("/", 1)
        return f"https://{owner.lower()}.github.io/{name}"
    return "https://example.com"


def _rfc2822(iso: str) -> str:
    return format_datetime(datetime.fromisoformat(iso).astimezone(timezone.utc))


def _hms(seconds: int) -> str:
    h, rem = divmod(seconds, 3600)
    m, sec = divmod(rem, 60)
    return f"{h:d}:{m:02d}:{sec:02d}"


def write_feed(s: Settings) -> Path:
    site = _site(s)
    episodes = load_episodes(s)
    owner_email = os.environ.get("PODCAST_EMAIL", "")
    items = []
    for e in episodes:
        link = f"{site}/{e.page}" if e.page else site
        notes = e.description + (f"\n\nFull cheat sheet: {link}" if e.page else "")
        extra = ""
        if e.transcript:
            extra += f'\n      <podcast:transcript url="{escape(site)}/{escape(e.transcript)}" type="text/vtt" language="en"/>'
        if e.chapters:
            extra += f'\n      <podcast:chapters url="{escape(site)}/{escape(e.chapters)}" type="application/json+chapters"/>'
        items.append(f"""    <item>
      <title>{escape(e.title)}</title>
      <description>{escape(notes)}</description>
      <itunes:summary>{escape(notes)}</itunes:summary>
      <link>{escape(link)}</link>
      <guid isPermaLink="false">{escape(e.id)}</guid>
      <pubDate>{_rfc2822(e.published)}</pubDate>
      <enclosure url="{escape(e.audio_url)}" length="{e.audio_bytes}" type="audio/mpeg"/>
      <itunes:duration>{_hms(e.duration_s)}</itunes:duration>
      <itunes:episodeType>full</itunes:episodeType>{extra}
      <itunes:explicit>false</itunes:explicit>
    </item>""")

    owner = (
        f"""    <itunes:owner>
      <itunes:name>{escape(s.podcast_author)}</itunes:name>
      <itunes:email>{escape(owner_email)}</itunes:email>
    </itunes:owner>
"""
        if owner_email
        else ""
    )
    xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:itunes="http://www.itunes.com/dtds/podcast-1.0.dtd" xmlns:atom="http://www.w3.org/2005/Atom" xmlns:podcast="https://podcastindex.org/namespace/1.0">
  <channel>
    <title>{escape(s.podcast_title)}</title>
    <link>{escape(site)}</link>
    <atom:link href="{escape(site)}/feed.xml" rel="self" type="application/rss+xml"/>
    <language>en-us</language>
    <description>{escape(s.podcast_description)}</description>
    <itunes:summary>{escape(s.podcast_description)}</itunes:summary>
    <itunes:author>{escape(s.podcast_author)}</itunes:author>
{owner}    <itunes:image href="{escape(site)}/cover.png"/>
    <image><url>{escape(site)}/cover.png</url><title>{escape(s.podcast_title)}</title><link>{escape(site)}</link></image>
    <itunes:category text="Education"><itunes:category text="Self-Improvement"/></itunes:category>
    <itunes:category text="Leisure"><itunes:category text="Games"/></itunes:category>
    <itunes:explicit>false</itunes:explicit>
    <itunes:type>episodic</itunes:type>
    <lastBuildDate>{format_datetime(datetime.now(timezone.utc))}</lastBuildDate>
{chr(10).join(items)}
  </channel>
</rss>
"""
    s.feed_path.parent.mkdir(parents=True, exist_ok=True)
    s.feed_path.write_text(xml)
    return s.feed_path


# ------------------------------------------------------------------ web pages

_CSS = """
:root{--bg:#f7f5f0;--fg:#1d1d1f;--muted:#6b6b70;--card:#fff;--line:#e4e1d8;--accent:#0b3d91;--gold:#c9952b}
@media (prefers-color-scheme:dark){:root{--bg:#121318;--fg:#ececf0;--muted:#9a9aa5;--card:#1b1d24;--line:#2c2f3a;--accent:#8fb3ff;--gold:#e2b552}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);font:16px/1.55 system-ui,-apple-system,Segoe UI,sans-serif}
main{max-width:820px;margin:0 auto;padding:32px 16px 64px}h1{font-size:28px;margin:0 0 4px}h2{font-size:18px;margin:32px 0 8px;color:var(--accent)}
a{color:var(--accent)}.muted{color:var(--muted)}.card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:16px;margin:12px 0}
table{width:100%;border-collapse:collapse;font-size:15px}td{border-top:1px solid var(--line);padding:8px 6px;vertical-align:top}
td.v{white-space:nowrap;color:var(--muted);width:1%}td.a{font-weight:600;width:30%}.dd{color:var(--gold);font-size:12px;font-weight:700}
code{background:var(--card);border:1px solid var(--line);border-radius:6px;padding:2px 6px;word-break:break-all}
"""


def _page(title: str, body: str) -> str:
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>{html.escape(title)}</title>
<style>{_CSS}</style></head><body><main>{body}</main></body></html>
"""


def write_cheat_sheet(s: Settings, game: Game, episode_id: str) -> str:
    rel = f"episodes/{episode_id}.html"
    parts = [f"<p><a href='../index.html'>&larr; {html.escape(s.podcast_title)}</a></p>",
             f"<h1>{html.escape(game.title)}</h1>",
             f"<p class='muted'>Every clue and correct response, from <a href='{html.escape(game.url)}'>J-Archive</a>.</p>"]
    current = None
    for cat in game.categories:
        if cat.round != current:
            current = cat.round
            parts.append(f"<h2>{html.escape(current)}</h2>")
        rows = "".join(
            f"<tr><td class='v'>{html.escape(c.value)}{' <span class=dd>DD</span>' if c.daily_double else ''}</td>"
            f"<td>{html.escape(c.clue)}</td><td class='a'>{html.escape(c.answer)}</td></tr>"
            for c in cat.clues
        )
        note = f"<div class='muted'>{html.escape(cat.comments)}</div>" if cat.comments else ""
        parts.append(f"<div class='card'><strong>{html.escape(cat.name)}</strong>{note}<table>{rows}</table></div>")
    dest = s.docs_dir / rel
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(_page(game.title, "".join(parts)))
    return rel
