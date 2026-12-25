// Run with: node --test tests/js/*.mjs
import test from "node:test";
import assert from "node:assert/strict";

globalThis.localStorage = { _d: {}, getItem(k) { return this._d[k] ?? null; }, setItem(k, v) { this._d[k] = String(v); } };
const srs = await import("../../docs/js/srs.js");
const trainer = await import("../../docs/js/trainer.js");
const { md } = await import("../../docs/js/util.js");
const decks = await import("../../docs/js/decks.js");
const { clueId } = decks;

const L = (id, area, clues, topics = [id]) => ({ id, area, topics, clues, recent: 0 });
const none = () => null;

test("next lesson: how to play first, then by payoff and weakness, switching subject", () => {
  const lessons = [L("big", "History", 4000), L("small", "Film", 400), L("big2", "History", 3900), L(trainer.START_HERE, "Playing the game", 10)];
  assert.equal(trainer.rankLessons(lessons, { get: none, topic: none })[0].id, trainer.START_HERE);
  const read = { [trainer.START_HERE]: { t: 1 } };
  const ids = (r, topic = none) => trainer.rankLessons(lessons, { get: (id) => r[id] || null, topic }).map((l) => l.id);
  assert.deepEqual(ids(read), ["big", "big2", "small"]);
  // Already strong on "big": the other one comes first.
  assert.equal(ids(read, (t) => (t === "big" ? { recent: "1".repeat(20) } : null))[0], "big2");
  // Just read a small history lesson: an equally valuable film lesson beats more history.
  const pair = [L("h1", "History", 1000), L("h2", "History", 1000), L("f1", "Film", 1000)];
  assert.equal(trainer.rankLessons(pair, { get: (id) => (id === "h1" ? { t: 5 } : null), topic: none })[0].id, "f1");
});

test("when every lesson is read, the shakiest old one comes back first", () => {
  const lessons = [L("a", "X", 1), L("b", "Y", 1)];
  const now = 100 * 86400e3;
  const st = { a: { t: now - 10 * 86400e3, right: 10, total: 10 }, b: { t: now - 10 * 86400e3, right: 3, total: 10 } };
  assert.equal(trainer.rankLessons(lessons, { get: (id) => st[id], topic: none, now })[0].id, "b");
});

test("mixed quizzes spread across areas and favor weak topics", () => {
  const topics = [];
  for (const area of ["A", "B", "C", "D", "E"]) for (let i = 0; i < 6; i++) topics.push({ id: `${area}/${i}`, parent: area, score: 0.01 });
  const picked = trainer.pickTopics(topics, 10);
  assert.equal(picked.length, 10);
  assert.equal(new Set(picked.map((t) => t.id)).size, 10);
  for (const area of ["A", "B", "C", "D", "E"]) assert.equal(picked.filter((t) => t.parent === area).length, 2);
  let weak = 0;
  const state = (id) => ({ recent: (id === "A/0" ? "0" : "1").repeat(20) });
  const two = [topics[0], topics[1]];
  for (let i = 0; i < 400; i++) weak += trainer.pickTopics(two, 1, { state })[0].id === "A/0";
  assert.ok(weak > 240, `weak topic picked ${weak}/400`);
});

test("clues: unseen first, no repeated answer", () => {
  const clue = (i, answer) => ({ clue: `clue number ${i}`, answer, category: "X", date: "2020-01-01", round: "J", value: "400", dd: false, topic: "t" });
  const clues = [clue(1, "Rome"), clue(2, "Oslo"), clue(3, "Rome"), clue(4, "Lima")];
  const seen = { t: { recent: "", seen: [clueId(clues[1])] } };
  const got = trainer.pickClues(clues, 3, { state: (t) => seen[t] }).map((c) => c.answer);
  assert.deepEqual([...got].sort(), ["Lima", "Oslo", "Rome"]);
  assert.equal(got[2], "Oslo"); // the one already seen comes last
});

test("a missed clue becomes a flashcard and is due again; a right answer does not add one", () => {
  const c = (clue) => ({ clue, answer: "Oslo", category: "CAPITALS", date: "2020-01-01", round: "J", value: "200", dd: false, topic: "geography/world-capitals" });
  trainer.answer(c("missed one"), false);
  trainer.answer(c("knew it"), true);
  assert.ok(srs.cardState(clueId(c("missed one"))));
  assert.equal(srs.cardState(clueId(c("knew it"))), null);
  assert.deepEqual(decks.allDueCards().map((x) => x.front), ["missed one"]); // reviewable straight away
  const st = srs.topicState("geography/world-capitals");
  assert.equal(st.recent, "01"); assert.equal(st.total, 2); assert.equal(st.seen.length, 2);
  assert.equal(trainer.accuracy(["geography/world-capitals", "x"]).share, 0.5);
});

test("topics, lessons and days merge across devices", () => {
  srs.markLessonRead("m");
  const mine = srs.lessonState("m");
  srs.merge({ cards: {}, lessons: { m: { ...mine, t: mine.t - 5, right: 1, total: 10 }, n: { read: 1, t: 1 } },
    topics: { z: { recent: "11", right: 2, total: 2, seen: [], t: 9 } }, days: { [srs.dayKey()]: { quiz: 7 }, "2020-01-01": { quiz: 1 } } });
  assert.equal(srs.lessonState("m").total, undefined); // the older copy loses
  assert.ok(srs.lessonState("n") && srs.topicState("z"));
  assert.equal(srs.dayCounts().quiz, 7);
  assert.ok(srs.dayCounts().lesson >= 1);
});

test("streak counts back from today, or from yesterday if today hasn't started", () => {
  const day = (n) => { const d = new Date(2031, 4, 10 - n, 9); return srs.dayKey(d); };
  srs.merge({ cards: {}, days: { [day(1)]: { quiz: 1 }, [day(2)]: { review: 3 }, [day(4)]: { quiz: 1 } } });
  assert.equal(srs.streak(new Date(2031, 4, 10, 9)), 2);
  assert.equal(srs.streak(new Date(2031, 4, 13, 9)), 0);
});

test("markdown: bold italics and escaped asterisks", () => {
  assert.equal(md("See ***Hamlet*** and **Rome**"), "<p>See <strong><em>Hamlet</em></strong> and <strong>Rome</strong></p>");
  assert.equal(md("***M\\*A\\*S\\*H***"), "<p><strong><em>M&#42;A&#42;S&#42;H</em></strong></p>");
});

test("missing a clue leaves its card in the deck it's studied in", () => {
  const clue = { clue: "own deck", answer: "a", date: "2020-01-01", round: "J", value: "200", topic: "x/y", category: "C" };
  srs.grade(decks.clueToCard(clue, "subject:x/y"), "good");
  trainer.answer(clue, false);
  assert.equal(srs.cardState(decks.clueId(clue)).card.deck, "subject:x/y");
});
