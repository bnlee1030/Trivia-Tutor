// The trainer's screens: Today (daily plan), Learn (lessons by subject), a lesson, and quizzes.
import { $, $$, esc, fmtDate, fmtNum, getJSON, md, pathToHash, toast } from "./util.js";
import * as srs from "./srs.js";
import * as decks from "./decks.js";
import * as trainer from "./trainer.js";
import { loadEpisodes } from "./listen.js";
import { openTagSheet } from "./learn.js";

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
  return s.total ? `<span class="done-mark">✓ ${s.right}/${s.total}</span>` : `<span class="done-mark">✓ read</span>`;
}

const lessonRow = (l) => `
  <a class="item lesson" href="${lessonHref(l.id)}" data-filter="${esc(`${l.title} ${l.about} ${l.area}`.toLowerCase())}">
    <b>${esc(l.title)}</b>${lessonStatus(l)}
    <small>${esc(l.about)}</small>
    <small>${l.minutes} min${l.answers >= 20 ? ` · answers to ${fmtNum(l.clues)} past clues` : ""}</small>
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

  const step = (n, done, title, sub, href, action) => `
    <a class="step ${done ? "done" : ""}" href="${href}">
      <span class="tick">${done ? "✓" : n}</span>
      <span class="step-text"><b>${title}</b><small>${sub}</small></span>
      <span class="go">${action}</span>
    </a>`;
  const reviewed = day.review || 0;
  return `
    <h1>Today</h1>
    <section class="card plan">
      ${step(1, !due, "Review your misses", due ? `${due} card${due === 1 ? "" : "s"} due` : reviewed ? "All caught up" : "Nothing due. Clues you miss show up here.", due ? "#/review/all" : "#/practice", due ? "Start" : "")}
      ${step(2, Boolean(day.lesson), day.lesson ? `Learned: ${esc(readToday.map((l) => l.title).join(", ") || "a lesson")}` : esc(next.title), day.lesson ? `Up next: ${esc(next.title)}` : `${next.minutes} min lesson · ${esc(next.area)}`, lessonHref(next.id), day.lesson ? "More" : "Read")}
      ${step(3, Boolean(day.quiz), "Mixed quiz", "10 real clues across subjects, more from your weak spots", quizHref("mixed"), day.quiz ? "Again" : "Play")}
      ${step(4, Boolean(day.pop), "Pop culture trivia night", "Five quick rounds of bar trivia", "#/play/night", day.pop ? "Again" : "Play")}
      ${ep ? step("🎧", false, esc(ep.title), "Listen when you're on the move", "#/listen", "Listen")
        : step("🎧", false, "Podcast", "The daily drill and any episodes you've made", "#/listen", "Open")}
    </section>

    <div class="stats">
      <div><b>${streak}</b><small>day streak</small></div>
      <div><b>${read}/${index.lessons.length}</b><small>lessons read</small></div>
      <div><b>${acc ? pct(acc.share) : "–"}</b><small>quiz score</small></div>
    </div>

    <form id="lookup" class="lookup">
      <input id="lookup-q" type="search" placeholder="Look up anything: cassowary, Tudors…" autocomplete="off" enterkeyhint="go">
      <button class="btn">Go</button>
    </form>

    <h2>Lessons to do next</h2>
    <p class="muted small">Chosen by how often Jeopardy! asks about it and how you've been scoring, changing subject each time.</p>
    <div class="list">${ranked.slice(1, 5).map(lessonRow).join("")}</div>`;
}

// ------------------------------------------------------------------ Learn

export async function learnView(sort = "subjects") {
  const [index, topics, tx] = await Promise.all([trainer.lessonIndex(), topicStats(), getJSON("data/taxonomy.json")]);
  const { lessons } = index;
  const segs = [["subjects", "By subject"], ["asked", "Most asked first"]]
    .map(([id, label]) => `<a class="seg ${sort === id ? "on" : ""}" href="#/learn${id === "asked" ? "/asked" : ""}">${label}</a>`).join("");

  let body;
  if (sort === "asked") {
    body = `<div class="list" id="lessons">${lessons.map(lessonRow).join("")}</div>`;
  } else {
    const total = topics.reduce((a, t) => a + t.clues, 0) || 1;
    const areas = tx.topics.map((a) => {
      const ts = topics.filter((t) => t.parent === a.name);
      return { name: a.name, topics: ts, share: ts.reduce((x, t) => x + t.clues, 0) / total, score: ts.reduce((x, t) => x + t.score, 0), lessons: lessons.filter((l) => l.area === a.name) };
    }).filter((a) => a.topics.length).sort((a, b) => b.score - a.score);
    const start = lessons.filter((l) => l.id === trainer.START_HERE);
    body = `
      <div class="list">${start.map(lessonRow).join("")}</div>
      <div id="lessons">${areas.map((a) => {
        const read = a.lessons.filter((l) => srs.lessonState(l.id)).length;
        const acc = trainer.accuracy(a.topics.map((t) => t.id));
        return `<details class="area" data-area="${esc(a.name)}">
          <summary><span class="area-head"><b>${esc(a.name)}</b><small>${(100 * a.share).toFixed(1)}% of clues · ${read}/${a.lessons.length} lesson${a.lessons.length === 1 ? "" : "s"} read${acc ? ` · ${pct(acc.share)} right` : ""}</small></span></summary>
          <div class="list">${a.lessons.map(lessonRow).join("")}</div>
          <p class="area-actions"><a class="btn small primary" href="${quizHref("area:" + a.name)}">Quiz me on ${esc(a.name)}</a></p>
          <h4>Every topic in ${esc(a.name)}</h4>
          <div class="chips">${a.topics.map((t) => `<a class="chip" href="${pathToHash([t.parent, t.name])}">${esc(t.name)} <small>${fmtNum(t.clues)}</small></a>`).join("")}</div>
        </details>`;
      }).join("")}</div>`;
  }
  return `
    <h1>Learn</h1>
    <p class="muted">${lessons.length} short lessons. Together they teach the correct responses to ${pct(index.covered / index.clues)} of the ${fmtNum(index.clues)} clues in the archive.</p>
    <input id="lesson-filter" type="search" class="filter" placeholder="Find a lesson: monarchs, Bible, opera…">
    <div class="segs">${segs}</div>
    ${body}
    <h2>What Jeopardy! asks</h2>
    <div class="list">
      <a class="item" href="#/study"><b>All ${topics.length} topics, ranked</b><small>Every clue sorted into plain subjects, plus trigger words, category names and top answers</small></a>
      <a class="item" href="#/explore"><b>Explore anything</b><small>Drill down into any topic, with notes and podcasts on request</small></a>
    </div>`;
}

const openAreas = new Set(); // stays open when you come back from a lesson

export function learnMount() {
  const boxes = $$("details.area");
  for (const d of boxes) {
    d.open = openAreas.has(d.dataset.area);
    d.addEventListener("toggle", () => { if (!$("#lesson-filter").value) openAreas[d.open ? "add" : "delete"](d.dataset.area); });
  }
  $("#lesson-filter").addEventListener("input", (e) => {
    const words = e.target.value.trim().toLowerCase().split(/\s+/).filter(Boolean);
    for (const el of $$("a.lesson")) el.style.display = words.every((w) => el.dataset.filter.includes(w)) ? "" : "none";
    for (const d of boxes) {
      const any = $$("a.lesson", d).some((el) => el.style.display !== "none");
      d.style.display = any || !words.length ? "" : "none";
      d.open = words.length ? any : openAreas.has(d.dataset.area);
    }
  });
}

// ------------------------------------------------------------------ one lesson

let openLesson = null;

export async function lessonView(id) {
  const [l, mem] = await Promise.all([trainer.lesson(id), decks.memIndex()]);
  openLesson = l;
  const flash = mem.decks.filter((d) => l.topics.includes(d.subject));
  const taught = Object.keys(l.counts).length;
  return `
    <div class="crumbs"><a href="#/learn">Learn</a> › ${esc(l.area)}</div>
    <h1>${esc(l.title)}</h1>
    <p class="muted">${esc(l.about)}</p>
    ${taught >= 20 ? `<p class="muted small">Tap any <strong class="demo">bold answer</strong> to see how it's been asked. These ${fmtNum(taught)} answers were correct responses to ${fmtNum(l.clues)} clues.</p>` : ""}
    <article class="prose lesson-body" id="lesson-body">${md(l.body)}</article>
    <section class="card hero">
      <div><b>Now try to recall it</b><br><span class="muted small">10 real clues from this lesson. Anything you miss becomes a flashcard.</span></div>
      <a class="btn primary wide" href="${quizHref("lesson:" + l.id)}" id="lesson-quiz">Quiz me</a>
      <button class="btn" id="mark-read">${srs.lessonState(l.id) ? "✓ Read" : "Mark as read"}</button>
    </section>
    ${flash.length ? `<h2>Lists to memorize</h2><div class="list">${flash.map((d) => `<a class="item" href="#/deck/mem:${d.id}"><b>${esc(d.title)}</b><small>${d.count} flashcards</small></a>`).join("")}</div>` : ""}
    <h2>Go deeper</h2>
    <div class="chips" id="lesson-topics"></div>`;
}

export async function lessonMount(id, token, isCurrent) {
  const l = openLesson;
  $("#mark-read").addEventListener("click", (e) => {
    srs.markLessonRead(l.id);
    e.target.textContent = "✓ Read";
    toast("Marked as read");
  });
  $("#lesson-quiz").addEventListener("click", () => srs.markLessonRead(l.id));

  const byKey = {};
  for (const [term, n] of Object.entries(l.counts)) byKey[decks.normAnswer(term)] = n;
  for (const el of $$("#lesson-body strong")) {
    const n = byKey[decks.normAnswer(el.textContent)];
    if (!n) { el.classList.add("plain"); continue; }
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
  const back = quiz.kind === "lesson" ? `<a href="${lessonHref(quiz.id)}">Back to the lesson</a>` : `<a href="#/practice">Practice</a>`;
  return `<div class="crumbs">${back}</div><h1 class="quiz-title">${esc(quiz.title)}</h1><div id="quiz"></div>`;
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
    root.innerHTML = `
      <div class="qdots" aria-label="Question ${q.at + 1} of ${q.clues.length}">${q.clues.map((_, i) => `<i class="${i < q.at ? (q.missed.includes(q.clues[i]) ? "bad" : "ok") : i === q.at ? "now" : ""}"></i>`).join("")}</div>
      <section class="card flash quiz-card">
        <div class="clue-meta"><b>${esc(c.category)}</b>${worth ? ` · ${esc(worth)}` : ""}</div>
        <div class="front">${esc(c.clue)}</div>
        <div class="back hidden" id="back"><div class="answer">${esc(c.answer)}</div><small class="muted" id="where"></small></div>
      </section>
      <div id="controls"><button class="btn primary wide" id="reveal">Show answer</button>
        <p class="muted small center">Say your answer first, then check.</p></div>`;
    const reveal = () => {
      $("#back").classList.remove("hidden");
      $("#where").textContent = `${topicNames[c.topic] || ""} · ${fmtDate(c.date)}`;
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
        <div class="row center-row"><button class="btn primary" id="again">Another ${q.clues.length}</button><a class="btn" href="#/">Today</a></div>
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
