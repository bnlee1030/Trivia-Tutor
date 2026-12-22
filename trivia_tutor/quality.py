"""Keeping the show good: fact-check before recording, review after, and weekly self-tuning.

- fact_check: Claude checks every claim the hosts make beyond the J-Archive material (with web search)
  and rewrites lines that are wrong. Runs before any audio is made.
- review: Claude scores the finished script against podcast/STANDARDS.md. Saved to podcast/reviews/.
- tune: once a week, Claude reads the reviews and your episode ratings and proposes small, bounded
  changes to podcast/style.md and the knobs in podcast/show.json. They arrive as a pull request;
  nothing changes until you merge it. STANDARDS.md is never edited by the tuner.
"""

from __future__ import annotations

import difflib
import json
import os
import re
import subprocess
from datetime import date, datetime, timedelta, timezone

import anthropic

from . import show as showmod
from .config import ROOT, Settings
from .cost import Ledger
from .script import Script, run_claude

REVIEWS_DIR = showmod.PODCAST_DIR / "reviews"
CRITERIA = ["accuracy", "teaching_value", "fidelity", "listenability", "respect", "honesty"]
MAX_FIXES = 40


def _numbered(script: Script, names: dict[str, str]) -> str:
    out, seg = [], None
    for i, l in enumerate(script.lines):
        if l.segment != seg:
            seg = l.segment
            out.append(f"[SEGMENT: {seg}]")
        out.append(f"{i}. {names[l.speaker].upper()}: {l.text}{' [PAUSE]' if l.pause else ''}")
    return "\n".join(out)


def _tagged_json(text: str, tag: str):
    m = re.search(rf"<{tag}>\s*(.*?)\s*</{tag}>", text, re.S)
    raw = m.group(1) if m else text
    raw = re.sub(r"^```(?:json)?|```$", "", raw.strip(), flags=re.M).strip()
    return json.loads(raw)


# ------------------------------------------------------------------ fact-check


def apply_fixes(script: Script, fixes: list[dict]) -> list[dict]:
    """Apply line rewrites in place; returns the ones applied (with before/after)."""
    applied = []
    for f in fixes[:MAX_FIXES]:
        try:
            i = int(f["line"])
        except (KeyError, TypeError, ValueError):
            continue
        fixed = re.sub(r"\s*\[PAUSE\]\s*", " ", str(f.get("fixed", ""))).strip()
        fixed = re.sub(r"^[A-Z][A-Za-z]+:\s*", "", fixed)  # tolerate "THEO: ..." in the fix
        if not (0 <= i < len(script.lines)) or not fixed or fixed == script.lines[i].text:
            continue
        applied.append({"line": i, "problem": str(f.get("problem", "")), "before": script.lines[i].text, "after": fixed})
        script.lines[i].text = fixed
    return applied


def fact_check(s: Settings, show: dict, script: Script, material: str, names: dict[str, str], ledger: Ledger) -> dict:
    system = ("You are the fact-checker for a trivia podcast. You are meticulous and skeptical, and you change "
              "as little as possible: only lines that are wrong or misleading.")
    prompt = f"""Fact-check this script before it is recorded.

The material below is the ground truth for what the clues and correct responses were (from J-Archive). The hosts must state those responses exactly. Everything else the hosts say (context, dates, connections, mnemonics presented as fact) must be checked with web search.

<material>
{material}
</material>

<script>
{_numbered(script, names)}
</script>

For each line that is factually wrong, misstates a correct response, or presents something uncertain as fact, write a corrected version of the whole line: same speaker, same tone, similar length, answer reveals still after any [PAUSE] line.
Ignore style, jokes and opinions. Don't rewrite lines that are fine.

Reply with:
<corrections>
[{{"line": <line number>, "problem": "<what's wrong, briefly>", "fixed": "<the full corrected line, without the speaker name>"}}]
</corrections>
<summary>One or two sentences on how the script held up.</summary>
Use an empty list if nothing needs fixing."""
    raw = run_claude(s, ledger, "fact-check", system=system, prompt=prompt, web_search=True, effort="high", max_searches=15)
    try:
        fixes = _tagged_json(raw, "corrections")
    except (json.JSONDecodeError, ValueError):
        fixes = []
    summary = re.search(r"<summary>\s*(.*?)\s*</summary>", raw, re.S)
    applied = apply_fixes(script, fixes if isinstance(fixes, list) else [])
    return {"checked_lines": len(script.lines), "fixes": applied, "summary": summary.group(1).strip() if summary else ""}


# ------------------------------------------------------------------ review


REVIEW_SCHEMA = {
    "type": "object",
    "properties": {
        "scores": {"type": "object", "properties": {c: {"type": "integer", "enum": [1, 2, 3, 4, 5]} for c in CRITERIA},
                   "required": CRITERIA, "additionalProperties": False},
        "strengths": {"type": "array", "items": {"type": "string"}},
        "problems": {"type": "array", "items": {"type": "string"}},
        "suggestions": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["scores", "strengths", "problems", "suggestions"],
    "additionalProperties": False,
}


def review(s: Settings, script: Script, names: dict[str, str], target_minutes: int, factcheck: dict, ledger: Ledger) -> dict:
    client = anthropic.Anthropic()
    words = script.word_count()
    prompt = f"""Score this episode against the show's editorial standard, 1 (fails) to 5 (exemplary) per section.
Be a demanding editor: 5 means there's nothing to improve. Problems and suggestions should be concrete and short
(one sentence each, at most four of each), and about patterns a writer could change, not single typos.

<editorial_standard>
{showmod.read_text("STANDARDS.md")}
</editorial_standard>

Target length: {target_minutes} minutes (~{target_minutes * 155} words). Actual: {words} words.
The fact-checker made {len(factcheck.get('fixes', []))} corrections before recording: {json.dumps(factcheck.get('fixes', [])[:10])}

<script>
{script.to_text(names)}
</script>"""
    with client.beta.messages.stream(
        model=s.claude_model, max_tokens=16000,
        output_config={"effort": "medium", "format": {"type": "json_schema", "schema": REVIEW_SCHEMA}},
        betas=["server-side-fallback-2026-07-01"], fallbacks="default",
        messages=[{"role": "user", "content": prompt}],
    ) as stream:
        msg = stream.get_final_message()
    ledger.add_claude("review", s.claude_model, msg.usage)
    if msg.stop_reason == "refusal":
        return {}
    data = json.loads(next(b.text for b in msg.content if b.type == "text"))
    data["average"] = round(sum(data["scores"].values()) / len(CRITERIA), 2)
    data["words"] = words
    return data


def save_review(episode_id: str, title: str, kind: str, review_data: dict, factcheck: dict, cost: dict) -> None:
    REVIEWS_DIR.mkdir(parents=True, exist_ok=True)
    now = datetime.now(timezone.utc)
    row = {"episode": episode_id, "title": title, "kind": kind, "date": now.date().isoformat(),
           "review": review_data, "fact_check": {"fixes": len(factcheck.get("fixes", [])), "summary": factcheck.get("summary", "")},
           "cost_usd": cost.get("total_usd")}
    with (REVIEWS_DIR / f"{now:%Y-%m}.jsonl").open("a") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")


def recent_reviews(days: int = 14) -> list[dict]:
    cutoff = (date.today() - timedelta(days=days)).isoformat()
    rows = []
    for p in sorted(REVIEWS_DIR.glob("*.jsonl")):
        for line in p.read_text().splitlines():
            try:
                r = json.loads(line)
            except json.JSONDecodeError:
                continue
            if r.get("date", "") >= cutoff:
                rows.append(r)
    return rows


# ------------------------------------------------------------------ weekly tuning


TUNE_SCHEMA = {
    "type": "object",
    "properties": {
        "summary": {"type": "string"},
        "knob_changes": {"type": "array", "items": {
            "type": "object",
            "properties": {"name": {"type": "string"}, "value": {"type": "number"}, "reason": {"type": "string"}},
            "required": ["name", "value", "reason"], "additionalProperties": False}},
        "style_md": {"type": "string"},
        "roadmap_notes": {"type": "string"},
    },
    "required": ["summary", "knob_changes", "style_md", "roadmap_notes"],
    "additionalProperties": False,
}
MAX_KNOB_CHANGES = 3
MAX_STYLE_LINES_CHANGED = 12


def validate_tuning(show: dict, style: str, proposal: dict) -> tuple[list[dict], str | None, list[str]]:
    """Keep only changes inside the allowed bounds. Returns (knob changes, new style or None, rejections)."""
    rejected, changes = [], []
    for ch in proposal.get("knob_changes", [])[:MAX_KNOB_CHANGES]:
        k = show["knobs"].get(ch.get("name"))
        if not isinstance(k, dict):
            rejected.append(f"unknown setting {ch.get('name')!r}")
            continue
        value = type(k["min"])(ch["value"]) if isinstance(k["min"], int) and float(ch["value"]).is_integer() else ch["value"]
        if not (k["min"] <= value <= k["max"]):
            rejected.append(f"{ch['name']}={value} is outside {k['min']}-{k['max']}")
        elif value != k["value"]:
            changes.append({"name": ch["name"], "from": k["value"], "to": value, "reason": ch.get("reason", "")})
    new_style = proposal.get("style_md", "").strip() + "\n"
    if new_style.strip() and new_style != style:
        diff = [l for l in difflib.unified_diff(style.splitlines(), new_style.splitlines(), lineterm="", n=0)
                if l[:1] in "+-" and not l.startswith(("+++", "---"))]
        if len(diff) > MAX_STYLE_LINES_CHANGED:
            rejected.append(f"style guide edit too large ({len(diff)} changed lines, max {MAX_STYLE_LINES_CHANGED})")
            new_style = None
        elif not (0.6 < len(new_style) / max(len(style), 1) < 1.6):
            rejected.append("style guide edit changed its length too much")
            new_style = None
    else:
        new_style = None
    return changes, new_style, rejected


def tune(s: Settings, open_pr: bool = True) -> str:
    show = showmod.load_show()
    style = showmod.read_text("style.md")
    reviews = recent_reviews(14)
    listener = showmod.ListenerData.load()
    episodes = json.loads(s.episodes_json.read_text()) if s.episodes_json.exists() else []
    titles = {e["id"]: e["title"] for e in episodes}
    ratings = [{"episode": titles.get(eid, eid), **fb} for eid, fb in (listener.feedback or {}).items()
               if isinstance(fb, dict) and fb.get("at", "") >= (date.today() - timedelta(days=14)).isoformat()]
    if not reviews and not ratings:
        return "No reviews or ratings in the last two weeks; nothing to tune."

    client = anthropic.Anthropic()
    prompt = f"""You tune a trivia podcast. Below are the last two weeks of editor reviews, the listener's own ratings and notes,
the current style guide and the adjustable settings. Propose small, careful improvements:
- at most {MAX_KNOB_CHANGES} setting changes, each within its [min, max], each justified by a pattern (not one episode);
- edits to the style guide of at most {MAX_STYLE_LINES_CHANGED} changed lines; return the full new text (or the current text unchanged);
- the listener's ratings and notes outrank the editor's opinions;
- roadmap_notes: bigger ideas you're not allowed to change yourself (format changes, new segments, the editorial standard), or "" if none.
If things are going well, change nothing. Don't touch the editorial standard.

<settings>
{json.dumps(show["knobs"], indent=1)}
</settings>

<style_guide>
{style}
</style_guide>

<reviews>
{json.dumps(reviews, ensure_ascii=False)[:60000]}
</reviews>

<listener_ratings>
{json.dumps(ratings, ensure_ascii=False)}
</listener_ratings>"""
    ledger = Ledger()
    with client.beta.messages.stream(
        model=s.claude_model, max_tokens=32000, thinking={"type": "adaptive"},
        output_config={"effort": "high", "format": {"type": "json_schema", "schema": TUNE_SCHEMA}},
        betas=["server-side-fallback-2026-07-01"], fallbacks="default",
        messages=[{"role": "user", "content": prompt}],
    ) as stream:
        msg = stream.get_final_message()
    ledger.add_claude("tuning", s.claude_model, msg.usage)
    if msg.stop_reason == "refusal":
        return "Tuning request was declined."
    proposal = json.loads(next(b.text for b in msg.content if b.type == "text"))
    changes, new_style, rejected = validate_tuning(show, style, proposal)
    notes = proposal.get("roadmap_notes", "").strip()
    if not changes and not new_style and not notes:
        return f"No changes proposed. {proposal.get('summary', '')}" + (f" Rejected: {rejected}" if rejected else "")

    for ch in changes:
        show["knobs"][ch["name"]]["value"] = ch["to"]
    showmod.SHOW_JSON.write_text(json.dumps(show, indent=2, ensure_ascii=False) + "\n")
    if new_style:
        (showmod.PODCAST_DIR / "style.md").write_text(new_style)
    if notes:
        with (showmod.PODCAST_DIR / "ROADMAP.md").open("a") as f:
            f.write(f"\n## Suggested {date.today().isoformat()}\n{notes}\n")

    body = [f"Weekly tuning from {len(reviews)} episode reviews and {len(ratings)} of your ratings.", "",
            proposal.get("summary", ""), ""]
    if changes:
        body += ["**Settings**"] + [f"- `{c['name']}`: {c['from']} → {c['to']}. {c['reason']}" for c in changes] + [""]
    if new_style:
        body += ["**Style guide**: edited (see the diff).", ""]
    if notes:
        body += ["**Roadmap notes** (ideas for you to decide on):", notes, ""]
    if rejected:
        body += ["**Proposed but outside the allowed bounds, so dropped:**"] + [f"- {r}" for r in rejected] + [""]
    body += [f"Estimated cost of this tuning run: ${ledger.total:.2f}", "", "Merge to apply; close to reject."]
    body_text = "\n".join(body)
    if not open_pr:
        return body_text
    return _open_pull_request(f"Weekly tuning {date.today().isoformat()}", body_text)


def _open_pull_request(title: str, body: str) -> str:
    repo = os.environ.get("GITHUB_REPOSITORY")
    base = os.environ.get("GITHUB_REF_NAME", "main")
    branch = f"tune/{date.today().isoformat()}"
    run = lambda *a: subprocess.run(list(a), cwd=ROOT, check=True, capture_output=True, text=True)  # noqa: E731
    run("git", "checkout", "-B", branch)
    run("git", "add", "podcast/show.json", "podcast/style.md", "podcast/ROADMAP.md")
    run("git", "-c", "user.name=trivia-tutor-bot", "-c", "user.email=41898282+github-actions[bot]@users.noreply.github.com",
        "commit", "-m", title)
    run("git", "push", "-f", "origin", branch)
    out = run("gh", "api", f"repos/{repo}/pulls", "-f", f"title={title}", "-f", f"head={branch}", "-f", f"base={base}",
              "-f", f"body={body}")
    return "Opened " + json.loads(out.stdout).get("html_url", "a pull request")
