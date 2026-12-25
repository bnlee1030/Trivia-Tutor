// The Pop tab: bar-trivia pop culture. Kept apart from the Jeopardy! material: its own questions, its own scores
// (stored under "pop/<category>"), so a bad night on reality TV doesn't change which Jeopardy! lessons come up.
// The only thing shared is the flashcard pile, so one daily review covers everything you've missed.
import { $, $$, esc, getJSON, md, typing } from "./util.js";
import * as srs from "./srs.js";
import { fnv } from "./decks.js";
import { accuracy, strength } from "./trainer.js";
import { openTagSheet } from "./learn.js";
import { moth, quizAt, quizTop } from "./look.js";

export const QUIZ_SIZE = 10;
export const ROUND_SIZE = 4;
const enc = encodeURIComponent;
export const catHref = (id) => `#/pop/${enc(id)}`;
export const playHref = (key) => `#/play/${enc(key)}`;
const topicId = (id) => `pop/${id}`;

// ------------------------------------------------------------------ questions (no DOM)

let dataP = null;
export const load = () => (dataP ??= getJSON("data/pop.json").then((d) => d.categories).catch((e) => { dataP = null; throw e; }));

// In categories like "Name the movie", most entries are bare prompts (a quote, a song, three films).
// Full questions in the same category don't need the instruction.
const isPrompt = (q) => !/^(Who|What|Which|Where|How|Whose|Name)\b.*[^"]$/.test(q) && !/ whom\?$/.test(q);

export function unpack(cat) {
  return cat.questions.map(([q, answer, level, extra]) => ({
    id: `pop:${cat.id}:${fnv(q)}`, cat: cat.id, category: cat.title, group: cat.group, answer, level, extra: extra || "",
    ask: isPrompt(q) ? cat.ask || "" : "", q,
  }));
}

/** Unseen questions first, then the ones seen longest ago; aimed at your level; no answer twice. */
export function pick(cat, n, { rand = Math.random, state = srs.topicState } = {}) {
  const st = state(topicId(cat.id));
  const target = 1 + 2 * strength(st);
  const out = [], answers = new Set();
  const scored = unpack(cat).map((q) => ({ q, seenAt: st?.seen?.indexOf(q.id) ?? -1, fit: Math.abs(q.level - target) + rand() * 1.5 }));
  scored.sort((a, b) => a.seenAt - b.seenAt || a.fit - b.fit);
  for (const { q } of scored) {
    if (out.length === n) break;
    const k = q.answer.toLowerCase();
    if (answers.has(k)) continue;
    answers.add(k);
    out.push(q);
  }
  return out.sort((a, b) => a.level - b.level);
}

/** One category at random, favoring the ones you miss. */
export function pickCategory(cats, { rand = Math.random, state = srs.topicState } = {}) {
  const w = cats.map((c) => 1.4 - strength(state(topicId(c.id))));
  let x = rand() * w.reduce((a, b) => a + b, 0);
  return cats[Math.max(0, w.findIndex((v) => (x -= v) <= 0))];
}

const groupsOf = (cats) => [...new Set(cats.map((c) => c.group))];

/** key "night": one round from each group. key "cat:<id>": ten questions from one category. */
export function build(key, cats, opts = {}) {
  if (key === "night") {
    const rounds = groupsOf(cats).map((g) => pickCategory(cats.filter((c) => c.group === g), opts));
    return { night: true, title: "Trivia night", rounds: rounds.map((c) => ({ cat: c, questions: pick(c, ROUND_SIZE, opts) })) };
  }
  const cat = cats.find((c) => key === `cat:${c.id}`);
  if (!cat) throw new Error("That category doesn't exist.");
  return { night: false, title: cat.title, rounds: [{ cat, questions: pick(cat, QUIZ_SIZE, opts) }] };
}

export const toCard = (q) => ({ id: q.id, deck: "pop", front: q.ask ? `${q.ask}: ${q.q}` : q.q, back: q.answer, meta: { kind: "fact", note: [q.extra, q.category].filter(Boolean).join(" · ") } });

export function answer(q, right) {
  srs.recordAnswer(topicId(q.cat), q.id, right);
  const st = srs.cardState(q.id);
  if (!right) srs.grade(toCard(q), "again");
  else if (st && srs.isDue(st)) srs.grade(toCard(q), "good");
}

// ------------------------------------------------------------------ the tab

const pct = (x) => `${Math.round(100 * x)}%`;

export async function hubView() {
  const cats = await load();
  const total = cats.reduce((a, c) => a + c.questions.length, 0);
  const colors = ["sg", "bk", "si", "ox", "tp"];
  const tile = (c) => {
    const acc = accuracy([topicId(c.id)]);
    const read = srs.lessonState(topicId(c.id));
    return `<a class="tile pop-tile ${colors[cats.indexOf(c) % 5]}" href="${catHref(c.id)}"><b>${esc(c.title)}</b>
      <small>${acc ? `${pct(acc.share)} right lately` : read ? "Cheat sheet read" : `${c.questions.length} questions`}</small></a>`;
  };
  return `
    <h1>Pop culture</h1>
    <p class="muted">Bar trivia, not Jeopardy!: ${total} questions on movies, TV, music, celebrities and New York.</p>
    <a class="tile night tp" href="${playHref("night")}"><img src="art/moths.webp" alt=""><span class="tile-text"><b>Trivia night</b><small>Five rounds of four questions</small></span></a>
    ${groupsOf(cats).map((g) => `<h2>${esc(g)}</h2><div class="tiles">${cats.filter((c) => c.group === g).map(tile).join("")}</div>`).join("")}`;
}

export async function catView(id) {
  const cat = (await load()).find((c) => c.id === id);
  if (!cat) throw new Error("That category doesn't exist.");
  const qs = unpack(cat);
  const acc = accuracy([topicId(id)]);
  const names = { 1: "Easy", 2: "Medium", 3: "Hard" };
  return `
    <div class="crumbs"><a href="#/pop">Pop culture</a> › ${esc(cat.group)}</div>
    <h1>${esc(cat.title)}</h1>
    <p class="muted">${esc(cat.about)}</p>
    <a class="btn primary wide" href="${playHref("cat:" + id)}">Quiz me</a>
    ${acc ? `<p class="muted small center">${acc.right} of your last ${acc.total} right</p>` : ""}
    <h2>Cheat sheet</h2>
    <article class="card prose lesson-body pop-notes">${md(cat.notes)}<button class="btn wide" id="pop-read">${srs.lessonState(topicId(id)) ? "Read" : "Mark as read"}</button></article>
    <h2>All ${qs.length} questions</h2>
    <p class="muted small">Tap one to see the answer.${cat.ask ? ` ${esc(cat.ask)}${cat.ask.endsWith("?") ? "" : "."}` : ""}</p>
    ${[1, 2, 3].map((l) => `<h4>${names[l]}</h4><div class="answers">${qs.filter((q) => q.level === l).map((q) => `<details class="qa"><summary>${esc(q.q)}</summary><p><b>${esc(q.answer)}</b>${q.extra ? `<br><small class="muted">${esc(q.extra)}</small>` : ""}</p></details>`).join("")}</div>`).join("")}`;
}

export function catMount(id) {
  $("#pop-read").addEventListener("click", (e) => { srs.markLessonRead(topicId(id), "popRead"); e.target.textContent = "Read"; });
}

// ------------------------------------------------------------------ playing

let game = null;

export async function playView(key) {
  game = { ...build(key, await load()), key, round: 0, at: 0, missed: [], scores: [] };
  return `${quizTop(game.night ? `<a href="#/pop">Pop culture</a>` : `<a href="${catHref(game.rounds[0].cat.id)}">Back to the cheat sheet</a>`, game.title)}<div id="play"></div>`;
}

export function playMount(isCurrent, rerender) {
  const root = $("#play");
  const g = game;

  const intro = () => {
    if (!isCurrent()) return;
    const { cat, questions } = g.rounds[g.round];
    const last = g.scores[g.round - 1];
    quizAt(`Round ${g.round + 1} of ${g.rounds.length}`, g.round, g.rounds.length);
    root.innerHTML = `<section class="card done">
      ${last ? `<p class="muted">${esc(g.rounds[g.round - 1].cat.title)}: ${last.filter(Boolean).length} of ${last.length}</p>` : ""}
      <p class="round-no">${esc(cat.group)}</p>
      <h2>${esc(cat.title)}</h2>
      <p class="muted">${questions.length} questions, easiest first</p>
      <button class="btn primary wide" id="go">Start round</button></section>`;
    $("#go").addEventListener("click", show);
    document.onkeydown = null;
  };

  const show = () => {
    if (!isCurrent()) return;
    const { questions } = g.rounds[g.round];
    const marks = (g.scores[g.round] ||= []);
    const q = questions[g.at];
    const all = g.rounds.reduce((a, r) => a + r.questions.length, 0), done = g.scores.flat().length;
    quizAt(`${g.night ? `Round ${g.round + 1}, ` : ""}${g.at + 1} of ${questions.length}`, done, all);
    root.innerHTML = `
      <section class="card flash quiz-card">
        <div class="clue-meta"><i>${esc(q.category)}</i></div>
        ${q.ask ? `<p class="muted ask">${esc(q.ask)}</p>` : ""}
        <div class="front ${q.q.length > 130 ? "long" : ""}">${esc(q.q)}</div>
        <div class="back hidden" id="back"><div class="answer">${esc(q.answer)}</div>${q.extra ? `<small class="muted">${esc(q.extra)}</small>` : ""}</div>
        ${moth}
      </section>
      <div id="controls"><button class="btn primary wide" id="reveal">Show answer</button>
        <p class="muted small center">Say your answer first, then check.</p></div>`;
    const reveal = () => {
      $("#back").classList.remove("hidden");
      $("#controls").innerHTML = `<div class="two"><button class="btn wide miss" id="miss">Missed it</button><button class="btn primary wide" id="got">Got it</button></div>`;
      $("#got").addEventListener("click", () => rate(true));
      $("#miss").addEventListener("click", () => rate(false));
    };
    const rate = (right) => {
      answer(q, right);
      marks.push(right);
      if (!right) g.missed.push(q);
      if (++g.at < questions.length) return show();
      g.at = 0;
      if (++g.round < g.rounds.length) return intro();
      finish();
    };
    $("#reveal").addEventListener("click", reveal);
    $(".quiz-card").addEventListener("click", () => { if ($("#reveal")) reveal(); });
    document.onkeydown = (e) => {
      if (!isCurrent()) { document.onkeydown = null; return; }
      if (typing(e)) return;
      if (e.key === " " && $("#reveal")) { e.preventDefault(); reveal(); }
      else if (!$("#reveal") && (e.key === "1" || e.key === "2")) rate(e.key === "2");
    };
  };

  const finish = () => {
    document.onkeydown = null;
    quizAt("Finished", 1, 1);
    const all = g.scores.flat(), right = all.filter(Boolean).length;
    srs.recordPop();
    root.innerHTML = `
      <section class="card done">
        <div class="score">${right}<small>/${all.length}</small></div>
        <p>${g.missed.length ? `${g.missed.length} miss${g.missed.length === 1 ? "" : "es"} saved as flashcards. They'll come back until they stick.` : "A clean sweep."}</p>
        <div class="row center-row"><button class="btn primary" id="again">Play again</button><a class="btn" href="#/pop">All categories</a></div>
      </section>
      ${g.night ? `<h2>By round</h2><div class="list">${g.rounds.map((r, i) => `<a class="item" href="${catHref(r.cat.id)}"><b>${esc(r.cat.title)}</b><small>${g.scores[i].filter(Boolean).length} of ${g.scores[i].length}. Open the cheat sheet</small></a>`).join("")}</div>` : ""}
      ${g.missed.length ? `<h2>What you missed</h2><div class="list">${g.missed.map((q, i) => `<div class="item"><b>${esc(q.answer)}</b><small>${esc(q.q)}</small><button class="linkish" data-save="${i}">+ Add to a deck</button></div>`).join("")}</div>` : ""}`;
    $("#again").addEventListener("click", rerender);
    $$("[data-save]").forEach((b) => b.addEventListener("click", () => openTagSheet(toCard(g.missed[+b.dataset.save]))));
    window.scrollTo(0, 0);
  };

  if (g.night) intro(); else show();
}
