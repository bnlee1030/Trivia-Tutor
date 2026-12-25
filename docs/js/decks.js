// Where flashcards come from, and the order they're taught in.
//
// Deck ids:
//   subject:<topic id>   real Jeopardy! clues in one normalized subject (e.g. subject:literature/shakespeare)
//   mem:<id>             built-in memorization deck (docs/data/decks/<id>.json)
//   gen:<slug>           memorization deck Claude made for you (saved in your library)
//   tag:<name>           your own deck of starred/tagged clues ("Favorites" is one)
//
// Every card has a level from 1 (foundational) to 5 (obscure). For clues the level comes from
// the dollar row; for memorization decks from each card's tier. A level only unlocks once you
// know most of the core of the level below it.
import * as archive from "./archive.js";
import * as srs from "./srs.js";
import { getJSON, slug } from "./util.js";

export const LEVEL_NAMES = {
  1: "Level 1: foundations ($200 row)",
  2: "Level 2: core ($400 row)",
  3: "Level 3: solid ($600 row, Daily Doubles)",
  4: "Level 4: deep ($800 row)",
  5: "Level 5: obscure ($1,000 row, Final Jeopardy!)",
};
export const TIER_NAMES = { 1: "Tier 1: the essentials", 2: "Tier 2: next most asked", 3: "Tier 3: the tricky ones", 4: "Tier 4", 5: "Tier 5" };
const CORE_SIZE = 40;      // how many of a level's first cards count as its "core"
const UNLOCK_SHARE = 0.8;  // share of that core you must know to unlock the next level

// ------------------------------------------------------------------ clue cards

export function fnv(s) {
  let h = 0x811c9dc5;
  for (let i = 0; i < s.length; i++) { h ^= s.charCodeAt(i); h = Math.imul(h, 0x01000193); }
  return (h >>> 0).toString(36);
}

// Keyed by air date + clue text, so the same clue gets the same id wherever it's shown.
export const clueId = (c) => `clue:${c.date}:${fnv(c.clue)}`;

/** Difficulty 1-5 from the board position. Values doubled on 2001-11-26, so older games are scaled. */
export function clueLevel(c) {
  if (c.round === "FJ" || c.round === "TB") return 5;
  if (c.dd || !c.value) return 3; // a Daily Double's value is the wager, not the row
  let base = c.date && c.date < "2001-11-26" ? 100 : 200;
  if (c.round === "DJ") base *= 2;
  const row = Math.min(5, Math.max(1, Math.round(+c.value / base)));
  return c.round === "DJ" ? Math.min(5, row + 1) : row; // Double Jeopardy! plays a notch harder
}

export const normCategory = (name) => String(name).trim().replace(/\s+/g, " ").toUpperCase();
// Has to give the same keys as norm_answer in trivia_tutor/analyze.py.
export const normAnswer = (a) => String(a).replace(/\([^)]*\)/g, " ").replace(/&/g, " and ").replace(/["'“”‘’.,!?]/g, "")
  .trim().replace(/^(the|a|an)\s+/i, "").replace(/\s+/g, " ").toLowerCase();

let subjectsP = null;
export const categorySubjects = () => (subjectsP ??= getJSON("data/category_topics.json").catch(() => { subjectsP = null; return {}; }));

let taxP = null;
export async function subjectName(topicId) {
  taxP ??= getJSON("data/taxonomy.json").catch(() => { taxP = null; return { topics: [] }; });
  const tx = await taxP;
  for (const t of tx.topics) for (const c of t.children) if (c.id === topicId) return { parent: t.name, name: c.name };
  return { parent: "", name: topicId };
}

export function clueToCard(c, deck, subject = "") {
  return {
    id: clueId(c), deck, front: c.clue, back: c.answer,
    meta: { kind: "clue", category: c.category, subject, value: c.value, date: c.date, round: c.round, dd: c.dd, gameId: c.gameId, level: clueLevel(c) },
  };
}

/** Order for teaching: easiest level first; within a level, the answers Jeopardy! asks most, then newest. */
function curriculumOrder(cards) {
  const freq = new Map();
  for (const c of cards) { const k = normAnswer(c.back); freq.set(k, (freq.get(k) || 0) + 1); }
  return cards.sort((a, b) =>
    a.meta.level - b.meta.level
    || freq.get(normAnswer(b.back)) - freq.get(normAnswer(a.back))
    || String(b.meta.date || "").localeCompare(String(a.meta.date || "")));
}

const subjectCache = new Map();
export async function subjectDeck(topicId) {
  const version = archive.version();
  if (subjectCache.get(topicId)?.version === version) return subjectCache.get(topicId).deck;
  const [mapping, info] = await Promise.all([categorySubjects(), subjectName(topicId)]);
  const id = `subject:${topicId}`;
  const cards = [];
  const status = await archive.downloadStatus();
  if (status.have) {
    await archive.scan((row) => {
      if (mapping[normCategory(row.category)] === topicId) cards.push(clueToCard(row, id, topicId));
    });
  }
  const deck = { id, kind: "subject", title: info.name, subtitle: info.parent, topicId, levelNames: LEVEL_NAMES, cards: curriculumOrder(cards), needsArchive: !status.have };
  if (cards.length) subjectCache.set(topicId, { version, deck });
  return deck;
}

// ------------------------------------------------------------------ memorization decks

let memIndexP = null;
export const memIndex = () => (memIndexP ??= getJSON("data/decks/index.json").catch(() => { memIndexP = null; return { decks: [] }; }));

function memCards(deckId, data) {
  const reverse = srs.settings().reverse?.[deckId];
  const cards = [];
  for (const c of data.cards) {
    const base = `${deckId}:${slug(c.front, 60)}`;
    const meta = { kind: "fact", note: c.note || "", level: c.tier || 1 };
    cards.push({ id: base, deck: deckId, front: c.front, back: c.back, meta });
    if (reverse && c.reverse_front) cards.push({ id: base + ":r", deck: deckId, front: c.reverse_front, back: c.reverse_back || c.front, meta });
  }
  return cards.sort((a, b) => a.meta.level - b.meta.level); // stable: keeps the deck's own order within a tier
}

export async function memDeck(id) {
  const data = await getJSON(`data/decks/${id}.json`);
  return { ...data, id: `mem:${id}`, kind: "mem", levelNames: TIER_NAMES, cards: memCards(`mem:${id}`, data) };
}

// Decks Claude generated, kept on this device and in your GitHub library.
const GEN_KEY = "tt-gen-decks";
export function genDecks() {
  try { return JSON.parse(localStorage.getItem(GEN_KEY) || "{}"); } catch { return {}; }
}
export function saveGenDeck(data) {
  const all = genDecks();
  all[data.slug] = data;
  try { localStorage.setItem(GEN_KEY, JSON.stringify(all)); } catch {}
}
export function removeGenDeck(s) {
  const all = genDecks();
  delete all[s];
  try { localStorage.setItem(GEN_KEY, JSON.stringify(all)); } catch {}
}
export function genDeck(s) {
  const data = genDecks()[s];
  if (!data) return null;
  return { ...data, id: `gen:${s}`, kind: "gen", levelNames: TIER_NAMES, cards: memCards(`gen:${s}`, data) };
}

// ------------------------------------------------------------------ tag decks

export function tagDeck(name) {
  const cards = srs.tagCards(name).map((c) => ({ ...c, deck: `tag:${name}`, meta: { ...c.meta, level: 1 } }));
  return { id: `tag:${name}`, kind: "tag", title: name, levelNames: { 1: "All cards" }, cards };
}

export async function loadDeck(id) {
  const [kind, ...rest] = id.split(":");
  const key = rest.join(":");
  if (kind === "subject") return subjectDeck(key);
  if (kind === "mem") return memDeck(key);
  if (kind === "gen") return genDeck(key);
  if (kind === "tag") return tagDeck(key);
  return null;
}

// ------------------------------------------------------------------ progress and sessions

export function levelProgress(deck) {
  const levels = [...new Set(deck.cards.map((c) => c.meta.level))].sort((a, b) => a - b);
  const out = [];
  let unlocked = true;
  for (const L of levels) {
    const cards = deck.cards.filter((c) => c.meta.level === L);
    const states = cards.map((c) => srs.cardState(c.id));
    const core = states.slice(0, CORE_SIZE);
    const coreKnown = core.filter(srs.isKnown).length / Math.max(1, core.length);
    out.push({
      level: L, name: deck.levelNames?.[L] || `Level ${L}`, total: cards.length, unlocked,
      seen: states.filter(Boolean).length, known: states.filter(srs.isKnown).length,
      mastered: states.filter(srs.isMastered).length, coreKnown,
    });
    if (deck.kind !== "tag" && coreKnown < UNLOCK_SHARE) unlocked = false; // everything above waits
  }
  return out;
}

export function deckCounts(deck, now = Date.now()) {
  let due = 0, fresh = 0, learning = 0;
  for (const c of deck.cards) {
    const st = srs.cardState(c.id);
    if (!st) fresh++;
    else if (srs.isDue(st, now)) (srs.isLearning(st) ? learning++ : due++);
  }
  return { due, learning, fresh };
}

/** New cards to introduce today: round-robin across unlocked levels, lowest first, each in curriculum order. */
export function pickNew(deck, limit) {
  if (limit <= 0) return [];
  const unlocked = levelProgress(deck).filter((l) => l.unlocked).map((l) => l.level);
  const pools = unlocked.map((L) => deck.cards.filter((c) => c.meta.level === L && !srs.cardState(c.id)));
  const out = [];
  while (out.length < limit && pools.some((p) => p.length)) {
    for (const p of pools) if (p.length && out.length < limit) out.push(p.shift());
  }
  return out;
}

/** Cards for a study session: due learning cards, due reviews, then today's new cards mixed in. */
export function buildQueue(decks, now = Date.now()) {
  const learning = [], reviews = [], fresh = [];
  const seen = new Set();
  for (const deck of decks) {
    for (const c of deck.cards) {
      const st = srs.cardState(c.id);
      if (!st || seen.has(c.id) || !srs.isDue(st, now)) continue;
      seen.add(c.id);
      (srs.isLearning(st) ? learning : reviews).push(c);
    }
    const limit = deck.kind === "tag" ? 50 : srs.settings().newPerDay - srs.newSeenToday(deck.id);
    for (const c of pickNew(deck, limit)) if (!seen.has(c.id)) { seen.add(c.id); fresh.push(c); }
  }
  const byDue = (a, b) => srs.cardState(a.id).due - srs.cardState(b.id).due;
  learning.sort(byDue);
  reviews.sort(byDue);
  const queue = [...learning];
  while (reviews.length || fresh.length) {
    queue.push(...reviews.splice(0, 2));
    if (fresh.length) queue.push(fresh.shift());
  }
  return queue;
}

/** Which card of a session comes next: one you're still learning if its time is up, else the first in the queue that's
 *  new or due, else (only learning cards left) the soonest, even if it's a few minutes early. */
export function nextIndex(queue, now = Date.now()) {
  const due = (i) => srs.cardState(queue[i].id)?.due ?? 0;
  const all = queue.map((_, i) => i);
  const soonest = (list) => list.reduce((a, b) => (due(b) < due(a) ? b : a));
  const learning = all.filter((i) => srs.isLearning(srs.cardState(queue[i].id)) && due(i) <= now);
  if (learning.length) return soonest(learning);
  const ready = all.find((i) => due(i) <= now);
  return ready ?? (all.length ? soonest(all) : 0);
}

const LEARN_AHEAD = 20 * 60e3; // cards still being learned can come up this early, so a fresh miss is reviewable at once

/** Every card due anywhere, rebuilt from the copies stored with each card's review state. */
export function allDueCards(now = Date.now()) {
  return Object.entries(srs.getStore().cards)
    .filter(([, st]) => st.card && st.due <= (srs.isLearning(st) ? now + LEARN_AHEAD : now))
    .sort((a, b) => a[1].due - b[1].due)
    .map(([id, st]) => ({ id, ...st.card }));
}
