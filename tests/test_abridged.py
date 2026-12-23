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


def test_the_book_data_matches_the_text():
    data = json.loads((abridged.OUT / "books.json").read_text(encoding="utf-8"))
    books = data["books"]
    assert [b["key"] for b in books] == [b["key"] for b in abridged.load_books()]
    assert {b["shelf"] for b in books} == set(data["shelves"])
    assert all(b["text"] and (b["by"] in b["about"]) for b in books)
    assert sum(a["books"] for a in data["authors"]) == sum(b["by"] not in ("", "Anonymous") for b in books)


def test_books_link_to_the_right_crash_course():
    terms = abridged.book_terms(abridged.load_books())
    assert terms["great-expectations"] == "great-expectations"
    assert terms["the-invisible-man"] != terms["invisible-man"]  # Wells and Ellison
    pages = {r[0]: r[2] for r in json.loads((abridged.OUT.parent / "crash" / "find.json").read_text(encoding="utf-8"))}
    assert not [k for k, id_ in terms.items() if re.match(r"(Film|Movie|Musical|TV)", pages[id_])]


def test_the_stage_data_matches_the_text():
    data = json.loads((abridged.OUT / "stage.json").read_text(encoding="utf-8"))
    works = data["books"]
    assert [w["key"] for w in works] == [w["key"] for w in abridged.load_books(abridged.STAGE)]
    assert {w["shelf"] for w in works} == set(data["shelves"])
    names = {a["name"] for a in data["authors"]}
    assert all(w["text"] and set(w.get("who", [])) <= names for w in works)
    assert not names & {"", "various songwriters"}


def test_stage_works_link_to_the_right_crash_course():
    terms = abridged.stage_terms(abridged.load_books(abridged.STAGE))
    pages = {r[0]: r[2] for r in json.loads((abridged.OUT.parent / "crash" / "find.json").read_text(encoding="utf-8"))}
    assert set(abridged.STAGE_PAGES.values()) <= set(terms.values())
    assert set(filter(None, abridged.NAME_PAGES.values())) <= set(pages)
    assert terms["faust-1808"] != terms["faust-1859"]  # Goethe and Gounod
    assert "copenhagen-1998" not in terms and "spartacus-1956" not in terms  # the city and the man
    people = {a["name"]: a.get("term") for a in json.loads((abridged.OUT / "stage.json").read_text(encoding="utf-8"))["authors"]}
    assert people["Giuseppe Verdi"] == "verdi" and people["Robert E. Lee"] is None  # the playwright, not the general


@pytest.mark.parametrize("name", abridged.LIBRARIES)
def test_the_other_libraries_match_their_text(name):
    data = json.loads((abridged.OUT / f"{name}.json").read_text(encoding="utf-8"))
    works, lib = data["books"], abridged.LIBRARIES[name]
    assert [w["key"] for w in works] == [w["key"] for w in abridged.load_books(abridged.SRC.parent / name)]
    assert {w["shelf"] for w in works} == set(data["shelves"])
    names = {a["name"] for a in data["authors"]}
    assert all(w["text"] and set(w.get("who", [])) <= names for w in works)
    linked = {x.get("term") for x in works + data["authors"]}
    pages = {r[0] for r in json.loads((abridged.OUT.parent / "crash" / "find.json").read_text(encoding="utf-8"))}
    assert linked - {None} <= pages
    assert {p for p in [*lib["pages"].values(), *lib["people"].values()] if p} <= linked  # no exception is out of date
    assert json.loads((abridged.OUT / "counts.json").read_text(encoding="utf-8"))[name] == len(works)


def test_namesakes_in_the_other_libraries():
    get = lambda name, part: {x.get("key") if part == "books" else x["name"]: x.get("term") for x in json.loads((abridged.OUT / f"{name}.json").read_text(encoding="utf-8"))[part]}
    art = get("art", "books")
    assert art["the-last-supper-1498"] == "last-supper" and art["the-last-supper-1594"] is None  # Leonardo and Tintoretto
    assert "the-kiss-1908-klimt" in art and "the-kiss-1908-brancusi" in art
    assert get("albums", "authors")["Parliament"] is None  # not the owls
    assert get("poems", "books")["ulysses-1842"] is None  # not the novel


def test_joint_credits_are_split():
    assert abridged.album_people("Simon & Garfunkel") == ["Simon & Garfunkel"]
    assert abridged.album_people("John Lennon and Yoko Ono") == ["John Lennon", "Yoko Ono"]
    assert abridged.makers("Alfred, Lord Tennyson") == ["Alfred, Lord Tennyson"]
    assert abridged.people("Leonard Bernstein, Comden and Green") == ["Leonard Bernstein", "Comden and Green"]
    assert abridged.people("Rodgers and Hammerstein") == ["Rodgers and Hammerstein"]
    assert abridged.people("George and Ira Gershwin") == ["George Gershwin", "Ira Gershwin"]
    assert abridged.people("various songwriters") == []


def test_book_headings():
    assert abridged.last_name("Ursula K. Le Guin") == "Le Guin"
    assert abridged.last_name("Émile Zola") == "Zola"
    assert abridged.last_name("Horatio Alger Jr.") == "Alger"
    assert abridged.last_name("Homer") == "Homer"
    assert abridged.last_name("Hans Holbein the Younger") == "Holbein"
    assert abridged.filed_under("Vincent van Gogh", "art") == "van Gogh"
    assert abridged.filed_under("The Rolling Stones", "albums") == "Rolling Stones"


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
