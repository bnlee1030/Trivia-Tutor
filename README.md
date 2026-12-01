# Trivia Tutor

A personal podcast that teaches you trivia. Two hosts, Maya and Theo, have a relaxed conversation that covers every answer you'd need. You can listen in Apple Podcasts or any other podcast app.

It makes two kinds of episodes:

1. **Jeopardy! recaps.** Every weekday morning it pulls the latest game from [J-Archive](https://j-archive.com). The hosts go through each category, explain any wordplay, and say every correct response out loud. They end with a quick recap of the answers. Each episode also gets a web page listing every clue and its answer.
2. **Topic episodes.** You type something like *"The TV show Succession"* or *"Every US Vice President"* and get a 15-minute crash course on what trivia writers ask about it. Claude uses web search while writing these, so recent shows come out right.

```
J-Archive game ─┐
                ├─► Claude writes the dialogue ─► text-to-speech (2 voices) ─► ffmpeg joins it into one MP3
Your topic ─────┘                                                                    │
                       GitHub Release hosts the MP3 ◄────────────────────────────────┘
                       GitHub Pages hosts feed.xml + cheat sheets ─► Apple Podcasts
```

Everything runs on GitHub Actions. Once it's set up, you don't need to run anything on your own computer.

## One-time setup (about 10 minutes)

1. **Get API keys.**
   - Claude: an `ANTHROPIC_API_KEY` from https://platform.claude.com. Claude writes the scripts.
   - Voices: an `OPENAI_API_KEY` from https://platform.openai.com. It's only used for text-to-speech.
     - If you'd rather use ElevenLabs voices, which sound more natural but cost more, add an `ELEVENLABS_API_KEY` instead.
     - Then set the repository variable `TTS_PROVIDER=elevenlabs`.
2. **Add the keys to the repo.** Go to Settings → Secrets and variables → Actions → *New repository secret* and add each key.
3. **Turn on GitHub Pages.** Go to Settings → Pages → Source: *Deploy from a branch* → Branch `main`, folder `/docs`. Your feed will be at
   **`https://bnlee1030.github.io/Trivia-Tutor/feed.xml`**
4. **Optional repository variables** (Settings → Secrets and variables → Actions → *Variables*):

   | Variable | What it does | Default |
   |---|---|---|
   | `PODCAST_TITLE` | Show name | Trivia Tutor |
   | `PODCAST_EMAIL` | Owner email in the feed. Only needed if you submit the show to the Apple Podcasts directory. | (none) |
   | `HOST_A_NAME` / `HOST_B_NAME` | Host names | Maya / Theo |
   | `VOICE_A` / `VOICE_B` | Voices. OpenAI options include `coral`, `ash`, `sage`, `verse`, `ballad`, `nova`, `onyx`. For ElevenLabs, use voice IDs. | coral / ash |
   | `TTS_PROVIDER` | `openai` or `elevenlabs` | openai |
   | `AUDIO_STORAGE` | `github-release` or `pages` (see below) | github-release |

5. **Make the first episode.** Go to Actions → *Daily Jeopardy episode* → *Run workflow*. It takes about 5–10 minutes.
6. **Subscribe in Apple Podcasts.**
   - **Private, instant:** Open the Podcasts app. On iPhone: Library → ⋯ → *Follow a Show by URL*. On Mac: File → *Follow a Show by URL*. Paste the feed URL. Nothing gets published to the Apple directory.
   - **Listed publicly:** Submit the feed URL at https://podcastsconnect.apple.com. Set `PODCAST_EMAIL` first, because Apple uses it to verify you own the show. Review usually takes a few days.

## Daily use

- **Jeopardy!** Runs on its own Tuesday through Saturday at about 8am Eastern, which is the morning after each show. J-Archive is run by fans, so a game sometimes takes a day to show up. If it isn't there yet, the run does nothing and the next day's run catches up. To make a past game, run the workflow by hand with a `date` such as `2025-11-28` or a `game_id`.
- **A topic.** Go to Actions → *Topic episode* → *Run workflow* and type the topic. The GitHub mobile app can do this, so you can ask for an episode from your phone.

New episodes show up in your podcast app a few minutes after the run finishes, once Pages redeploys.

## Running locally

```bash
sudo apt install ffmpeg          # or: brew install ffmpeg
pip install -e '.[dev]'
export ANTHROPIC_API_KEY=... OPENAI_API_KEY=...

trivia-tutor jeopardy --script-only            # just write the script (output/*.txt), to read or check
trivia-tutor jeopardy --date 2025-11-28 --no-publish   # make the MP3 locally
trivia-tutor topic "The Sopranos" --minutes 20 --no-publish
pytest
```

To publish from your laptop, set `GITHUB_REPOSITORY=bnlee1030/Trivia-Tutor`, log in with `gh auth login`, then commit the updated `docs/` folder.

## Where the audio lives

- `github-release` (default): each MP3 is uploaded as a GitHub Release asset. The files stay out of the git history and there's no size cap to worry about. The repo has to stay **public** so podcast apps can download them.
- `pages`: MP3s are committed to `docs/audio/`. This is simpler, but the repo grows by about 15–25 MB per episode, and Pages sites are capped at 1 GB, which is roughly 50 episodes.

## Cost (rough)

These are rough estimates, not measured numbers.

- A 30-minute Jeopardy! episode costs about $0.50 in Claude (Opus 5.5) and about $0.50 in OpenAI text-to-speech, so around $1.
- A weekday schedule comes to about $20 a month.
- To lower the cost, set the repository variable `CLAUDE_MODEL=claude-sonnet-5-5`, use shorter `--minutes`, or switch to `OPENAI_TTS_MODEL=tts-1`.
- ElevenLabs costs several times more for the voices.

## Notes

- J-Archive is a fan-run site. The scraper makes a few requests per run and caches pages. Please keep it gentle.
- Clue data comes from J-Archive and is presented here for personal study. *Jeopardy!* is a trademark of its owners, and this project isn't affiliated with the show.
