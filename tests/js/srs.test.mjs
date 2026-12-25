// Run with: node --test tests/js/*.mjs
import test from "node:test";
import assert from "node:assert/strict";

globalThis.localStorage = { _d: {}, getItem(k) { return this._d[k] ?? null; }, setItem(k, v) { this._d[k] = String(v); } };
const srs = await import("../../docs/js/srs.js");
const decks = await import("../../docs/js/decks.js");

const MIN = 60e3, DAY = 86400e3;

test("new card: learning steps, then graduates to one day", () => {
  const t0 = 1_000_000;
  let s = srs.schedule(null, "good", t0);
  assert.equal(s.step, 1); assert.equal(s.due, t0 + 10 * MIN);
  s = srs.schedule(s, "good", t0 + 10 * MIN);
  assert.equal(s.step, -1); assert.equal(s.ivl, 1);
  s = srs.schedule(s, "good", t0 + DAY);
  assert.ok(s.ivl >= 2 && s.ivl <= 3, `ivl ${s.ivl}`);
  const lapsed = srs.schedule(s, "again", t0 + 3 * DAY);
  assert.equal(lapsed.step, 0); assert.equal(lapsed.lapses, 1); assert.ok(lapsed.ease < s.ease);
  assert.equal(srs.schedule(null, "easy", t0).ivl, 4);
});

test("intervals grow and Easy beats Good beats Hard", () => {
  let s = { ivl: 10, ease: 2.5, reps: 5, lapses: 0, step: -1, due: 0 };
  const [h, g, e] = ["hard", "good", "easy"].map((x) => srs.schedule(s, x, 0).ivl);
  assert.ok(h < g && g < e, `${h} ${g} ${e}`);
});

test("clue levels follow the dollar row, with pre-2001 values doubled", () => {
  const L = (value, round, date = "2015-01-01", dd = false) => decks.clueLevel({ value, round, date, dd });
  assert.equal(L("200", "J"), 1);
  assert.equal(L("1000", "J"), 5);
  assert.equal(L("100", "J", "1995-01-01"), 1);
  assert.equal(L("500", "J", "1995-01-01"), 5);
  assert.equal(L("400", "DJ"), 2);
  assert.equal(L("2000", "DJ"), 5);
  assert.equal(L("", "FJ"), 5);
  assert.equal(L("3000", "J", "2015-01-01", true), 3);
});

test("higher levels stay locked until the core of the level below is known", () => {
  const cards = [];
  for (let L = 1; L <= 3; L++) for (let i = 0; i < 50; i++) cards.push({ id: `c${L}-${i}`, deck: "d", front: "f", back: `a${L}-${i}`, meta: { level: L } });
  const deck = { id: "d", kind: "mem", cards };
  let lv = decks.levelProgress(deck);
  assert.deepEqual(lv.map((l) => l.unlocked), [true, false, false]);
  assert.ok(decks.pickNew(deck, 20).every((c) => c.meta.level === 1));
  // Learn 32 of level 1's first 40 cards (80%): level 2 opens, new cards then alternate levels 1 and 2.
  for (let i = 0; i < 32; i++) { const c = cards[i]; srs.grade(c, "easy"); }
  lv = decks.levelProgress(deck);
  assert.deepEqual(lv.map((l) => l.unlocked), [true, true, false]);
  const picks = decks.pickNew(deck, 6).map((c) => c.meta.level);
  assert.deepEqual(picks, [1, 2, 1, 2, 1, 2]);
});

test("tags store whole cards, and deletes sync as tombstones", () => {
  const card = { id: "clue:2020-01-01:x", front: "This bird...", back: "cassowary", meta: { kind: "clue" } };
  srs.setTag("Birds", card, true);
  assert.deepEqual(srs.tagCards("Birds")[0].back, "cassowary");
  srs.deleteTag("Birds");
  assert.ok(!srs.tagNames().includes("Birds"));
  srs.merge({ cards: {}, tags: { Birds: { cards: { [card.id]: card }, updated: 1 } } }); // older remote copy
  assert.ok(!srs.tagNames().includes("Birds"));
});

test("merge keeps the most recent review of each card", () => {
  srs.grade({ id: "m1", deck: "d", front: "f", back: "b" }, "good");
  const mine = srs.cardState("m1");
  srs.merge({ cards: { m1: { ...mine, last: mine.last - 1000, ivl: 99 } } });
  assert.notEqual(srs.cardState("m1").ivl, 99);
  srs.merge({ cards: { m1: { ...mine, last: mine.last + 1000, ivl: 99 } } });
  assert.equal(srs.cardState("m1").ivl, 99);
});

test("a review keeps the mix of new and due cards, and brings back a learning card on time", () => {
  const now = Date.now(), at = (id, due, step) => { srs.getStore().cards[id] = { ivl: 5, ease: 2.5, reps: 3, lapses: 0, step, due, last: 1 }; };
  at("mix-due", now - DAY, -1); at("mix-learn", now - 1, 0); at("mix-later", now + MIN, 0); at("mix-latest", now + 9 * MIN, 0);
  const pick = (...ids) => ids[decks.nextIndex(ids.map((id) => ({ id })), now)];
  assert.equal(pick("mix-due", "mix-new"), "mix-due");
  assert.equal(pick("mix-new", "mix-due"), "mix-new");
  assert.equal(pick("mix-later", "mix-new", "mix-learn"), "mix-learn");
  assert.equal(pick("mix-later", "mix-new"), "mix-new");
  assert.equal(pick("mix-latest", "mix-later"), "mix-later");
});

test("answers with & get the same key as in Python", () => {
  assert.equal(decks.normAnswer("Lewis & Clark"), decks.normAnswer("Lewis and Clark"));
  assert.equal(decks.normAnswer("Lewis & Clark"), "lewis and clark"); // same case in tests/test_archive.py
});
