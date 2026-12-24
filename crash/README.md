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
any: Alaska|gold                     only if one-word clues get sorted under other topics: count those that match too
nolink: Emma                         only if a bold word here would link to the wrong page
namesake: yes                        only if the name is a common one: other pages link here only if one names the other
id: beatrice-dante                   only if another page in the subject already has the same name

The short version, then the rest.
```

`only` and `not` are regular expressions, tested against `the clue [the answer]`. So is `any`, but against the clue alone.
A one-word answer normally counts only when the clue was sorted under the lesson's own topic or subject. `any: .` takes
every clue with that answer, for a word that has just one meaning.

An answer taught in two lessons of a subject is written up once, and both lessons open that page. If it means something
else in the second lesson, write it there too, with an `id`. `related` can name any page in the subject, by its term or
its id.

In the text: `## Heading`, `- clue words | answer`, `**key word**` (becomes a link if it has its own page; one in
small letters, like **cat**, only between related pages), `*title*`,
`***title that is also a key word***`, and `**Label.**` to open a paragraph.

Length follows how often the answer has come up: 50 clues or more gets the full treatment, 25 to 49 a few short
paragraphs, and fewer than that a few sentences.
