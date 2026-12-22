# Abridged

Overviews of shows, films, books and stage works, for answering trivia about things you'll never watch or read.
One file per title, in a folder per category (`tv/` so far; `film/`, `books/` and `stage/` would follow the same format).

## Format

- `# Title`, then `id:` and `about:` lines, then the text.
- `### Name | Actor` starts an entry about a person. Under "Season by season" it's `### Season 1 | 1994–95`.
- `- clue | answer` is a row in a cheat sheet.
- `**bold**` marks an answer, as in the app's lessons.
- Everything before `# Going deeper` is the quick read, about 5 minutes. It should cover most past clues on its own.
- Long-running shows, film series and big novels get a "Going deeper" part. Single films, plays and operas usually don't need one.

## Writing one

Start from the archive, not from a plot summary: read the past clues about the title and make sure the page answers them.
Clues mostly want characters, actors, catchphrases, settings and one odd detail from a famous episode.

## How much to write per show

The length follows how often a show turns up in the clue archive.

| Tier | Where | Length | Shows |
| --- | --- | --- | --- |
| In depth | `tv/<show>.md` | 600 to 1,300 words, with a "Going deeper" half and a quiz | 19 |
| Medium | `tv/medium.md` | about 150 words | 46 |
| Brief | `tv/brief/<group>.md` | about 30 to 60 words: plot, cast, one or two clues | 783 |

The medium and brief files share a compact format:

```
# Title | genre, network, years
A sentence or two of plot, with **likely answers** in bold.
@ Character = Actor; Another character = Another actor
* Character | Actor | optional note
- clue | answer
```

`@` puts several cast members on one line, and `*` gives each its own line.
Recent shows (2025 and 2026) go stale quickly, so check their dates and awards again before relying on them.

`tv/quizzes.json` holds each big show's ten quiz clues, the coverage note and how often the show has been the answer.
After any edit, run `trivia-tutor abridged` to rebuild `docs/data/abridged/` for the app. A new big show also needs a spine: add it to `SHOWS` in `docs/js/look.js` and put `show-<id>.webp` in `docs/art/`.
