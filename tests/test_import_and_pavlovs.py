import io
import json
import zipfile
from collections import Counter
from types import SimpleNamespace

from trivia_tutor import analyze, archive, importer, jarchive
from tests.test_archive import fake_site, make_game  # noqa: F401  (fixture)

KAGGLE_JSON = [  # "question" holds the clue, wrapped in quotes; HTML links in media clues
    {"category": "SHAKESPEARE", "air_date": "2004-12-31", "question": "'Mercutio dies in this play'", "value": "$200",
     "answer": "Romeo and Juliet", "round": "Jeopardy!", "show_number": "4680"},
    {"category": "SHAKESPEARE", "air_date": "2004-12-31", "question": "'<a href=\"x\">This</a> Danish prince'",
     "value": "$400", "answer": "Hamlet", "round": "Jeopardy!", "show_number": "4680"},
    {"category": "AUTHORS", "air_date": "2004-12-31", "question": "'He wrote Moby-Dick'", "value": None,
     "answer": "Herman Melville", "round": "Final Jeopardy!", "show_number": "4680"},
]
KAGGLE_CSV = "Show Number, Air Date, Round, Category, Value, Question, Answer\n" \
             "4681,2005-01-03,Double Jeopardy!,THE BARD,$800,\"Tybalt is killed in this tragedy, set in Verona\",Romeo & Juliet\n"
# jwolle-style: "answer" is the clue and "question" the response, rounds as numbers, DD in its own column
JWOLLE_TSV = "round\tclue_value\tdaily_double_value\tcategory\tcomments\tanswer\tquestion\tair_date\tnotes\n" \
             "1\t200\t0\tBIRDS\t\tThis flightless bird of New Guinea has a bony casque on its head\tcassowary\t1996-02-14\t\n" \
             "2\t0\t1500\tBIRDS\t\tThe fastest bird in a dive, this falcon can top 200 mph\tperegrine falcon\t1996-02-14\t\n"


def test_import_three_formats_then_sync_skips_imported_dates(fake_site, tmp_path, monkeypatch):
    src = tmp_path / "src"
    src.mkdir()
    (src / "kaggle.json").write_text(json.dumps(KAGGLE_JSON))
    (src / "kaggle.csv").write_text(KAGGLE_CSV)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("season12.tsv", JWOLLE_TSV)
    (src / "jwolle.zip").write_bytes(buf.getvalue())

    results = [importer.import_records(importer.read_records([src / f])) for f in ("kaggle.json", "kaggle.csv", "jwolle.zip")]
    assert [r["games"] for r in results] == [1, 1, 1]

    rows = {(r.air_date, r.answer): r for r in archive.iter_rows()}
    hamlet = rows[("2004-12-31", "Hamlet")]
    assert hamlet.clue == "This Danish prince" and hamlet.value == "400" and hamlet.round == "J"
    assert rows[("2004-12-31", "Herman Melville")].round == "FJ"
    assert rows[("2005-01-03", "Romeo & Juliet")].round == "DJ"
    caso = rows[("1996-02-14", "cassowary")]
    assert caso.clue.startswith("This flightless bird") and caso.game_id == -19960214
    falcon = rows[("1996-02-14", "peregrine falcon")]
    assert falcon.dd and falcon.value == "1500" and falcon.round == "DJ"
    idx = archive.load_index()
    assert [12, "1996-02-14", ""] != idx["seasons"]["12"][0] and idx["seasons"]["21"][0][2] in {"4680", "4681"}

    # Re-importing is a no-op.
    assert importer.import_records(importer.read_records([src / "kaggle.json"]))["games"] == 0

    # The daily scraper doesn't refetch a date that came from the import.
    game = make_game(555, "2004-12-31", [("Jeopardy!", "X", [("c", "a")] * 30)])
    monkeypatch.setattr(jarchive, "list_seasons", lambda: ["21"])
    monkeypatch.setattr(jarchive, "list_season_games", lambda s, max_age_s=None: [(555, "2004-12-31", "4680")])
    fetched = []
    monkeypatch.setattr(jarchive, "fetch_game", lambda gid: fetched.append(gid) or game)
    assert archive.sync() == 0 and fetched == []


def test_pavlovs_find_mercutio():
    pairs = [
        ("Mercutio and Tybalt both die in this tragedy", "romeo and juliet"),
        ("In this play Mercutio gives the Queen Mab speech", "romeo and juliet"),
        ("The Capulets feud with the Montagues in this play", "romeo and juliet"),
        ("Capulet's daughter falls for a Montague in this play", "romeo and juliet"),
        ("This Danish prince says 'to be or not to be'", "hamlet"),
        ("Yorick's skull turns up in this Danish tragedy", "hamlet"),
        ("Ophelia drowns in this Danish play", "hamlet"),
        ("The ghost of a Danish king appears in this play", "hamlet"),
        ("This play is set in Verona, not Denmark", "two gentlemen of verona"),
    ]
    # Realistic base rates: most clues are about other things, and "play"/"tragedy" are everywhere.
    pairs += [(f"This {kind} number {i} was a hit", f"other answer {i}")
              for i in range(80) for kind in (["play", "tragedy", "novel", "film"][i % 4],)]
    counts = Counter(a for _, a in pairs)
    pav = analyze.compute_pavlovs(pairs, counts)
    rj = {w: (n, p) for w, n, p in pav["romeo and juliet"]}
    assert rj["mercutio"] == (2, 1.0)
    assert "play" not in rj  # appears with every answer, so it predicts nothing
    assert pav["hamlet"][0][0] == "danish"
    assert "tragedy" not in {w for w, *_ in pav["hamlet"]}  # 1 of 2 'tragedy' clues isn't 2 clues


def test_guides_batch(fake_site, monkeypatch):
    archive.sync(max_games=10)
    (fake_site / "category_topics.json").write_text(json.dumps({"ROYALS": "history/royalty-and-monarchs",
                                                                "KINGS & QUEENS": "history/royalty-and-monarchs"}))
    monkeypatch.setattr(analyze, "GUIDES_DIR", fake_site / "stats" / "guides")
    monkeypatch.setattr(analyze, "GUIDES_STATE", fake_site / "guides_state.json")
    analyze.build_stats()
    sent = {}

    class Batches:
        def create(self, requests):
            sent["r"] = requests
            return SimpleNamespace(id="g1")

        def retrieve(self, bid):
            return SimpleNamespace(id=bid, processing_status="ended")

        def results(self, bid):
            msg = SimpleNamespace(content=[SimpleNamespace(type="text", text="## The short version\nKings.")])
            return [SimpleNamespace(custom_id=r["custom_id"], result=SimpleNamespace(type="succeeded", message=msg))
                    for r in sent["r"]]

    monkeypatch.setattr(analyze.anthropic, "Anthropic", lambda: SimpleNamespace(messages=SimpleNamespace(batches=Batches())))
    from trivia_tutor.config import Settings

    assert "submitted batch g1 with 1 requests" in analyze.guides(Settings())
    assert "Pavlovs" in sent["r"][0]["params"]["messages"][0]["content"]
    assert "1 succeeded" in analyze.guides(Settings())
    assert (fake_site / "stats" / "guides" / "history--royalty-and-monarchs.md").read_text().startswith("## The short")
    assert "nothing to do" in analyze.guides(Settings())  # up to date, so nothing is resent
