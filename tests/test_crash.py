import json
import re

import pytest

from trivia_tutor import analyze, archive, crash, trainer
from trivia_tutor.trainer import someone_else

DATA = archive.ROOT / "docs" / "data"


def test_someone_else():
    for answer, term in [("(John) Irving", "Washington Irving"), ("(Arthur) Miller", "Daisy Miller"), ("(Anthony) Eden", "East of Eden"),
                         ("(Booker T.) Washington", "George Washington"), ("(George) Washington", "Martha Washington")]:
        assert someone_else(answer, term), answer
    for answer, term in [("(Washington) Irving", "Washington Irving"), ("Irving", "Washington Irving"), ("(H.) James", "Henry James"),
                         ("(James Earl) Carter", "Jimmy Carter"), ("(Joe) McCarthy", "Joseph McCarthy"), ("(Émile) Zola", "Emile Zola"),
                         ("(Mt.) Ararat", "Mount Ararat"), ("(William) Clark", "Lewis & Clark"), ("(Alfred Joyce) Kilmer", "Joyce Kilmer"),
                         ("(the) Pequod", "the Pequod"), ("(electric) current", "Alternating current")]:
        assert not someone_else(answer, term), answer


def test_parse_catches_mistakes():
    good = "# A\nabout: novel\nrelated: B; C\n\nText **key**.\n- clue | answer\n"
    assert crash.parse(good, "x.md")[0]["related"] == ["B", "C"]
    for bad in ("# A\n\nNo about line.", "# A\nabout: x\ncolour: red\n\nText.", "# A\nabout: x\n\nOpen **key.", "# A\nabout: x\n\n- no answer"):
        with pytest.raises(ValueError):
            crash.parse(bad, "x.md")


def test_names_in():
    page = crash.parse("# Tom\nabout: x\n\nWith **Becky Thatcher**, ***Tom Abroad*** and **a fence**.\n- Villain | *Injun Joe*\n", "x.md")[0]
    assert crash.names_in(page) == ["Becky Thatcher", "Injun Joe", "Tom Abroad"]


def test_every_lesson_with_pages_is_complete():
    index = json.loads((DATA / "crash" / "index.json").read_text(encoding="utf-8"))
    lessons = {x.id: x for x in trainer.load_lessons()}
    for lesson_id, pages in crash.load().items():
        counted = json.loads((DATA / "lessons" / f"{lesson_id}.json").read_text(encoding="utf-8"))["counts"]
        assert {p["term"] for p in pages} <= set(lessons[lesson_id].terms)
        assert {analyze.norm_answer(t) for t in counted} <= set(index["lessons"][lesson_id])
        assert all(index["lessons"][lesson_id][analyze.norm_answer(p["term"])] == p["id"] for p in pages)
    filtered = {p["id"] for pages in crash.load().values() for p in pages if "only" in p or "not" in p}
    for page_id, title in index["titles"].items():
        page = json.loads((DATA / "crash" / "pages" / f"{page_id}.json").read_text(encoding="utf-8"))
        assert re.fullmatch(r"[a-z0-9-]+", page_id) and page["title"] == title
        assert page["clues"] or page_id in filtered, f"{title} has no clues"
        dates = [c[2] for c in page["clues"]]
        assert dates == sorted(dates, reverse=True)
        assert all(to in index["titles"] and to != page_id for to, _ in page["related"])


def test_a_common_first_name_links_only_between_related_pages():
    def links(x):
        return json.loads((DATA / "crash" / "pages" / f"{x}.json").read_text(encoding="utf-8"))["links"].values()
    assert "gertrude" in links("hamlet") and "gertrude" not in links("sons-and-lovers")


def test_any_counts_clues_sorted_under_other_topics():
    def clues(x):
        return json.loads((DATA / "crash" / "pages" / f"{x}.json").read_text(encoding="utf-8"))["clues"]
    assert len(clues("nome-iditarod")) >= 15 and len(clues("spoonerism")) >= 8


def test_a_name_with_two_pages():
    def links(x):
        return json.loads((DATA / "crash" / "pages" / f"{x}.json").read_text(encoding="utf-8"))["links"]
    assert links("mississippi-river")["ohio"] == "ohio-river"  # its own lesson comes first
    assert links("ozarks")["missouri"] == "missouri-state"
