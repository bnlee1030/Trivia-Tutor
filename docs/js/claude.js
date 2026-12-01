// Claude, called straight from the phone with your own API key (stored only on this device).
import { Anthropic } from "../vendor/anthropic-sdk-1.8.0.js";
import { getSettings } from "./settings.js";

function client() {
  const { anthropicKey } = getSettings();
  if (!anthropicKey) throw new Error("Add your Anthropic API key in Settings first.");
  return new Anthropic({ apiKey: anthropicKey, dangerouslyAllowBrowser: true });
}

const SYSTEM = `You are the writer behind Trivia Tutor, a study app for someone who wants to be great at trivia and Jeopardy!.
You write crisp, accurate, memorable reference notes. Every fact must be correct; if unsure, leave it out.
Write in Markdown using only: ## headings, short paragraphs, "- " bullets, **bold** for the names, dates and terms a quiz is most likely to ask for. No tables, no links, no emojis.`;

// Stream a response, following server-side web search through pause_turn continuations.
async function streamText({ system, prompt, effort = "medium", webSearch = false, onText }) {
  const c = client();
  const { model } = getSettings();
  let messages = [{ role: "user", content: prompt }];
  let full = "";
  for (let turn = 0; turn < 4; turn++) {
    const stream = c.beta.messages.stream({
      model,
      max_tokens: 16000,
      system,
      messages,
      thinking: { type: "adaptive" },
      output_config: { effort },
      betas: ["server-side-fallback-2026-07-01"],
      fallbacks: "default",
      ...(webSearch ? { tools: [{ type: "web_search_20260209", name: "web_search", max_uses: 3 }] } : {}),
    });
    stream.on("text", (t) => { full += t; onText?.(full); });
    const msg = await stream.finalMessage();
    if (msg.stop_reason === "pause_turn") {
      messages = [...messages, { role: "assistant", content: msg.content }];
      continue;
    }
    if (msg.stop_reason === "refusal") throw new Error("Claude declined this request.");
    break;
  }
  return full.trim();
}

function pastCluesBlock(clues) {
  if (!clues?.length) return "";
  const lines = clues.slice(0, 40).map((c) => `- [${c.category}, ${c.date}] ${c.clue} -> ${c.answer}`);
  return `\n\nReal past Jeopardy! clues about this (from J-Archive):\n<past_clues>\n${lines.join("\n")}\n</past_clues>`;
}

export function writeNotes({ path, pastClues = [], cheatSheet = "", onText }) {
  const topic = path[path.length - 1];
  const where = path.length > 1 ? ` (filed under: ${path.slice(0, -1).join(" > ")})` : "";
  const prompt = `Write trivia-ready notes on: ${topic}${where}.
${pastCluesBlock(pastClues)}${cheatSheet ? `\n\nMost frequent Jeopardy! answers in this topic:\n<frequent>\n${cheatSheet}\n</frequent>` : ""}

Structure:
## The basics
Two or three sentences: what it is and why it matters.
## Key facts
8-14 bullets with the facts quiz writers love: names, dates, places, records, "firsts", nicknames. For a TV show, film or book: premise, setting, main characters (and actors), how it ends, famous quotes, awards. For a broad topic, cover its most-asked members.
## How it shows up on Jeopardy!
${pastClues.length || cheatSheet ? "Using the real past clues above, explain what Jeopardy! tends to ask and the patterns in its wording, quoting a couple of clues." : "There are no archived clues in hand, so describe the angles a Jeopardy! clue would most likely take, and write two example clues with their responses."}
## Pavlovs
4-8 bullets of trigger words that should instantly make you think of an answer here, as "**trigger** → **answer**" (e.g. "**Mercutio** → **Romeo and Juliet**"). Use the trigger words given above when present.
## Memory hooks
2-4 bullets with mnemonics or connections that make the key answers stick.

Keep it under 550 words. Use web search only if the topic is recent or you need to confirm a fact.`;
  return streamText({ system: SYSTEM, prompt, effort: "medium", webSearch: true, onText });
}

export async function suggestSubtopics({ path, existing = [] }) {
  const c = client();
  const { model } = getSettings();
  const msg = await c.beta.messages.create({
    model,
    max_tokens: 4000,
    output_config: {
      effort: "low",
      format: {
        type: "json_schema",
        schema: {
          type: "object",
          properties: { subtopics: { type: "array", items: { type: "string" } } },
          required: ["subtopics"],
          additionalProperties: false,
        },
      },
    },
    betas: ["server-side-fallback-2026-07-01"],
    fallbacks: "default",
    messages: [{
      role: "user",
      content: `A trivia study app has a topic tree. Suggest 10-14 subtopics of "${path.join(" > ")}" that are worth studying for trivia and Jeopardy!, ordered from most to least commonly asked.
Mix narrower groupings (e.g. "Flightless birds") with specific famous items (e.g. "Cassowary"). Each entry is a short name, 1-5 words, no explanations.
Already present (don't repeat): ${existing.join(", ") || "none"}.`,
    }],
  });
  if (msg.stop_reason === "refusal") throw new Error("Claude declined this request.");
  const text = msg.content.find((b) => b.type === "text")?.text || "{}";
  return (JSON.parse(text).subtopics || []).map((s) => s.trim()).filter(Boolean);
}

/** A memorization deck for any list ("Oscar Best Picture winners"), as structured JSON. */
export async function generateDeck(request) {
  const c = client();
  const { model } = getSettings();
  const stream = c.beta.messages.stream({
    model,
    max_tokens: 32000,
    thinking: { type: "adaptive" },
    output_config: {
      effort: "medium",
      format: {
        type: "json_schema",
        schema: {
          type: "object",
          properties: {
            title: { type: "string" },
            description: { type: "string" },
            cards: {
              type: "array",
              items: {
                type: "object",
                properties: {
                  front: { type: "string" }, back: { type: "string" }, note: { type: "string" },
                  tier: { type: "integer", enum: [1, 2, 3] },
                  reverse_front: { type: "string" }, reverse_back: { type: "string" },
                },
                required: ["front", "back", "note", "tier", "reverse_front", "reverse_back"],
                additionalProperties: false,
              },
            },
          },
          required: ["title", "description", "cards"],
          additionalProperties: false,
        },
      },
    },
    betas: ["server-side-fallback-2026-07-01"],
    fallbacks: "default",
    messages: [{
      role: "user",
      content: `Make a flashcard deck for memorizing this, for Jeopardy! and trivia: ${request}

Rules:
- Cover the complete list when it's a closed set (all of them, in a sensible order); otherwise the 40-150 items a quiz is most likely to ask about.
- Every fact must be correct. Leave out anything you are not sure of rather than guess.
- front: a short prompt in the style of a quiz clue ("Best Picture winner for 1972", "Roman equivalent of Hermes"). back: the answer only, as short as possible.
- note: one short helpful detail or memory hook, or "" if none.
- tier: 1 for the essentials Jeopardy! asks most, 2 for the next layer, 3 for the obscure ones. Roughly a third in each.
- reverse_front / reverse_back: the same fact asked the other way round, or "" for both when that makes no sense.
- title: a short deck name. description: one sentence.`,
    }],
  });
  const msg = await stream.finalMessage();
  if (msg.stop_reason === "refusal") throw new Error("Claude declined this request.");
  if (msg.stop_reason === "max_tokens") throw new Error("That list is too long for one deck; try a narrower one.");
  const deck = JSON.parse(msg.content.find((b) => b.type === "text")?.text || "{}");
  deck.cards = (deck.cards || []).map((card) => {
    const out = { front: card.front, back: card.back, tier: card.tier || 2 };
    if (card.note) out.note = card.note;
    if (card.reverse_front && card.reverse_back) { out.reverse_front = card.reverse_front; out.reverse_back = card.reverse_back; }
    return out;
  });
  return deck;
}
