import { $, $$, esc, fmtDate, fmtNum, getJSON, md, pathKey, pathToHash, toast } from "./util.js";
import { icon } from "./look.js";
import { getSettings, hasClaude, hasGitHub, saveSettings } from "./settings.js";
import * as gh from "./github.js";
import * as archive from "./archive.js";
import * as claude from "./claude.js";
import * as learn from "./learn.js";
import * as train from "./train.js";
import { listenView, listenMount, loadEpisodes } from "./listen.js";
import * as srs from "./srs.js";
import * as decks from "./decks.js";
import * as trainer from "./trainer.js";
import * as pop from "./pop.js";
import * as abridged from "./abridged.js";
import * as crash from "./crash.js";

const view = $("#view");
let renderToken = 0;
for (const el of $$(".tabs [data-icon]")) el.innerHTML = icon(el.dataset.icon);

// ------------------------------------------------------------------ shared data

let taxonomyP = null;
const taxonomy = () => (taxonomyP ??= getJSON("data/taxonomy.json").catch(() => ({ topics: [] })));
let statsP = null;
const statsTopics = () => (statsP ??= getJSON("data/stats/topics.json", { fresh: true }).catch(() => null));

async function taxonomyNode(path) {
  const tx = await taxonomy();
  const top = tx.topics.find((t) => t.name === path[0]);
  if (!top) return null;
  if (path.length === 1) return { top, child: null, children: top.children.map((c) => c.name) };
  if (path.length === 2) {
    const child = top.children.find((c) => c.name === path[1]);
    if (child) return { top, child, children: [] };
  }
  return null;
}

// ------------------------------------------------------------------ small components

// Plain subject names for creative category titles ("THE BARD" -> Shakespeare). The list covers every category
// ever used (2 MB), so it's only loaded by the screens that show it.
let subjectOf = () => "";
async function loadSubjects() {
  const [mapping, tx] = await Promise.all([decks.categorySubjects(), taxonomy()]);
  const names = {};
  for (const top of tx.topics) for (const ch of top.children) names[ch.id] = ch.name;
  subjectOf = (category) => names[mapping[decks.normCategory(category)]] || "";
}

// Every clue on screen is registered so its ☆ / + Deck buttons can save the full card.
const clueCards = new Map();
function registerClue(c) {
  const card = decks.clueToCard({ ...c, value: c.value || "", round: c.round || "J" }, "", "");
  delete card.deck;
  clueCards.set(card.id, card);
  return card;
}

const clueCard = (c, { showMeta = true } = {}) => {
  const card = registerClue(c);
  const subject = subjectOf(c.category);
  const fav = srs.hasTag("Favorites", card.id);
  return `
  <details class="clue">
    <summary>
      <span class="clue-text">${esc(c.clue)}</span>
      ${showMeta ? `<span class="clue-meta">${subject ? `<span class="subj">${esc(subject)}</span> · ` : ""}${esc(c.category)} · ${esc(fmtDate(c.date))}${c.value ? ` · $${esc(c.value)}` : ""}${c.dd ? ' · <b class="dd">Daily Double</b>' : ""}</span>` : ""}
    </summary>
    <div class="answer">${esc(c.answer)}
      <span class="clue-actions"><button class="icon" data-fav="${esc(card.id)}" aria-label="Favorite">${fav ? "★" : "☆"}</button><button class="icon" data-tagclue="${esc(card.id)}" aria-label="Add to deck">+ Deck</button></span>
    </div>
  </details>`;
};

document.addEventListener("click", (e) => {
  const fav = e.target.closest("[data-fav]");
  const tag = e.target.closest("[data-tagclue]");
  if (!fav && !tag) return;
  e.preventDefault();
  const card = clueCards.get((fav || tag).dataset.fav || (fav || tag).dataset.tagclue);
  if (!card) return;
  if (tag) return learn.openTagSheet(card);
  const on = !srs.hasTag("Favorites", card.id);
  srs.setTag("Favorites", card, on);
  fav.textContent = on ? "★" : "☆";
  toast(on ? "Saved to Favorites" : "Removed from Favorites");
});

// Games imported from the dataset have no show number, so they go by their date.
const gameName = (show, date) => (show ? `Show #${show}` : fmtDate(date));

const sampleToClue = (s) => ({ clue: s[0], answer: s[1], category: s[2], date: s[3] });

const empty = (msg) => `<div class="empty">${msg}</div>`;

function setupBanner() {
  const missing = [];
  if (!hasClaude()) missing.push("an Anthropic API key (for notes)");
  if (!hasGitHub()) missing.push("a GitHub token (for podcasts and saving your library)");
  if (!missing.length) return "";
  return `<a class="banner" href="#/settings">Finish setup: add ${missing.join(" and ")} →</a>`;
}

function podcastControls(id, minutes) {
  const opts = [8, 15, 25, 40].map((m) => `<option value="${m}" ${m === minutes ? "selected" : ""}>${m} min</option>`).join("");
  return `<div class="row"><select id="${id}-min" aria-label="Length">${opts}</select>
    <button class="btn primary" id="${id}">Make podcast</button></div>`;
}

// ------------------------------------------------------------------ views

function homeMount() {
  if (!$("#lookup")) return;
  const found = crash.searchBox($("#lookup-q"), $("#lookup-hits"), (q, hits) =>
    `<a class="item" href="${pathToHash([q])}"><b>${hits.length ? "Something else" : `Look up “${esc(q)}”`}</b><small>${hits.length ? `Look up “${esc(q)}” in the whole archive` : "Search the whole archive"}</small></a>`);
  $("#lookup").addEventListener("submit", (e) => {
    e.preventDefault();
    const q = $("#lookup-q").value.trim();
    const top = found()[0];
    if (top && top.rank < 2) location.hash = `#/term/${encodeURIComponent(top.id)}`;
    else if (q) location.hash = pathToHash([q]);
  });
}

async function exploreView() {
  const tx = await taxonomy();
  const stats = await statsTopics();
  const recent = gh.recentEntries().slice(0, 8);
  const counts = {};
  for (const t of stats || []) counts[t.parent] = (counts[t.parent] || 0) + t.clues;
  return `
    <div class="crumbs"><a href="#/learn">Learn</a></div>
    <h1>Explore</h1>
    ${setupBanner()}
    <p class="muted">Pick a subject, then keep drilling down: Science &amp; Nature › Birds › Flightless birds › Cassowary. Every topic gets notes, real past clues and a podcast button.</p>
    <div class="list">${tx.topics.map((t) => `
      <a class="item" href="${pathToHash([t.name])}">
        <b>${esc(t.name)}</b>
        <small>${t.children.length} subtopics${counts[t.name] ? ` · ${fmtNum(counts[t.name])} Jeopardy! clues` : ""}</small>
      </a>`).join("")}</div>
    ${recent.length ? `<h2>Recently opened</h2><div class="chips">${recent.map((r) => `<a class="chip" href="${pathToHash(r.path)}">${esc(r.path[r.path.length - 1])}</a>`).join("")}</div>` : ""}`;
}

// The topic page: notes, Jeopardy! history, subtopics, podcast.
async function topicView(path) {
  const key = pathKey(path);
  const name = path[path.length - 1];
  const tnode = await taxonomyNode(path);
  const entry = gh.cachedEntry(key) || { path, notes: "", children: [] };
  const crumbs = path.slice(0, -1).map((p, i) => `<a href="${pathToHash(path.slice(0, i + 1))}">${esc(p)}</a>`).join(" › ");
  return `
    <div class="crumbs"><a href="#/explore">Explore</a>${crumbs ? " › " + crumbs : ""}</div>
    <h1>${esc(name)}</h1>
    ${tnode?.child ? `<section class="card"><div class="row between"><h3>Learn it</h3><a class="btn small primary" href="${train.quizHref("topic:" + tnode.child.id)}">Quiz me</a></div>
      <div id="topic-lessons" class="list"></div></section>` : ""}
    <section class="card">
      <h3>Podcast</h3>
      <p class="muted">Two hosts teach you ${esc(name)}${path.length > 1 ? ` (in the context of ${esc(path.slice(0, -1).join(" › "))})` : ""}, plus how it shows up on Jeopardy!</p>
      ${podcastControls("pod", getSettings().podcastMinutes)}
    </section>
    <section class="card">
      <div class="row between"><h3>Notes</h3><button class="btn small" id="write-notes">${entry.notes ? "Rewrite" : "Write notes"}</button></div>
      <div id="notes" class="prose">${entry.notes ? md(entry.notes) : `<p class="muted">No notes yet. Tap “Write notes” for the trivia-ready version: key facts, how Jeopardy! asks about it, and memory hooks.</p>`}</div>
    </section>
    ${tnode?.child ? `
      <section class="card"><h3>Flashcards</h3><div id="flash-links" class="list"></div></section>
      <section class="card" id="guide-card" hidden><h3>Study guide</h3><div id="guide" class="prose"></div></section>
      <section class="card"><h3>Pavlovs: if you see this, think that</h3><div id="pavlovs"><p class="muted">Loading…</p></div></section>
      <section class="card"><h3>Jeopardy! cheat sheet</h3><div id="cheat"><p class="muted">Loading…</p></div></section>` : ""}
    ${tnode ? "" : `<section class="card"><h3>On Jeopardy!</h3><div id="past"><p class="muted">Searching past clues…</p></div></section>`}
    <section class="card">
      <div class="row between"><h3>Go deeper</h3><button class="btn small" id="suggest">Suggest</button></div>
      <div id="children" class="chips"></div>
      <form id="add-child" class="row"><input id="child-name" placeholder="Add a subtopic, e.g. Cassowary"><button class="btn">Add</button></form>
    </section>`;
}

async function topicMount(path, token) {
  const key = pathKey(path);
  const name = path[path.length - 1];
  const tnode = await taxonomyNode(path);
  let entry = gh.cachedEntry(key) || { path, notes: "", children: [] };
  let pastClues = [];
  let cheatText = "";

  const renderChildren = () => {
    const names = [...new Set([...(tnode?.children || []), ...(entry.children || [])])];
    $("#children").innerHTML = names.length
      ? names.map((c) => `<a class="chip" href="${pathToHash([...path, c])}">${esc(c)}</a>`).join("")
      : `<span class="muted">No subtopics yet. Tap Suggest, or add your own.</span>`;
  };
  renderChildren();

  // Fresh copy of the entry from GitHub (another device may have added notes).
  gh.loadEntry(key).then((fresh) => {
    if (!fresh || token !== renderToken) return;
    entry = { ...entry, ...fresh };
    if (entry.notes) { $("#notes").innerHTML = md(entry.notes); $("#write-notes").textContent = "Rewrite"; }
    renderChildren();
  });

  if (tnode?.child) trainer.lessonIndex().then(({ lessons }) => {
    if (token !== renderToken) return;
    const mine = lessons.filter((l) => l.topics.includes(tnode.child.id));
    $("#topic-lessons").innerHTML = mine.map((l) => `<a class="item" href="${train.lessonHref(l.id)}"><b>${esc(l.title)}</b><small>${esc(l.about)}</small></a>`).join("");
  }).catch(() => {});

  // Cheat sheet for taxonomy subtopics, past-clue search for everything else.
  if (tnode?.child) {
    try {
      const detail = await getJSON(`data/stats/topics/${tnode.child.id.replace("/", "--")}.json`);
      cheatText = detail.answers.slice(0, 40).map((a) => `- ${a.answer} (${a.count} clues)${a.triggers?.length ? `; triggers: ${a.triggers.slice(0, 3).map((x) => x[0]).join(", ")}` : ""}${a.samples[0] ? `; e.g. "${a.samples[0][0]}"` : ""}`).join("\n");
      if (token === renderToken) {
        $("#cheat").innerHTML = cheatSheetHTML(detail);
        $("#pavlovs").innerHTML = detail.pavlovs?.length
          ? `<p class="muted">Words that, across the whole archive, almost always point to one answer in this topic.</p>${pavlovList(detail.pavlovs.slice(0, 30))}`
          : `<p class="muted">No strong trigger words in this topic yet.</p>`;
      }
      decks.memIndex().then((idx) => {
        if (token !== renderToken) return;
        const mems = idx.decks.filter((d) => d.subject === tnode.child.id);
        $("#flash-links").innerHTML = `<a class="item" href="#/deck/${encodeURIComponent("subject:" + tnode.child.id)}"><b>Real Jeopardy! clues: ${esc(tnode.child.name)}</b><small>Spaced repetition, $200 row first</small></a>`
          + mems.map((d) => `<a class="item" href="#/deck/mem:${d.id}"><b>Memorize: ${esc(d.title)}</b><small>${d.count} cards</small></a>`).join("");
      });
      fetch(`data/stats/guides/${tnode.child.id.replace("/", "--")}.md`).then((r) => (r.ok ? r.text() : "")).then((text) => {
        if (token !== renderToken) return;
        if (text) { $("#guide").innerHTML = md(text); $("#guide-card").hidden = false; }
      }).catch(() => {});
    } catch {
      if (token === renderToken) {
        const msg = `<p class="muted">Not built yet. It appears once the clue archive is imported and sorted into topics (see Study).</p>`;
        $("#cheat").innerHTML = msg; $("#pavlovs").innerHTML = msg;
      }
    }
  } else if (!tnode) {
    const status = await archive.downloadStatus();
    if (!status.have) {
      $("#past").innerHTML = status.files
        ? `<p class="muted">Download the clue archive once to search every past clue (works offline after).</p><a class="btn" href="#/settings">Download archive</a>`
        : `<p class="muted">The clue archive is still being built on GitHub.</p>`;
    } else {
      const [{ results, count, searched, total }] = await Promise.all([archive.search(name), loadSubjects()]);
      pastClues = results;
      if (token === renderToken) {
        $("#past").innerHTML = (results.length
          ? `<p class="muted">${fmtNum(count)} clue${count === 1 ? "" : "s"} mention “${esc(name)}”. Tap to reveal.</p>${results.slice(0, 25).map((c) => clueCard(c)).join("")}`
          : `<p class="muted">No past clues mention “${esc(name)}”.</p>`)
          + (searched < total ? `<p class="muted small">Searched ${searched} of ${total} seasons. <a href="#/settings">Download the rest</a>.</p>` : "");
      }
    }
  }

  $("#write-notes").addEventListener("click", async (e) => {
    const btn = e.currentTarget;
    btn.disabled = true;
    btn.textContent = "Writing…";
    const box = $("#notes");
    box.innerHTML = `<p class="muted">Thinking…</p>`;
    try {
      const notes = await claude.writeNotes({
        path, pastClues, cheatSheet: cheatText,
        onText: (t) => { if (token === renderToken) box.innerHTML = md(t); },
      });
      entry = await gh.saveEntry(key, { ...entry, path, notes });
      box.innerHTML = md(notes);
      toast(hasGitHub() ? "Saved to your library" : "Saved on this phone");
    } catch (err) {
      box.innerHTML = `<p class="error">${esc(err.message)}</p>`;
    } finally {
      btn.disabled = false;
      btn.textContent = "Rewrite";
    }
  });

  $("#suggest").addEventListener("click", async (e) => {
    const btn = e.currentTarget;
    btn.disabled = true; btn.textContent = "Thinking…";
    try {
      const have = [...(tnode?.children || []), ...(entry.children || [])];
      const more = await claude.suggestSubtopics({ path, existing: have });
      entry = await gh.saveEntry(key, { ...entry, path, children: [...new Set([...(entry.children || []), ...more])] });
      renderChildren();
    } catch (err) { toast(err.message); }
    finally { btn.disabled = false; btn.textContent = "Suggest"; }
  });

  $("#add-child").addEventListener("submit", async (e) => {
    e.preventDefault();
    const v = $("#child-name").value.trim();
    if (!v) return;
    entry = { ...entry, path, children: [...new Set([...(entry.children || []), v])] };
    renderChildren();
    $("#child-name").value = "";
    try { entry = await gh.saveEntry(key, entry); } catch (err) { toast(err.message); }
  });

  $("#pod").addEventListener("click", async (e) => {
    const minutes = +$("#pod-min").value;
    const btn = e.currentTarget;
    btn.disabled = true;
    try {
      await gh.startTopicPodcast({ topic: name, context: path.slice(0, -1).join(" > "), topicId: tnode?.child?.id || "", minutes });
      saveSettings({ podcastMinutes: minutes });
      toast("Podcast started. It'll be in Listen in about 5–10 minutes.", 5000);
    } catch (err) { toast(err.message); }
    finally { btn.disabled = false; }
  });
}

const triggersHTML = (triggers) => triggers?.length
  ? `<div class="triggers">Trigger words: ${triggers.slice(0, 5).map(([w, n]) => `<span class="trig">${esc(w)} <small>×${n}</small></span>`).join("")}</div>` : "";

const pavlovList = (items) => `<div class="pavs">${items.map((p) => `
  <a class="pav" href="${pathToHash([p.answer])}" data-filter="${esc(`${p.trigger} ${p.answer}`.toLowerCase())}">
    <b>${esc(p.trigger)}</b><span class="arrow">→</span><span>${esc(p.answer)}</span>
    <small>${p.count} clues · ${Math.round(p.precision * 100)}%</small>
  </a>`).join("")}</div>`;

function cheatSheetHTML(detail) {
  const answers = detail.answers || [];
  return `
    <p class="muted">${fmtNum(detail.clues)} clues all-time (${fmtNum(detail.recent)} in the last ten seasons). The answers Jeopardy! comes back to most, recent seasons weighted higher. Tap a clue to reveal.</p>
    <div class="answers">${answers.slice(0, 60).map((a, i) => `
      <details class="ans">
        <summary><span class="rank">${i + 1}</span><b>${esc(a.answer)}</b><span class="count">×${a.count}</span></summary>
        ${triggersHTML(a.triggers)}
        ${a.samples.map((s) => clueCard(sampleToClue(s))).join("")}
      </details>`).join("")}</div>
    ${detail.categories?.length ? `<h4>Categories it shows up in</h4><div class="chips">${detail.categories.slice(0, 24).map((c) => `<span class="chip static">${esc(c.name)} <small>×${c.count}</small></span>`).join("")}</div>` : ""}`;
}

// ---- Study guide

async function studyView(tab = "topics") {
  const overview = await getJSON("data/stats/overview.json", { fresh: true }).catch(() => null);
  if (!overview) {
    const idx = await archive.gamesIndex();
    const games = Object.values(idx.seasons || {}).reduce((a, g) => a + g.length, 0);
    return `<h1>Study guide</h1>${empty(`The study guide appears once GitHub has built the clue archive and sorted it into topics.
      ${games ? `<br><br>Progress: <b>${fmtNum(games)}</b> games archived so far.` : "<br><br>No history yet. Run <i>Archive import</i> from the repo's Actions tab (see the README)."}`)}`;
  }
  const tabs = [["topics", "Topics"], ["pavlovs", "Pavlovs"], ["categories", "Categories"], ["answers", "Answers"]]
    .map(([id, label]) => `<a class="seg ${tab === id ? "on" : ""}" href="#/study/${id}">${label}</a>`).join("");
  let body = "";
  if (tab === "topics") {
    const topics = (await statsTopics()) || [];
    const max = Math.max(...topics.map((t) => t.score), 0.0001);
    body = `<p class="muted">Ranked by how often each topic comes up, with the last ten seasons counting most. Tap one for its cheat sheet.</p>
      <div class="list">${topics.map((t, i) => `
        <a class="item bar" href="${pathToHash([t.parent, t.name])}">
          <span class="fill" style="width:${(100 * t.score) / max}%"></span>
          <b><span class="rank">${i + 1}</span>${esc(t.name)}</b>
          <small>${esc(t.parent)} · ${(t.share * 100).toFixed(1)}% of clues · ${fmtNum(t.clues)}</small>
        </a>`).join("")}</div>`;
  } else if (tab === "pavlovs") {
    const pavs = await getJSON("data/stats/pavlovs.json").catch(() => []);
    body = `<p class="muted">“Pavlovs”: clue words that point to one answer at least half the time, across every archived clue. Percent = how often that word means that answer.</p>
      <input id="pav-filter" type="search" placeholder="Filter: mercutio, opera, Romeo…" class="filter">
      ${pavs.length ? pavlovList(pavs.slice(0, 1500)) : empty("Not built yet.")}`;
  } else if (tab === "categories") {
    const cats = await getJSON("data/stats/categories.json").catch(() => []);
    body = `<p class="muted">The category names that recur most. Many are evergreens worth knowing cold.</p>
      <div class="list">${cats.slice(0, 150).map((c, i) => `
        <div class="item"><b><span class="rank">${i + 1}</span>${esc(c.name)}</b>
        <small>${fmtNum(c.count)} clues · ${c.first.slice(0, 4)}–${c.last.slice(0, 4)}${c.recent ? ` · ${fmtNum(c.recent)} recent` : ""}</small></div>`).join("")}</div>`;
  } else {
    const [answers] = await Promise.all([getJSON("data/stats/answers.json").catch(() => []), loadSubjects()]);
    body = `<p class="muted">The most frequent correct responses in Jeopardy! history. Tap for example clues.</p>
      <div class="answers">${answers.slice(0, 250).map((a, i) => `
        <details class="ans">
          <summary><span class="rank">${i + 1}</span><b>${esc(a.answer)}</b><span class="count">×${a.count}</span></summary>
          ${triggersHTML(a.triggers)}
          ${a.samples.map((s) => clueCard(sampleToClue(s))).join("")}
          <a class="btn small" href="${pathToHash([a.answer])}">Open topic page →</a>
        </details>`).join("")}</div>`;
  }
  return `
    <div class="crumbs"><a href="#/learn">Learn</a></div>
    <h1>What Jeopardy! asks</h1>
    <div class="stats">
      <div><b>${fmtNum(overview.clues)}</b><small>clues</small></div>
      <div><b>${fmtNum(overview.games)}</b><small>games</small></div>
      <div><b>${overview.first.slice(0, 4)}–${overview.last.slice(0, 4)}</b><small>seasons covered</small></div>
    </div>
    ${overview.classified_share < 0.95 ? `<p class="muted small">Topic sorting is ${(overview.classified_share * 100).toFixed(0)}% done; rankings will settle as it finishes.</p>` : ""}
    <div class="segs">${tabs}</div>
    ${body}`;
}

function studyMount() {
  const input = $("#pav-filter");
  if (!input) return;
  const items = $$(".pav");
  input.addEventListener("input", () => {
    const q = input.value.trim().toLowerCase();
    for (const el of items) el.style.display = !q || el.dataset.filter.includes(q) ? "" : "none";
  });
}

// ---- Jeopardy!

async function jeopardyView() {
  const idx = await archive.gamesIndex();
  const seasons = Object.keys(idx.seasons || {}).sort((a, b) => b - a);
  const latest = seasons.length ? idx.seasons[seasons[0]][0] : null;
  const seasonOpts = seasons.map((s) => {
    const g = idx.seasons[s];
    const yr = g.length ? g[g.length - 1][1].slice(0, 4) : "";
    return `<option value="${s}">Season ${s}${yr ? ` (${yr}–${+yr + 1})` : ""}</option>`;
  }).join("");
  return `
    <h1>Jeopardy!</h1>
    <section class="card">
      <h3>Latest game</h3>
      ${latest ? `<p><b>${esc(gameName(latest[2], latest[1]))}</b>${latest[2] ? ` · ${esc(fmtDate(latest[1]))}` : ""}</p>
        <div class="row"><a class="btn" href="#/game/${latest[0]}">View clues</a>
        <button class="btn primary" data-pod-game="${latest[0]}">Podcast</button></div>`
        : `<p class="muted">The archive isn't built yet, but you can still request the newest game:</p>
           <button class="btn primary" data-pod-latest>Podcast of the latest game</button>`}
    </section>
    <section class="card">
      <h3>Any date</h3>
      <p class="muted">Anything from September 1984 on, like a 1990s classic.</p>
      <form id="by-date" class="row"><input type="date" id="date" min="1984-09-10" max="${new Date().toISOString().slice(0, 10)}" required>
      <button class="btn">Find</button></form>
      <div id="date-result"></div>
    </section>
    ${seasons.length ? `<section class="card"><h3>Browse a season</h3>
      <select id="season">${seasonOpts}</select><div id="season-games" class="list"></div></section>` : ""}`;
}

async function jeopardyMount() {
  const idx = await archive.gamesIndex();
  const podGame = async (gameId, date = "") => {
    if (+gameId < 0) { // imported from a dataset: no J-Archive id, so ask by air date
      date = Object.values(idx.seasons || {}).flat().find((g) => g[0] === +gameId)?.[1] || date;
      gameId = "";
    }
    try {
      await gh.startJeopardyPodcast({ gameId, date });
      toast("Podcast started. Check Listen in about 10 minutes.", 5000);
    } catch (err) { toast(err.message); }
  };
  $$("[data-pod-game]").forEach((b) => b.addEventListener("click", () => podGame(b.dataset.podGame)));
  $("[data-pod-latest]")?.addEventListener("click", () => podGame(""));

  $("#by-date").addEventListener("submit", (e) => {
    e.preventDefault();
    const d = $("#date").value;
    const game = Object.values(idx.seasons || {}).flat().find((g) => g[1] === d);
    $("#date-result").innerHTML = game
      ? `<div class="item"><b>${esc(gameName(game[2], d))}</b>${game[2] ? `<small>${esc(fmtDate(d))}</small>` : ""}<div class="row"><a class="btn" href="#/game/${game[0]}">View clues</a><button class="btn primary" id="date-pod">Podcast</button></div></div>`
      : `<p class="muted">That date isn't in the local archive (no show that day, or not synced yet). You can still try: GitHub will look it up on J-Archive.</p><button class="btn primary" id="date-pod">Podcast for ${esc(fmtDate(d))}</button>`;
    $("#date-pod").addEventListener("click", () => podGame(game ? game[0] : "", game ? "" : d));
  });

  const sel = $("#season");
  if (sel) {
    const show = () => {
      $("#season-games").innerHTML = idx.seasons[sel.value].map((g) =>
        `<a class="item" href="#/game/${g[0]}"><b>${esc(gameName(g[2], g[1]))}</b>${g[2] ? `<small>${esc(fmtDate(g[1]))}</small>` : ""}</a>`).join("");
    };
    sel.addEventListener("change", show);
    show();
  }
}

async function gameView(gameId) {
  const data = await archive.gameClues(gameId);
  if (!data) return `<h1>Game ${esc(gameId)}</h1>${empty("This game isn't in the local archive yet.")}`;
  const { meta, clues } = data;
  const eps = await loadEpisodes();
  const ep = eps.find((e) => e.game_id === +gameId || (e.kind === "jeopardy" && e.air_date && e.air_date === meta.date));
  const rounds = { J: "Jeopardy!", DJ: "Double Jeopardy!", FJ: "Final Jeopardy!", TB: "Tiebreaker" };
  let html = "";
  for (const [code, label] of Object.entries(rounds)) {
    const rc = clues.filter((c) => c.round === code);
    if (!rc.length) continue;
    html += `<h2>${label}</h2>`;
    const cats = [...new Set(rc.map((c) => c.category))];
    for (const cat of cats) {
      html += `<section class="card tight"><h3>${esc(cat)}</h3>${rc.filter((c) => c.category === cat).map((c) => clueCard(c, { showMeta: false })).join("")}</section>`;
    }
  }
  return `
    <div class="crumbs"><a href="#/jeopardy">Jeopardy!</a> › Season ${esc(meta.season)}</div>
    <h1>${esc(gameName(meta.show, meta.date))}</h1>
    <p class="muted">${meta.show ? `${esc(fmtDate(meta.date))} · ` : ""}${clues.length} clues · tap a clue to reveal the response</p>
    <section class="card">
      ${ep ? `<b>${esc(ep.title)}</b><audio controls preload="none" src="${esc(ep.audio_url)}"></audio>`
        : `<div class="row"><button class="btn primary" id="game-pod">Make a podcast of this game</button></div>`}
    </section>
    ${html || empty("No clues stored for this game.")}`;
}

async function gameMount(gameId) {
  const data = await archive.gameClues(gameId);
  $("#game-pod")?.addEventListener("click", async () => {
    try {
      await gh.startJeopardyPodcast(+gameId < 0 ? { date: data?.meta?.date } : { gameId });
      toast("Podcast started. Check Listen in about 10 minutes.", 5000);
    } catch (err) { toast(err.message); }
  });
}

// ---- Listen

// ---- Settings

function settingsView() {
  const s = getSettings();
  const models = [["claude-opus-5-5", "Claude Opus 5.5 (best)"], ["claude-sonnet-5-5", "Claude Sonnet 5.5 (cheaper)"], ["claude-haiku-5-5", "Claude Haiku 5.5 (cheapest)"]];
  return `
    <h1>Settings</h1>
    <form id="settings" class="card form">
      <label>GitHub repository<input name="repo" value="${esc(s.repo)}" placeholder="owner/Trivia-Tutor"></label>
      <label>GitHub token
        <input name="githubToken" type="password" value="${esc(s.githubToken)}" placeholder="github_pat_…" autocomplete="off">
        <small>A fine-grained token for just this repo with <b>Contents</b> and <b>Actions</b> set to read &amp; write.
        <a href="https://github.com/settings/personal-access-tokens/new" target="_blank" rel="noopener">Create one</a>.</small></label>
      <label>Anthropic API key
        <input name="anthropicKey" type="password" value="${esc(s.anthropicKey)}" placeholder="sk-ant-…" autocomplete="off">
        <small>Used for notes and subtopic suggestions. <a href="https://platform.claude.com" target="_blank" rel="noopener">Get a key</a>.</small></label>
      <label>Model for notes
        <select name="model">${models.map(([v, l]) => `<option value="${v}" ${v === s.model ? "selected" : ""}>${l}</option>`).join("")}</select></label>
      <p class="muted small">Keys are stored only on this device and sent only to GitHub and Anthropic.</p>
      <div class="row"><button class="btn primary">Save</button><button type="button" class="btn" id="test">Test GitHub</button></div>
    </form>
    <section class="card">
      <h3>Clue archive</h3>
      <div id="arch"><p class="muted">Checking…</p></div>
    </section>`;
}

async function settingsMount() {
  $("#settings").addEventListener("submit", (e) => {
    e.preventDefault();
    const data = Object.fromEntries(new FormData(e.target));
    for (const k of Object.keys(data)) data[k] = data[k].trim();
    saveSettings(data);
    toast("Saved");
  });
  $("#test").addEventListener("click", async () => {
    try {
      const repo = await gh.checkAccess();
      toast(`Connected to ${repo.full_name}`);
    } catch (err) { toast(err.message); }
  });

  const drawArchive = async () => {
    const st = await archive.downloadStatus();
    const mb = (b) => (b / 1e6).toFixed(0);
    $("#arch").innerHTML = !st.files
      ? `<p class="muted">Not built yet: GitHub Actions is still downloading J-Archive.</p>`
      : `<p>${st.have} of ${st.files} seasons on this phone (${mb(st.bytes)} of ${mb(st.total)} MB; the download is compressed, so it's smaller).</p>
         <p class="muted small">Needed to search past clues from topic pages. Works offline afterwards.</p>
         <button class="btn primary" id="dl">${st.have === st.files ? "Check for updates" : "Download archive"}</button>`;
    $("#dl")?.addEventListener("click", async (e) => {
      e.currentTarget.disabled = true;
      try {
        await archive.download((i, n) => { e.target.textContent = `Downloading ${i}/${n}…`; });
        toast("Archive ready");
      } catch (err) { toast(err.message); }
      drawArchive();
    });
  };
  drawArchive();
}

// ------------------------------------------------------------------ router

const routes = [
  [/^#?\/?$/, () => [train.todayView(), homeMount], "home"],
  [/^#\/explore$/, () => [exploreView(), null], "learn"],
  [/^#\/t\/(.+)$/, (m, t) => { const p = m[1].split("/").map(decodeURIComponent); return [topicView(p), () => topicMount(p, t)]; }, "learn"],
  [/^#\/study(?:\/(\w+))?$/, (m) => [studyView(m[1]), studyMount], "learn"],
  [/^#\/jeopardy$/, () => [jeopardyView(), jeopardyMount], "jeopardy"],
  [/^#\/game\/(-?\d+)$/, (m) => [gameView(m[1]), () => gameMount(m[1])], "jeopardy"],
  [/^#\/listen$/, (m, t) => [listenView(), () => listenMount(t, () => t === renderToken)], "listen"],
  [/^#\/settings$/, () => [settingsView(), settingsMount], "settings"],
  [/^#\/learn(?:\/(asked))?$/, (m) => [train.learnView(m[1]), () => train.learnMount(m[1])], "learn"],
  [/^#\/area\/(.+)$/, (m) => [train.areaView(decodeURIComponent(m[1])), null], "learn"],
  [/^#\/abridged$/, () => [abridged.shelfView(), null], "learn"],
  [/^#\/shows$/, () => [abridged.azView(), abridged.azMount], "learn"],
  [/^#\/show\/(.+)$/, (m) => [abridged.showView(decodeURIComponent(m[1])), abridged.showMount], "learn"],
  [/^#\/term\/(.+)$/, (m) => [crash.termView(decodeURIComponent(m[1])), crash.termMount], "learn"],
  [/^#\/lesson\/(.+)$/, (m, t) => { const id = decodeURIComponent(m[1]); return [train.lessonView(id), () => train.lessonMount(id, t, () => t === renderToken)]; }, "learn"],
  [/^#\/practice$/, (m, t) => [learn.learnView(), () => learn.learnMount(t, render)], "practice"],
  [/^#\/quiz\/(.+)$/, (m, t) => [train.quizView(decodeURIComponent(m[1])), () => train.quizMount(t, () => t === renderToken, render)], "practice"],
  [/^#\/pop$/, () => [pop.hubView(), null], "pop"],
  [/^#\/pop\/(.+)$/, (m) => { const id = decodeURIComponent(m[1]); return [pop.catView(id), () => pop.catMount(id)]; }, "pop"],
  [/^#\/play\/(.+)$/, (m, t) => [pop.playView(decodeURIComponent(m[1])), () => pop.playMount(() => t === renderToken, render)], "pop"],
  [/^#\/deck\/(.+)$/, (m) => { const id = decodeURIComponent(m[1]); return [learn.deckView(id), () => learn.deckMount(id, render)]; }, "practice"],
  [/^#\/review\/(.+)$/, (m, t) => [learn.reviewView(decodeURIComponent(m[1])), () => learn.reviewMount(t, () => t === renderToken)], "practice"],
];

// ---- going back. An installed app has no browser button, so every screen below a tab gets its own.

const TABS = /^#\/(learn|abridged|pop|practice|jeopardy|listen)?$/;
const trail = [{ hash: location.hash || "#/", y: 0 }]; // screens opened since the app started, and how far down each was
let returnTo = 0;
history.scrollRestoration = "manual";

function moved() {
  const hash = location.hash || "#/";
  returnTo = 0;
  if (trail.at(-2)?.hash === hash) {
    trail.pop();
    returnTo = trail.at(-1).y;
  } else if (trail.at(-1).hash !== hash) {
    trail.push({ hash, y: 0 });
  }
  render();
}

// Note how far down this screen is before leaving it. A link to the screen we just came from counts as
// going back, so Back never bounces between the same two screens.
document.addEventListener("click", (e) => {
  trail.at(-1).y = window.scrollY;
  const link = e.target.closest?.('a[href^="#"]');
  if (link && trail.at(-2)?.hash === link.hash) { e.preventDefault(); history.back(); }
}, true);

function addBack(hash, tab) {
  if (TABS.test(hash)) return;
  let bar = $(".crumbs", view);
  if (!bar) {
    bar = document.createElement("div");
    bar.className = "crumbs";
    view.prepend(bar);
  }
  // Opened straight from a link, there's nothing to go back to: go up a level instead.
  const up = $$("a", bar).at(-1)?.getAttribute("href") || (tab === "settings" ? "#/" : `#/${tab}`);
  if (/^Back to/.test(bar.textContent.trim())) bar.textContent = "";
  else if (!bar.classList.contains("row")) bar.innerHTML = `<span>${bar.innerHTML}</span>`;
  bar.classList.add("has-back");
  bar.insertAdjacentHTML("afterbegin", `<button class="go-back"><svg aria-hidden="true" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M20 12H4M10 6l-6 6 6 6"/></svg>Back</button>`);
  $(".go-back", bar).addEventListener("click", () => {
    if (trail.length > 1) return history.back();
    trail[0] = { hash: up, y: 0 };
    location.replace(up);
  });
}

async function render() {
  const token = ++renderToken;
  const hash = location.hash || "#/";
  for (const [re, fn, tab] of routes) {
    const m = hash.match(re);
    if (!m) continue;
    $$(".tabs a").forEach((a) => { a.classList.toggle("on", a.dataset.tab === tab); a.dataset.tab === tab ? a.setAttribute("aria-current", "page") : a.removeAttribute("aria-current"); });
    const [htmlP, mount] = fn(m, token);
    try {
      const html = await htmlP;
      if (token !== renderToken) return;
      view.innerHTML = html;
      addBack(hash, tab);
      const y = returnTo;
      returnTo = 0;
      window.scrollTo(0, y);
      await mount?.(token);
      if (y && token === renderToken && window.scrollY < y) window.scrollTo(0, y); // lists drawn after the page
    } catch (err) {
      if (token === renderToken) {
        view.innerHTML = `<p class="error">${esc(err.message)}</p>`;
        addBack(hash, tab);
      }
      console.error(err);
    }
    return;
  }
  location.hash = "#/";
}

window.addEventListener("hashchange", moved);
learn.startSync();
render();

if ("serviceWorker" in navigator) navigator.serviceWorker.register("sw.js").catch(() => {});
