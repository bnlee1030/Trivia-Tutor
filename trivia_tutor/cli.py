"""Command line entry point.

    trivia-tutor jeopardy                    # most recent game on J-Archive
    trivia-tutor jeopardy --date 2025-11-28  # a specific air date
    trivia-tutor jeopardy --game-id 9301     # a specific J-Archive game
    trivia-tutor topic "The TV show Succession"
    trivia-tutor topic "Flightless birds" --context "Science & Nature > Birds"
    trivia-tutor archive import ~/Downloads/jeopardy.zip   # one-time history load from a dataset
    trivia-tutor archive sync                   # pick up new games from J-Archive (add --backfill for gaps)
    trivia-tutor archive classify               # sort category names into topics (Claude batch)
    trivia-tutor archive stats                  # rebuild the study-guide data, including Pavlovs
    trivia-tutor archive guides                 # Claude-written study guide per topic (batch)
    trivia-tutor archive search cassowary
    trivia-tutor feed                        # rebuild feed.xml from episodes.json
"""

from __future__ import annotations

import argparse
import re
import sys
from datetime import date, datetime, timezone
from pathlib import Path

import json
import time

from . import analyze, archive, audio, feed, importer, jarchive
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


def _produce(s: Settings, args, episode_id: str, kind: str, script: Script, page: str = "", **meta) -> None:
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
            **meta,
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
    _produce(s, args, episode_id, "jeopardy", script, page=page, game_id=game.game_id, air_date=game.air_date)
    return 0


def _jeopardy_context(topic: str, topic_id: str = "", search: str = "") -> str:
    """Real past clues about the topic, for the script prompt. Empty if the archive isn't built yet."""
    lines = []
    if topic_id:
        path = analyze.STATS_DIR / "topics" / f"{topic_id.replace('/', '--')}.json"
        if path.exists():
            detail = json.loads(path.read_text())
            lines.append(f"Most frequent answers in the Jeopardy! topic '{detail['name']}':")
            for a in detail["answers"][:40]:
                ex = a["samples"][0] if a["samples"] else None
                lines.append(f"- {a['answer']} ({a['count']} clues)" + (f" e.g. [{ex[2]}] {ex[0]}" if ex else ""))
    query = search or topic.split(">")[-1]
    hits = archive.search(query, limit=40)
    if hits:
        lines.append(f"\nPast clues mentioning '{query.strip()}':")
        lines += [f"- [{r.category}, {r.air_date}] {r.clue} -> {r.answer}" for r in hits]
    return "\n".join(lines)


def cmd_topic(s: Settings, args) -> int:
    topic = " ".join(args.topic).strip()
    if not topic:
        print("Give a topic, e.g.: trivia-tutor topic \"The Sopranos\"")
        return 2
    full = f"{args.context} > {topic}" if args.context else topic
    episode_id = f"topic-{datetime.now(timezone.utc):%Y%m%d-%H%M}-{_slug(topic)}"
    ctx = _jeopardy_context(topic, args.topic_id or "", args.search or "")
    print(f"Writing script about {full!r} with Claude (with web search; {ctx.count(chr(10)) + bool(ctx)} lines of past-clue context)...")
    script = write_topic_script(s, full, minutes=args.minutes, jeopardy_context=ctx)
    _produce(s, args, episode_id, "topic", script, topic=full)
    return 0


def cmd_archive(s: Settings, args) -> int:
    if args.action == "sync":
        n = archive.sync(max_games=args.max_games, time_budget_s=args.minutes * 60,
                         seasons_back=None if args.backfill else 2)
        print(f"Added {n} games.")
    elif args.action == "import":
        if not args.query:
            print("Give one or more files or folders to import.")
            return 2
        result = importer.import_records(importer.read_records(Path(q) for q in args.query))
        print(json.dumps(result, indent=1))

    elif args.action in ("classify", "guides"):
        step = analyze.classify if args.action == "classify" else analyze.guides
        deadline = time.monotonic() + args.wait * 60
        while True:
            msg = step(s)
            print(msg, flush=True)
            if "nothing to do" in msg or time.monotonic() > deadline:
                break
            if "still" in msg or "submitted" in msg:
                time.sleep(60)  # batches usually finish within the hour
    elif args.action == "stats":
        print(json.dumps(analyze.build_stats(), indent=1))
    elif args.action == "search":
        for r in archive.search(" ".join(args.query), limit=args.limit):
            print(f"{r.air_date}  [{r.category}] {r.clue}\n            -> {r.answer}")
    return 0


def cmd_feed(s: Settings, args) -> int:
    feed.write_feed(s)
    print(f"Wrote {s.feed_path}")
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
    t.add_argument("--context", help="where the topic sits, e.g. 'Science & Nature > Birds'")
    t.add_argument("--topic-id", help="taxonomy id, e.g. history/royalty-and-monarchs, to pull its cheat sheet")
    t.add_argument("--search", help="words to look up in past clues (default: the topic)")
    common(t, 15)

    a = sub.add_parser("archive", help="build and analyze the local J-Archive copy")
    a.add_argument("action", choices=["import", "sync", "classify", "stats", "guides", "search"])
    a.add_argument("query", nargs="*")
    a.add_argument("--max-games", type=int, default=300)
    a.add_argument("--backfill", action="store_true", help="sync: check every season, not just the latest two")
    a.add_argument("--wait", type=float, default=0, help="classify/guides: keep going up to this many minutes until done")
    a.add_argument("--minutes", type=float, default=40, help="time budget for sync")
    a.add_argument("--limit", type=int, default=25)

    sub.add_parser("feed", help="rebuild feed.xml from docs/episodes.json")

    args = p.parse_args(argv)
    s = Settings()
    return {"jeopardy": cmd_jeopardy, "topic": cmd_topic, "archive": cmd_archive, "feed": cmd_feed}[args.cmd](s, args)


if __name__ == "__main__":
    sys.exit(main())
