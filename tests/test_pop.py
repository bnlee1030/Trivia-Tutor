import json

import pytest

from trivia_tutor import analyze, pop

GOOD = "# Quotes\nid: q\ngroup: Movies\nicon: x\nabout: A.\nask: Name the movie\n\n- **Note**\n\n### Easy\n- \"I'll be back\" | The Terminator | 1984\n### Hard\n- Who made it? | James Cameron\n"


def test_parse():
    [c] = pop.parse(GOOD)
    assert (c["id"], c["ask"], c["notes"]) == ("q", "Name the movie", "- **Note**")
    assert c["questions"] == [['"I\'ll be back"', "The Terminator", 1, "1984"], ["Who made it?", "James Cameron", 3]]
    pop.check([c])


@pytest.mark.parametrize("bad, message", [
    (GOOD.replace("Who made it?", "Who is James Cameron?"), "gives away"),
    (GOOD.replace("ask: Name the movie\n", ""), "no 'ask:' line"),
    (GOOD + GOOD, "used twice")])
def test_check_catches_mistakes(bad, message):
    with pytest.raises(ValueError, match=message):
        pop.check(pop.parse(bad))


def test_missing_answer_is_an_error():
    with pytest.raises(ValueError, match="expected"):
        pop.parse(GOOD + "- No answer here\n")


def test_real_questions_are_sound_and_the_app_file_is_up_to_date():
    cats = pop.load()
    pop.check(cats)
    for c in cats:
        assert len(c["questions"]) >= 25 and {q[2] for q in c["questions"]} == {1, 2, 3}, c["title"]
    built = json.loads((analyze.DATA / "pop.json").read_text(encoding="utf-8"))
    assert built == {"categories": cats}, "run: trivia-tutor pop"
