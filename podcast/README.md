# Podcast (paused)

The podcast features are switched off for now. The app has no Listen tab or podcast buttons, and nothing runs on a schedule. The code that makes episodes is still in `trivia_tutor/`, and the *Daily episode*, *Topic episode* and *Weekly tuning* workflows can still be run by hand from the Actions tab.

To bring it back: restore the app screens from git history (`docs/js/listen.js` and the commit that removed it) and put the `schedule` lines back in `.github/workflows/daily-jeopardy.yml` and `weekly-tune.yml`.

It needs `OPENAI_API_KEY` (or `ELEVENLABS_API_KEY` with the variable `TTS_PROVIDER=elevenlabs`) for the two-host voices, `ANTHROPIC_API_KEY` for the scripts, and, to start episodes from the app, a GitHub token with **Actions** set to read & write. For weekly tuning, tick **Allow GitHub Actions to create and approve pull requests** in the repo's Actions settings.

Optional repository variables: `HOST_A_NAME` / `HOST_B_NAME`, `VOICE_A` / `VOICE_B`, `TTS_PROVIDER`, `PODCAST_TITLE`, `PODCAST_EMAIL`, and `AUDIO_STORAGE` (`github-release`, or `pages` to commit MP3s into `docs/audio/`).

The rest of this page describes how it worked when it was on.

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
