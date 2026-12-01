// Spaced repetition: an SM-2-style scheduler with short learning steps (like Anki's defaults),
// plus the per-device store of review state, tag decks and settings. The store syncs to the
// GitHub library branch (library/user/study.json) so progress follows you across devices.

const KEY = "tt-study-v1";
const MIN = 60e3, DAY = 86400e3;
const LEARN_STEPS = [1 * MIN, 10 * MIN];
const RELEARN_STEPS = [10 * MIN];

export const GRADES = ["again", "hard", "good", "easy"];

function load() {
  try {
    const s = JSON.parse(localStorage.getItem(KEY) || "null");
    if (s && s.cards) return s;
  } catch {}
  return { cards: {}, tags: {}, daily: {}, settings: { newPerDay: 20, reverse: {} }, updated: 0 };
}

let store = load();
const listeners = new Set();

function persist() {
  store.updated = Date.now();
  try { localStorage.setItem(KEY, JSON.stringify(store)); } catch {}
  listeners.forEach((fn) => fn());
}

export const onChange = (fn) => listeners.add(fn);
export const getStore = () => store;
export const cardState = (id) => store.cards[id] || null;
export const settings = () => store.settings;
export function setSetting(k, v) { store.settings[k] = v; persist(); }

// ------------------------------------------------------------------ scheduling

const fuzz = (days) => (days < 3 ? days : days * (0.95 + Math.random() * 0.1));

/** Next state after grading a card. Pure function; `now` is injectable for tests. */
export function schedule(prev, grade, now = Date.now()) {
  const s = prev ? { ...prev } : { ivl: 0, ease: 2.5, reps: 0, lapses: 0, step: 0, due: now };
  s.last = now;
  s.reps += 1;
  const learning = s.step >= 0;
  const steps = s.lapses > 0 ? RELEARN_STEPS : LEARN_STEPS;

  if (learning) {
    if (grade === "again") { s.step = 0; s.due = now + steps[0]; }
    else if (grade === "hard") { s.due = now + (steps[s.step] ?? steps[0]) * 1.5; }
    else if (grade === "good") {
      if (s.step + 1 < steps.length) { s.step += 1; s.due = now + steps[s.step]; }
      else { s.step = -1; s.ivl = Math.max(1, s.ivl || 1); s.due = now + s.ivl * DAY; }
    } else { // easy: graduate straight away
      s.step = -1; s.ivl = Math.max(4, s.ivl * 1.5 || 4); s.due = now + s.ivl * DAY;
    }
    return s;
  }
  if (grade === "again") {
    s.lapses += 1;
    s.ease = Math.max(1.3, s.ease - 0.2);
    s.ivl = Math.max(1, s.ivl * 0.5);
    s.step = 0;
    s.due = now + RELEARN_STEPS[0];
    return s;
  }
  if (grade === "hard") { s.ivl = Math.max(s.ivl + 1, s.ivl * 1.2); s.ease = Math.max(1.3, s.ease - 0.15); }
  if (grade === "good") s.ivl = Math.max(s.ivl + 1, s.ivl * s.ease);
  if (grade === "easy") { s.ivl = Math.max(s.ivl + 2, s.ivl * s.ease * 1.3); s.ease += 0.15; }
  s.ivl = Math.min(fuzz(s.ivl), 3650);
  s.due = now + s.ivl * DAY;
  return s;
}

/** Short label for what each grade would do, e.g. "10m", "1d", "3.2w". */
export function preview(prev, grade) {
  const now = Date.now();
  const ms = schedule(prev, grade, now).due - now;
  if (ms < 60 * MIN) return `${Math.max(1, Math.round(ms / MIN))}m`;
  if (ms < DAY) return `${Math.round(ms / (60 * MIN))}h`;
  const d = ms / DAY;
  if (d < 30) return `${Math.round(d)}d`;
  if (d < 365) return `${(d / 30).toFixed(1)}mo`;
  return `${(d / 365).toFixed(1)}y`;
}

export const isNew = (st) => !st;
export const isLearning = (st) => st && st.step >= 0;
export const isKnown = (st) => st && st.step < 0;          // graduated at least once and not currently lapsed
export const isMastered = (st) => st && st.step < 0 && st.ivl >= 21;
export const isDue = (st, now = Date.now()) => st && st.due <= now;

const today = () => new Date().toLocaleDateString("en-CA");

export function newSeenToday(deckId) {
  const d = store.daily[today()] || {};
  return d[deckId] || 0;
}

export function grade(card, g) {
  const prev = store.cards[card.id];
  // Keep a copy of the card with its state, so "review everything due" works without rebuilding decks.
  store.cards[card.id] = { ...schedule(prev, g), card: { deck: card.deck, front: card.front, back: card.back, meta: card.meta || {} } };
  if (!prev) {
    const t = today();
    store.daily = { [t]: { ...(store.daily[t] || {}), [card.deck]: newSeenToday(card.deck) + 1 } };
  }
  persist();
  return store.cards[card.id];
}

// ------------------------------------------------------------------ tags (favorites and your own decks)

// A tagged card is stored whole ({id, front, back, meta}) so the deck works without the archive.
export const tagNames = () => Object.keys(store.tags).filter((n) => !store.tags[n].deleted).sort((a, b) => (a === "Favorites" ? -1 : b === "Favorites" ? 1 : a.localeCompare(b)));
export const tagCards = (name) => Object.values(store.tags[name]?.cards || {});
export const hasTag = (name, id) => Boolean(store.tags[name]?.cards?.[id]);
export const cardTags = (id) => tagNames().filter((n) => hasTag(n, id));

export function setTag(name, card, on) {
  if (store.tags[name]?.deleted) store.tags[name] = null;
  const t = (store.tags[name] ||= { cards: {}, created: Date.now() });
  if (on) t.cards[card.id] = { id: card.id, front: card.front, back: card.back, meta: card.meta || {} };
  else delete t.cards[card.id];
  t.updated = Date.now();
  persist();
}

export function deleteTag(name) {
  store.tags[name] = { deleted: true, cards: {}, updated: Date.now() }; // tombstone, so other devices drop it too
  persist();
}

// ------------------------------------------------------------------ sync

/** Merge a remote copy into this device's store: per card, the most recent review wins. */
export function merge(remote) {
  if (!remote?.cards) return false;
  let changed = false;
  for (const [id, st] of Object.entries(remote.cards)) {
    if (!store.cards[id] || (st.last || 0) > (store.cards[id].last || 0)) { store.cards[id] = st; changed = true; }
  }
  for (const [name, t] of Object.entries(remote.tags || {})) {
    const mine = store.tags[name];
    if (!mine || (t.updated || 0) > (mine.updated || 0)) { store.tags[name] = t; changed = true; }
  }
  if (changed) persist();
  return changed;
}

export const snapshot = () => JSON.parse(JSON.stringify(store));
