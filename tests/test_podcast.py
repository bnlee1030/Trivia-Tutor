import json
import shutil
import subprocess
import xml.etree.ElementTree as ET
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest

from trivia_tutor import analyze, audio, feed, jarchive, podcast, quality
from trivia_tutor import show as showmod
from trivia_tutor.config import Settings
from trivia_tutor.cost import Ledger
from trivia_tutor.script import Brief, Line, Script, parse, system_prompt, user_prompt

FIX = Path(__file__).parent / "fixtures"
NAMES = {"A": "Maya", "B": "Theo"}

RAW = """TITLE: Bards and Birds
DESCRIPTION: A quick one. Written and voiced by AI. Clues from J-Archive.
---
[SEGMENT: cold_open]
MAYA: Did you know the cassowary can kick through a door?
THEO: That's today's show.
[SEGMENT: play_along]
MAYA: Category Shakespeare. Mercutio dies in this play. Play along. [PAUSE]
THEO: Romeo and Juliet.
MAYA: Next. This Danish prince
says to be or not to be. [PAUSE]
THEO: Hamlet.
[SEGMENT: outro]
MAYA: That's the show.
"""


def test_parse_segments_and_pauses():
    sc = parse(RAW, NAMES)
    assert sc.segments() == ["cold_open", "play_along", "outro"]
    paused = [l.text for l in sc.lines if l.pause]
    assert paused == ["Category Shakespeare. Mercutio dies in this play. Play along.", "Next. This Danish prince says to be or not to be."]
    assert sc.lines[2].segment == "play_along"
    assert parse(sc.to_text(NAMES), NAMES).lines == sc.lines  # round trip


def test_brief_drops_empty_segments_and_prompt_has_standards():
    show = showmod.load_show()
    b = Brief(format="jeopardy", subject="x", source="game", minutes=30, segments=show["formats"]["jeopardy"]["segments"],
              play_along=[{"category": "C", "clue": "q", "answer": "a"}])
    assert b.active_segments() == ["cold_open", "board", "play_along", "outro"]
    prompt = user_prompt(b, show)
    assert "[PAUSE]" in prompt and "pavlov_corner" not in prompt and "4 seconds" in prompt
    sp = system_prompt(Settings(), show)
    assert "Accuracy" in sp and "Style guide" in sp and "MAYA:" in sp


def test_apply_fixes_is_bounded_and_keeps_pauses():
    sc = parse(RAW, NAMES)
    applied = quality.apply_fixes(sc, [
        {"line": 0, "problem": "unverified", "fixed": "THEO: The cassowary has a dagger-like claw on each foot."},
        {"line": 2, "problem": "x", "fixed": "Category Shakespeare. Mercutio dies in this tragedy. Play along. [PAUSE]"},
        {"line": 99, "fixed": "out of range"}, {"line": "bad"}, {"line": 3, "fixed": ""},
    ])
    assert [a["line"] for a in applied] == [0, 2]
    assert sc.lines[0].text == "The cassowary has a dagger-like claw on each foot." and sc.lines[0].speaker == "A"
    assert sc.lines[2].pause and "[PAUSE]" not in sc.lines[2].text


def test_validate_tuning_enforces_bounds():
    show = showmod.load_show()
    style = showmod.read_text("style.md")
    changes, new_style, rejected = quality.validate_tuning(show, style, {
        "knob_changes": [{"name": "pause_seconds", "value": 5, "reason": "more time"},
                         {"name": "banter", "value": 0.9, "reason": "fun"},
                         {"name": "made_up", "value": 1, "reason": ""}],
        "style_md": style.replace("Avoid", "Avoid these") + "- Saying 'stay tuned'.\n",
    })
    assert [c["name"] for c in changes] == ["pause_seconds"] and changes[0]["to"] == 5
    assert any("banter" in r for r in rejected) and any("made_up" in r for r in rejected)
    assert new_style and "stay tuned" in new_style
    _, too_big, rejected = quality.validate_tuning(show, style, {"knob_changes": [], "style_md": "# Totally new\n" * 40})
    assert too_big is None and rejected


def test_weak_cards_and_mailbag():
    now = datetime(2026, 12, 1, tzinfo=timezone.utc)
    ms = now.timestamp() * 1000
    study = {"cards": {
        "a": {"lapses": 3, "ease": 1.8, "step": -1, "last": ms, "card": {"front": "Capital of Australia", "back": "Canberra"}},
        "b": {"lapses": 0, "ease": 2.6, "step": -1, "last": ms, "card": {"front": "Capital of France", "back": "Paris"}},
        "c": {"lapses": 1, "ease": 2.3, "step": 0, "reps": 3, "last": ms - 60 * 86400e3, "card": {"front": "Capital of Bhutan", "back": "Thimphu"}},
        "d": {"lapses": 2, "ease": 2.0, "step": -1, "last": ms},  # no card copy: skipped
    }}
    assert [c["back"] for c in showmod.weak_cards(study, 5, now)] == ["Canberra", "Thimphu"]
    qs = [{"id": "q1", "question": "Why opera?", "asked": "2026-11-01"}, {"id": "q2", "question": "Kiwi?", "asked": "2026-11-02"}]
    assert [q["id"] for q in showmod.open_questions(qs, {"q1"}, 2)] == ["q2"]


def test_curator_prefers_important_weak_uncovered(tmp_path, monkeypatch):
    monkeypatch.setattr(analyze, "STATS_DIR", tmp_path)
    monkeypatch.setattr(analyze, "CATEGORY_TOPICS_JSON", tmp_path / "ct.json")
    (tmp_path / "ct.json").write_text(json.dumps({"BIRDS": "science-and-nature/birds"}))
    (tmp_path / "topics.json").write_text(json.dumps([
        {"id": "history/royalty-and-monarchs", "parent": "History", "name": "Royalty & Monarchs", "score": 0.03},
        {"id": "science-and-nature/birds", "parent": "Science & Nature", "name": "Birds", "score": 0.01},
        {"id": "fine-arts/opera", "parent": "Fine Arts", "name": "Opera", "score": 0.009},
    ]))
    listener = showmod.ListenerData()
    today = date(2026, 12, 14)
    assert showmod.pick_study_topic([], listener, today)[0]["name"] == "Royalty & Monarchs"
    recent = [{"id": "e1", "topic_id": "history/royalty-and-monarchs", "published": "2026-12-07T13:00:00+00:00"}]
    assert showmod.pick_study_topic(recent, listener, today)[0]["name"] == "Birds"
    listener.study = {"cards": {"x": {"lapses": 4, "card": {"meta": {"category": "OPERA"}}},
                                "y": {"lapses": 3, "card": {"meta": {"subject": "fine-arts/opera"}}}}}
    topic, why = showmod.pick_study_topic(recent, listener, today)
    assert topic["name"] == "Opera" and "missed 3 flashcards" in why


def test_play_along_spreads_across_board():
    game = jarchive.parse_game((FIX / "game.html").read_text(), game_id=9001)
    picks = showmod.play_along_from_game(game, 3)
    assert picks[-1]["answer"] == "Ernest Hemingway"  # Final Jeopardy! closes the quiz
    assert len({p["category"] for p in picks}) == len(picks)


def test_cost_ledger():
    led = Ledger()
    led.add_claude("script", "claude-opus-5-5", SimpleNamespace(input_tokens=10_000, output_tokens=8_000, cache_read_input_tokens=0,
                                                                 cache_creation_input_tokens=0, server_tool_use=SimpleNamespace(web_search_requests=5)))
    led.add_tts("openai", 1800)
    assert led.summary()["parts"]["script"] == pytest.approx(0.04 + 0.16 + 0.05)
    assert led.summary()["parts"]["voices (openai)"] == pytest.approx(0.45)


def test_vtt_and_chapters():
    tl = [{"kind": "speech", "start": 0, "end": 1.5, "speaker": "A", "text": "Hi", "segment": "cold_open"},
          {"kind": "music", "start": 1.5, "end": 4.0, "segment": "board"},
          {"kind": "speech", "start": 4.0, "end": 65.25, "speaker": "B", "text": "First category", "segment": "board"}]
    vtt = audio.build_vtt(tl, NAMES)
    assert vtt.startswith("WEBVTT") and "00:00:04.000 --> 00:01:05.250\n<v Theo>First category" in vtt
    ch = audio.build_chapters(tl, "Ep")
    assert [(c["startTime"], c["title"]) for c in ch["chapters"]] == [(0, "Cold open"), (1.5, "The board")]


def test_feed_has_transcript_and_chapters(tmp_path, monkeypatch):
    monkeypatch.setenv("GITHUB_REPOSITORY", "someone/Trivia-Tutor")
    s = Settings()
    s.docs_dir = tmp_path
    feed.add_episode(s, feed.Episode("week-1", "topic", "Week", "D", "2026-12-13T13:00:00+00:00", "https://x/a.mp3", 10, 600,
                                     format="weekly-review", transcript="episodes/week-1.vtt", chapters="episodes/week-1.chapters.json",
                                     cost={"total_usd": 0.5}, review={"average": 4.2}))
    root = ET.parse(tmp_path / "feed.xml").getroot()
    ns = {"podcast": "https://podcastindex.org/namespace/1.0"}
    item = root.find("channel/item")
    assert item.find("podcast:transcript", ns).get("url") == "https://someone.github.io/Trivia-Tutor/episodes/week-1.vtt"
    assert item.find("podcast:chapters", ns).get("type") == "application/json+chapters"
    assert feed.load_episodes(s)[0].cost == {"total_usd": 0.5}


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="needs ffmpeg")
def test_full_pipeline_with_fakes(tmp_path, monkeypatch):
    """Brief -> script -> fact-check -> audio -> review -> publish, with Claude and the voices faked."""
    monkeypatch.setenv("GITHUB_REPOSITORY", "someone/Trivia-Tutor")
    monkeypatch.setenv("AUDIO_STORAGE", "pages")
    monkeypatch.setattr(quality, "REVIEWS_DIR", tmp_path / "reviews")
    s = Settings()
    s.docs_dir = tmp_path / "docs"
    s.output_dir = tmp_path / "out"
    show = showmod.load_show()

    def fake_claude(s_, ledger, label, **kw):
        ledger.add_claude(label, s_.claude_model, {"input_tokens": 1000, "output_tokens": 500})
        if label == "script":
            assert "<play_along_clues>" in kw["prompt"]
            return RAW
        return '<corrections>[{"line": 0, "problem": "unverified", "fixed": "The cassowary has a long dagger-like claw."}]</corrections><summary>One fix.</summary>'

    monkeypatch.setattr("trivia_tutor.script.run_claude", fake_claude)
    monkeypatch.setattr(quality, "run_claude", fake_claude)
    monkeypatch.setattr(quality, "review", lambda *a, **k: {"average": 4.5, "scores": {c: 4 for c in quality.CRITERIA}})

    class FakeTTS:
        limit = 300

        def synth(self, speaker, text, dest):
            subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "sine=f=300:d=0.5", "-c:a", "libmp3lame", str(dest)], check=True)

    monkeypatch.setattr(audio, "_tts", lambda s_, show_: FakeTTS())
    game = jarchive.parse_game((FIX / "game.html").read_text(), game_id=9001)
    brief = podcast.jeopardy_brief(s, show, game, showmod.ListenerData(), 10)
    podcast.produce(s, show, brief, "jeopardy-9001", podcast.Options(), meta={"game_id": 9001, "air_date": game.air_date})

    ep = feed.load_episodes(s)[0]
    assert ep.format == "jeopardy" and ep.fact_check["fixes"] == 1 and ep.review["average"] == 4.5
    assert ep.cost["total_usd"] > 0 and ep.segments == ["cold_open", "play_along", "outro"]
    vtt = (s.docs_dir / ep.transcript).read_text()
    assert "dagger-like claw" in vtt  # the fact-check fix is what got recorded
    chapters = json.loads((s.docs_dir / ep.chapters).read_text())["chapters"]
    assert [c["title"] for c in chapters] == ["Cold open", "Play Along", "Lightning round and goodbye"]
    assert ep.duration_s >= 4 + 2 * 4  # speech plus two answer pauses
    review_rows = (tmp_path / "reviews").glob("*.jsonl")
    assert json.loads(next(review_rows).read_text().splitlines()[0])["fact_check"]["fixes"] == 1
