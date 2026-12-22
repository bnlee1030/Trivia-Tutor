// The Practice tab: quizzes, flashcard decks, level progress, and the spaced-repetition review screen.
import { $, $$, esc, fmtDate, fmtNum, getJSON, slug, toast } from "./util.js";
import { hasClaude, hasGitHub } from "./settings.js";
import * as srs from "./srs.js";
import * as decks from "./decks.js";
import * as gh from "./github.js";
import * as claude from "./claude.js";
import { strengthsHTML } from "./train.js";

const SUGGESTED = [
  "Oscar Best Picture winners by year", "US vice presidents in order", "Books of the Bible",
  "World currencies", "Roman emperors", "Wonders of the ancient world", "Planets and their notable moons",
  "Famous painters and their best-known paintings", "Broadway musicals and their composers",
  "Phobias", "Nobel Prize in Literature winners", "NFL teams and their cities",
];

// ------------------------------------------------------------------ syncing progress with GitHub

let pushTimer = null;
export function startSync() {
  if (!hasGitHub()) return;
  gh.readLibraryJSON("user/study.json").then((remote) => remote && srs.merge(remote)).catch(() => {});
  srs.onChange(() => {
    clearTimeout(pushTimer);
    pushTimer = setTimeout(() => gh.writeLibraryJSON("user/study.json", srs.snapshot(), "Study progress").catch(() => {}), 8000);
  });
}

async function syncGenDecks() {
  if (!hasGitHub()) return;
  try {
    const have = decks.genDecks();
    for (const name of await gh.listLibraryDir("decks")) {
      const s = name.replace(/\.json$/, "");
      if (!have[s]) { const d = await gh.readLibraryJSON(`decks/${name}`); if (d) decks.saveGenDeck(d); }
    }
  } catch {}
}

// ------------------------------------------------------------------ shared bits

function deckStats() {
  // Seen/known/due per deck, straight from the review store (cheap: no deck building).
  const out = {};
  const now = Date.now();
  for (const st of Object.values(srs.getStore().cards)) {
    const id = st.card?.deck;
    if (!id) continue;
    const s = (out[id] ||= { seen: 0, known: 0, due: 0 });
    s.seen++;
    if (srs.isKnown(st)) s.known++;
    if (st.due <= now) s.due++;
  }
  return out;
}

const bar = (part, total) => `<span class="pbar"><span style="width:${total ? Math.min(100, (100 * part) / total) : 0}%"></span></span>`;

function deckRow(href, title, sub, stat, total) {
  const s = stat || { seen: 0, known: 0, due: 0 };
  return `<a class="item deck" href="${href}">
    <b>${esc(title)}</b>${s.due ? `<span class="due">${s.due} due</span>` : ""}
    <small>${esc(sub)}</small>
    ${total ? `${bar(s.known, total)}<small>${fmtNum(s.known)} of ${fmtNum(total)} learned</small>` : ""}
  </a>`;
}

// ------------------------------------------------------------------ hub

export async function learnView() {
  const stats = deckStats();
  const due = decks.allDueCards().length;
  const [mem, topics, strengths] = await Promise.all([decks.memIndex(), getJSON("data/stats/topics.json").catch(() => []), strengthsHTML()]);
  const gens = Object.values(decks.genDecks());
  const tags = srs.tagNames();
  const s = srs.settings();
  return `
    <h1>Practice</h1>
    ${strengths}
    <h2>Flashcards</h2>
    <section class="card hero">
      <div><b class="big">${due}</b> card${due === 1 ? "" : "s"} due for review</div>
      <div class="row">
        ${due ? `<a class="btn primary" href="#/review/all">Review now</a>` : `<span class="muted">All caught up. Take a quiz, or start a deck below.</span>`}
        <label class="inline">New cards per deck per day
          <select id="new-per-day">${[5, 10, 20, 30, 50].map((n) => `<option ${n === s.newPerDay ? "selected" : ""}>${n}</option>`).join("")}</select>
        </label>
      </div>
    </section>

    <h2>Your decks</h2>
    <div class="list">
      ${tags.length ? tags.map((t) => deckRow(`#/deck/${encodeURIComponent("tag:" + t)}`, (t === "Favorites" ? "★ " : "") + t, `${srs.tagCards(t).length} card${srs.tagCards(t).length === 1 ? "" : "s"} you saved`, stats["tag:" + t], srs.tagCards(t).length)).join("")
        : `<div class="empty">Tap ☆ on any clue (after revealing it) to save it to Favorites, or “+ Deck” to file it in a deck of your own.</div>`}
    </div>

    <h2>Memorize</h2>
    <p class="muted">The lists you simply have to know. Tier 1 first; the tricky ones unlock once the essentials stick.</p>
    <div class="list">
      ${mem.decks.map((d) => deckRow(`#/deck/mem:${d.id}`, d.title, d.description, stats["mem:" + d.id], d.count)).join("")}
      ${gens.map((d) => deckRow(`#/deck/gen:${d.slug}`, d.title, `Made with Claude · ${d.cards.length} cards`, stats["gen:" + d.slug], d.cards.length)).join("")}
    </div>
    <section class="card">
      <h3>Make a deck for any list</h3>
      <p class="muted">Claude writes the cards; skim them once for accuracy.</p>
      <form id="gen-form" class="row"><input id="gen-q" placeholder="e.g. Oscar Best Picture winners" ${hasClaude() ? "" : "disabled"}><button class="btn primary" ${hasClaude() ? "" : "disabled"}>Make</button></form>
      <div class="chips" style="margin-top:10px">${SUGGESTED.map((q) => `<button class="chip" data-gen="${esc(q)}" ${hasClaude() ? "" : "disabled"}>${esc(q)}</button>`).join("")}</div>
      ${hasClaude() ? "" : `<p class="muted small">Add your Anthropic key in <a href="#/settings">Settings</a> to make decks.</p>`}
      <div id="gen-status"></div>
    </section>

    <h2>Jeopardy! clues by subject</h2>
    <p class="muted">Real clues, sorted into plain subjects whatever the category was called. You start on the $200 row and climb as you master each level.</p>
    ${topics.length ? `<details class="extras"><summary>Show all ${topics.length} subjects</summary><div class="list">${topics.map((t) => deckRow(`#/deck/${encodeURIComponent("subject:" + t.id)}`, t.name, `${t.parent} · ${fmtNum(t.clues)} clues`, stats["subject:" + t.id], 0)).join("")}</div></details>`
      : `<div class="empty">Appears once the clue archive is imported and sorted into subjects.</div>`}`;
}

export async function learnMount(token, rerender) {
  $("#new-per-day").addEventListener("change", (e) => srs.setSetting("newPerDay", +e.target.value));
  const make = async (q) => {
    if (!q) return;
    const status = $("#gen-status");
    status.innerHTML = `<p class="muted">Writing “${esc(q)}” flashcards… (up to a minute)</p>`;
    $$("#gen-form button, [data-gen]").forEach((b) => (b.disabled = true));
    try {
      const d = await claude.generateDeck(q);
      d.slug = slug(d.title || q, 50);
      d.request = q;
      d.created = new Date().toISOString();
      decks.saveGenDeck(d);
      gh.writeLibraryJSON(`decks/${d.slug}.json`, d, `Deck: ${d.title}`).catch(() => {});
      location.hash = `#/deck/gen:${d.slug}`;
    } catch (err) {
      status.innerHTML = `<p class="error">${esc(err.message)}</p>`;
      $$("#gen-form button, [data-gen]").forEach((b) => (b.disabled = false));
    }
  };
  $("#gen-form").addEventListener("submit", (e) => { e.preventDefault(); make($("#gen-q").value.trim()); });
  $$("[data-gen]").forEach((b) => b.addEventListener("click", () => make(b.dataset.gen)));
  const before = Object.keys(decks.genDecks()).length;
  await syncGenDecks();
  if (Object.keys(decks.genDecks()).length !== before) rerender();
}

// ------------------------------------------------------------------ one deck

export async function deckView(id) {
  const deck = await decks.loadDeck(id);
  if (!deck) return `<h1>Deck not found</h1>`;
  if (deck.kind === "subject" && deck.needsArchive) {
    return `<div class="crumbs"><a href="#/practice">Practice</a></div><h1>${esc(deck.title)}</h1>
      <div class="empty">This deck is built from the clue archive on your phone. <a href="#/settings">Download the archive</a> first (once), then come back.</div>`;
  }
  const counts = decks.deckCounts(deck);
  const levels = decks.levelProgress(deck);
  const newLeft = deck.kind === "tag" ? Math.min(50, counts.fresh) : Math.min(counts.fresh, Math.max(0, srs.settings().newPerDay - srs.newSeenToday(deck.id)));
  const canStudy = counts.due + counts.learning + newLeft > 0;
  const reverseOn = srs.settings().reverse?.[deck.id];
  return `
    <div class="crumbs"><a href="#/practice">Practice</a>${deck.subtitle ? ` › ${esc(deck.subtitle)}` : ""}</div>
    <h1>${esc(deck.title)}</h1>
    ${deck.description ? `<p class="muted">${esc(deck.description)}</p>` : ""}
    <section class="card">
      <div class="stats">
        <div><b>${counts.due + counts.learning}</b><small>due</small></div>
        <div><b>${newLeft}</b><small>new today</small></div>
        <div><b>${fmtNum(deck.cards.length)}</b><small>cards</small></div>
      </div>
      <div class="row">
        ${canStudy ? `<a class="btn primary" href="#/review/${encodeURIComponent(deck.id)}">Study now</a>` : `<span class="muted">Done for today. Come back tomorrow, or raise new cards per day on the Practice tab.</span>`}
        ${deck.reverse ? `<label class="inline"><input type="checkbox" id="reverse" ${reverseOn ? "checked" : ""}> Also quiz in reverse</label>` : ""}
      </div>
    </section>
    ${deck.kind === "tag" ? "" : `
    <h2>${deck.kind === "subject" ? "Levels" : "Tiers"}</h2>
    <p class="muted small">Each ${deck.kind === "subject" ? "level" : "tier"} unlocks when you know 80% of the core (first 40 cards) of the one before it. ${deck.kind === "subject" ? "Within a level, the answers Jeopardy! repeats most come first." : ""}</p>
    <div class="list">${levels.map((l) => `
      <div class="item level ${l.unlocked ? "" : "locked"}">
        <b>${l.unlocked ? "" : ""}${esc(l.name)}</b>
        ${bar(l.known, l.total)}
        <small>${fmtNum(l.known)} of ${fmtNum(l.total)} learned · ${fmtNum(l.mastered)} mastered${l.unlocked && l.coreKnown < 0.8 ? ` · core ${Math.round(l.coreKnown * 100)}% (next unlocks at 80%)` : ""}</small>
      </div>`).join("")}</div>`}
    ${deck.kind === "tag" ? `<h2>Cards</h2><div class="list">${deck.cards.map((c) => `
      <div class="item"><b>${esc(c.back)}</b><small>${esc(c.front)}</small>
      <button class="btn small" data-untag="${esc(c.id)}">Remove</button></div>`).join("") || empty("No cards yet.")}</div>` : ""}
    ${deck.kind === "gen" || deck.kind === "tag" ? `<p style="margin-top:20px"><button class="btn" id="delete-deck">Delete this deck</button></p>` : ""}
    ${deck.kind === "gen" ? `<h2>All cards</h2><div class="list">${deck.cards.filter((c) => !c.id.endsWith(":r")).map((c) => `<div class="item"><b>${esc(c.back)}</b><small>${esc(c.front)}${c.meta.note ? ` · ${esc(c.meta.note)}` : ""}</small></div>`).join("")}</div>` : ""}`;
}

const empty = (msg) => `<div class="empty">${msg}</div>`;

export function deckMount(id, rerender) {
  $("#reverse")?.addEventListener("change", (e) => {
    srs.setSetting("reverse", { ...(srs.settings().reverse || {}), [id]: e.target.checked });
    rerender();
  });
  $$("[data-untag]").forEach((b) => b.addEventListener("click", () => {
    const name = id.slice(4);
    srs.setTag(name, { id: b.dataset.untag }, false);
    rerender();
  }));
  $("#delete-deck")?.addEventListener("click", () => {
    if (!confirm("Delete this deck? Your review history for its cards is kept.")) return;
    if (id.startsWith("gen:")) {
      decks.removeGenDeck(id.slice(4));
      gh.deleteLibraryFile(`decks/${id.slice(4)}.json`).catch(() => {});
    } else srs.deleteTag(id.slice(4));
    location.hash = "#/practice";
  });
}

// ------------------------------------------------------------------ review session

let session = null;

export async function reviewView(id) {
  let list;
  if (id === "all") list = decks.allDueCards();
  else {
    const deck = await decks.loadDeck(id);
    list = deck ? decks.buildQueue([deck]) : [];
  }
  session = { id, queue: list, done: 0, again: 0, startedWith: list.length };
  return `<div class="crumbs"><a href="#/practice">Practice</a>${id === "all" ? " › Due cards" : ` › <a href="#/deck/${encodeURIComponent(id)}">Deck</a>`}</div>
    <div id="review"></div>`;
}

export function reviewMount(token, isCurrent) {
  const root = $("#review");
  const next = () => {
    if (!isCurrent()) return;
    const now = Date.now();
    // Due cards first; if only learning cards remain, show the soonest even if it's a few minutes early.
    session.queue.sort((a, b) => (srs.cardState(a.id)?.due || 0) - (srs.cardState(b.id)?.due || 0));
    const idx = session.queue.findIndex((c) => !srs.cardState(c.id) || srs.cardState(c.id).due <= now);
    const card = session.queue.splice(idx >= 0 ? idx : 0, 1)[0];
    if (!card) return finish();
    show(card);
  };

  const finish = () => {
    root.innerHTML = `<section class="card done">
      <h2>Done for now</h2>
      <p>${session.done} review${session.done === 1 ? "" : "s"}${session.again ? `, ${session.again} to see again soon` : ""}.</p>
      <div class="row"><a class="btn primary" href="#/">Back to Today</a>
      ${session.id !== "all" ? `<a class="btn" href="#/deck/${encodeURIComponent(session.id)}">Deck progress</a>` : ""}</div>
    </section>`;
  };

  const show = (card) => {
    const st = srs.cardState(card.id);
    const m = card.meta || {};
    const meta = m.kind === "clue"
      ? [m.subjectName || "", m.category, m.value ? `$${m.value}` : m.round === "FJ" ? "Final Jeopardy!" : "", m.date ? fmtDate(m.date) : ""].filter(Boolean).map(esc).join(" · ")
      : "";
    const fav = srs.hasTag("Favorites", card.id);
    root.innerHTML = `
      <div class="rv-top"><span>${session.queue.length + 1} left</span>${st ? "" : `<span class="badge new">new</span>`}${m.level ? `<span class="badge">L${m.level}</span>` : ""}</div>
      <section class="card flash" id="flash">
        ${meta ? `<div class="clue-meta">${meta}</div>` : ""}
        <div class="front ${card.front.length > 130 ? "long" : ""}">${esc(card.front)}</div>
        <div class="back hidden" id="back">
          <div class="answer">${esc(card.back)}</div>
          ${m.note ? `<p class="muted">${esc(m.note)}</p>` : ""}
          <div class="row tag-row">
            <button class="btn small" id="fav">${fav ? "★ Favorited" : "☆ Favorite"}</button>
            <button class="btn small" id="tag">+ Deck</button>
          </div>
        </div>
      </section>
      <div id="controls">
        <button class="btn primary wide" id="reveal">Show answer</button>
      </div>`;
    const reveal = () => {
      $("#back").classList.remove("hidden");
      $("#controls").innerHTML = `<div class="grades">${srs.GRADES.map((g, i) => `
        <button class="btn grade g-${g}" data-g="${g}"><b>${g[0].toUpperCase() + g.slice(1)}</b><small>${srs.preview(st, g)}</small></button>`).join("")}</div>`;
      $$("[data-g]").forEach((b) => b.addEventListener("click", () => rate(b.dataset.g)));
    };
    const rate = (g) => {
      const after = srs.grade(card, g);
      session.done++;
      if (g === "again") session.again++;
      if (after.step >= 0 && after.due - Date.now() < 20 * 60e3) session.queue.push(card); // still learning: see it again this session
      next();
    };
    $("#reveal").addEventListener("click", reveal);
    $("#flash").addEventListener("click", (e) => { if (!e.target.closest("button") && $("#back").classList.contains("hidden")) reveal(); });
    $("#fav").addEventListener("click", () => {
      const on = !srs.hasTag("Favorites", card.id);
      srs.setTag("Favorites", card, on);
      $("#fav").textContent = on ? "★ Favorited" : "☆ Favorite";
    });
    $("#tag").addEventListener("click", () => openTagSheet(card));
    document.onkeydown = (e) => {
      if (!isCurrent()) { document.onkeydown = null; return; }
      if (e.key === " " && $("#reveal")) { e.preventDefault(); reveal(); }
      const g = { 1: "again", 2: "hard", 3: "good", 4: "easy" }[e.key];
      if (g && !$("#reveal")) rate(g);
    };
  };

  if (!session.queue.length) {
    root.innerHTML = `<div class="empty">Nothing to review right now. <a href="#/practice">Pick a deck</a>.</div>`;
    return;
  }
  // Show each clue's plain subject ("Shakespeare") next to its creative category name.
  const needsLookup = session.queue.some((c) => c.meta?.kind === "clue" && !c.meta.subjectName && !c.meta.subject);
  (needsLookup ? decks.categorySubjects() : Promise.resolve({})).then(async (mapping) => {
    for (const c of session.queue) {
      if (c.meta?.kind === "clue" && !c.meta.subjectName) {
        const tid = c.meta.subject || mapping[decks.normCategory(c.meta.category)];
        if (tid) c.meta.subjectName = (await decks.subjectName(tid)).name;
      }
    }
  }).finally(next);
}

// ------------------------------------------------------------------ tag sheet (shared with clue cards elsewhere)

export function openTagSheet(card) {
  document.querySelector(".sheet")?.remove();
  const names = srs.tagNames().filter((n) => n !== "Favorites");
  const el = document.createElement("div");
  el.className = "sheet";
  el.innerHTML = `<div class="sheet-body">
    <h3>Add to a deck</h3>
    <p class="muted small">${esc(card.back)}</p>
    ${names.map((n) => `<label class="check"><input type="checkbox" data-tag="${esc(n)}" ${srs.hasTag(n, card.id) ? "checked" : ""}> ${esc(n)}</label>`).join("")
      || `<p class="muted small">No decks yet. Name one below.</p>`}
    <form class="row"><input id="new-tag" placeholder="New deck, e.g. Opera or Missed in practice"><button class="btn">Add</button></form>
    <div class="row" style="margin-top:12px"><button class="btn primary" id="sheet-done">Done</button></div>
  </div>`;
  document.body.appendChild(el);
  el.addEventListener("click", (e) => { if (e.target === el) el.remove(); });
  $$("[data-tag]", el).forEach((cb) => cb.addEventListener("change", () => srs.setTag(cb.dataset.tag, card, cb.checked)));
  $("form", el).addEventListener("submit", (e) => {
    e.preventDefault();
    const n = $("#new-tag", el).value.trim();
    if (!n) return;
    srs.setTag(n, card, true);
    toast(`Added to “${n}”`);
    el.remove();
  });
  $("#sheet-done", el).addEventListener("click", () => el.remove());
}
