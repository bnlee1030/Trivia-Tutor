# Crash courses

The page behind each underlined answer in a lesson. One folder per lesson, named after its file in `lessons/`; the files
inside are only there to keep things a readable size. Run `trivia-tutor crash` after editing (free, no API calls). It
adds every past clue from the archive and writes `docs/data/crash/`.

```
# Tom Sawyer                         exactly as underlined in the lesson
title: The Adventures of Tom Sawyer  only if the page should be called something else
about: *novel*, Mark Twain, 1876     one line for the cover
related: Mark Twain; Huckleberry Finn
only: Twain|\[Tom Sawyer\]           only if the answer means other things too: keep clues that match
not: Rush                            and drop clues that match

The short version, then the rest.
```

`only` and `not` are regular expressions, tested against `the clue [the answer]`.

In the text: `## Heading`, `- clue words | answer`, `**key word**` (becomes a link if it has its own page), `*title*`,
`***title that is also a key word***`, and `**Label.**` to open a paragraph.

Length follows how often the answer has come up: 50 clues or more gets the full treatment, 25 to 49 a few short
paragraphs, and fewer than that a few sentences.
