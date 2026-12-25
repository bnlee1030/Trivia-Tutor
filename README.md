# Trivia Tutor

A trivia trainer for your phone, built on 544,110 real Jeopardy! clues. It's a web app you install on your home screen.

**How it's organised.** You *learn* by subject, because facts stick when they sit next to related ones. You *practise* mixed, because a real board jumps between subjects. What comes next is chosen by how often Jeopardy! asks about something and how often you miss it.

- **Today.** A short daily plan: review your misses, read one lesson, take a 10-clue mixed quiz.
- **Learn.** 80 written lessons across 17 subject areas: world capitals, monarchs, Bible stories, Shakespeare, presidents, painters, movies, food, the elements and so on.
  - Tap a bold answer to see how often it's been asked, its giveaway words and real clues.
  - Each lesson ends with a quiz on real clues. Anything you miss becomes a flashcard.
  - The areas and lessons are ranked by how much they come up, and every topic in each area is listed with its clue count.
  - *Abridged* (the other half of Learn) is for things you'll never watch, read or hear. TV has full overviews and quizzes for 19 big shows, and short entries for 829 more. Movies has short entries for the 20 to 30 most important films of each year from 1930 to 2026, plus some silents, 2,466 in all. Books has 971 short entries, from Gilgamesh to 2024, by shelf and by author. Stage has 1,066 plays, musicals, operas and ballets, from the Greeks to 2025, by shelf and by writer or composer. The rest work the same way: 402 poems and nursery rhymes, 423 paintings and sculptures, 510 albums, 233 classical pieces, 274 video games, comics and board games, 915 songs, 369 myths and legends, 272 tales and short stories, and 692 ads and slogans. All are searchable by title, person or character. The text lives in `abridged/`, with a folder per category. Edit it, then run `trivia-tutor abridged`. See `abridged/README.md`.
  - *Crash courses* sit behind the underlined answers in a lesson: what it is, the plot or life story, and every past clue it answered. Every lesson has them. The text lives in `crash/`. Edit it, then run `trivia-tutor crash`. See `crash/README.md`.
- **Pop.** Bar trivia, kept separate from the Jeopardy! material: 26 categories of movies, TV, music, celebrities, brands, New York and more.
  - *Trivia night* is five rounds of four questions. Each category also has a cheat sheet and its own quiz.
  - Scores here don't affect which Jeopardy! lessons come up, but anything you miss joins the same flashcard review.
  - The questions live in `pop/*.md`. Edit them, then run `trivia-tutor pop`. *Pop culture this year* covers 2026 and needs a refresh each year.
- **Practice.** Mixed quizzes, quizzes by subject (weakest first) and the flashcard decks below.

Also in the app:

- **Topic library.** Look up anything (*The Office*, *Tudors*, *cassowary*) or browse a topic tree: Science & Nature › Birds › Flightless birds › Cassowary. Every topic page has:
  - **Notes:** a trivia-ready fact sheet Claude writes in a few seconds and saves to your library.
  - **On Jeopardy!:** every past clue that mentions it, with the answer hidden until you tap.
  - **Go deeper:** subtopics you can drill into. Tap ✨ Suggest for ideas, or add your own.
- **Jeopardy! games.** The latest game, or any game back to 1984. You can view every clue as flashcards. New games are added automatically every morning.
- **Flashcards with spaced repetition** (in Practice). Cards come back just before you'd forget them.
  - **Jeopardy! clues by subject:** every real clue, filed under a plain subject (Shakespeare, US Presidents, World Capitals…) whatever the category was called. You start on the $200 row. Each level unlocks only once you know 80% of the core of the level below, and within a level the answers Jeopardy! repeats most come first.
  - **Memorize:** 16 hand-checked decks (938 cards) for the lists you simply have to know: US state capitals, world capitals, presidents in order, chemical elements, rivers, state nicknames, Shakespeare, Greek and Roman mythology, kings and queens of England, constitutional amendments, operas, classic books, animal names, anniversaries and birthstones, the Greek alphabet, geography superlatives. Most can also quiz you in reverse.
  - **Make a deck for any list** with Claude (Oscar Best Picture winners, Books of the Bible, …).
  - **Your own decks:** tap ☆ on any revealed clue to save it to Favorites, or "+ Deck" to file it in a deck you name. Your progress and decks sync across devices through your library.
- **What Jeopardy! asks** (in Learn). Built from the whole J-Archive:
  - **Rankings:** the most important topics (recent seasons weighted higher), the most frequent categories, and the most frequent answers.
  - **Pavlovs:** clue words that almost always point to one answer, such as *Mercutio* → *Romeo and Juliet* or *Elsinore* → *Hamlet*. They're calculated from every archived clue, and you can search the full list.
  - **A page for each topic,** such as *Shakespeare* or *Royalty & Monarchs*. It has:
    - a study guide Claude writes from the data: what to know cold, the Pavlovs, how the clues are worded, and a study checklist
    - a cheat sheet of the answers Jeopardy! keeps coming back to, each with its trigger words and real example clues

The podcast features are paused for now. See `podcast/README.md` for what they did and how to bring them back.

## How it fits together

Everything is free and runs on GitHub. There's no server to pay for.

| Piece | Where it runs |
|---|---|
| The app (`docs/`) | GitHub Pages, installed on your phone's home screen |
| Notes and subtopic suggestions | Claude, called directly from your phone with your API key |
| Your library (notes, subtopics) | JSON files on the repo's `library` branch, so they sync across devices |
| Clue archive (`docs/data/archive/`) | Loaded once from a downloaded dataset (*Archive import*). After that, a daily job pulls only new games from J-Archive (*Archive sync*). One file per season. |
| Study guide (`docs/data/stats/`) | GitHub Actions: every clue is sorted into one of 126 topics by a small text classifier (`trivia_tutor/sorter.py`, free), then the statistics and Pavlovs are calculated. With an Anthropic key, Claude also writes a study guide per topic. |
| Lessons (`lessons/*.md`) | Plain text you can edit. `trivia-tutor archive trainer` ties each **bold** answer to real clues and builds the lesson and quiz files in `docs/data/lessons/` and `docs/data/practice/` (free) |

## Setup (about 15 minutes, once)

1. **Merge into `main`.** GitHub only runs scheduled jobs and "Run workflow" from the default branch.
2. **Add repository secrets.** Go to Settings → Secrets and variables → Actions → *New repository secret*:
   - `ANTHROPIC_API_KEY` from https://platform.claude.com. Claude writes the optional study guides.
3. **Turn on GitHub Pages.** Go to Settings → Pages → *Deploy from a branch* → `main`, folder `/docs`.
4. **Finish loading the history (once).** The clue archive is already in the repo: 544,110 clues from seasons 1–42 (September 1984 to July 2026), imported from the fan-compiled [jeopardy_clue_dataset](https://github.com/jwolle1/jeopardy_clue_dataset). The topics, statistics, lessons and quizzes are already built.

   Go to Actions → *Archive import* → *Run workflow* and leave the form empty. The study guides are the slow part (Claude's half-price batch jobs):
   - downloads the newer games (season 43 onward) from J-Archive
   - sorts the new clues into topics and rebuilds the statistics, lessons and quizzes
   - writes the topic study guides, if you've added an Anthropic key

   After that, *Archive sync* runs every morning and adds only new games. To refresh from a newer dataset release later, put its file in `imports/` (or paste its link into the workflow form) and run *Archive import* again; dates already in the archive are skipped.

5. **Install the app on your phone.**
   - Open **https://bnlee1030.github.io/Trivia-Tutor/** in Safari, tap Share → **Add to Home Screen**. On Android, use Chrome → *Install app*.
6. **Connect the app.** Open the app, tap ⚙︎ in the top corner, and paste in:
   - **A GitHub token**, so the app can save your library.
     - Create a [fine-grained token](https://github.com/settings/personal-access-tokens/new) with access to *only this repository*.
     - Set **Contents** to read & write.
   - **Your Anthropic API key**, for notes.
   - Both stay on the phone and are only sent to GitHub and Anthropic.
   - Your notes, decks and study progress are saved to the `library` branch. **This repo is public, so anyone can read them.** Without a GitHub token they stay on the phone.
7. **Download the clue archive** (Settings → Clue archive) once it's built. This lets topic pages search every past clue, even offline. The full archive is about 80 MB as plain text and much less over the wire.

### Optional repository variables

These go under Settings → Secrets and variables → Actions → *Variables*.

| Variable | What it does | Default |
|---|---|---|
| `CLAUDE_MODEL` | Model for the study guides | `claude-opus-5-5` |
| `CLASSIFY_MODEL` | Overrides the model for the study guides only | same as `CLAUDE_MODEL` |

## Cost (rough estimates)

- **Notes:** a few cents each.
- **Lessons, quizzes, topic sorting:** free. No API calls.
- **Topic study guides:** about 120 guides, a few dollars in total. Each is rewritten only when its topic's top answers change, and no more than every 90 days.
- **Hosting:** GitHub Pages and Actions are free for public repos.

## Running locally

```bash
pip install -e '.[dev]'
export ANTHROPIC_API_KEY=...

trivia-tutor archive import ~/Downloads/jeopardy.zip   # one-time history load
trivia-tutor archive sync                    # new games from J-Archive (--backfill to fill older gaps)
trivia-tutor archive search cassowary
trivia-tutor archive sort && trivia-tutor archive stats && trivia-tutor archive trainer   # free, about 2 minutes
trivia-tutor archive trainer unmatched       # also list taught answers that no clue has used
trivia-tutor pop                              # rebuild the Pop tab after editing pop/*.md
trivia-tutor archive guides --wait 60        # optional, uses your Anthropic key
pytest
node --test tests/js/*.mjs                  # scheduler, lesson order, quizzes, sync, archive search
python3 scripts/make_decks.py               # rebuild the built-in memorization decks after editing them

python3 -m http.server -d docs 8000          # the app, at http://localhost:8000 (set the repo in Settings)
```

## Notes

- Topic sorting is automatic and not perfect. On category names it hadn't seen, it picked the exact topic 75% of the time and the right area 85% of the time, so rankings are reliable but a single clue can be filed oddly.
- J-Archive is run by volunteers, which is why the history comes from a one-time dataset import. The daily sync only checks the latest two seasons, makes one request every 1.5 seconds, and skips any date already in the archive.
- Clue data comes from J-Archive and is presented for personal study. *Jeopardy!* is a trademark of its owners, and this project isn't affiliated with the show.
- The repo has to stay public: GitHub Pages needs it.
