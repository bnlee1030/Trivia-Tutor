# Trivia Tutor

A phone app for getting good at trivia and Jeopardy!. It's a web app you install on your home screen. It has three parts:

- **Topic library.** Look up anything (*The Office*, *Tudors*, *cassowary*) or browse a topic tree: Science & Nature › Birds › Flightless birds › Cassowary. Every topic page has:
  - **Notes:** a trivia-ready fact sheet Claude writes in a few seconds and saves to your library.
  - **On Jeopardy!:** every past clue that mentions it, with the answer hidden until you tap.
  - **Go deeper:** subtopics you can drill into. Tap ✨ Suggest for ideas, or add your own.
  - **🎧 Make podcast:** a conversation between two hosts that teaches the topic, including the answers Jeopardy! has used before.
- **Jeopardy! episodes.** The latest game, or any game back to 1984. You can view every clue as flashcards or turn the game into a podcast. A new episode is also made automatically every weekday morning.
- **Learn (flashcards with spaced repetition).** Cards come back just before you'd forget them.
  - **Jeopardy! clues by subject:** every real clue, filed under a plain subject (Shakespeare, US Presidents, World Capitals…) whatever the category was called. You start on the $200 row. Each level unlocks only once you know 80% of the core of the level below, and within a level the answers Jeopardy! repeats most come first.
  - **Memorize:** 16 hand-checked decks (938 cards) for the lists you simply have to know: US state capitals, world capitals, presidents in order, chemical elements, rivers, state nicknames, Shakespeare, Greek and Roman mythology, kings and queens of England, constitutional amendments, operas, classic books, animal names, anniversaries and birthstones, the Greek alphabet, geography superlatives. Most can also quiz you in reverse.
  - **Make a deck for any list** with Claude (Oscar Best Picture winners, Books of the Bible, …).
  - **Your own decks:** tap ☆ on any revealed clue to save it to Favorites, or "+ Deck" to file it in a deck you name. Your progress and decks sync across devices through your library.
- **Study guide.** Built from the whole J-Archive:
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
| Your flashcards | Cards due today in the app's Learn tab |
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
| Study guide (`docs/data/stats/`) | GitHub Actions: Claude sorts category names into ~120 topics, the statistics and Pavlovs are calculated, and Claude writes each topic's study guide |

## Setup (about 15 minutes, once)

1. **Merge into `main`.** GitHub only runs scheduled jobs and "Run workflow" from the default branch.
2. **Add repository secrets.** Go to Settings → Secrets and variables → Actions → *New repository secret*:
   - `ANTHROPIC_API_KEY` from https://platform.claude.com. Claude writes the scripts and sorts the study guide.
   - `OPENAI_API_KEY` from https://platform.openai.com, used for the podcast voices.
     - Or use `ELEVENLABS_API_KEY` and set the variable `TTS_PROVIDER=elevenlabs`.
3. **Turn on GitHub Pages.** Go to Settings → Pages → *Deploy from a branch* → `main`, folder `/docs`.
4. **Finish loading the history (once).** The clue archive is already in the repo: 544,110 clues from seasons 1–42 (September 1984 to July 2026), imported from the fan-compiled [jeopardy_clue_dataset](https://github.com/jwolle1/jeopardy_clue_dataset). The most frequent answers, categories and Pavlovs are already built.

   Go to Actions → *Archive import* → *Run workflow* and leave the form empty. One run, about 1–4 hours (mostly waiting on Claude's half-price batch jobs):
   - downloads the newer games (season 43 onward) from J-Archive
   - sorts every category into topics
   - rebuilds the study guide and Pavlovs by topic
   - writes the topic study guides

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
| `CLASSIFY_MODEL` | Model for sorting categories into topics | same as `CLAUDE_MODEL` |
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
- **Study-guide sorting:** a one-time pass over roughly 50,000 distinct category names. It uses the half-price Batch API, at about $10–20 with Opus 5.5.
  - Set `CLASSIFY_MODEL=claude-haiku-5-5` to make it a few dollars.
  - After that, only new categories are sorted.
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
trivia-tutor archive classify --wait 120 && trivia-tutor archive stats && trivia-tutor archive guides --wait 60
trivia-tutor daily --format study-hall --script-only   # write + fact-check a script, no audio
trivia-tutor jeopardy --date 1996-02-14 --no-publish   # full episode locally (output/)
trivia-tutor tune --no-pr                    # see what the weekly tuning would change
trivia-tutor topic "Cassowary" --context "Science & Nature > Birds" --no-publish
pytest
node --test tests/js/srs.test.mjs          # spaced-repetition scheduler and level gating
python3 scripts/make_decks.py               # rebuild the built-in memorization decks after editing them

python3 -m http.server -d docs 8000          # the app, at http://localhost:8000 (set the repo in Settings)
```

## Notes

- J-Archive is run by volunteers, which is why the history comes from a one-time dataset import. The daily sync only checks the latest two seasons, makes one request every 1.5 seconds, and skips any date already in the archive.
- Clue data comes from J-Archive and is presented for personal study. *Jeopardy!* is a trademark of its owners, and this project isn't affiliated with the show.
- The repo has to stay public: GitHub Pages and the podcast MP3 downloads need it.
