import json
from types import SimpleNamespace

import pytest

from trivia_tutor import analyze, archive, jarchive
from trivia_tutor.jarchive import Category, Clue, Game


def make_game(gid, aired, cats):
    return Game(
        game_id=gid, title=f"Show #{gid} - {aired}", air_date=aired, url="",
        categories=[Category(round=r, name=n, clues=[Clue(value="$400", clue=c, answer=a) for c, a in clues])
                    for r, n, clues in cats],
    )


ROYAL = [("This queen reigned 63 years", "Victoria"), ("Henry VIII's last wife", "Catherine Parr"),
         ("Elizabeth I's father", "Henry VIII")] * 10  # 30 clues so the game counts as complete
BIRDS = [("This flightless bird of New Guinea has a casque", "the cassowary"), ("Largest living bird", "an ostrich")]


@pytest.fixture
def fake_site(tmp_path, monkeypatch):
    data = tmp_path / "data"
    monkeypatch.setattr(archive, "DATA_DIR", data)
    monkeypatch.setattr(archive, "ARCHIVE_DIR", data / "archive")
    monkeypatch.setattr(archive, "GAMES_JSON", data / "games.json")
    monkeypatch.setattr(archive, "REQUEST_DELAY_S", 0)
    monkeypatch.setattr(analyze, "DATA", data)
    monkeypatch.setattr(analyze, "CATEGORY_TOPICS_JSON", data / "category_topics.json")
    monkeypatch.setattr(analyze, "STATE_JSON", data / "classify_state.json")
    monkeypatch.setattr(analyze, "STATS_DIR", data / "stats")

    games = {
        101: make_game(101, "2024-10-01", [("Jeopardy!", "ROYALS", ROYAL), ("Jeopardy!", "BIRDS", BIRDS)]),
        102: make_game(102, "2024-10-02", [("Jeopardy!", "ROYALS", ROYAL)]),
        51: make_game(51, "1995-03-01", [("Jeopardy!", "KINGS & QUEENS", ROYAL),
                                         ("Final Jeopardy!", "BIRDS", [("Bird on the NZ coat of arms? No, this one", "Kiwi")])]),
    }
    seasons = {"41": [(102, "2024-10-02", "9102"), (101, "2024-10-01", "9101")], "11": [(51, "1995-03-01", "2401")]}
    monkeypatch.setattr(jarchive, "list_seasons", lambda: ["41", "11"])
    monkeypatch.setattr(jarchive, "list_season_games", lambda s, max_age_s=None: seasons[s])
    monkeypatch.setattr(jarchive, "fetch_game", lambda gid: games[gid])
    return data


def test_sync_search_and_resume(fake_site):
    assert archive.sync(max_games=2) == 2  # stops at the limit...
    assert archive.sync(max_games=10) == 1  # ...and picks up where it left off
    assert archive.sync(max_games=10) == 0
    idx = json.loads((fake_site / "games.json").read_text())
    assert [g[0] for g in idx["seasons"]["41"]] == [102, 101]
    assert idx["complete"] == ["11"]  # past seasons are marked done; the current one isn't
    assert archive.game_for_date("1995-03-01") == 51
    hits = archive.search("cassowary")
    assert len(hits) == 1 and hits[0].answer == "the cassowary" and hits[0].game_id == 101
    assert {r.answer for r in archive.search("flightless bird")} == {"the cassowary"}
    manifest = json.loads((fake_site / "archive" / "manifest.json").read_text())
    assert [f["file"] for f in manifest["files"]] == ["s11.tsv", "s41.tsv"]


def test_stats(fake_site):
    archive.sync(max_games=10)
    (fake_site / "category_topics.json").write_text(json.dumps({
        "ROYALS": "history/royalty-and-monarchs", "KINGS & QUEENS": "history/royalty-and-monarchs",
        "BIRDS": "science-and-nature/birds"}))
    ov = analyze.build_stats()
    assert ov["clues"] == 30 * 3 + 2 + 1 and ov["games"] == 3 and ov["classified_share"] == 1.0
    topics = json.loads((fake_site / "stats" / "topics.json").read_text())
    assert topics[0]["id"] == "history/royalty-and-monarchs"
    detail = json.loads((fake_site / "stats" / "topics" / "history--royalty-and-monarchs.json").read_text())
    assert detail["answers"][0]["answer"] in {"Victoria", "Catherine Parr", "Henry VIII"}
    assert detail["answers"][0]["samples"][0][3] == "2024-10-02"  # newest example first
    answers = json.loads((fake_site / "stats" / "answers.json").read_text())
    assert {a["key"] for a in answers} >= {"cassowary", "ostrich", "kiwi"}


def test_norm_answer():
    assert analyze.norm_answer("(Abraham) Lincoln") == "lincoln"
    assert analyze.norm_answer('the "Nile" River') == "nile river"
    assert analyze.display_answer("(Abraham) Lincoln") == "Lincoln"


def test_classify_batch_roundtrip(fake_site, monkeypatch):
    archive.sync(max_games=10)
    submitted = {}

    class Batches:
        def create(self, requests):
            submitted["requests"] = requests
            return SimpleNamespace(id="b1")

        def retrieve(self, bid):
            return SimpleNamespace(id=bid, processing_status="ended")

        def results(self, bid):
            req = submitted["requests"][0]
            prompt = req["params"]["messages"][0]["content"]
            names = [line.split(". ", 1)[1].split(" (sample")[0] for line in prompt.splitlines() if line[:1].isdigit()]
            topic = {"ROYALS": "history/royalty-and-monarchs", "KINGS & QUEENS": "history/royalty-and-monarchs",
                     "BIRDS": "science-and-nature/birds"}
            text = json.dumps({"results": [{"n": i, "topic": topic[n]} for i, n in enumerate(names)]})
            msg = SimpleNamespace(content=[SimpleNamespace(type="text", text=text)])
            return [SimpleNamespace(custom_id=req["custom_id"], result=SimpleNamespace(type="succeeded", message=msg))]

    fake = SimpleNamespace(messages=SimpleNamespace(batches=Batches()))
    monkeypatch.setattr(analyze.anthropic, "Anthropic", lambda: fake)
    from trivia_tutor.config import Settings

    assert "submitted batch b1" in analyze.classify(Settings())
    assert "3 categories classified" in analyze.classify(Settings())
    assert analyze.classify(Settings()).startswith("all 3")
    mapping = json.loads((fake_site / "category_topics.json").read_text())
    assert mapping["BIRDS"] == "science-and-nature/birds"
