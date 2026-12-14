"""Write a two-host, segmented podcast script with Claude.

The script format, which every later step (fact-check, review, audio, captions) relies on:

    TITLE: <title>
    DESCRIPTION: <description>
    ---
    [SEGMENT: cold_open]
    MAYA: <line>
    THEO: <line> [PAUSE]
    ...

[SEGMENT: id] starts a segment (the audio puts a music sting between segments and a chapter
marker at each). [PAUSE] at the end of a line leaves the listener time to answer.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

import anthropic

from . import show as showmod
from .config import Settings
from .cost import Ledger

WORDS_PER_MINUTE = 155

SEGMENT_TITLES = {
    "cold_open": "Cold open",
    "board": "The board",
    "deep_dive": "Deep dive",
    "week_in_review": "The week in review",
    "pavlov_corner": "Pavlov Corner",
    "play_along": "Play Along",
    "your_deck": "From Your Deck",
    "mailbag": "Mailbag",
    "outro": "Lightning round and goodbye",
}


@dataclass
class Line:
    speaker: str  # "A" or "B"
    text: str
    segment: str = ""
    pause: bool = False


@dataclass
class Script:
    title: str
    description: str
    lines: list[Line]

    def word_count(self) -> int:
        return sum(len(l.text.split()) for l in self.lines)

    def segments(self) -> list[str]:
        out = []
        for l in self.lines:
            if l.segment and (not out or out[-1] != l.segment):
                out.append(l.segment)
        return out

    def to_text(self, names: dict[str, str]) -> str:
        rows, seg = [], None
        for l in self.lines:
            if l.segment != seg:
                seg = l.segment
                rows.append(f"[SEGMENT: {seg}]")
            rows.append(f"{names[l.speaker].upper()}: {l.text}{' [PAUSE]' if l.pause else ''}")
        return f"TITLE: {self.title}\nDESCRIPTION: {self.description}\n---\n" + "\n".join(rows) + "\n"


@dataclass
class Brief:
    """Everything the writer needs for one episode."""
    format: str  # jeopardy | study-hall | topic | weekly-review
    subject: str  # one line: what today's episode covers
    source: str  # the main material (a full game, a topic with past clues, the week's episodes)
    minutes: int
    segments: list[str]
    pavlovs: list[dict] = field(default_factory=list)
    play_along: list[dict] = field(default_factory=list)
    deck: list[dict] = field(default_factory=list)
    mailbag: list[dict] = field(default_factory=list)
    previous: str = ""  # last episode, for a light sense of continuity
    tomorrow: str = ""  # what's next, for the outro tease
    web_search: bool = False

    def active_segments(self) -> list[str]:
        """Drop segments that have nothing to say today."""
        empty = {"pavlov_corner": not self.pavlovs, "play_along": not self.play_along,
                 "your_deck": not self.deck, "mailbag": not self.mailbag}
        return [s for s in self.segments if not empty.get(s, False)]


# ------------------------------------------------------------------ prompts


def system_prompt(s: Settings, show: dict) -> str:
    a, b = show["hosts"]["A"], show["hosts"]["B"]
    a_name, b_name = s.host_a if s.host_a != "Maya" else a["name"], s.host_b if s.host_b != "Theo" else b["name"]
    return f"""You write scripts for "{s.podcast_title}", a two-host audio show that makes the listener better at trivia and Jeopardy!.

The hosts:
- {a_name}: {a['persona']}.
- {b_name}: {b['persona']}.

<editorial_standard>
{showmod.read_text("STANDARDS.md")}
</editorial_standard>

<style_guide>
{showmod.read_text("style.md")}
</style_guide>

Show settings: keep banter to roughly {int(showmod.knob(show, "banter") * 100)}% of lines.

Output format, exactly:
TITLE: <a short, catchy episode title, max 80 characters>
DESCRIPTION: <2-4 sentence episode description for a podcast app, plain text; end with "Written and voiced by AI. Clues from J-Archive.">
---
[SEGMENT: <segment id>]
{a_name.upper()}: <line>
{b_name.upper()}: <line>
...

- Use the segment ids you are given, in the order given, each exactly once.
- One speaker turn per line. Nothing after the last line.
- End a line with [PAUSE] only where the listener should answer before hearing the response (Play Along and From Your Deck). Never put the answer on the same line as its [PAUSE]."""


def _segment_instructions(brief: Brief, show: dict) -> str:
    n_pav, n_play = len(brief.pavlovs), len(brief.play_along)
    pause = showmod.knob(show, "pause_seconds")
    text = {
        "cold_open": "20-40 seconds. Tease the most surprising thing in today's material, then one line introducing the show and today's subject. Theme music plays right after this segment.",
        "board": "Walk through every category in round order, ending with Final Jeopardy!. Introduce each category's theme or wordplay, then work every correct response into the conversation with the context that makes it stick. Every correct response in the game must be clearly stated. Flag Daily Doubles in passing.",
        "deep_dive": "Teach the subject: big picture first, then the facts quiz writers love: names, dates, places, firsts, nicknames. Point out the trivia angles as you go, and use the real past clues provided.",
        "week_in_review": "Revisit this week's episodes, listed in the material. For each, the three to five answers most worth keeping, with a quick hook. Then connect the week: answers that share a theme, era or Pavlov.",
        "pavlov_corner": f"Introduce it as Pavlov Corner. Go through these {n_pav} trigger words: say the trigger, the answer it points to, and why. These come from statistics over every archived clue, so you may say how often.",
        "play_along": f"Introduce it as Play Along and tell the listener to answer out loud. For each of the {n_play} clues: one host reads the clue (lightly paraphrased is fine; keep the category) and ends that line with [PAUSE]; the audio leaves {pause} seconds of silence. Then the other host gives the correct response and one sentence of why. Don't hint at the answer before the pause.",
        "your_deck": "Introduce it as From Your Deck: flashcards the listener keeps missing in the app. Same pattern as Play Along: prompt, [PAUSE], answer, then a memory hook that's different from the obvious one.",
        "mailbag": "Read each listener question in your own words and answer it accurately and concisely. If a question can't be answered reliably, say so.",
        "outro": "Under a minute: a lightning recap of six to eight key answers, " + (f"a one-line tease for next time ({brief.tomorrow}), " if brief.tomorrow else "") + "then a brief note that the show is written and voiced by AI with clues from J-Archive, and goodbye.",
    }
    return "\n".join(f"- {sid} ({SEGMENT_TITLES[sid]}): {text[sid]}" for sid in brief.active_segments())


def user_prompt(brief: Brief, show: dict) -> str:
    parts = [f"Today's episode: {brief.subject}",
             f"Length: about {brief.minutes} minutes (roughly {brief.minutes * WORDS_PER_MINUTE} words, not counting pauses).",
             f"<material>\n{brief.source}\n</material>"]
    if brief.pavlovs:
        parts.append("<pavlovs>\n" + "\n".join(
            f"- {p['trigger']} -> {p['answer']} ({p['count']} past clues, {int(p['precision'] * 100)}% of the time)" for p in brief.pavlovs) + "\n</pavlovs>")
    if brief.play_along:
        parts.append("<play_along_clues>\n" + "\n".join(
            f"- [{c['category']}] {c['clue']} -> {c['answer']}" for c in brief.play_along) + "\n</play_along_clues>")
    if brief.deck:
        parts.append("<missed_flashcards>\n" + "\n".join(f"- {c['front']} -> {c['back']}" for c in brief.deck) + "\n</missed_flashcards>")
    if brief.mailbag:
        parts.append("<listener_questions>\n" + "\n".join(f"- {q['question']}" for q in brief.mailbag) + "\n</listener_questions>")
    if brief.previous:
        parts.append(f"Last episode, if a callback fits naturally (don't force it): {brief.previous}")
    if brief.web_search:
        parts.append("Use web search to confirm facts you add beyond the material, and for anything recent. Don't mention searching in the script.")
    parts.append("Segments, in this order:\n" + _segment_instructions(brief, show))
    return "\n\n".join(parts)


# ------------------------------------------------------------------ parsing


def parse(raw: str, names: dict[str, str]) -> Script:
    start = raw.find("TITLE:")
    if start == -1:
        raise ValueError("The response did not contain a TITLE: line.\n\n" + raw[:2000])
    raw = raw[start:]
    title = re.search(r"^TITLE:\s*(.+)$", raw, re.M).group(1).strip()
    desc_m = re.search(r"^DESCRIPTION:\s*(.+?)(?=^---\s*$)", raw, re.M | re.S)
    description = desc_m.group(1).strip() if desc_m else ""
    body = raw.split("\n---", 1)[1] if "\n---" in raw else raw

    by_name = {v.upper(): k for k, v in names.items()}
    speaker_re = re.compile(rf"^\s*\**({'|'.join(map(re.escape, by_name))})\**\s*:\s*(.+)$", re.I)
    segment_re = re.compile(r"^\s*\[SEGMENT:\s*([a-z_]+)\s*\]\s*$", re.I)
    pause_re = re.compile(r"\s*\[PAUSE\]\s*", re.I)
    lines: list[Line] = []
    segment = ""
    for row in body.splitlines():
        if m := segment_re.match(row):
            segment = m.group(1).lower()
            continue
        if m := speaker_re.match(row):
            text = m.group(2).strip()
            pause = bool(pause_re.search(text))
            lines.append(Line(by_name[m.group(1).upper()], pause_re.sub(" ", text).strip(), segment, pause))
        elif row.strip() and lines and not row.strip().startswith(("TITLE:", "DESCRIPTION:", "---")):
            extra = row.strip()
            lines[-1].pause = lines[-1].pause or bool(pause_re.search(extra))
            lines[-1].text += " " + pause_re.sub(" ", extra).strip()
    if len(lines) < 4:
        raise ValueError("Could not find host dialogue in the response.\n\n" + raw[:2000])
    return Script(title=title, description=description, lines=lines)


def host_names(s: Settings, show: dict) -> dict[str, str]:
    return {"A": s.host_a if s.host_a != "Maya" else show["hosts"]["A"]["name"],
            "B": s.host_b if s.host_b != "Theo" else show["hosts"]["B"]["name"]}


# ------------------------------------------------------------------ Claude


def run_claude(s: Settings, ledger: Ledger, label: str, *, system: str, prompt: str, web_search: bool,
               effort: str | None = None, max_searches: int = 8) -> str:
    """One streamed Claude call that follows web-search pause_turn continuations. Returns all text."""
    client = anthropic.Anthropic()
    messages: list[dict] = [{"role": "user", "content": prompt}]
    tools = [{"type": "web_search_20260209", "name": "web_search", "max_uses": max_searches}] if web_search else []
    text_parts: list[str] = []
    for _ in range(6):
        with client.beta.messages.stream(
            model=s.claude_model,
            max_tokens=64000,
            system=system,
            messages=messages,
            thinking={"type": "adaptive"},
            output_config={"effort": effort or s.claude_effort},
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
            **({"tools": tools} if tools else {}),
        ) as stream:
            msg = stream.get_final_message()
        ledger.add_claude(label, s.claude_model, msg.usage)
        text_parts += [b.text for b in msg.content if b.type == "text"]
        if msg.stop_reason == "pause_turn":
            messages = [*messages, {"role": "assistant", "content": msg.content}]
            continue
        if msg.stop_reason == "refusal":
            raise RuntimeError(f"Claude declined ({label}): {msg.stop_details}")
        if msg.stop_reason == "max_tokens":
            raise RuntimeError(f"Output was cut off at max_tokens ({label}).")
        break
    return "".join(text_parts)


def write_script(s: Settings, show: dict, brief: Brief, ledger: Ledger) -> Script:
    raw = run_claude(s, ledger, "script", system=system_prompt(s, show), prompt=user_prompt(brief, show),
                     web_search=brief.web_search)
    return parse(raw, host_names(s, show))
