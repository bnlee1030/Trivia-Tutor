# Trivia Tutor

A phone app for getting good at trivia and Jeopardy!. It's a web app you install on your home screen. It has three parts:

- **Topic library.** Look up anything (*The Office*, *Tudors*, *cassowary*) or browse a topic tree: Science & Nature › Birds › Flightless birds › Cassowary. Every topic page has:
  - **Notes:** a trivia-ready fact sheet Claude writes in a few seconds and saves to your library.
  - **On Jeopardy!:** every past clue that mentions it, with the answer hidden until you tap.
  - **Go deeper:** subtopics you can drill into. Tap ✨ Suggest for ideas, or add your own.
  - **🎧 Make podcast:** a conversation between two hosts that teaches the topic, including the answers Jeopardy! has used before.
- **Jeopardy! episodes.** The latest game, or any game back to 1984. You can view every clue as flashcards or turn the game into a podcast. A new episode is also made automatically every weekday morning.
- **Study guide.** Built from the whole J-Archive: the most important topics (with recent seasons weighted higher), the most frequent categories, and the most frequent answers. Each topic, such as *Royalty & Monarchs*, gets a cheat sheet of the answers Jeopardy! keeps coming back to, with real example clues.

Podcasts appear in the app's **Listen** tab and in a regular podcast feed you can follow in Apple Podcasts.

## How it fits together

Everything is free and runs on GitHub. There's no server to pay for.

| Piece | Where it runs |
|---|---|
| The app (`docs/`) | GitHub Pages, installed on your phone's home screen |
| Notes and subtopic suggestions | Claude, called directly from your phone with your API key |
| Your library (notes, subtopics) | JSON files on the repo's `library` branch, so they sync across devices |
| Podcasts | GitHub Actions: Claude writes the script, text-to-speech voices it, ffmpeg mixes it, and the MP3 goes to a GitHub Release |
| Clue archive (`docs/data/archive/`) | GitHub Actions downloads J-Archive game by game, one file per season |
| Study guide (`docs/data/stats/`) | GitHub Actions: Claude sorts category names into ~120 topics, then the guide's statistics are recalculated |

## Setup (about 15 minutes, once)

1. **Merge into `main`.** GitHub only runs scheduled jobs and "Run workflow" from the default branch.
2. **Add repository secrets.** Go to Settings → Secrets and variables → Actions → *New repository secret*:
   - `ANTHROPIC_API_KEY` from https://platform.claude.com. Claude writes the scripts and sorts the study guide.
   - `OPENAI_API_KEY` from https://platform.openai.com, used for the podcast voices.
     - Or use `ELEVENLABS_API_KEY` and set the variable `TTS_PROVIDER=elevenlabs`.
3. **Turn on GitHub Pages.** Go to Settings → Pages → *Deploy from a branch* → `main`, folder `/docs`.
4. **Start the archive.** Go to Actions → *Archive sync* → *Run workflow*.
   - After that it runs every hour by itself.
   - Each run downloads up to 400 games, about 35 minutes of polite, one-at-a-time requests. All ~9,000 games take roughly a day.
   - The study guide fills in as it goes.
5. **Install the app on your phone.**
   - Open **https://bnlee1030.github.io/Trivia-Tutor/** in Safari, tap Share → **Add to Home Screen**. On Android, use Chrome → *Install app*.
6. **Connect the app.** Open the app, tap ⚙︎ in the top corner, and paste in:
   - **A GitHub token**, so the app can start podcasts and save your library.
     - Create a [fine-grained token](https://github.com/settings/personal-access-tokens/new) with access to *only this repository*.
     - Set **Contents** to read & write and **Actions** to read & write.
   - **Your Anthropic API key**, for notes.
   - Both stay on the phone and are only sent to GitHub and Anthropic.
7. **Download the clue archive** (Settings → Clue archive) once it's built. This lets topic pages search every past clue, even offline. The full archive is about 80 MB as plain text and much less over the wire.
8. **Optional: follow the podcast feed.** In Apple Podcasts, go to Library → ⋯ → *Follow a Show by URL* and paste `https://bnlee1030.github.io/Trivia-Tutor/feed.xml`.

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
- **Podcasts:** about $0.50–$1 each, split between Claude and text-to-speech.
  - A 30-minute Jeopardy! episode every weekday comes to about $20 a month.
  - Topic podcasts are made only when you ask for one.
- **Study-guide sorting:** a one-time pass over roughly 50,000 distinct category names. It uses the half-price Batch API, at about $10–20 with Opus 5.5.
  - Set `CLASSIFY_MODEL=claude-haiku-5-5` to make it a few dollars.
  - After that, only new categories are sorted.
- **Hosting:** GitHub Pages and Actions are free for public repos.

## Running locally

```bash
sudo apt install ffmpeg                      # or: brew install ffmpeg
pip install -e '.[dev]'
export ANTHROPIC_API_KEY=... OPENAI_API_KEY=...

trivia-tutor archive sync --max-games 20     # grow the clue archive
trivia-tutor archive search cassowary
trivia-tutor archive classify && trivia-tutor archive stats
trivia-tutor jeopardy --date 1996-02-14 --script-only
trivia-tutor topic "Cassowary" --context "Science & Nature > Birds" --no-publish
pytest

python3 -m http.server -d docs 8000          # the app, at http://localhost:8000 (set the repo in Settings)
```

## Notes

- J-Archive is run by volunteers. The sync makes one request every 1.5 seconds, caches what it can, and stops after each run's limit. Please keep it gentle.
- Clue data comes from J-Archive and is presented for personal study. *Jeopardy!* is a trademark of its owners, and this project isn't affiliated with the show.
- The repo has to stay public: GitHub Pages and the podcast MP3 downloads need it.
