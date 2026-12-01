"""Command line entry point.

    trivia-tutor jeopardy                    # most recent game on J-Archive
    trivia-tutor jeopardy --date 2025-11-28  # a specific air date
    trivia-tutor jeopardy --game-id 9301     # a specific J-Archive game
    trivia-tutor topic "The TV show Succession"
    trivia-tutor feed                        # rebuild feed.xml + site from episodes.json
"""

from __future__ import annotations

import argparse
import re
import sys
from datetime import date, datetime, timezone
from pathlib import Path

from . import audio, feed, jarchive
from .config import Settings
from .script import Script, write_jeopardy_script, write_topic_script


def _slug(text: str, n: int = 50) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:n].strip("-") or "episode"


def _save_script(s: Settings, episode_id: str, script: Script) -> Path:
    path = s.output_dir / f"{episode_id}.txt"
    path.parent.mkdir(parents=True, exist_ok=True)
    names = {"A": s.host_a.upper(), "B": s.host_b.upper()}
    body = "\n".join(f"{names[l.speaker]}: {l.text}" for l in script.lines)
    path.write_text(f"TITLE: {script.title}\nDESCRIPTION: {script.description}\n---\n{body}\n")
    return path


def _produce(s: Settings, args, episode_id: str, kind: str, script: Script, page: str = "") -> None:
    txt = _save_script(s, episode_id, script)
    words = script.word_count()
    print(f"  script: {txt}  ({words} words, ~{words // 155} min)")
    if args.script_only:
        return
    mp3 = audio.render(s, script, s.output_dir / f"{episode_id}.mp3")
    print(f"  audio:  {mp3}  ({mp3.stat().st_size / 1e6:.1f} MB)")
    if args.no_publish:
        return
    url = feed.publish_audio(s, mp3, episode_id, script.title)
    feed.add_episode(
        s,
        feed.Episode(
            id=episode_id,
            kind=kind,
            title=script.title,
            description=script.description,
            published=datetime.now(timezone.utc).isoformat(timespec="seconds"),
            audio_url=url,
            audio_bytes=mp3.stat().st_size,
            duration_s=audio.duration_seconds(mp3),
            page=page,
        ),
    )
    print(f"  published: {url}\n  feed updated: {s.feed_path}")


def cmd_jeopardy(s: Settings, args) -> int:
    if args.game_id:
        game_id = args.game_id
    else:
        on = date.fromisoformat(args.date) if args.date else None
        game_id = jarchive.find_game(on)
    episode_id = f"jeopardy-{game_id}"
    if not args.force and not args.no_publish and not args.script_only and feed.has_episode(s, episode_id):
        print(f"Episode {episode_id} already published; nothing to do. (Use --force to redo it.)")
        return 0

    print(f"Fetching J-Archive game {game_id}...")
    game = jarchive.fetch_game(game_id)
    print(f"  {game.title}: {len(game.categories)} categories, {game.clue_count()} clues")
    if game.clue_count() < 20:
        print("  Game looks incomplete on J-Archive (still being transcribed?). Try again later.")
        return 2

    print("Writing script with Claude...")
    script = write_jeopardy_script(s, game, minutes=args.minutes)
    if game.air_date:
        script.title = f"{script.title} ({game.air_date})"
    page = feed.write_cheat_sheet(s, game, episode_id)
    _produce(s, args, episode_id, "jeopardy", script, page=page)
    return 0


def cmd_topic(s: Settings, args) -> int:
    topic = " ".join(args.topic).strip()
    if not topic:
        print("Give a topic, e.g.: trivia-tutor topic \"The Sopranos\"")
        return 2
    episode_id = f"topic-{datetime.now(timezone.utc):%Y%m%d-%H%M}-{_slug(topic)}"
    print(f"Writing script about {topic!r} with Claude (with web search)...")
    script = write_topic_script(s, topic, minutes=args.minutes)
    _produce(s, args, episode_id, "topic", script)
    return 0


def cmd_feed(s: Settings, args) -> int:
    feed.write_feed(s)
    feed.write_index(s)
    print(f"Wrote {s.feed_path} and {s.docs_dir / 'index.html'}")
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="trivia-tutor", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)

    def common(sp, minutes: int):
        sp.add_argument("--minutes", type=int, default=minutes, help=f"target episode length (default {minutes})")
        sp.add_argument("--script-only", action="store_true", help="write the script but skip audio and publishing")
        sp.add_argument("--no-publish", action="store_true", help="make the MP3 locally but don't publish it")

    j = sub.add_parser("jeopardy", help="episode from a Jeopardy! game on J-Archive")
    j.add_argument("--date", help="air date, YYYY-MM-DD (default: most recent archived game)")
    j.add_argument("--game-id", type=int, help="J-Archive game_id")
    j.add_argument("--force", action="store_true", help="regenerate even if already published")
    common(j, 30)

    t = sub.add_parser("topic", help="episode teaching any topic")
    t.add_argument("topic", nargs="+")
    common(t, 15)

    sub.add_parser("feed", help="rebuild feed.xml and the site from docs/episodes.json")

    args = p.parse_args(argv)
    s = Settings()
    return {"jeopardy": cmd_jeopardy, "topic": cmd_topic, "feed": cmd_feed}[args.cmd](s, args)


if __name__ == "__main__":
    sys.exit(main())
