// The Listen tab: episodes with chapters and a live transcript, ratings that feed the weekly
// tuning, the Mailbag ("Ask the hosts"), job progress and a running cost estimate.
import { $, $$, esc, fmtDate, getJSON, toast } from "./util.js";
import { hasGitHub } from "./settings.js";
import * as gh from "./github.js";

const FORMAT_LABEL = {
  drill: "🎯 Daily drill", jeopardy: "📺 Jeopardy!", "study-hall": "📚 Study Hall", "weekly-review": "🗓 Week in review", topic: "🧠 Topic",
};

export async function loadEpisodes() {
  try {
    if (hasGitHub()) {
      const eps = await gh.episodesFromRepo();
      if (eps) return eps;
    }
  } catch {}
  return getJSON("episodes.json", { fresh: true }).catch(() => []);
}

// ---- small local+GitHub stores for feedback and the mailbag

function localGet(key, fallback) { try { return JSON.parse(localStorage.getItem(key) || "null") ?? fallback; } catch { return fallback; } }
function localSet(key, v) { try { localStorage.setItem(key, JSON.stringify(v)); } catch {} }

async function loadShared(path, key, fallback) {
  const local = localGet(key, fallback);
  if (!hasGitHub()) return local;
  try {
    const remote = await gh.readLibraryJSON(path);
    if (remote) { localSet(key, remote); return remote; }
  } catch {}
  return local;
}

async function saveShared(path, key, value, message) {
  localSet(key, value);
  if (hasGitHub()) await gh.writeLibraryJSON(path, value, message);
}

// ---- view

export async function listenView() {
  const eps = await loadEpisodes();
  const month = new Date().toISOString().slice(0, 7);
  const thisMonth = eps.filter((e) => (e.published || "").startsWith(month));
  const spend = thisMonth.reduce((a, e) => a + (e.cost?.total_usd || 0), 0);
  return `
    <h1>Listen</h1>
    <div id="jobs"></div>
    ${(() => {
      const today = new Date().toISOString().slice(0, 10);
      const drill = eps.find((e) => e.format === "drill");
      const fresh = drill && drill.published.slice(0, 10) === today;
      return `<section class="card drill-card">
        <h3>🎯 Daily drill</h3>
        <p class="muted small">About 10 minutes, ready around 6am Eastern: your due flashcards, last night's game, a topic of the day, and clues from earlier drills coming back. Answer out loud at the tick.</p>
        <div class="row">
          ${fresh ? `<button class="btn primary" id="play-drill">▶ Play today's drill</button>` : ""}
          ${hasGitHub() ? `<button class="btn" id="make-drill">${fresh ? "Remake" : "Make today's drill now"}</button>` : ""}
        </div>
      </section>`;
    })()}
    ${thisMonth.length ? `<p class="muted small">This month: ${thisMonth.length} episode${thisMonth.length === 1 ? "" : "s"}${spend ? ` · about $${spend.toFixed(2)} in API costs (estimate)` : ""}</p>` : ""}
    <section class="card">
      <h3>Ask the hosts</h3>
      <p class="muted small">Questions go in the Mailbag segment of the next episode.</p>
      <form id="ask" class="row"><input id="ask-q" placeholder="e.g. Why does Jeopardy! love opera so much?" maxlength="400"><button class="btn">Send</button></form>
      <div id="mailbag"></div>
    </section>
    ${eps.length ? eps.map(episodeCard).join("") : `<div class="empty">No episodes yet. Make one from a topic page or the Jeopardy! tab.</div>`}
    <p class="muted small">Prefer a podcast app? Follow <code>${esc(new URL("feed.xml", location.href).href)}</code> in Apple Podcasts (Library › ⋯ › Follow a Show by URL). Chapters and transcripts show up there too.</p>`;
}

function episodeCard(e) {
  const fmt = e.format || (e.kind === "jeopardy" ? "jeopardy" : "topic");
  const quality = [
    e.fact_check?.fixes != null && e.fact_check.summary !== "skipped" ? `fact-checked (${e.fact_check.fixes} fix${e.fact_check.fixes === 1 ? "" : "es"})` : "",
    e.review?.average ? `editor score ${e.review.average}/5` : "",
    e.cost?.total_usd ? `~$${e.cost.total_usd.toFixed(2)}` : "",
  ].filter(Boolean).join(" · ");
  return `
    <section class="card episode" data-ep="${esc(e.id)}">
      <div class="ep-kind">${FORMAT_LABEL[fmt] || "🎧"} · ${esc(fmtDate(e.published))} · ${Math.round(e.duration_s / 60)} min</div>
      <h3>${esc(e.title)}</h3>
      <p class="muted">${esc(e.description)}</p>
      ${e.why ? `<p class="muted small">Picked because ${esc(e.why)}.</p>` : ""}
      <audio controls preload="none" src="${esc(e.audio_url)}"></audio>
      ${e.chapters || e.transcript ? `<details class="extras"><summary>Chapters &amp; transcript</summary><div class="extras-body"><p class="muted small">Loading…</p></div></details>` : ""}
      <div class="row rate">
        <button class="btn small" data-rate="1" aria-label="Good episode">👍</button>
        <button class="btn small" data-rate="-1" aria-label="Not great">👎</button>
        <input class="note" placeholder="What worked or didn't? (optional)" maxlength="300">
        ${e.game_id ? `<a class="small" href="#/game/${e.game_id}">Every clue →</a>` : ""}
      </div>
      ${quality ? `<p class="muted small">${esc(quality)}</p>` : ""}
    </section>`;
}

function parseVtt(text) {
  const cues = [];
  const blocks = text.split(/\n\n+/);
  for (const b of blocks) {
    const m = b.match(/(\d+):(\d+):([\d.]+)\s*-->\s*(\d+):(\d+):([\d.]+)\s*\n<v ([^>]+)>([\s\S]*)/);
    if (m) cues.push({ start: +m[1] * 3600 + +m[2] * 60 + +m[3], end: +m[4] * 3600 + +m[5] * 60 + +m[6], who: m[7], text: m[8].trim() });
  }
  return cues;
}

const clock = (s) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, "0")}`;

async function loadExtras(card, ep) {
  const body = $(".extras-body", card);
  const audio = $("audio", card);
  const [chapters, vtt] = await Promise.all([
    ep.chapters ? getJSON(ep.chapters).catch(() => null) : null,
    ep.transcript ? fetch(ep.transcript).then((r) => (r.ok ? r.text() : "")).catch(() => "") : "",
  ]);
  const cues = vtt ? parseVtt(vtt) : [];
  body.innerHTML = `
    ${chapters?.chapters?.length ? `<div class="chapters">${chapters.chapters.map((c) =>
      `<button class="chip" data-seek="${c.startTime}">${clock(c.startTime)} ${esc(c.title)}</button>`).join("")}</div>` : ""}
    ${cues.length ? `<div class="transcript">${cues.map((c, i) =>
      `<p data-cue="${i}" data-seek="${c.start}"><b>${esc(c.who)}</b> ${esc(c.text)}</p>`).join("")}</div>` : ""}`;
  $$("[data-seek]", body).forEach((el) => el.addEventListener("click", () => {
    audio.currentTime = +el.dataset.seek;
    audio.play().catch(() => {});
  }));
  let active = -1;
  audio.addEventListener("timeupdate", () => {
    const t = audio.currentTime;
    const i = cues.findIndex((c) => t >= c.start && t < c.end + 0.3);
    if (i === active || i < 0) return;
    $(`[data-cue="${active}"]`, body)?.classList.remove("now");
    const el = $(`[data-cue="${i}"]`, body);
    el?.classList.add("now");
    el?.scrollIntoView({ block: "nearest", behavior: "smooth" });
    active = i;
  });
}

export async function listenMount(token, isCurrent) {
  const eps = await loadEpisodes();
  const byId = Object.fromEntries(eps.map((e) => [e.id, e]));

  // Chapters & transcript, loaded when opened.
  $$(".episode").forEach((card) => {
    const d = $("details.extras", card);
    d?.addEventListener("toggle", () => { if (d.open && !d.dataset.loaded) { d.dataset.loaded = "1"; loadExtras(card, byId[card.dataset.ep]); } });
  });

  // Ratings -> library/user/feedback.json, read by the weekly tuning job.
  let feedback = await loadShared("user/feedback.json", "tt-feedback", {});
  const paint = () => $$(".episode").forEach((card) => {
    const fb = feedback[card.dataset.ep];
    $$("[data-rate]", card).forEach((b) => b.classList.toggle("on", fb?.rating === +b.dataset.rate));
    if (fb?.note && !$(".note", card).value) $(".note", card).value = fb.note;
  });
  paint();
  const save = async (id, patch) => {
    feedback = { ...feedback, [id]: { ...(feedback[id] || {}), ...patch, at: new Date().toISOString().slice(0, 10) } };
    paint();
    try { await saveShared("user/feedback.json", "tt-feedback", feedback, "Episode feedback"); toast("Thanks: the weekly tuning reads this"); }
    catch (err) { toast(err.message); }
  };
  $$(".episode").forEach((card) => {
    const id = card.dataset.ep;
    $$("[data-rate]", card).forEach((b) => b.addEventListener("click", () => save(id, { rating: +b.dataset.rate })));
    $(".note", card).addEventListener("change", (e) => save(id, { note: e.target.value.trim() }));
  });

  // Mailbag -> library/user/mailbag.json, answered in the next episode with a Mailbag segment.
  let mailbag = await loadShared("user/mailbag.json", "tt-mailbag", { questions: [] });
  const answeredIn = {};
  for (const e of eps) for (const q of e.mailbag_ids || []) answeredIn[q] = e;
  const drawMailbag = () => {
    const qs = [...(mailbag.questions || [])].reverse().slice(0, 8);
    $("#mailbag").innerHTML = qs.length ? `<div class="list">${qs.map((q) => `
      <div class="item"><b>${esc(q.question)}</b><small>${answeredIn[q.id] ? `Answered in “${esc(answeredIn[q.id].title)}”` : "Waiting for the next Mailbag"}</small></div>`).join("")}</div>` : "";
  };
  drawMailbag();
  $("#ask").addEventListener("submit", async (e) => {
    e.preventDefault();
    const q = $("#ask-q").value.trim();
    if (!q) return;
    mailbag = { questions: [...(mailbag.questions || []), { id: `q${Date.now().toString(36)}`, question: q, asked: new Date().toISOString() }] };
    $("#ask-q").value = "";
    drawMailbag();
    try { await saveShared("user/mailbag.json", "tt-mailbag", mailbag, "Mailbag question"); toast("Sent to the Mailbag"); }
    catch (err) { toast(err.message); }
  });

  $("#play-drill")?.addEventListener("click", () => {
    const card = $(".episode[data-ep^='drill-']");
    card?.scrollIntoView({ behavior: "smooth", block: "center" });
    $("audio", card)?.play().catch(() => {});
  });
  $("#make-drill")?.addEventListener("click", async (e) => {
    e.currentTarget.disabled = true;
    try { await gh.startDrill(); toast("Making your drill: about 5 minutes."); }
    catch (err) { toast(err.message); }
  });

  // Episodes being made right now.
  if (!hasGitHub()) return;
  const draw = async () => {
    if (!isCurrent()) return;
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
