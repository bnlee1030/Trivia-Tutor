"""Make an episode end to end: brief -> script -> fact-check -> audio -> review -> publish.

Formats (see podcast/show.json):
  jeopardy       last night's game (or any game), category by category
  study-hall     a topic the curator picks: important, not covered lately, where your flashcards are weak
  topic          any topic you ask for
  weekly-review  the week's episodes, revisited
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from . import archive, audio, feed, jarchive, quality
from . import show as showmod
from .config import Settings
from .cost import Ledger
from .script import Brief, Script, host_names, write_script


@dataclass
class Options:
    minutes: int | None = None
    script_only: bool = False
    no_publish: bool = False
    skip_fact_check: bool = False
    skip_review: bool = False


def _fmt(show: dict, name: str) -> dict:
    return show["formats"][name]


def _common(show: dict, s: Settings, listener: showmod.ListenerData, fmt: str) -> dict:
    """Material shared by every format: your missed flashcards, mailbag questions, continuity."""
    episodes = [vars(e) for e in feed.load_episodes(s)]
    answered = {q for e in episodes for q in e.get("mailbag_ids", [])}
    segments = _fmt(show, fmt)["segments"]
    prev = episodes[0] if episodes else None
    return {
        "deck": showmod.weak_cards(listener.study, showmod.knob(show, "deck_cards")) if "your_deck" in segments else [],
        "mailbag": showmod.open_questions(listener.mailbag, answered, showmod.knob(show, "mailbag_questions")) if "mailbag" in segments else [],
        "previous": f"{prev['title']}: {prev['description']}" if prev else "",
        "tomorrow": _tomorrow(show),
    }


def _tomorrow(show: dict) -> str:
    nxt = showmod.todays_format(show, datetime.now(timezone.utc).date() + timedelta(days=1))
    return {"jeopardy": "tomorrow's episode covers tonight's game", "study-hall": "Monday is Study Hall, a deep dive on one big topic",
            "weekly-review": "Sunday's episode reviews the whole week"}.get(nxt, "")


# ------------------------------------------------------------------ briefs


def jeopardy_brief(s: Settings, show: dict, game: jarchive.Game, listener: showmod.ListenerData, minutes: int | None) -> Brief:
    answers = [c.answer for cat in game.categories for c in cat.clues]
    return Brief(
        format="jeopardy", subject=f"Jeopardy! {game.title}", source=game.to_prompt_text(),
        minutes=minutes or _fmt(show, "jeopardy")["minutes"], segments=_fmt(show, "jeopardy")["segments"],
        pavlovs=showmod.pavlovs_for_answers(answers, showmod.knob(show, "pavlovs")),
        play_along=showmod.play_along_from_game(game, showmod.knob(show, "play_along_clues")),
        web_search=False, **_common(show, s, listener, "jeopardy"),
    )


def _past_clues_text(query: str, topic_id: str = "") -> str:
    lines = []
    if topic_id:
        from . import analyze
        path = analyze.STATS_DIR / "topics" / f"{analyze.topic_file(topic_id)}.json"
        if path.exists():
            detail = json.loads(path.read_text())
            lines.append(f"Most frequent Jeopardy! answers in '{detail['name']}' ({detail['clues']} clues in the archive):")
            for a in detail["answers"][:40]:
                ex = a["samples"][0] if a["samples"] else None
                trig = ", ".join(t[0] for t in a.get("triggers", [])[:3])
                lines.append(f"- {a['answer']} ({a['count']} clues)" + (f"; triggers: {trig}" if trig else "") + (f"; e.g. [{ex[2]}] {ex[0]}" if ex else ""))
    hits = archive.search(query, limit=40)
    if hits:
        lines.append(f"\nPast clues mentioning '{query.strip()}':")
        lines += [f"- [{r.category}, {r.air_date}] {r.clue} -> {r.answer}" for r in hits]
    return "\n".join(lines)


def topic_brief(s: Settings, show: dict, topic: str, context: str, topic_id: str, listener: showmod.ListenerData,
                minutes: int | None, fmt: str = "topic") -> Brief:
    full = f"{context} > {topic}" if context else topic
    past = _past_clues_text(topic, topic_id)
    source = f"Topic: {full}\n\n{past}" if past else f"Topic: {full}\n\n(No archived clues yet; rely on well-established facts.)"
    pav = showmod.topic_pavlovs(topic_id, showmod.knob(show, "pavlovs")) if topic_id else []
    return Brief(
        format=fmt, subject=f"{_fmt(show, fmt)['title']}: {full}", source=source,
        minutes=minutes or _fmt(show, fmt)["minutes"], segments=_fmt(show, fmt)["segments"],
        pavlovs=pav, play_along=showmod.play_along_from_archive(topic, showmod.knob(show, "play_along_clues")),
        web_search=True, **_common(show, s, listener, fmt),
    )


def weekly_brief(s: Settings, show: dict, listener: showmod.ListenerData, minutes: int | None) -> Brief | None:
    week = showmod.week_material([vars(e) for e in feed.load_episodes(s)])
    week = [e for e in week if e.get("format") != "weekly-review"]
    if not week:
        return None
    blocks = []
    for e in week:
        vtt = s.docs_dir / e["transcript"] if e.get("transcript") else None
        text = ""
        if vtt and vtt.exists():
            text = " ".join(re.sub(r"<v [^>]+>", "", l) for l in vtt.read_text().splitlines() if l.startswith("<v "))
        blocks.append(f"## {e['title']} ({e['published'][:10]})\n{e['description']}\n{text[:6000]}")
    play = []
    for e in week:
        if e.get("air_date"):
            gid = archive.game_for_date(e["air_date"])
            rows = [r for r in archive.iter_rows() if r.air_date == e["air_date"]] if gid else []
            play += [{"category": r.category, "clue": r.clue, "answer": r.answer, "round": r.round} for r in rows[::7][:2]]
    return Brief(
        format="weekly-review", subject="The week in review", source="\n\n".join(blocks),
        minutes=minutes or _fmt(show, "weekly-review")["minutes"], segments=_fmt(show, "weekly-review")["segments"],
        play_along=play[: showmod.knob(show, "play_along_clues")], web_search=False,
        **_common(show, s, listener, "weekly-review"),
    )


# ------------------------------------------------------------------ the pipeline


def produce(s: Settings, show: dict, brief: Brief, episode_id: str, opts: Options, *, page: str = "",
            meta: dict | None = None) -> Path:
    names = host_names(s, show)
    ledger = Ledger()
    out = s.output_dir
    out.mkdir(parents=True, exist_ok=True)

    print(f"Writing the script ({brief.format}, {brief.minutes} min, segments: {', '.join(brief.active_segments())})...")
    script = write_script(s, show, brief, ledger)
    (out / f"{episode_id}.draft.txt").write_text(script.to_text(names))
    print(f"  {len(script.lines)} lines, {script.word_count()} words")

    check = {"fixes": [], "summary": "skipped"}
    if not opts.skip_fact_check:
        print("Fact-checking...")
        check = quality.fact_check(s, show, script, brief.source, names, ledger)
        print(f"  {len(check['fixes'])} correction(s). {check['summary']}")
    (out / f"{episode_id}.txt").write_text(script.to_text(names))
    (out / f"{episode_id}.factcheck.json").write_text(json.dumps(check, indent=1, ensure_ascii=False))
    if opts.script_only:
        print(f"  script: {out / f'{episode_id}.txt'}")
        return out / f"{episode_id}.txt"

    rendered = audio.render(s, show, script, out / f"{episode_id}.mp3", names)
    ledger.add_tts(s.tts_provider, rendered.speech_s)
    print(f"  audio: {rendered.mp3} ({rendered.duration_s / 60:.1f} min)")

    review = {}
    if not opts.skip_review:
        print("Reviewing against the editorial standard...")
        review = quality.review(s, script, names, brief.minutes, check, ledger)
        if review:
            print(f"  average {review['average']}/5: {review['scores']}")
    cost = ledger.summary()
    print(f"  estimated cost: ${cost['total_usd']:.2f} {cost['parts']}")
    if opts.no_publish:
        return rendered.mp3

    ep_dir = s.docs_dir / "episodes"
    ep_dir.mkdir(parents=True, exist_ok=True)
    (ep_dir / f"{episode_id}.vtt").write_text(rendered.vtt)
    (ep_dir / f"{episode_id}.chapters.json").write_text(json.dumps(rendered.chapters, indent=1, ensure_ascii=False))
    url = feed.publish_audio(s, rendered.mp3, episode_id, script.title)
    feed.add_episode(s, feed.Episode(
        id=episode_id, kind="jeopardy" if brief.format == "jeopardy" else "topic", title=script.title,
        description=script.description, published=datetime.now(timezone.utc).isoformat(timespec="seconds"),
        audio_url=url, audio_bytes=rendered.mp3.stat().st_size, duration_s=round(rendered.duration_s), page=page,
        format=brief.format, transcript=f"episodes/{episode_id}.vtt", chapters=f"episodes/{episode_id}.chapters.json",
        segments=script.segments(), cost=cost,
        review={"average": review.get("average"), "scores": review.get("scores", {})} if review else {},
        fact_check={"fixes": len(check["fixes"]), "summary": check["summary"]},
        mailbag_ids=[q["id"] for q in brief.mailbag], **(meta or {}),
    ))
    quality.save_review(episode_id, script.title, brief.format, review, check, cost)
    print(f"  published: {url}")
    return rendered.mp3
