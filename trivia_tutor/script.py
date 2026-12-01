"""Write a two-host podcast script with Claude."""

from __future__ import annotations

import re
from dataclasses import dataclass

import anthropic

from .config import Settings
from .jarchive import Game

WORDS_PER_MINUTE = 155


@dataclass
class Line:
    speaker: str  # "A" or "B"
    text: str


@dataclass
class Script:
    title: str
    description: str
    lines: list[Line]

    def word_count(self) -> int:
        return sum(len(l.text.split()) for l in self.lines)


def _system_prompt(s: Settings) -> str:
    return f"""You write scripts for "{s.podcast_title}", a two-host audio show that helps the listener get better at trivia.

The hosts:
- {s.host_a}: curious, quick, loves connecting facts to stories and pop culture.
- {s.host_b}: warm, a little wry, good at making memorable hooks and mnemonics.
They are old friends. The tone is a relaxed, genuinely fun conversation between two smart people, not a lecture and not a game show.

What makes a good episode:
- The listener should come away able to answer the questions. Every key fact must be said out loud, clearly, at least once, and the most important ones get a second mention or a memory hook.
- Teach the *topic around* each fact, not just the fact: a sentence or two of context, why it's notable, how it might be asked differently next time.
- Natural speech: contractions, short sentences, the occasional reaction ("wait, really?", "oh, that's a good one"), light banter. Keep filler and laughing to a minimum; no stage directions, sound effects, or emojis.
- Written for the ear: spell out anything awkward to say, avoid lists of numbers, avoid parentheses, avoid abbreviations a text-to-speech voice might mangle (write "doctor" not "Dr.", "versus" not "vs.").
- Be accurate. If you are not sure of something, leave it out rather than guess.

Output format, exactly:
TITLE: <a short, catchy episode title, max 80 characters>
DESCRIPTION: <2-4 sentence episode description for a podcast app, plain text>
---
{s.host_a.upper()}: <line>
{s.host_b.upper()}: <line>
...and so on, one speaker turn per line, nothing else after the last line."""


def _jeopardy_prompt(game: Game, minutes: int) -> str:
    return f"""Here is a full Jeopardy! game from J-Archive, with every clue the contestants saw and its correct response.

<game>
{game.to_prompt_text()}
</game>

Write an episode of about {minutes} minutes (roughly {minutes * WORDS_PER_MINUTE} words) that walks through this game's categories so the listener would know every answer.

Guidance:
- Go category by category, in round order, and end with Final Jeopardy! as the big finish.
- Don't read clues robotically. Introduce each category's theme or wordplay, then work the answers into the conversation along with the surrounding knowledge ("so the clue was getting at X, and the reason that's a classic is..."). Every correct response above must be clearly stated.
- When a category is a pun or wordplay category, explain the trick so the listener can spot it next time.
- Flag Daily Doubles in passing.
- Open with a quick hello and mention which show and air date this is; close with a two-minute "lightning recap" where the hosts rapid-fire the most important answers again."""


def _topic_prompt(topic: str, minutes: int, jeopardy_context: str = "") -> str:
    context = ""
    if jeopardy_context:
        context = f"""
Here is how this subject has actually shown up on Jeopardy! (real past clues and correct responses from J-Archive).
Make sure the episode covers these answers, and point out patterns in how Jeopardy! asks about this subject:

<past_jeopardy>
{jeopardy_context}
</past_jeopardy>
"""
    return f"""The listener wants to learn about this topic for trivia:

<topic>
{topic}
</topic>
{context}
Write an episode of about {minutes} minutes (roughly {minutes * WORDS_PER_MINUTE} words) that gives them the "trivia-ready" version: the facts that actually come up in quiz questions.

Guidance:
- Assume they know nothing and will never read or watch the original material. Give them the big picture first, then the details people get quizzed on.
- For a TV show, movie, book, or franchise: premise, setting, main characters and who played them, major plot arcs and how it ends, famous catchphrases or episodes, awards and records, creators, and cultural impact.
- For a person: who they are, the three to five things they're most known for, key dates, nicknames, and connections to other famous people or works.
- For a place, era, or field: the names, dates, and "firsts" trivia writers love.
- Throughout, point out the likely trivia angles ("if you hear 'fictional paper company in Scranton,' that's Dunder Mifflin").
- Use web search to confirm facts and to get anything recent right. Don't mention searching in the script.
- Close with a quick-fire recap where one host asks the other ten likely trivia questions and they answer them."""


def _parse(raw: str, s: Settings) -> Script:
    start = raw.find("TITLE:")
    if start == -1:
        raise ValueError("Claude's response did not contain a TITLE: line.\n\n" + raw[:2000])
    raw = raw[start:]
    title = re.search(r"^TITLE:\s*(.+)$", raw, re.M).group(1).strip()
    desc_m = re.search(r"^DESCRIPTION:\s*(.+?)(?=^---\s*$)", raw, re.M | re.S)
    description = desc_m.group(1).strip() if desc_m else ""
    body = raw.split("\n---", 1)[1] if "\n---" in raw else raw

    names = {s.host_a.upper(): "A", s.host_b.upper(): "B"}
    pattern = re.compile(rf"^\s*\**({'|'.join(map(re.escape, names))})\**\s*:\s*(.+)$", re.I)
    lines: list[Line] = []
    for row in body.splitlines():
        m = pattern.match(row)
        if m:
            lines.append(Line(speaker=names[m.group(1).upper()], text=m.group(2).strip()))
        elif row.strip() and lines and not row.strip().startswith(("TITLE:", "DESCRIPTION:", "---")):
            lines[-1].text += " " + row.strip()  # wrapped continuation of the previous turn
    if len(lines) < 4:
        raise ValueError("Could not find host dialogue in Claude's response.\n\n" + raw[:2000])
    return Script(title=title, description=description, lines=lines)


def _generate(s: Settings, user_prompt: str, web_search: bool) -> Script:
    client = anthropic.Anthropic()
    messages: list[dict] = [{"role": "user", "content": user_prompt}]
    tools = [{"type": "web_search_20260209", "name": "web_search", "max_uses": 8}] if web_search else []
    text_parts: list[str] = []

    # Server-side web search can pause a long turn; continue it until Claude finishes.
    for _ in range(5):
        with client.beta.messages.stream(
            model=s.claude_model,
            max_tokens=64000,
            system=_system_prompt(s),
            messages=messages,
            thinking={"type": "adaptive"},
            output_config={"effort": s.claude_effort},
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
            **({"tools": tools} if tools else {}),
        ) as stream:
            msg = stream.get_final_message()

        text_parts += [b.text for b in msg.content if b.type == "text"]
        if msg.stop_reason == "pause_turn":
            messages = [*messages, {"role": "assistant", "content": msg.content}]
            continue
        if msg.stop_reason == "refusal":
            raise RuntimeError(f"Claude declined to write this episode: {msg.stop_details}")
        if msg.stop_reason == "max_tokens":
            raise RuntimeError("Script was cut off at max_tokens; try fewer --minutes.")
        break

    return _parse("".join(text_parts), s)


def write_jeopardy_script(s: Settings, game: Game, minutes: int = 30) -> Script:
    return _generate(s, _jeopardy_prompt(game, minutes), web_search=False)


def write_topic_script(s: Settings, topic: str, minutes: int = 15, jeopardy_context: str = "") -> Script:
    return _generate(s, _topic_prompt(topic, minutes, jeopardy_context), web_search=True)
