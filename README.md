# Trivia Tutor

A trivia trainer for your phone, built on 544,110 real Jeopardy! clues. It's a web app you install on your home screen.

**How it's organised.** You *learn* by subject, because facts stick when they sit next to related ones. You *practise* mixed, because a real board jumps between subjects. What comes next is chosen by how often Jeopardy! asks about something and how often you miss it.

- **Today.** A short daily plan: review your misses, read one lesson, take a 10-clue mixed quiz, listen to the drill.
- **Learn.** 80 written lessons across 17 subject areas: world capitals, monarchs, Bible stories, Shakespeare, presidents, painters, movies, food, the elements and so on.
  - Tap a bold answer to see how often it's been asked, its giveaway words and real clues.
  - Each lesson ends with a quiz on real clues. Anything you miss becomes a flashcard.
  - The areas and lessons are ranked by how much they come up, and every topic in each area is listed with its clue count.
  - *Abridged* (the other half of Learn) is for TV you'll never watch: full overviews and quizzes for 19 big shows, and short entries for 829 more, searchable by show, actor or character. The text lives in `abridged/tv/`. Edit it, then run `trivia-tutor abridged`. See `abridged/README.md`.
  - *Crash courses* sit behind the underlined answers in a lesson: what it is, the plot or life story, and every past clue it answered. So far all the Geography, History, Religion & Mythology, Literature, Fine Arts, Music, Film, Television, Science & Nature, Technology & Math, Government & Law, Business & Economics, Food & Drink, People & Culture and Sports & Games lessons have them. The text lives in `crash/`. Edit it, then run `trivia-tutor crash`. See `crash/README.md`.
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
  - **🎧 Make podcast:** a conversation between two hosts that teaches the topic, including the answers Jeopardy! has used before.
- **Jeopardy! episodes.** The latest game, or any game back to 1984. You can view every clue as flashcards or turn the game into a podcast. A new episode is also made automatically every weekday morning.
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

Podcasts appear in the app's **Listen** tab and in a regular podcast feed you can follow in Apple Podcasts.

## The Daily Drill (what runs every morning)

A short audio quiz, about 10 minutes, ready around 6am Eastern for the walk to work. One narrator. At each tick you answer out loud, then you hear the answer.

| Segment | What's in it |
|---|---|
| Your flashcards | Cards due today in the app's Practice tab |
| Last night's game | 10 clues spread across the board, easiest first, Final Jeopardy! last |
| Topic of the day | Answers Jeopardy! repeats most in one high-value topic, picked like Study Hall |
| Remember these? | Clues from the drills 1, 3, 7, 14 and 30 days ago: spaced repetition with nothing to tap |
| Pavlov of the day | One trigger word and the answer it points to |
| Recap | Today's answers, rapid-fire |

- **No new game?** On weekends there isn't one, so the drill gives more topic clues instead.
- **Audio only:** clues that need a picture or video are skipped.
- **Cost:** it's **free to run**. The clues and answers come straight from the archive, so no AI writes the drill. The voice is [Piper](https://github.com/OHF-Voice/piper1-gpl), an open-source voice that runs on GitHub's machine.
  - The one optional extra: Claude Haiku adds a one-line memory hook after each answer, about a cent a day. Set the variable `DRILL_HOOKS=0` to turn it off.
- **Other voices:** set the variable `DRILL_TTS` to `kokoro` (more natural, slower to set up), `edge` (Microsoft Edge's voices: excellent, but an unofficial service that could stop working) or `openai` (paid). `DRILL_VOICE` picks the voice:
  - Piper: e.g. `en_US-lessac-medium`, `en_US-ryan-high`
  - Kokoro: e.g. `af_heart`, `am_michael`
  - Edge: e.g. `en-US-AvaMultilingualNeural`, `en-US-AndrewMultilingualNeural`
- **Where to listen:** in the app's Listen tab ("▶ Play today's drill"), or in any podcast app through the feed, with chapters and a transcript.
- **Make one now:** run `trivia-tutor drill`, or use *Make today's drill now* in the Listen tab.

## The two-host podcast (optional)

A longer show with two AI hosts, Maya and Theo. It uses Claude and paid voices, so it isn't on the schedule by default. You can make topic episodes from any topic page, or put these formats back on the schedule.

**The formats** (schedule them in `podcast/show.json`, or run them by hand):

| When | Show |
|---|---|
| e.g. Tue–Sat | **Last night's game** (`jeopardy`), category by category, every correct response |
| e.g. Mon | **Study Hall** (`study-hall`): one high-value topic the curator picks. It favors what ranks high in the study guide, where your flashcards are weakest, and what you've rated up, and skips anything covered in the last 60 days. The episode says why it was picked. |
| e.g. Sun | **The week in review** (`weekly-review`): the week's key answers, connected |

You can also ask for a topic episode on anything, any time, from a topic page.

**Every episode is built from segments**, with original music stings in between (to use your own music, drop `intro.mp3`, `transition.mp3`, `outro.mp3` or `tick.mp3` into `assets/music/`):
- **Cold open:** a hook from today's material.
- **The board / Deep dive:** the teaching.
- **Pavlov Corner:** trigger words from the clue statistics ("if you hear Elsinore, think Hamlet").
- **Play Along:** real clues read aloud, then a few seconds of ticking silence so you can answer before the reveal.
- **From Your Deck:** the flashcards you keep missing in the app, quizzed the same way.
- **Mailbag:** answers to questions you sent from the app's Listen tab.
- **Lightning round and goodbye.**

Segments with nothing to say that day are skipped.

**How each episode is made:**
1. Claude writes the script to the show's editorial standard (`podcast/STANDARDS.md`) and style guide (`podcast/style.md`).
2. A second Claude pass **fact-checks** it with web search and rewrites any wrong lines before recording. J-Archive's answers are the ground truth.
3. Text-to-speech voices each line. ffmpeg assembles the music, the pauses and loudness levelling into one MP3.
4. The same timeline produces **captions and chapters**, published in the feed in the Podcasting 2.0 format that Apple Podcasts and others read, and shown in the app with a live transcript.
5. Claude **scores** the episode against the editorial standard. The score, the fact-check corrections and a **cost estimate** are saved with the episode and shown in the app, alongside a running monthly total.

**The show improves itself, with you approving:**
- You rate episodes 👍/👎, with an optional note, in the Listen tab.
- Every Sunday the *Weekly tuning* job reads the two weeks of editor scores and your ratings. It proposes small changes to the style guide and the show's knobs: banter level, pause length, quiz size and so on. Each knob is bounded by a min and max in `show.json`.
- The changes arrive as a **pull request**. Merge to apply, close to reject.
- Ideas it isn't allowed to make itself go into `podcast/ROADMAP.md`.
- Nothing ever edits `STANDARDS.md` but you.

**Left out on purpose** (compared with similar projects):
- A captioned YouTube video. It needs a Google account and OAuth setup; it's noted in the roadmap.
- Paid search and summary services, and separate audio hosting. Claude's web search and GitHub cover them.

## How it fits together

Everything is free and runs on GitHub. There's no server to pay for.

| Piece | Where it runs |
|---|---|
| The app (`docs/`) | GitHub Pages, installed on your phone's home screen |
| Notes and subtopic suggestions | Claude, called directly from your phone with your API key |
| Your library (notes, subtopics) | JSON files on the repo's `library` branch, so they sync across devices |
| Podcasts | GitHub Actions: Claude writes the script, text-to-speech voices it, ffmpeg mixes it, and the MP3 goes to a GitHub Release |
| Clue archive (`docs/data/archive/`) | Loaded once from a downloaded dataset (*Archive import*). After that, a daily job pulls only new games from J-Archive (*Archive sync*). One file per season. |
| Study guide (`docs/data/stats/`) | GitHub Actions: every clue is sorted into one of 126 topics by a small text classifier (`trivia_tutor/sorter.py`, free), then the statistics and Pavlovs are calculated. With an Anthropic key, Claude also writes a study guide per topic. |
| Lessons (`lessons/*.md`) | Plain text you can edit. `trivia-tutor archive trainer` ties each **bold** answer to real clues and builds the lesson and quiz files in `docs/data/lessons/` and `docs/data/practice/` (free) |

## Setup (about 15 minutes, once)

1. **Merge into `main`.** GitHub only runs scheduled jobs and "Run workflow" from the default branch.
2. **Add repository secrets.** Go to Settings → Secrets and variables → Actions → *New repository secret*:
   - `ANTHROPIC_API_KEY` from https://platform.claude.com. Claude writes the podcast scripts and the optional study guides.
   - `OPENAI_API_KEY` from https://platform.openai.com, used for the podcast voices.
     - Or use `ELEVENLABS_API_KEY` and set the variable `TTS_PROVIDER=elevenlabs`.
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
   - **A GitHub token**, so the app can start podcasts and save your library.
     - Create a [fine-grained token](https://github.com/settings/personal-access-tokens/new) with access to *only this repository*.
     - Set **Contents** to read & write and **Actions** to read & write.
   - **Your Anthropic API key**, for notes.
   - Both stay on the phone and are only sent to GitHub and Anthropic.
7. **Download the clue archive** (Settings → Clue archive) once it's built. This lets topic pages search every past clue, even offline. The full archive is about 80 MB as plain text and much less over the wire.
8. **Let the weekly tuning open pull requests.** Go to Settings → Actions → General → *Workflow permissions* and tick **Allow GitHub Actions to create and approve pull requests**.
9. **Optional: follow the podcast feed.** In Apple Podcasts, go to Library → ⋯ → *Follow a Show by URL* and paste `https://bnlee1030.github.io/Trivia-Tutor/feed.xml`.

### Optional repository variables

These go under Settings → Secrets and variables → Actions → *Variables*.

| Variable | What it does | Default |
|---|---|---|
| `CLAUDE_MODEL` | Model for podcast scripts | `claude-opus-5-5` |
| `CLASSIFY_MODEL` | Model for the topic study guides | same as `CLAUDE_MODEL` |
| `HOST_A_NAME` / `HOST_B_NAME` | Host names | Maya / Theo |
| `VOICE_A` / `VOICE_B` | Voices. OpenAI options include `coral`, `ash`, `sage`, `verse`, `ballad`, `nova`, `onyx`. For ElevenLabs, use voice IDs. | coral / ash |
| `TTS_PROVIDER` | `openai` or `elevenlabs` | openai |
| `PODCAST_TITLE`, `PODCAST_EMAIL` | Feed details. The email is only needed if you submit to Apple's directory. | Trivia Tutor |
| `AUDIO_STORAGE` | `github-release`, or `pages` to commit MP3s into `docs/audio/` | github-release |

## Cost (rough estimates)

- **Notes:** a few cents each.
- **Daily Drill:** free (open-source voice), plus about a cent a day if the Haiku memory hooks are on.
- **Two-host podcasts (optional):** roughly $1–1.50 for a 30-minute episode on Opus 5.5: the script, the fact-check with web searches, the review, and about $0.45 of voices.
  - A daily show comes to about $30–45 a month.
  - Set `CLAUDE_MODEL=claude-sonnet-5-5` to halve the Claude part, bringing a daily show to about $20–25 a month. Shorter episodes also help.
  - The app's Listen tab shows each episode's estimated cost and the monthly total, so you can see the real numbers.
  - Topic podcasts are made only when you ask for one; weekly tuning is a few cents.
- **Lessons, quizzes, topic sorting:** free. No API calls.
- **Topic study guides:** about 120 guides, a few dollars in total. Each is rewritten only when its topic's top answers change, and no more than every 90 days.
- **Hosting:** GitHub Pages and Actions are free for public repos.

## Running locally

```bash
sudo apt install ffmpeg                      # or: brew install ffmpeg
pip install -e '.[dev]'
export ANTHROPIC_API_KEY=... OPENAI_API_KEY=...

trivia-tutor archive import ~/Downloads/jeopardy.zip   # one-time history load
trivia-tutor archive sync                    # new games from J-Archive (--backfill to fill older gaps)
trivia-tutor archive search cassowary
trivia-tutor archive sort && trivia-tutor archive stats && trivia-tutor archive trainer   # free, about 2 minutes
trivia-tutor archive trainer unmatched       # also list taught answers that no clue has used
trivia-tutor pop                              # rebuild the Pop tab after editing pop/*.md
trivia-tutor archive guides --wait 60        # optional, uses your Anthropic key
trivia-tutor daily --format study-hall --script-only   # write + fact-check a script, no audio
trivia-tutor jeopardy --date 1996-02-14 --no-publish   # full episode locally (output/)
trivia-tutor tune --no-pr                    # see what the weekly tuning would change
trivia-tutor topic "Cassowary" --context "Science & Nature > Birds" --no-publish
pytest
node --test tests/js/*.mjs                  # scheduler, lesson order, quizzes, sync
python3 scripts/make_decks.py               # rebuild the built-in memorization decks after editing them

python3 -m http.server -d docs 8000          # the app, at http://localhost:8000 (set the repo in Settings)
```

## Notes

- Topic sorting is automatic and not perfect. On category names it hadn't seen, it picked the exact topic 75% of the time and the right area 85% of the time, so rankings are reliable but a single clue can be filed oddly.
- J-Archive is run by volunteers, which is why the history comes from a one-time dataset import. The daily sync only checks the latest two seasons, makes one request every 1.5 seconds, and skips any date already in the archive.
- Clue data comes from J-Archive and is presented for personal study. *Jeopardy!* is a trademark of its owners, and this project isn't affiliated with the show.
- The repo has to stay public: GitHub Pages and the podcast MP3 downloads need it.
