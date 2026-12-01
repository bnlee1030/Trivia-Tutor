import json
import shutil
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from trivia_tutor import audio, feed, jarchive
from trivia_tutor.config import Settings
from trivia_tutor.script import Line, Script, _parse

FIX = Path(__file__).parent / "fixtures"


def test_parse_game():
    g = jarchive.parse_game((FIX / "game.html").read_text(), game_id=9001, url="u")
    assert g.air_date == "2025-03-03"
    assert g.show_number == "9001"
    names = [(c.round, c.name) for c in g.categories]
    assert names == [
        ("Jeopardy!", "WORLD CAPITALS"),
        ("Jeopardy!", '"B" MOVIES'),
        ("Double Jeopardy!", "OLD MARKUP"),
        ("Final Jeopardy!", "AMERICAN AUTHORS"),
    ]
    caps = g.categories[0].clues
    assert [(c.answer, c.daily_double) for c in caps] == [("Paris", False), ("Nairobi", True)]
    assert caps[1].value == "DD: $1,000"
    assert g.categories[1].comments.startswith("(Ken:")
    assert g.categories[2].clues[0].answer == "Mount Everest"
    assert g.categories[3].clues[0].answer == "Ernest Hemingway"
    text = g.to_prompt_text()
    assert "Correct response: Babe" in text and "[DAILY DOUBLE]" in text


def test_parse_season():
    games = jarchive.parse_season((FIX / "season.html").read_text())
    assert games[0] == (9003, "2025-03-05")
    assert len(games) == 3


def test_parse_script_tolerates_preamble_and_wrapping():
    s = Settings()
    raw = (
        "Sure, here it is.\nTITLE: Capitals and Pigs\nDESCRIPTION: A fun one.\nTwo lines.\n---\n"
        "MAYA: Hi Theo!\nTHEO: Hey Maya.\n**Maya**: Paris is the capital\nof France.\nTHEO: Right.\n"
    )
    sc = _parse(raw, s)
    assert sc.title == "Capitals and Pigs"
    assert sc.description == "A fun one.\nTwo lines."
    assert [l.speaker for l in sc.lines] == ["A", "B", "A", "B"]
    assert sc.lines[2].text == "Paris is the capital of France."


def test_chunks():
    text = "One sentence here. " * 400
    parts = audio._chunks(text.strip(), 1000)
    assert all(len(p) <= 1000 for p in parts)
    assert " ".join(parts) == text.strip()


def test_feed_and_site(tmp_path, monkeypatch):
    monkeypatch.setenv("GITHUB_REPOSITORY", "someone/Trivia-Tutor")
    monkeypatch.setenv("PODCAST_EMAIL", "me@example.com")
    s = Settings()
    s.docs_dir = tmp_path
    g = jarchive.parse_game((FIX / "game.html").read_text(), game_id=9001, url="https://j-archive.com/x")
    page = feed.write_cheat_sheet(s, g, "jeopardy-9001")
    feed.add_episode(s, feed.Episode("jeopardy-9001", "jeopardy", "Ep & <1>", "Desc", "2025-03-04T13:00:00+00:00",
                                     "https://example.com/a.mp3", 1234, 1865, page))
    root = ET.parse(tmp_path / "feed.xml").getroot()
    ns = {"itunes": "http://www.itunes.com/dtds/podcast-1.0.dtd"}
    item = root.find("channel/item")
    assert item.find("title").text == "Ep & <1>"
    assert item.find("enclosure").get("length") == "1234"
    assert item.find("itunes:duration", ns).text == "0:31:05"
    assert root.find("channel/itunes:image", ns).get("href") == "https://someone.github.io/Trivia-Tutor/cover.png"
    assert "Nairobi" in (tmp_path / page).read_text()
    assert "Ep &amp; &lt;1&gt;" in (tmp_path / "index.html").read_text()
    assert json.loads((tmp_path / "episodes.json").read_text())[0]["id"] == "jeopardy-9001"


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="needs ffmpeg")
def test_render_with_fake_tts(tmp_path, monkeypatch):
    class FakeTTS:
        limit = 100

        def synth(self, speaker, text, dest):
            freq = 440 if speaker == "A" else 660
            subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", f"sine=f={freq}:d=1",
                            "-c:a", "libmp3lame", str(dest)], check=True)

    monkeypatch.setattr(audio, "_tts", lambda s: FakeTTS())
    sc = Script("T", "D", [Line("A", "hello"), Line("B", "hi"), Line("A", "bye")])
    out = audio.render(Settings(), sc, tmp_path / "ep.mp3")
    assert 3 <= audio.duration_seconds(out) <= 5
