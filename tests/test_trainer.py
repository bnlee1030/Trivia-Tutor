import json

import pytest

from trivia_tutor import analyze, archive, sorter, trainer
from trivia_tutor.archive import Row


def row(clue, answer, value="200", rnd="J", date="2020-01-01", cat="ROYALS", dd=False):
    return Row(1, date, rnd, cat, value, dd, clue, answer)


def test_parse_lessons():
    a, b = trainer.parse_lessons("# One\nid: one\ntopics: x/y, x/z\nabout: First.\n\n**Rome** and ***Hamlet***, then **rome**.\n\n"
                                 "# Two\nid: two\narea: Skills\ntopics: x/y\nabout: Second.\n\n## Part\n- ***M\\*A\\*S\\*H***\n")
    assert (a.id, a.topics, a.terms) == ("one", ["x/y", "x/z"], ["Rome", "Hamlet"])  # each answer once
    assert (b.title, b.area, b.terms) == ("Two", "Skills", ["M*A*S*H"])


def test_matching_names_and_context():
    m = trainer.Matcher(["Abraham Lincoln", "Guy Fawkes", "Agincourt", "a horse", "Shakespeare", "Henry VIII", "Anne Boleyn"])
    assert m("abraham lincoln") == m("lincoln") == "Abraham Lincoln"
    assert m("william shakespeare") == "Shakespeare"
    assert m("horse") == "a horse" and m("horse", same_topic=False) is None
    assert m("guy fawkes", same_topic=False, same_area=False) == "Guy Fawkes"
    assert m("agincourt", False, True) == "Agincourt" and m("agincourt", False, False) is None
    assert m("viii") == "Henry VIII" or m("viii") is None
    assert trainer.Matcher(["John Adams", "Samuel Adams"])("adams") is None  # could be either


@pytest.mark.parametrize("r, level", [
    (row("c", "a"), 1), (row("c", "a", "1000"), 5), (row("c", "a", "100", date="1995-01-01"), 1),
    (row("c", "a", "400", "DJ"), 2), (row("c", "a", "", "FJ"), 5), (row("c", "a", "3000", dd=True), 3)])
def test_levels_match_the_app(r, level):  # same cases as tests/js/srs.test.mjs
    assert trainer.clue_level(r) == level


def test_picture_and_clip_clues_are_left_out():
    assert trainer.text_only(row("This queen of Scots lost her head in 1587", "Mary"))
    for bad in ("The bird seen here is this flightless one", "(Sarah of the Clue Crew reports from Rome.) This river",
                "[audio clue] Name this composer, a favorite", "Listen to this composer's best-known waltz"):
        assert not trainer.text_only(row(bad, "Mary")), bad


def test_build(tmp_path, monkeypatch):
    rows = [row(f"This king had six wives, fact number {i}", "Henry VIII", str(200 * (1 + i % 5))) for i in range(6)]
    rows += [row(f"She reigned for over sixty years, fact {i}", "Queen Victoria") for i in range(4)]
    topic = "history/royalty-and-monarchs"
    data = tmp_path / "data"
    src = tmp_path / "lessons"
    src.mkdir()
    (src / "a.md").write_text(f"# Kings\nid: kings\ntopics: {topic}\nabout: K.\n\n**Henry VIII**, **Victoria** and **Zog**.\n")
    monkeypatch.setattr(analyze, "DATA", data)
    monkeypatch.setattr(trainer, "LESSONS_SRC", src)
    monkeypatch.setattr(archive, "iter_rows", lambda: iter(rows))
    monkeypatch.setattr(sorter, "load_topics", lambda: [topic] * len(rows))
    result = trainer.build()
    assert result["clues_covered"] == 10 and result["unmatched"] == {"kings": ["Zog"]}
    lesson = json.loads((data / "lessons" / "kings.json").read_text())
    assert lesson["counts"] == {"Henry VIII": 6, "Victoria": 4} and lesson["area"] == "History"
    assert {c[1] for c in lesson["practice"][:2]} == {"Henry VIII", "Queen Victoria"}  # goes round the answers
    assert lesson["practice"][0][7] == 0  # which of the lesson's topics the clue belongs to
    assert len(json.loads((data / "practice" / "history--royalty-and-monarchs.json").read_text())) == 10


def test_the_real_lessons_are_well_formed():
    lessons = trainer.load_lessons()
    trainer.check_lessons(lessons, analyze.subtopics())
    assert len(lessons) >= 80
    for x in lessons:
        assert x.about and "**" not in x.about, x.id
        assert all(line.count("**") % 2 == 0 for line in x.body.splitlines()), f"{x.id}: unbalanced bold"
