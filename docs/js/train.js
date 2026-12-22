// The trainer's screens: Today (daily plan), Learn (lessons by subject), a lesson, and quizzes.
import { $, $$, esc, fmtDate, fmtNum, getJSON, md, pathToHash, toast } from "./util.js";
import * as srs from "./srs.js";
import * as decks from "./decks.js";
import * as trainer from "./trainer.js";
import { loadEpisodes } from "./listen.js";
import { openTagSheet } from "./learn.js";
import { searchBox } from "./crash.js";
import { BOOKS, areaColor, areaSpine, candle, icon, moth, quizAt, quizTop, sprig } from "./look.js";

const enc = encodeURIComponent;
export const lessonHref = (id) => `#/lesson/${enc(id)}`;
export const quizHref = (key) => `#/quiz/${enc(key)}`;

let topicsP = null;
export const topicStats = () => (topicsP ??= getJSON("data/stats/topics.json").catch((e) => { topicsP = null; throw e; }));

const pct = (x) => `${Math.round(100 * x)}%`;
const bar = (share) => `<span class="pbar"><span style="width:${Math.min(100, 100 * share)}%"></span></span>`;

function lessonStatus(l) {
  const s = srs.lessonState(l.id);
  if (!s) return "";
  return s.total ? `<span class="done-mark">${s.right} of ${s.total}</span>` : `<span class="done-mark">Read</span>`;
}

const lessonRow = (l) => `
  <a class="item lesson" href="${lessonHref(l.id)}" data-filter="${esc(`${l.title} ${l.about} ${l.area}`.toLowerCase())}">
    <b>${esc(l.title)}</b>${lessonStatus(l)}
    <small>${esc(l.about)}</small>
    <small>${l.minutes} min${l.answers >= 20 ? `, answers to ${fmtNum(l.clues)} past clues` : ""}</small>
  </a>`;

// ------------------------------------------------------------------ Today

export async function todayView() {
  const [index, topics, eps] = await Promise.all([trainer.lessonIndex(), topicStats(), loadEpisodes().catch(() => [])]);
  const due = decks.allDueCards().length;
  const day = srs.dayCounts();
  const ranked = trainer.rankLessons(index.lessons);
  const readToday = index.lessons.filter((l) => { const s = srs.lessonState(l.id); return s && srs.dayKey(new Date(s.t)) === srs.dayKey(); });
  const next = ranked[0];
  const read = index.lessons.filter((l) => srs.lessonState(l.id)).length;
  const streak = srs.streak();
  const acc = trainer.accuracy(topics.map((t) => t.id));
  const ep = eps[0];

  const reviewed = day.review || 0;
  const tile = (cls, href, title, sub, art = "") => `<a class="tile ${cls}" href="${href}">${art}<span class="tile-text"><b>${title}</b><small>${sub}</small></span></a>`;
  const stats = [streak ? `${streak} day streak` : "No streak yet", `${read} of ${index.lessons.length} lessons read`, acc ? `${pct(acc.share)} right` : ""].filter(Boolean);
  return `
    <div class="page-head"><h1>Today</h1><a href="#/settings">Settings</a></div>
    <p class="muted">${stats.join(". ")}.</p>
    <form id="lookup"><input id="lookup-q" type="search" class="filter" placeholder="Look up anything: Mark Twain, Tudors" aria-label="Look up anything" autocomplete="off" enterkeyhint="go"></form>
    <div class="list" id="lookup-hits" hidden></div>
    <div class="tiles today">
      ${tile("next ox", lessonHref(next.id), esc(next.title), day.lesson ? `Up next. You’ve read ${readToday.length === 1 ? "one" : readToday.length || "one"} today` : `Your next lesson, ${next.minutes} min`, sprig())}
      ${tile("mixed sg", quizHref("mixed"), "Mixed quiz", day.quiz ? "Done. Play again" : "10 real clues", `<img src="art/bust.webp" alt="">`)}
      ${tile("bk", due ? "#/review/all" : "#/practice", "Review", due ? `${due} card${due === 1 ? "" : "s"} due` : reviewed ? "All caught up" : "Nothing due", icon("practice", 30, 1.1))}
      ${tile("si", "#/listen", "Podcast", ep ? esc(ep.title) : "The daily drill", icon("listen", 30, 1.1))}
      ${tile("night tp", "#/play/night", "Pop culture trivia night", day.pop ? "Done today. Play again" : "Five quick rounds of bar trivia", `<img src="art/moths.webp" alt="">`)}
    </div>
    <h2>Lessons to do next</h2>
    <p class="muted small">Chosen by how often Jeopardy! asks about it and how you've been scoring, changing subject each time.</p>
    <div class="list">${ranked.slice(1, 5).map(lessonRow).join("")}</div>`;
}

// ------------------------------------------------------------------ Learn

/** The title of the Learn tab, with its two halves: lessons by subject, and Abridged. */
export const learnHead = (on) => `<div class="page-head"><h1>Learn</h1><nav class="halves" aria-label="Learn">
  ${[["subjects", "Subjects", "#/learn"], ["abridged", "Abridged", "#/abridged"]].map(([id, name, href]) => `<a href="${href}" ${id === on ? 'aria-current="page"' : ""}>${name}</a>`).join("")}</nav></div>`;

async function areaList() {
  const [topics, tx, { lessons }] = await Promise.all([topicStats(), getJSON("data/taxonomy.json"), trainer.lessonIndex()]);
  const total = topics.reduce((a, t) => a + t.clues, 0) || 1;
  return tx.topics.map((a) => {
    const ts = topics.filter((t) => t.parent === a.name);
    const mine = lessons.filter((l) => l.area === a.name);
    return { name: a.name, topics: ts, share: ts.reduce((x, t) => x + t.clues, 0) / total, lessons: mine,
      read: mine.filter((l) => srs.lessonState(l.id)).length, acc: trainer.accuracy(ts.map((t) => t.id)) };
  }).filter((a) => a.topics.length).sort((a, b) => b.share - a.share);
}

export async function learnView(sort = "subjects") {
  const [index, topics, areas] = await Promise.all([trainer.lessonIndex(), topicStats(), areaList()]);
  const { lessons } = index;
  const start = lessons.find((l) => l.id === trainer.START_HERE);
  const spine = (a) => areaSpine(a.name, `#/area/${enc(a.name)}`, `${(100 * a.share).toFixed(1)}%`, `${a.name}, ${(100 * a.share).toFixed(1)} percent of clues, ${a.read} of ${a.lessons.length} lessons read`);
  const shelved = areas.filter((a) => BOOKS[a.name]);
  const shelf = (from, to, before = "", after = "") => `<div class="shelf">${before}${shelved.slice(from, to).map(spine).join("")}${after}</div><div class="board"></div>`;
  return `
    ${learnHead("subjects")}
    <input id="lesson-filter" type="search" class="filter" placeholder="Find a lesson or name: opera, Mark Twain" aria-label="Find a lesson or name" autocomplete="off">
    <div class="list" id="term-hits" hidden></div>
    <div class="list" id="lesson-hits" ${sort === "asked" ? "" : "hidden"}>${lessons.map(lessonRow).join("")}<p class="none" hidden>No lesson mentions that. Try Today’s search to look up anything.</p></div>
    <div id="shelves" ${sort === "asked" ? "hidden" : ""}>
      <div class="bookcase"><div class="dentils"></div>
        ${shelf(0, 5, "", `<img class="bust" src="art/bust.webp" alt="">`)}
        ${shelf(5, 10, candle(0.9))}
        ${shelf(10, 16)}
      </div>
      <p class="lede">Each book is a subject. The number is its share of all Jeopardy! clues, so start from the top left.</p>
      ${start && !srs.lessonState(start.id) ? `<h2>Start here</h2><div class="list">${lessonRow(start)}</div>` : ""}
      <h2>More ways in</h2>
      <div class="list">
        <a class="item" href="#/learn/asked"><b>All ${lessons.length} lessons, most asked first</b><small>Together they teach the answers to ${pct(index.covered / index.clues)} of ${fmtNum(index.clues)} past clues</small></a>
        <a class="item" href="#/study"><b>What Jeopardy! asks</b><small>All ${topics.length} topics ranked, trigger words, category names and top answers</small></a>
        <a class="item" href="#/explore"><b>Explore anything</b><small>Drill down into any topic, with notes and podcasts on request</small></a>
      </div>
    </div>`;
}

export function learnMount(sort) {
  const found = searchBox($("#lesson-filter"), $("#term-hits"));
  $("#lesson-filter").addEventListener("input", (e) => {
    const words = e.target.value.trim().toLowerCase().split(/\s+/).filter(Boolean);
    const rows = $$("#lesson-hits a.lesson");
    for (const el of rows) el.hidden = !words.every((w) => el.dataset.filter.includes(w));
    const list = Boolean(words.length) || sort === "asked";
    const any = rows.some((el) => !el.hidden);
    $("#lesson-hits").hidden = !list || (!any && found().length > 0);
    $("#shelves").hidden = list;
    $("#lesson-hits .none").hidden = any;
  });
}

/** One book off the shelf: its lessons, a quiz and every topic in it. */
export async function areaView(name) {
  const a = (await areaList()).find((x) => x.name === name);
  if (!a) throw new Error("That subject isn't on the shelf.");
  return `
    <div class="crumbs row between"><a href="#/learn">Learn</a><span>${a.read} of ${a.lessons.length} read</span></div>
    <article class="paper">
      <header class="cover ${areaColor(name)}"><h1>${esc(name)}</h1><p>${(100 * a.share).toFixed(1)}% of all clues.${a.acc ? ` You’ve got ${pct(a.acc.share)} of your recent ones right.` : ""}</p>${sprig()}</header>
      <div class="list inset">${a.lessons.map(lessonRow).join("")}</div>
      <div class="inset"><a class="btn primary wide" href="${quizHref("area:" + a.name)}">Quiz me on ${esc(a.name)}</a></div>
    </article>
    <h2>Every topic in ${esc(a.name)}</h2>
    <p class="muted small">Each one opens a cheat sheet. The number is how many past clues it has.</p>
    <div class="chips">${a.topics.map((t) => `<a class="chip" href="${pathToHash([t.parent, t.name])}">${esc(t.name)} <small>${fmtNum(t.clues)}</small></a>`).join("")}</div>`;
}

// ------------------------------------------------------------------ one lesson

let openLesson = null;
let openPages = {};

/** The crash course page of each answer in a lesson, for the lessons that have them. */
const termPages = (id) => getJSON("data/crash/index.json").then((x) => x.lessons[id] || {}).catch(() => ({}));

export async function lessonView(id) {
  const [l, mem, index, pages] = await Promise.all([trainer.lesson(id), decks.memIndex(), trainer.lessonIndex(), termPages(id)]);
  const info = index.lessons.find((x) => x.id === id);
  openLesson = l;
  openPages = pages;
  const flash = mem.decks.filter((d) => l.topics.includes(d.subject));
  const taught = Object.keys(l.counts).length;
  return `
    <div class="crumbs row between"><span><a href="#/learn">Learn</a>, ${BOOKS[l.area] ? `<a href="#/area/${enc(l.area)}">${esc(l.area)}</a>` : esc(l.area)}</span><span>${l.minutes || info?.minutes || 3} min</span></div>
    <article class="paper">
    <header class="cover ${areaColor(l.area)}"><h1>${esc(l.title)}</h1><p>${esc(l.about)}</p>${sprig()}</header>
    <div class="inset">
    ${taught >= 20 ? `<p class="muted small">Tap any <strong class="demo">underlined answer</strong> ${Object.keys(pages).length ? "for a crash course on it and every clue it answered" : "to see how it's been asked"}. These ${fmtNum(taught)} answers were correct responses to ${fmtNum(l.clues)} clues.</p>` : ""}
    <div class="prose lesson-body" id="lesson-body">${md(l.body)}</div>
    <section class="recall">
      <div><b>Now try to recall it</b><br><span class="muted small">10 real clues from this lesson. Anything you miss becomes a flashcard.</span></div>
      <a class="btn primary wide" href="${quizHref("lesson:" + l.id)}" id="lesson-quiz">Quiz me</a>
      <button class="btn wide" id="mark-read">${srs.lessonState(l.id) ? "Read" : "Mark as read"}</button>
    </section></div></article>
    ${flash.length ? `<h2>Lists to memorize</h2><div class="list">${flash.map((d) => `<a class="item" href="#/deck/mem:${d.id}"><b>${esc(d.title)}</b><small>${d.count} flashcards</small></a>`).join("")}</div>` : ""}
    <h2>Go deeper</h2>
    <div class="chips" id="lesson-topics"></div>`;
}

export async function lessonMount(id, token, isCurrent) {
  const l = openLesson;
  $("#mark-read").addEventListener("click", (e) => {
    srs.markLessonRead(l.id);
    e.target.textContent = "Read";
    toast("Marked as read");
  });
  $("#lesson-quiz").addEventListener("click", () => srs.markLessonRead(l.id));

  const byKey = {};
  for (const [term, n] of Object.entries(l.counts)) byKey[decks.normAnswer(term)] = n;
  for (const el of $$("#lesson-body strong")) {
    const n = byKey[decks.normAnswer(el.textContent)];
    if (!n) { el.classList.add("plain"); continue; }
    const page = openPages[decks.normAnswer(el.textContent)];
    if (page) { el.innerHTML = `<a href="#/term/${enc(page)}">${el.innerHTML}</a>`; continue; }
    el.tabIndex = 0;
    el.setAttribute("role", "button");
    const open = () => termSheet(l, el.textContent, n);
    el.addEventListener("click", open);
    el.addEventListener("keydown", (e) => { if (e.key === "Enter") open(); });
  }
  const topics = await topicStats();
  if (!isCurrent()) return;
  $("#lesson-topics").innerHTML = topics.filter((t) => l.topics.includes(t.id))
    .map((t) => `<a class="chip" href="${pathToHash([t.parent, t.name])}">${esc(t.name)} cheat sheet</a>`).join("");
}

/** The sheet behind a bold answer: how often it's asked, and a real clue or two. */
async function termSheet(l, term, count) {
  const key = decks.normAnswer(term);
  const same = (a) => { const k = decks.normAnswer(a); return k === key || k.endsWith(" " + key) || key.endsWith(" " + k); };
  document.querySelector(".sheet")?.remove();
  const el = document.createElement("div");
  el.className = "sheet";
  const draw = (samples, triggers) => {
    el.innerHTML = `<div class="sheet-body" role="dialog" aria-label="${esc(term)}">
      <h3>${esc(term)}</h3>
      <p class="muted small">The answer to ${fmtNum(count)} clue${count === 1 ? "" : "s"} in the archive.</p>
      ${triggers?.length ? `<div class="triggers">Giveaway words: ${triggers.slice(0, 5).map(([w]) => `<span class="trig">${esc(w)}</span>`).join("")}</div>` : ""}
      ${samples.map((c) => `<p class="sample">${esc(c[0])}<br><small class="muted">${esc(c[2])} · ${esc(fmtDate(c[3]))}</small></p>`).join("") || `<p class="muted">No sample clue saved for this one.</p>`}
      <div class="row"><button class="btn primary" id="sheet-close">Close</button><a class="btn" href="${pathToHash([term])}">Look it up</a></div>
    </div>`;
    $("#sheet-close", el).addEventListener("click", () => el.remove());
  };
  el.addEventListener("click", (e) => { if (e.target === el || e.target.closest("a")) el.remove(); });
  const mine = l.practice.filter((c) => same(c[1]));
  draw(mine.slice(0, 3));
  document.body.appendChild(el);
  // The topic's cheat sheet has more examples and the trigger words.
  for (const t of l.topics) {
    const d = await getJSON(`data/stats/topics/${t.replace("/", "--")}.json`).catch(() => null);
    const a = d?.answers.find((x) => decks.normAnswer(x.answer) === key) || d?.answers.find((x) => same(x.answer));
    if (!a) continue;
    const seen = new Set(mine.map((c) => c[0]));
    if (el.isConnected) draw([...mine, ...a.samples.filter((s) => !seen.has(s[0]))].slice(0, 4), a.triggers);
    break;
  }
}

// ------------------------------------------------------------------ quiz

let quiz = null;

export async function quizView(key) {
  quiz = { ...(await trainer.buildQuiz(key, await topicStats())), key, at: 0, right: 0, missed: [] };
  const back = quiz.kind === "lesson" ? `<a href="${lessonHref(quiz.id)}">Back to the lesson</a>`
    : quiz.kind === "show" ? `<a href="#/show/${enc(quiz.id)}">Back to the overview</a>` : `<a href="#/practice">Practice</a>`;
  return `${quizTop(back, quiz.title)}<div id="quiz"></div>`;
}

export function quizMount(token, isCurrent, rerender) {
  const root = $("#quiz");
  const q = quiz;
  let topicNames = {};
  topicStats().then((ts) => { topicNames = Object.fromEntries(ts.map((t) => [t.id, t.name])); });

  const show = () => {
    if (!isCurrent()) return;
    if (q.at >= q.clues.length) return finish();
    const c = q.clues[q.at];
    const worth = c.round === "FJ" ? "Final Jeopardy!" : c.value && !c.dd ? `$${c.value}` : c.dd ? "Daily Double" : "";
    quizAt(`${q.at + 1} of ${q.clues.length}`, q.at, q.clues.length);
    root.innerHTML = `
      <section class="card flash quiz-card">
        <div class="clue-meta"><i>${esc(c.category)}</i>${worth ? `<span class="worth">${esc(worth)}</span>` : ""}</div>
        <div class="front ${c.clue.length > 130 ? "long" : ""}">${esc(c.clue)}</div>
        <div class="back hidden" id="back"><div class="answer">${esc(c.answer)}</div><small class="stamp" id="where"></small></div>
        ${moth}
      </section>
      <div id="controls"><button class="btn primary wide" id="reveal">Show answer</button>
        <p class="muted small center">Say your answer first, then check.</p></div>`;
    const reveal = () => {
      $("#back").classList.remove("hidden");
      $("#where").innerHTML = `${esc(fmtDate(c.date))}${topicNames[c.topic] ? `<span>${esc(topicNames[c.topic])}</span>` : ""}`;
      $("#controls").innerHTML = `<div class="two"><button class="btn wide miss" id="miss">Missed it</button><button class="btn primary wide" id="got">Got it</button></div>`;
      $("#got").addEventListener("click", () => rate(true));
      $("#miss").addEventListener("click", () => rate(false));
    };
    const rate = (right) => {
      trainer.answer(c, right);
      if (right) q.right++; else q.missed.push(c);
      q.at++;
      show();
    };
    $("#reveal").addEventListener("click", reveal);
    $(".quiz-card").addEventListener("click", () => { if ($("#reveal")) reveal(); });
    document.onkeydown = (e) => {
      if (!isCurrent()) { document.onkeydown = null; return; }
      if (e.key === " " && $("#reveal")) { e.preventDefault(); reveal(); }
      else if (!$("#reveal") && (e.key === "1" || e.key === "2")) rate(e.key === "2");
    };
  };

  const finish = async () => {
    document.onkeydown = null;
    quizAt("Finished", 1, 1);
    srs.recordQuiz(q.kind, q.id, q.right, q.clues.length);
    const index = await trainer.lessonIndex().catch(() => ({ lessons: [] }));
    if (!isCurrent()) return;
    // After a miss, point at the unread lesson that covers it.
    const missedTopics = new Set(q.missed.map((c) => c.topic));
    const helpful = trainer.rankLessons(index.lessons.filter((l) => l.id !== trainer.START_HERE && !(q.kind === "lesson" && l.id === q.id) && l.topics.some((t) => missedTopics.has(t)))).slice(0, 3);
    root.innerHTML = `
      <section class="card done">
        <div class="score">${q.right}<small>/${q.clues.length}</small></div>
        <p>${q.missed.length ? `${q.missed.length} miss${q.missed.length === 1 ? "" : "es"} saved as flashcards. They'll come back until they stick.` : "A clean sweep."}</p>
        <div class="row center-row"><button class="btn primary" id="again">${q.kind === "show" ? "Play again" : `Another ${q.clues.length}`}</button><a class="btn" href="#/">Today</a></div>
      </section>
      ${q.missed.length ? `<h2>What you missed</h2><div class="list">${q.missed.map((c, i) => `<div class="item"><b>${esc(c.answer)}</b><small>${esc(c.clue)}</small><button class="linkish" data-save="${i}">+ Add to a deck</button></div>`).join("")}</div>` : ""}
      ${helpful.length && q.kind !== "lesson" ? `<h2>Lessons that would help</h2><div class="list">${helpful.map(lessonRow).join("")}</div>` : ""}
      ${q.kind === "lesson" ? `<h2>Keep going</h2><div class="list">${trainer.rankLessons(index.lessons).slice(0, 2).map(lessonRow).join("")}</div>` : ""}`;
    $("#again").addEventListener("click", rerender);
    $$("[data-save]").forEach((b) => b.addEventListener("click", () => openTagSheet(decks.clueToCard(q.missed[+b.dataset.save], "", ""))));
    window.scrollTo(0, 0);
  };
  show();
}

// ------------------------------------------------------------------ the top of the Practice tab

export async function strengthsHTML() {
  const topics = await topicStats().catch(() => []);
  const areas = {};
  for (const t of topics) (areas[t.parent] ||= []).push(t);
  const rows = Object.entries(areas).map(([name, ts]) => ({ name, score: ts.reduce((a, t) => a + t.score, 0), acc: trainer.accuracy(ts.map((t) => t.id)) }));
  const tried = rows.filter((r) => r.acc).sort((a, b) => a.acc.share - b.acc.share);
  const rest = rows.filter((r) => !r.acc).sort((a, b) => b.score - a.score);
  return `
    <section class="card hero">
      <div><b>Mixed quiz</b><br><span class="muted small">10 real clues across subjects, weighted toward what's asked most and what you miss.</span></div>
      <a class="btn primary wide" href="${quizHref("mixed")}">Start</a>
    </section>
    <h2>Quiz by subject</h2>
    ${tried.length ? `<p class="muted small">Weakest first, from your most recent answers.</p>` : ""}
    <div class="list">${tried.map((r) => `<a class="item" href="${quizHref("area:" + r.name)}"><b>${esc(r.name)}</b>${bar(r.acc.share)}<small>${r.acc.right} of your last ${r.acc.total} right</small></a>`).join("")}</div>
    ${rest.length ? `<div class="chips quiz-chips">${rest.map((r) => `<a class="chip" href="${quizHref("area:" + r.name)}">${esc(r.name)}</a>`).join("")}</div>` : ""}`;
}
