# Abridged

Overviews of shows, films, books, stage works, poems, art, albums, classical music, games, songs, myths, tales and ads, for answering trivia about things you'll never watch, read or hear.
There is a folder per category: `tv/`, `film/`, `books/`, `stage/`, `poems/`, `art/`, `albums/`, `classical/`, `games/`, `songs/`, `myths/`, `tales/` and `ads/`.

Big shows get a file each, in the format below. Other shows, and everything in the other folders, use the compact format further down.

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

## Movies

`film/` has a file per decade, with the 20 to 30 most important films of each year from 1930 and a few from the silent era. All are short.

```
## 1994
# Title | Genre | Director
One to three sentences: the plot, the hook, the famous line and any big Oscars, with **likely answers** in bold.
@ Character = Actor; Another character = Another actor, who won an Oscar
- clue | answer
```

- Put the most important films of a year first.
- For films from outside the U.S., add the place to the genre: `Drama, French`.
- Two films can share a title if the years differ.
- The year is the first release, so an Oscar can belong to the next year. "The Hurt Locker" is under 2008, for example.

The films were chosen by how often they come up in the clue archive, their Oscars, and how many people saw them.
Directors and cast lists were checked against data from [TMDB](https://www.themoviedb.org/). This product uses the TMDB data but is not endorsed or certified by TMDB.
The plots, quotes and award notes were written from memory for films up to 2025. Names, years, credits and awards were then checked against Wikipedia (a May 2026 copy). Plot details and quotes were only partly checked, so fix any that look wrong.

## Books

`books/` has a file per shelf. The first line, `## Shelf name`, is what the app shows, and the files' order is the shelves' order.

```
# Title | Genre, Place | Author | Year
One to four short sentences: the plot with its ending, the setting, the famous line, with **likely answers** in bold.
@ Character = who they are; Another character = who they are
- clue | answer
```

- Books sort by year on their shelf, so the order within a file doesn't matter. The year can be `about 750 BC`.
- The place is for books from outside the shelf's country. Leave it out where the shelf already says it.
- Write `unknown` for the author of an anonymous old book.
- A book links to its crash course when a page has the same title and names the author. If the course uses another title, add it to `OTHER_TITLES` in `trivia_tutor/abridged.py`.

The books were chosen by how often they come up in the clue archive, plus well-known recent ones and prize winners.
Most titles and authors were checked against a public Goodreads dataset, and years against the crash courses where there is one.
The plots, characters and quotes were written from memory. Names, years, credits and awards were then checked against Wikipedia (a May 2026 copy). Plot details and quotes were only partly checked, so fix any that look wrong.

## Stage

`stage/` has plays, musicals, operas and ballets. It works just like `books/`, with a file per shelf and the same headings:

```
# Title | Genre, Place | Playwright, composer or team | Year
```

- The year is the first staging anywhere, so it can be earlier than Broadway's.
- Two works can share a title if the years differ, such as the play, the opera and the ballet of "Romeo and Juliet".
- Joint credits are split, so each person gets a page: `Jule Styne and Stephen Sondheim`. Pairs known as one name, such as Rodgers and Hammerstein, stay together. They're listed in `TEAMS` in `trivia_tutor/abridged.py`.
- Write `various songwriters` for a show made of many people's hits.
- Put the big songs in the text, in bold and quotes, and use `@` for characters or the actors who made the parts famous.
- A work links to its crash course when a page has the same title and says it's a play, musical, opera or ballet. For other pages, add the title to `STAGE_PAGES`. People are matched by full name, with exceptions in `NAME_PAGES`.

The works were chosen by how often they come up in the clue archive, plus Pulitzer and Tony winners and recent hits.
The text was written from memory. Years and credits were compared with the archive's clues where a clue gives them. Names, years, credits and awards were then checked against Wikipedia (a May 2026 copy). Plot details and quotes were only partly checked, so fix any that look wrong.

## Poems, art, albums, classical music and games

These five folders also work like `books/`: a file per shelf, and `# Title | Genre, Place | Maker | Year` headings.

- `poems/` has nursery rhymes too, and books of poems. Epics that read like stories, such as "The Odyssey", are in `books/`.
- `art/` has paintings, sculpture and monuments. Say where the work hangs, in bold if clues ask for it.
- `albums/` gives the hits in bold and quotes, then the cover or the story. The genre is one or two words, with no place.
- `classical/` leaves operas and ballets to `stage/`.
- `games/` has video games, comic books, comic strips, and board and card games. The maker can be a company.
- Two works can share a title if the year or the maker differs. Rodin, Klimt, Munch and Brancusi all have a "Kiss".
- Links to crash courses are set in `LIBRARIES` in `trivia_tutor/abridged.py`. Titles and names are matched when the page's description fits the category, and exceptions go in `pages` and `people`. `None` means no link.
- Bands have "and" in their names, so album credits are split only for the pairs listed in `album_people`.

To add another library, make the folder, add it to `LIBRARIES`, and add it to `LIBS` in `docs/js/abridged.js`. That gives it pages, a card and search.

The works were chosen by how often they come up in the clue archive, plus well-known recent ones.
The text was written from memory. It was compared with the archive's clues that name each title. Names, years, credits and awards were then checked against Wikipedia (a May 2026 copy). Plot details and quotes were only partly checked, so fix any that look wrong.

## Songs, myths, tales and ads

These work the same way.

- `songs/` files each song under the singer people know it by, and the text names the writer. Write a guest as `Queen with David Bowie`, so both get a page. Describe the words and don't quote more than a phrase, since lyrics are under copyright. Songs from shows are in `stage/`.
- `myths/` and `ads/` can leave out the maker and the year: `# Medusa | Monster, Greek`. Undated entries come first on their shelf: myths in the order you write them, brands in alphabetical order. The `loose` setting in `LIBRARIES` allows it.
- `tales/` has fairy tales, fables and short stories. Some famous stories, such as "The Lottery" and "The Tell-Tale Heart", are in `books/`.
- `ads/` files brands by name, with slogans and mascots in the text. Commercials, causes and political slogans have shelves of their own.
