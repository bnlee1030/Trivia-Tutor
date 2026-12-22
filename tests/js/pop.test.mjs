// Run with: node --test tests/js/*.mjs
import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

globalThis.localStorage = { _d: {}, getItem(k) { return this._d[k] ?? null; }, setItem(k, v) { this._d[k] = String(v); } };
const srs = await import("../../docs/js/srs.js");
const decks = await import("../../docs/js/decks.js");
const pop = await import("../../docs/js/pop.js");
const cats = JSON.parse(readFileSync(new URL("../../docs/data/pop.json", import.meta.url))).categories;
const groups = new Set(cats.map((c) => c.group));

test("trivia night: one round per group, no repeats, easiest first", () => {
  for (let i = 0; i < 50; i++) {
    const g = pop.build("night", cats);
    assert.deepEqual(new Set(g.rounds.map((r) => r.cat.group)), groups);
    for (const r of g.rounds) {
      assert.equal(r.questions.length, pop.ROUND_SIZE);
      assert.equal(new Set(r.questions.map((q) => q.answer)).size, pop.ROUND_SIZE);
      assert.deepEqual(r.questions.map((q) => q.level), r.questions.map((q) => q.level).sort());
    }
  }
});

test("every category can fill a quiz, and ids are unique", () => {
  const ids = cats.flatMap((c) => pop.unpack(c).map((q) => q.id));
  assert.equal(new Set(ids).size, ids.length);
  for (const c of cats) assert.equal(pop.build(`cat:${c.id}`, cats).rounds[0].questions.length, pop.QUIZ_SIZE);
  assert.throws(() => pop.build("cat:nope", cats));
});

test("bare prompts get the instruction; full questions don't", () => {
  const all = cats.flatMap(pop.unpack);
  const ask = (start) => all.find((q) => q.q.startsWith(start)).ask;
  assert.equal(ask('"Bohemian Rhapsody"'), "Who sang it?");
  assert.equal(ask('"Why so serious?"'), "Name the movie");
  assert.equal(ask("Top Gun ·"), "Name the actor in all three");
  assert.equal(ask("Who wrote"), "");
  assert.equal(ask('"Under Pressure" is'), "");
  assert.equal(ask("What symbol is hidden"), "");
});

test("questions already seen wait their turn", () => {
  const c = cats[0], qs = pop.unpack(c);
  const seen = qs.slice(0, qs.length - 5).map((q) => q.id);
  const got = pop.pick(c, 5, { state: () => ({ recent: "", seen }) }).map((q) => q.id);
  assert.ok(got.every((id) => !seen.includes(id)));
});

test("a miss becomes a due flashcard, and Pop scores stay out of the Jeopardy! ones", () => {
  const q = pop.unpack(cats[0])[0];
  pop.answer(q, false);
  srs.recordPop();
  srs.markLessonRead("pop/sitcoms", "popRead");
  assert.equal(srs.dayCounts().lesson, undefined);
  const [card] = decks.allDueCards();
  assert.equal(card.back, q.answer);
  assert.ok(card.front.startsWith("Name the movie: "));
  assert.deepEqual(Object.keys(srs.getStore().topics), [`pop/${cats[0].id}`]);
  assert.equal(srs.dayCounts().quiz, undefined);
  assert.equal(srs.dayCounts().pop, 1);
  assert.equal(srs.streak(), 1);
});
