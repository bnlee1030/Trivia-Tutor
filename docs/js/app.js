import { $, $$, esc, fmtDate, fmtNum, getJSON, md, pathKey, pathToHash, toast } from "./util.js";
import { getSettings, hasClaude, hasGitHub, saveSettings } from "./settings.js";
import * as gh from "./github.js";
import * as archive from "./archive.js";
import * as claude from "./claude.js";
import * as learn from "./learn.js";
import * as srs from "./srs.js";
import * as decks from "./decks.js";

const view = $("#view");
let renderToken = 0;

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

async function loadEpisodes() {
  try {
    if (hasGitHub()) {
      const eps = await gh.episodesFromRepo();
      if (eps) return eps;
    }
  } catch {}
  return getJSON("episodes.json", { fresh: true }).catch(() => []);
}

// ------------------------------------------------------------------ small components

// Plain subject names for creative category titles ("THE BARD" -> Shakespeare), loaded in the background.
let subjectOf = () => "";
Promise.all([decks.categorySubjects(), getJSON("data/taxonomy.json").catch(() => ({ topics: [] }))]).then(([mapping, tx]) => {
  const names = {};
  for (const top of tx.topics) for (const ch of top.children) names[ch.id] = ch.name;
  subjectOf = (category) => names[mapping[decks.normCategory(category)]] || "";
});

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
    <button class="btn primary" id="${id}">🎧 Make podcast</button></div>`;
}

// ------------------------------------------------------------------ views

async function homeView() {
  const recent = gh.recentEntries().slice(0, 8);
  const tx = await taxonomy();
  return `
    ${setupBanner()}
    <form id="lookup" class="lookup">
      <input id="lookup-q" type="search" placeholder="Look up anything: The Office, cassowary, Tudors…" autocomplete="off" enterkeyhint="go">
      <button class="btn primary">Go</button>
    </form>
    <div class="tiles">
      <a class="tile" href="#/jeopardy"><span>📺</span><b>Latest Jeopardy!</b><small>Clues + podcast</small></a>
      <a class="tile" href="#/study"><span>📈</span><b>Study guide</b><small>What gets asked most</small></a>
      <a class="tile" href="#/explore"><span>🧭</span><b>Explore topics</b><small>Browse and go deeper</small></a>
      <a class="tile" href="#/learn"><span>🃏</span><b>Learn</b><small>${decks.allDueCards().length ? `${decks.allDueCards().length} cards due` : "Flashcards that stick"}</small></a>
    </div>
    <h2>Recently opened</h2>
    ${recent.length ? `<div class="list">${recent.map((r) => `<a class="item" href="${pathToHash(r.path)}"><b>${esc(r.path[r.path.length - 1])}</b><small>${esc(r.path.slice(0, -1).join(" › "))}</small></a>`).join("")}</div>`
      : empty(`Nothing yet. Try looking up a show you've never watched, or start from <a href="#/explore">Explore</a>.`)}
    <h2>Popular starting points</h2>
    <div class="chips">${tx.topics.slice(0, 16).map((t) => `<a class="chip" href="${pathToHash([t.name])}">${esc(t.name)}</a>`).join("")}</div>`;
}
function homeMount() {
  $("#lookup")?.addEventListener("submit", (e) => {
    e.preventDefault();
    const q = $("#lookup-q").value.trim();
    if (q) location.hash = pathToHash([q]);
  });
}

async function exploreView() {
  const tx = await taxonomy();
  const stats = await statsTopics();
  const counts = {};
  for (const t of stats || []) counts[t.parent] = (counts[t.parent] || 0) + t.clues;
  return `
    <h1>Explore</h1>
    <p class="muted">Pick a subject, then keep drilling down: Science &amp; Nature › Birds › Flightless birds › Cassowary. Every topic gets notes, real past clues and a podcast button.</p>
    <div class="list">${tx.topics.map((t) => `
      <a class="item" href="${pathToHash([t.name])}">
        <b>${esc(t.name)}</b>
        <small>${t.children.length} subtopics${counts[t.name] ? ` · ${fmtNum(counts[t.name])} Jeopardy! clues` : ""}</small>
      </a>`).join("")}</div>`;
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
    <section class="card">
      <h3>Podcast</h3>
      <p class="muted">Two hosts teach you ${esc(name)}${path.length > 1 ? ` (in the context of ${esc(path.slice(0, -1).join(" › "))})` : ""}, plus how it shows up on Jeopardy!</p>
      ${podcastControls("pod", getSettings().podcastMinutes)}
    </section>
    <section class="card">
      <div class="row between"><h3>Notes</h3><button class="btn small" id="write-notes">${entry.notes ? "Rewrite" : "✨ Write notes"}</button></div>
      <div id="notes" class="prose">${entry.notes ? md(entry.notes) : `<p class="muted">No notes yet. Tap “Write notes” for the trivia-ready version: key facts, how Jeopardy! asks about it, and memory hooks.</p>`}</div>
    </section>
    ${tnode?.child ? `
      <section class="card"><h3>Flashcards</h3><div id="flash-links" class="list"></div></section>
      <section class="card"><h3>Study guide</h3><div id="guide" class="prose"><p class="muted">Loading…</p></div></section>
      <section class="card"><h3>Pavlovs: if you see this, think that</h3><div id="pavlovs"><p class="muted">Loading…</p></div></section>
      <section class="card"><h3>Jeopardy! cheat sheet</h3><div id="cheat"><p class="muted">Loading…</p></div></section>` : ""}
    ${tnode ? "" : `<section class="card"><h3>On Jeopardy!</h3><div id="past"><p class="muted">Searching past clues…</p></div></section>`}
    <section class="card">
      <div class="row between"><h3>Go deeper</h3><button class="btn small" id="suggest">✨ Suggest</button></div>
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
        $("#guide").innerHTML = text ? md(text) : `<p class="muted">Not written yet. Claude writes one for each topic after the archive import; meanwhile, “Write notes” above uses the same data.</p>`;
      });
    } catch {
      if (token === renderToken) {
        const msg = `<p class="muted">Not built yet. It appears once the clue archive is imported and sorted into topics (see Study).</p>`;
        $("#cheat").innerHTML = msg; $("#pavlovs").innerHTML = msg; $("#guide").innerHTML = msg;
      }
    }
  } else if (!tnode) {
    const status = await archive.downloadStatus();
    if (!status.have) {
      $("#past").innerHTML = status.files
        ? `<p class="muted">Download the clue archive once to search every past clue (works offline after).</p><a class="btn" href="#/settings">Download archive</a>`
        : `<p class="muted">The clue archive is still being built on GitHub.</p>`;
    } else {
      const { results, count, searched, total } = await archive.search(name);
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
    finally { btn.disabled = false; btn.textContent = "✨ Suggest"; }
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
    const answers = await getJSON("data/stats/answers.json").catch(() => []);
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
    <h1>Study guide</h1>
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
      ${latest ? `<p><b>Show #${esc(latest[2])}</b> · ${esc(fmtDate(latest[1]))}</p>
        <div class="row"><a class="btn" href="#/game/${latest[0]}">View clues</a>
        <button class="btn primary" data-pod-game="${latest[0]}">🎧 Podcast</button></div>`
        : `<p class="muted">The archive isn't built yet, but you can still request the newest game:</p>
           <button class="btn primary" data-pod-latest>🎧 Podcast of the latest game</button>`}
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
      ? `<div class="item"><b>Show #${esc(game[2])}</b> · ${esc(fmtDate(d))}<div class="row"><a class="btn" href="#/game/${game[0]}">View clues</a><button class="btn primary" id="date-pod">🎧 Podcast</button></div></div>`
      : `<p class="muted">That date isn't in the local archive (no show that day, or not synced yet). You can still try: GitHub will look it up on J-Archive.</p><button class="btn primary" id="date-pod">🎧 Podcast for ${esc(fmtDate(d))}</button>`;
    $("#date-pod").addEventListener("click", () => podGame(game ? game[0] : "", game ? "" : d));
  });

  const sel = $("#season");
  if (sel) {
    const show = () => {
      $("#season-games").innerHTML = idx.seasons[sel.value].map((g) =>
        `<a class="item" href="#/game/${g[0]}"><b>Show #${esc(g[2])}</b><small>${esc(fmtDate(g[1]))}</small></a>`).join("");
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
    <h1>Show #${esc(meta.show)}</h1>
    <p class="muted">${esc(fmtDate(meta.date))} · ${clues.length} clues · tap a clue to reveal the response</p>
    <section class="card">
      ${ep ? `<b>${esc(ep.title)}</b><audio controls preload="none" src="${esc(ep.audio_url)}"></audio>`
        : `<div class="row"><button class="btn primary" id="game-pod">🎧 Make a podcast of this game</button></div>`}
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

async function listenView() {
  const eps = await loadEpisodes();
  return `
    <h1>Listen</h1>
    <div id="jobs"></div>
    ${eps.length ? eps.map((e) => `
      <section class="card episode">
        <div class="ep-kind">${e.kind === "jeopardy" ? "📺 Jeopardy!" : "🧠 Topic"} · ${esc(fmtDate(e.published))} · ${Math.round(e.duration_s / 60)} min</div>
        <h3>${esc(e.title)}</h3>
        <p class="muted">${esc(e.description)}</p>
        <audio controls preload="none" src="${esc(e.audio_url)}"></audio>
        ${e.game_id ? `<a class="small" href="#/game/${e.game_id}">See every clue →</a>` : ""}
      </section>`).join("")
      : empty("No episodes yet. Make one from a topic page or the Jeopardy! tab.")}
    <p class="muted small">Prefer a podcast app? Follow <code>${esc(new URL("feed.xml", location.href).href)}</code> in Apple Podcasts (Library › ⋯ › Follow a Show by URL).</p>`;
}

async function listenMount(token) {
  if (!hasGitHub()) return;
  const draw = async () => {
    if (token !== renderToken) return;
    try {
      const runs = await gh.recentRuns();
      const active = runs.filter((r) => r.status !== "completed");
      const failed = runs.filter((r) => r.conclusion === "failure" && Date.now() - new Date(r.created_at) < 86400e3);
      $("#jobs").innerHTML = [...active, ...failed].map((r) => `
        <div class="job ${r.status === "completed" ? "bad" : ""}">
          <span>${r.status === "completed" ? "⚠️ Failed" : r.status === "queued" ? "⏳ Queued" : "⚙️ Making"}</span>
          <b>${esc(r.display_title || r.name)}</b>
          <a href="${esc(r.html_url)}" target="_blank" rel="noopener">details</a>
        </div>`).join("");
      if (active.length) setTimeout(draw, 20000);
    } catch (err) { $("#jobs").innerHTML = `<p class="error small">${esc(err.message)}</p>`; }
  };
  draw();
}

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
  [/^#?\/?$/, () => [homeView(), homeMount], "home"],
  [/^#\/explore$/, () => [exploreView(), null], "explore"],
  [/^#\/t\/(.+)$/, (m, t) => { const p = m[1].split("/").map(decodeURIComponent); return [topicView(p), () => topicMount(p, t)]; }, "explore"],
  [/^#\/study(?:\/(\w+))?$/, (m) => [studyView(m[1]), studyMount], "study"],
  [/^#\/jeopardy$/, () => [jeopardyView(), jeopardyMount], "jeopardy"],
  [/^#\/game\/(-?\d+)$/, (m) => [gameView(m[1]), () => gameMount(m[1])], "jeopardy"],
  [/^#\/listen$/, (m, t) => [listenView(), () => listenMount(t)], "listen"],
  [/^#\/settings$/, () => [settingsView(), settingsMount], "settings"],
  [/^#\/learn$/, (m, t) => [learn.learnView(), () => learn.learnMount(t, render)], "learn"],
  [/^#\/deck\/(.+)$/, (m) => { const id = decodeURIComponent(m[1]); return [learn.deckView(id), () => learn.deckMount(id, render)]; }, "learn"],
  [/^#\/review\/(.+)$/, (m, t) => [learn.reviewView(decodeURIComponent(m[1])), () => learn.reviewMount(t, () => t === renderToken)], "learn"],
];

async function render() {
  const token = ++renderToken;
  const hash = location.hash || "#/";
  for (const [re, fn, tab] of routes) {
    const m = hash.match(re);
    if (!m) continue;
    $$(".tabs a").forEach((a) => a.classList.toggle("on", a.dataset.tab === tab));
    const [htmlP, mount] = fn(m, token);
    try {
      const html = await htmlP;
      if (token !== renderToken) return;
      view.innerHTML = html;
      window.scrollTo(0, 0);
      await mount?.(token);
    } catch (err) {
      if (token === renderToken) view.innerHTML = `<p class="error">${esc(err.message)}</p>`;
      console.error(err);
    }
    return;
  }
  location.hash = "#/";
}

window.addEventListener("hashchange", render);
learn.startSync();
render();

if ("serviceWorker" in navigator) navigator.serviceWorker.register("sw.js").catch(() => {});
