import json
import re

import pytest

from trivia_tutor import abridged


def test_the_app_data_matches_the_text():
    big, short = abridged.load()
    index = json.loads((abridged.OUT / "index.json").read_text(encoding="utf-8"))["shows"]
    assert len(index) == len(big) + len(short)
    assert {s["id"] for s in index if "id" in s} == {s["id"] for s in big}
    # addresses are shared by big shows (id) and short entries (key), so they can't clash
    assert not {s["id"] for s in big} & {s["key"] for s in index if "id" not in s}


def test_the_movie_data_matches_the_text():
    films = json.loads((abridged.OUT / "films.json").read_text(encoding="utf-8"))["films"]
    assert [f["key"] for f in films] == [f["key"] for f in abridged.load_films()]
    assert len({f["key"] for f in films}) == len(films)
    per_year = abridged.Counter(f["year"] for f in films)
    assert [y for y in range(1930, 2027) if not 20 <= per_year[y] <= 30] == []
    assert all(f["text"] and " by " in f["about"] for f in films)


def test_movie_headings():
    assert abridged.film_about("Drama, French", "Jean Renoir") == "French drama by Jean Renoir"
    assert abridged.film_about("Western, Italian", "Sergio Leone") == "Italian Western by Sergio Leone"
    assert abridged.film_key("Amélie", "2001") == "amelie-2001"
    assert abridged.film_key("Ocean's Eleven", "1960") == "oceans-eleven-1960"


def test_every_big_show_has_a_quiz_and_a_spine():
    look = (abridged.archive.ROOT / "docs/js/look.js").read_text(encoding="utf-8")
    for s in abridged.load()[0]:
        page = json.loads((abridged.OUT / "shows" / f"{s['id']}.json").read_text(encoding="utf-8"))
        assert len(page["clues"]) == 10 and page["quick"] and page["deep"]
        assert re.search(rf'"id": "{s["id"]}"', look)
        assert (abridged.archive.ROOT / f"docs/art/show-{s['id']}.webp").exists()


def test_bad_lines_are_caught():
    with pytest.raises(ValueError):
        abridged.parse_short("# Taxi | Sitcom\n@ Alex Rieger", "x.md")


def test_quotes():
    assert abridged.curl("\"It's 'em,\" in the '90s") == "“It’s ’em,” in the ’90s"
