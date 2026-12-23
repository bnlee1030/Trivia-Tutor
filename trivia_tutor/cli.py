"""Command line entry point.

Episodes (each one: script -> fact-check -> audio with music, pauses, captions, chapters -> review -> publish):
    trivia-tutor daily                       # whatever podcast/show.json schedules for today (the cron runs this)
    trivia-tutor drill                       # the short daily audio quiz (free voice by default)
    trivia-tutor jeopardy                    # most recent game on J-Archive
    trivia-tutor jeopardy --date 1996-02-14  # a specific air date
    trivia-tutor topic "The TV show Succession"
    trivia-tutor topic "Flightless birds" --context "Science & Nature > Birds"
    trivia-tutor study-hall                  # a topic the curator picks for you
    trivia-tutor weekly-review
    trivia-tutor tune                        # weekly: propose show tweaks from reviews and your ratings (opens a PR)

The archive and study guide:
    trivia-tutor archive import ~/Downloads/jeopardy.zip   # one-time history load from a dataset
    trivia-tutor archive sync                   # pick up new games from J-Archive (add --backfill for gaps)
    trivia-tutor archive sort                   # sort every clue into a topic (free, about a minute)
    trivia-tutor archive stats                  # rebuild the study-guide data, including Pavlovs
    trivia-tutor archive trainer                # rebuild lessons and practice clues for the app (free)
    trivia-tutor archive guides                 # Claude-written study guide per topic (batch)
    trivia-tutor archive search cassowary
    trivia-tutor pop                            # rebuild the Pop tab's questions after editing pop/*.md (free)
    trivia-tutor crash                          # rebuild the crash course pages after editing crash/ (free)
    trivia-tutor abridged                       # rebuild the Abridged overviews (TV, movies, books, art...) after editing abridged/ (free)
    trivia-tutor feed                           # rebuild feed.xml from episodes.json
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
from datetime import date, datetime, timezone
from pathlib import Path

from . import abridged, analyze, archive, crash, drill, feed, importer, jarchive, podcast, pop, quality, sorter, trainer
from . import show as showmod
from .config import Settings


def _slug(text: str, n: int = 50) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:n].strip("-") or "episode"


def _opts(args) -> podcast.Options:
    return podcast.Options(minutes=args.minutes, script_only=args.script_only, no_publish=args.no_publish,
                           skip_fact_check=args.no_fact_check, skip_review=args.no_review)


def _published_today(s: Settings, fmt: str) -> bool:
    today = datetime.now(timezone.utc).date().isoformat()
    return any(e.format == fmt and e.published[:10] == today for e in feed.load_episodes(s))


def cmd_jeopardy(s: Settings, args) -> int:
    show = showmod.load_show()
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
    brief = podcast.jeopardy_brief(s, show, game, showmod.ListenerData.load(), args.minutes)
    page = "" if args.script_only or args.no_publish else feed.write_cheat_sheet(s, game, episode_id)
    podcast.produce(s, show, brief, episode_id, _opts(args), page=page,
                    meta={"game_id": game.game_id, "air_date": game.air_date})
    return 0


def cmd_topic(s: Settings, args) -> int:
    topic = " ".join(args.topic).strip()
    if not topic:
        print("Give a topic, e.g.: trivia-tutor topic \"The Sopranos\"")
        return 2
    show = showmod.load_show()
    full = f"{args.context} > {topic}" if args.context else topic
    episode_id = f"topic-{datetime.now(timezone.utc):%Y%m%d-%H%M}-{_slug(topic)}"
    brief = podcast.topic_brief(s, show, topic, args.context or "", args.topic_id or "", showmod.ListenerData.load(), args.minutes)
    podcast.produce(s, show, brief, episode_id, _opts(args), meta={"topic": full, "topic_id": args.topic_id or ""})
    return 0


def cmd_study_hall(s: Settings, args) -> int:
    show = showmod.load_show()
    listener = showmod.ListenerData.load()
    topic, why = showmod.pick_study_topic([vars(e) for e in feed.load_episodes(s)], listener)
    if not topic:
        print(f"No Study Hall topic available: {why}.")
        return 0
    print(f"Study Hall topic: {topic['parent']} > {topic['name']} ({why})")
    episode_id = f"study-{datetime.now(timezone.utc):%Y%m%d}-{_slug(topic['name'])}"
    brief = podcast.topic_brief(s, show, topic["name"], topic["parent"], topic["id"], listener, args.minutes, fmt="study-hall")
    podcast.produce(s, show, brief, episode_id, _opts(args),
                    meta={"topic": f"{topic['parent']} > {topic['name']}", "topic_id": topic["id"], "why": why})
    return 0


def cmd_weekly(s: Settings, args) -> int:
    show = showmod.load_show()
    brief = podcast.weekly_brief(s, show, showmod.ListenerData.load(), args.minutes)
    if not brief:
        print("No episodes this week to review.")
        return 0
    episode_id = f"week-{datetime.now(timezone.utc):%Y%m%d}"
    podcast.produce(s, show, brief, episode_id, _opts(args))
    return 0


def cmd_drill(s: Settings, args) -> int:
    today = datetime.now(timezone.utc).date()
    if not getattr(args, "force", False) and not args.no_publish and (drill.drills_dir(s) / f"{today.isoformat()}.json").exists():
        print("Today's drill is already published. (Use --force to redo it.)")
        return 0
    drill.produce(s, showmod.load_show(), today=today, publish=not args.no_publish)
    return 0


def cmd_daily(s: Settings, args) -> int:
    show = showmod.load_show()
    fmt = args.format or showmod.todays_format(show)
    print(f"Today's show: {fmt}")
    if fmt == "drill":
        return cmd_drill(s, args)
    if fmt == "jeopardy":
        args.date = args.game_id = None
        args.force = False
        try:
            return cmd_jeopardy(s, args)
        except LookupError as e:
            print(e)
            return 0
    if _published_today(s, fmt) and not args.force:
        print(f"A {fmt} episode was already published today.")
        return 0
    return {"study-hall": cmd_study_hall, "weekly-review": cmd_weekly}[fmt](s, args)


def cmd_tune(s: Settings, args) -> int:
    print(quality.tune(s, open_pr=not args.no_pr))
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
    elif args.action == "sort":
        print(sorter.sort_archive())
    elif args.action == "trainer":
        result = trainer.build()
        result["crash_courses"] = crash.build()["pages"]  # new clues belong on these pages too
        unmatched = result.pop("unmatched")
        print(json.dumps(result, indent=1))
        if args.query:  # e.g. "archive trainer unmatched": list taught answers with no real clue behind them
            for lesson, terms in unmatched.items():
                print(f"{lesson}: {'; '.join(terms)}")
    elif args.action == "guides":
        deadline = time.monotonic() + args.wait * 60
        while True:
            msg = analyze.guides(s)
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


def cmd_crash(s: Settings, args) -> int:
    print(json.dumps(crash.build()))
    return 0


def cmd_abridged(s: Settings, args) -> int:
    print(json.dumps(abridged.build()))
    return 0


def cmd_pop(s: Settings, args) -> int:
    print(json.dumps(pop.build()))
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="trivia-tutor", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)

    def common(sp):
        sp.add_argument("--minutes", type=int, help="target episode length (default: from podcast/show.json)")
        sp.add_argument("--script-only", action="store_true", help="write and fact-check the script, but skip audio and publishing")
        sp.add_argument("--no-publish", action="store_true", help="make the MP3 locally but don't publish it")
        sp.add_argument("--no-fact-check", action="store_true", help="skip the fact-checking pass")
        sp.add_argument("--no-review", action="store_true", help="skip the editorial review")

    d = sub.add_parser("daily", help="today's scheduled episode (see podcast/show.json)")
    d.add_argument("--format", choices=["drill", "jeopardy", "study-hall", "weekly-review"], help="override the schedule")
    d.add_argument("--force", action="store_true")
    common(d)

    j = sub.add_parser("jeopardy", help="episode from a Jeopardy! game on J-Archive")
    j.add_argument("--date", help="air date, YYYY-MM-DD (default: most recent archived game)")
    j.add_argument("--game-id", type=int, help="J-Archive game_id")
    j.add_argument("--force", action="store_true", help="regenerate even if already published")
    common(j)

    t = sub.add_parser("topic", help="episode teaching any topic")
    t.add_argument("topic", nargs="+")
    t.add_argument("--context", help="where the topic sits, e.g. 'Science & Nature > Birds'")
    t.add_argument("--topic-id", help="taxonomy id, e.g. history/royalty-and-monarchs, to pull its cheat sheet")
    common(t)

    dr = sub.add_parser("drill", help="the short daily audio quiz")
    dr.add_argument("--no-publish", action="store_true", help="make the MP3 locally but don't publish it")
    dr.add_argument("--force", action="store_true", help="redo today's drill")
    common(sub.add_parser("study-hall", help="a topic the curator picks for you"))
    common(sub.add_parser("weekly-review", help="revisit the week's episodes"))

    tu = sub.add_parser("tune", help="propose small show improvements from reviews and your ratings")
    tu.add_argument("--no-pr", action="store_true", help="write the changes locally instead of opening a pull request")

    a = sub.add_parser("archive", help="build and analyze the local J-Archive copy")
    a.add_argument("action", choices=["import", "sync", "sort", "stats", "trainer", "guides", "search"])
    a.add_argument("query", nargs="*")
    a.add_argument("--max-games", type=int, default=300)
    a.add_argument("--backfill", action="store_true", help="sync: check every season, not just the latest two")
    a.add_argument("--wait", type=float, default=0, help="guides: keep going up to this many minutes until done")
    a.add_argument("--minutes", type=float, default=40, help="time budget for sync")
    a.add_argument("--limit", type=int, default=25)

    sub.add_parser("feed", help="rebuild feed.xml from docs/episodes.json")

    sub.add_parser("crash", help="rebuild the crash course pages from crash/")
    sub.add_parser("abridged", help="rebuild the Abridged overviews (TV, movies, books, art...) from abridged/")
    sub.add_parser("pop", help="rebuild the Pop tab's questions from pop/*.md")

    args = p.parse_args(argv)
    s = Settings()
    return {"daily": cmd_daily, "drill": cmd_drill, "jeopardy": cmd_jeopardy, "topic": cmd_topic, "study-hall": cmd_study_hall,
            "weekly-review": cmd_weekly, "tune": cmd_tune, "archive": cmd_archive, "feed": cmd_feed, "pop": cmd_pop, "abridged": cmd_abridged, "crash": cmd_crash}[args.cmd](s, args)


if __name__ == "__main__":
    sys.exit(main())
