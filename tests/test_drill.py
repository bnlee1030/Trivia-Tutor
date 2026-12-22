import json
import shutil
import subprocess
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest

from trivia_tutor import analyze, audio, drill, feed, jarchive
from trivia_tutor import show as showmod
from trivia_tutor.config import Settings

FIX = Path(__file__).parent / "fixtures"
TODAY = date(2026, 12, 22)


def test_media_clues_are_skipped_and_text_is_speakable():
    assert not drill.audio_friendly("Seen here, this bird lives in New Guinea", "cassowary")
    assert not drill.audio_friendly("(Kelly of the Clue Crew reports from Rome.) This fountain...", "Trevi")
    assert drill.audio_friendly("This flightless bird of New Guinea has a casque", "cassowary")
    assert drill.speakable('"Romeo & Juliet" is set in ____') == "Romeo and Juliet is set in blank"
    assert drill.speakable("(Abraham) Lincoln") == "Abraham Lincoln"


def test_due_cards_soonest_first_then_weakest():
    ms = lambda d: datetime.combine(d, datetime.min.time(), tzinfo=timezone.utc).timestamp() * 1000  # noqa: E731
    study = {"cards": {
        "a": {"due": ms(TODAY), "step": -1, "card": {"front": "Capital of Australia", "back": "Canberra"}},
        "b": {"due": ms(TODAY - timedelta(days=2)), "step": -1, "card": {"front": "Capital of Canada", "back": "Ottawa"}},
        "c": {"due": ms(TODAY + timedelta(days=9)), "step": -1, "lapses": 3, "ease": 1.7, "card": {"front": "Capital of Bhutan", "back": "Thimphu"}},
        "d": {"due": ms(TODAY + timedelta(days=9)), "step": -1, "card": {"front": "Capital of France", "back": "Paris"}},
    }}
    items = drill.due_cards(study, 3, TODAY)
    assert [i.answer for i in items] == ["Ottawa", "Canberra", "Thimphu"]  # Paris isn't due and isn't weak


@pytest.fixture
def site(tmp_path, monkeypatch):
    s = Settings()
    s.docs_dir = tmp_path / "docs"
    s.output_dir = tmp_path / "out"
    stats = tmp_path / "stats"
    (stats / "topics").mkdir(parents=True)
    monkeypatch.setattr(analyze, "STATS_DIR", stats)
    monkeypatch.setattr(analyze, "CATEGORY_TOPICS_JSON", tmp_path / "ct.json")
    (stats / "topics.json").write_text(json.dumps([{"id": "literature/shakespeare", "parent": "Literature", "name": "Shakespeare", "score": 0.02}]))
    (stats / "topics" / "literature--shakespeare.json").write_text(json.dumps({"answers": [
        {"answer": "Hamlet", "samples": [["This Danish prince says to be or not to be", "Hamlet", "THE BARD", "2020-01-01", "J"]]},
        {"answer": "Macbeth", "samples": [["Seen here, Birnam Wood", "Macbeth", "THE BARD", "2020-01-02", "J"],
                                          ["Three witches hail this thane of Cawdor", "Macbeth", "THE BARD", "2019-01-01", "J"]]},
    ]}))
    (stats / "pavlovs.json").write_text(json.dumps([{"trigger": "elsinore", "answer": "Hamlet", "count": 14, "precision": 0.93}]))
    game = jarchive.parse_game((FIX / "game.html").read_text(), game_id=9001)
    monkeypatch.setattr(jarchive, "find_game", lambda on=None: 9001)
    monkeypatch.setattr(jarchive, "fetch_game", lambda gid: game)
    monkeypatch.setattr(jarchive.Game, "clue_count", lambda self: 61)
    # An older drill, 3 days ago, for "Remember these?"
    old = s.docs_dir / "drills"
    old.mkdir(parents=True)
    (old / f"{TODAY - timedelta(days=3)}.json").write_text(json.dumps({"day": str(TODAY - timedelta(days=3)), "game_id": 8000, "topic": {},
        "items": [{"kind": "game", "prompt": "Largest living bird", "answer": "ostrich", "category": "BIRDS", "hook": ""},
                  {"kind": "deck", "prompt": "private card", "answer": "x", "category": "", "hook": ""}]}))
    return s


def test_build_and_narrate(site):
    show = showmod.load_show()
    d = drill.build(site, show, TODAY, listener=showmod.ListenerData())
    kinds = [i.kind for i in d.items]
    assert "game" in kinds and "topic" in kinds and kinds.count("callback") == 1
    assert d.game_id == 9001 and d.topic["name"] == "Shakespeare"
    assert [i.answer for i in d.items if i.kind == "topic"] == ["Hamlet", "Macbeth"]  # the "seen here" sample was skipped
    assert next(i for i in d.items if i.kind == "callback").answer == "ostrich"  # deck cards never come back as callbacks
    assert [i.answer for i in d.items if i.kind == "game"][-1] == "Ernest Hemingway"  # Final Jeopardy! last
    assert d.pavlov["trigger"] == "elsinore"  # matches today's answer Hamlet
    sc = drill.narrate(d, TODAY)
    assert sc.title == "Daily drill: Tuesday, December 22nd"
    assert sc.segments() == ["intro", "game", "topic", "callbacks", "pavlov", "recap", "signoff"]
    paused = [l for l in sc.lines if l.pause]
    assert len(paused) == len(d.items)
    i = sc.lines.index(paused[0])
    assert not sc.lines[i + 1].pause  # every pause is followed by its answer


def test_weekend_without_new_game_gets_more_topic(site):
    (site.docs_dir / "drills" / f"{TODAY - timedelta(days=1)}.json").write_text(json.dumps({"day": "x", "game_id": 9001, "items": []}))
    d = drill.build(site, showmod.load_show(), TODAY, listener=showmod.ListenerData())
    assert d.game_id == 0 and not [i for i in d.items if i.kind == "game"]


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="needs ffmpeg")
def test_produce_publishes_drill_with_chapters(site, monkeypatch):
    monkeypatch.setenv("AUDIO_STORAGE", "pages")
    monkeypatch.setenv("GITHUB_REPOSITORY", "someone/Trivia-Tutor")
    site.drill_hooks = False

    class FakeTTS:
        limit = 500

        def synth(self, speaker, text, dest):
            subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "sine=f=250:d=0.4", str(dest.with_suffix(".wav"))], check=True)
            dest.with_suffix(".wav").rename(dest)

    drill.produce(site, showmod.load_show(), today=TODAY, tts=FakeTTS())
    ep = feed.load_episodes(site)[0]
    assert ep.id == "drill-20261222" and ep.format == "drill" and ep.cost["total_usd"] == 0
    saved = json.loads((site.docs_dir / "drills" / "2026-12-22.json").read_text())
    assert saved["topic"]["name"] == "Shakespeare" and len(saved["items"]) >= 4
    chapters = [c["title"] for c in json.loads((site.docs_dir / ep.chapters).read_text())["chapters"]]
    assert chapters[:3] == ["Intro", "Last night's game", "Topic of the day"]
