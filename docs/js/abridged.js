// Abridged: overviews of TV shows and movies, for answering trivia about things you'll never watch. Lives inside the Learn tab.
// Nineteen shows have a full overview and a quiz; the rest are short entries, and so is every movie,
// listed by year. Text comes from abridged/ in the repo.
import { $, $$, esc, fmtNum, getJSON } from "./util.js";
import * as srs from "./srs.js";
import { SHOWS, candle, showIcon, showSpine } from "./look.js";
import { learnHead, quizHref } from "./train.js";

const enc = encodeURIComponent;
const showHref = (s) => `#/show/${enc(s.id || s.key)}`;
let indexP = null;
const index = () => (indexP ??= getJSON("data/abridged/index.json").catch((e) => { indexP = null; throw e; }));

// ------------------------------------------------------------------ text

export const inline = (t) => esc(t).replace(/\\\*/g, "&#42;").replace(/\*\*\*(.+?)\*\*\*/g, '<span class="key"><i>$1</i></span>').replace(/\*\*(.+?)\*\*/g, '<span class="key">$1</span>').replace(/\*(.+?)\*/g, "<i>$1</i>");
const plain = (t) => t.replace(/\\\*/g, "*");
const row = (a, b) => `<div class="pair"><span>${inline(a)}</span><span>${inline(b)}</span></div>`;

/** The overview format: "## heading", "### Name | Actor" with text under it, "- clue | answer", and paragraphs. */
export function overviewHTML(src) {
  const lines = src.trim().split("\n");
  let out = "";
  for (let i = 0; i < lines.length; i++) {
    const l = lines[i].trim();
    if (!l) continue;
    if (l.startsWith("### ")) {
      const [name, sub = ""] = l.slice(4).split(" | ");
      const text = [];
      while (i + 1 < lines.length && lines[i + 1].trim() && !/^(#|- )/.test(lines[i + 1])) text.push(lines[++i].trim());
      out += `<div class="person"><h3>${inline(name)}</h3>${sub ? `<p class="sub">${inline(sub)}</p>` : ""}<p>${inline(text.join(" "))}</p></div>`;
    } else if (l.startsWith("## ")) out += `<h2>${inline(l.slice(3))}</h2>`;
    else if (l.startsWith("- ")) { const [a, b = ""] = l.slice(2).split(" | "); out += row(a, b); }
    else {
      const m = l.match(/^\*\*(.+?[.?!”])\*\*(?= )(.*)$/); // a paragraph that opens with a label
      out += `<p>${m ? `<b>${inline(m[1])}</b>${inline(m[2])}` : inline(l)}</p>`;
    }
  }
  return out;
}

const minutes = (t) => Math.max(1, Math.round(t.replace(/[*#|]/g, " ").split(/\s+/).length / 130));

// ------------------------------------------------------------------ the shelf

export async function shelfView() {
  const [{ shows }, { films }] = await Promise.all([index(), filmIndex()]);
  const byId = Object.fromEntries(shows.filter((s) => s.id).map((s) => [s.id, s]));
  const big = SHOWS.filter((s) => byId[s.id]);
  const pile = (name) => big.filter((s) => s.shelf === name).map((s) => showSpine(s, plain(byId[s.id].title), showHref(s))).join("");
  return `
    ${learnHead("abridged")}
    <a class="find" href="#/shows">Find any of ${fmtNum(shows.length)} TV shows</a>
    <a class="card big-link" href="#/films"><b>Movies, year by year</b><span>${fmtNum(films.length)} short entries: the 20 to 30 films that matter most from each year since 1930, and some silents. Search by title, actor or character.</span></a>
    <h2>TV shows</h2>
    <p class="lede">For shows you’ll never watch. These ${big.length} come up so often that each gets a full overview and a quiz. The number on the spine is how often it’s been the answer.</p>
    <div class="bookcase piles">
      <h2>Comedies</h2>
      <div class="ornaments">${candle(0.8, "small")}<img src="art/bust.webp" alt=""></div>
      ${pile("Comedies")}<div class="board"></div>
      <h2>Dramas</h2>
      ${pile("Dramas")}<div class="board"></div>
    </div>
    <a class="card big-link" href="#/shows"><b>Every other show, A to Z</b><span>${fmtNum(shows.length - big.length)} short entries: the plot, the characters, the actors and the likeliest clues.</span></a>`;
}

// ------------------------------------------------------------------ every show, A to Z

const at = { q: "", letter: "A", kind: -1 }; // kept while you look at an entry and come back

export const fold = (t) => t.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/[‘’]/g, "'").replace(/[“”"*.\\]/g, "");
const hay = (s) => (s._hay ??= fold([s.title, s.about, ...(s.text || []), ...(s.cast || []).flat(), ...(s.clues || []).flat(), s.search || ""].join(" ")));
const letterOf = (s) => (/[a-z]/.test(s.key[0]) ? s.key[0].toUpperCase() : "#");

/** Title matches first, then shows that mention it: an actor, a character, a catchphrase. */
export function findShows(shows, { q = "", letter = "A", kind = -1 } = {}) {
  const pool = shows.filter((s) => kind < 0 || s.kind === kind);
  const want = fold(q).trim();
  if (!want) return pool.filter((s) => letterOf(s) === letter);
  const hits = pool.filter((s) => hay(s).includes(want));
  const inTitle = (s) => fold(s.title).includes(want);
  return [...hits.filter(inTitle), ...hits.filter((s) => !inTitle(s))];
}

export async function azView() {
  const { kinds } = await index();
  return `
    <div class="crumbs row between"><span><a href="#/abridged">Abridged</a></span><span id="az-count"></span></div>
    <input id="az-q" type="search" class="filter" placeholder="A show, an actor or a character" aria-label="Find a show" autocomplete="off" value="${esc(at.q)}">
    <div class="kinds">${["All", ...kinds].map((k, i) => `<button data-kind="${i - 1}">${esc(k)}</button>`).join("")}</div>
    <div class="letters">${[..."#ABCDEFGHIJKLMNOPQRSTUVWXYZ"].map((l) => `<button data-letter="${l}">${l}</button>`).join("")}</div>
    <div class="list" id="az-list"></div>`;
}

export async function azMount() {
  const { shows } = await index();
  const draw = () => {
    const found = findShows(shows, at);
    $("#az-count").textContent = `${found.length} show${found.length === 1 ? "" : "s"}`;
    $$("[data-kind]").forEach((b) => b.setAttribute("aria-pressed", +b.dataset.kind === at.kind));
    $$("[data-letter]").forEach((b) => b.setAttribute("aria-pressed", !at.q.trim() && b.dataset.letter === at.letter));
    $("#az-list").innerHTML = found.map((s) => `<a class="item" href="${showHref(s)}"><b>${esc(plain(s.title))}</b><small>${esc(s.about)}</small>${s.id ? `<small class="mark">Full overview and quiz</small>` : ""}</a>`).join("")
      || `<p class="none">${at.q ? "No entry mentions that. Check the spelling, or try All." : "Nothing under this letter."}</p>`;
  };
  $("#az-q").addEventListener("input", (e) => { at.q = e.target.value; draw(); });
  $$("[data-kind]").forEach((b) => b.addEventListener("click", () => { at.kind = +b.dataset.kind; draw(); }));
  $$("[data-letter]").forEach((b) => b.addEventListener("click", () => { at.letter = b.dataset.letter; at.q = $("#az-q").value = ""; draw(); }));
  draw();
}

// ------------------------------------------------------------------ movies

let filmsP = null;
const filmIndex = () => (filmsP ??= getJSON("data/abridged/films.json").catch((e) => { filmsP = null; throw e; }));
const filmHref = (f) => `#/film/${enc(f.key)}`;
let filmQ = ""; // kept while you look at a movie and come back

const facts = (e) => `
  ${e.text.map((p) => `<p>${inline(p)}</p>`).join("")}
  ${e.cast.length ? `<div class="pairs even">${e.cast.map((c) => row(...c)).join("")}</div>` : ""}`;
const course = (f) => (f.term ? `<p><a href="#/term/${enc(f.term)}">Crash course, with past clues</a></p>` : "");

/** Title matches first (names that start with it, newest first), then movies that mention it: an actor, a character, a quote. */
export function findFilms(films, q) {
  const want = fold(q).trim();
  if (want.length < 2) return [];
  if (/^(19|20)\d\d$/.test(want)) return films.filter((f) => f.year === +want || fold(f.title).includes(want));
  const rank = (f) => { const t = fold(f.title).replace(/^(the|a|an) (?=.)/, ""); return t === want || fold(f.title) === want ? 0 : t.startsWith(want) || fold(f.title).startsWith(want) ? 1 : 2; };
  const hits = films.filter((f) => hay(f).includes(want));
  const inTitle = hits.filter((f) => fold(f.title).includes(want)).sort((a, b) => rank(a) - rank(b) || b.year - a.year);
  return [...inTitle, ...hits.filter((f) => !fold(f.title).includes(want))];
}

export async function filmsView() {
  const { films } = await filmIndex();
  const years = [...new Set(films.map((f) => f.year))];
  const decades = [...new Set(years.map((y) => y - (y % 10)))].reverse();
  return `
    <div class="crumbs row between"><span><a href="#/abridged">Abridged</a></span><span id="film-count"></span></div>
    <input id="film-q" type="search" class="filter" placeholder="A movie, an actor or a character" aria-label="Find a movie" autocomplete="off" value="${esc(filmQ)}">
    <div class="list" id="film-hits" hidden></div>
    <div id="film-years">
      <h1>Movies</h1>
      <p class="muted">Pick a year for its most important films: the plot, who played whom and what clues tend to ask.</p>
      ${decades.map((d) => `<h2>${d}s</h2><div class="years">${years.filter((y) => y - (y % 10) === d).map((y) => `<a href="#/films/${y}">${y}</a>`).join("")}</div>`).join("")}
    </div>`;
}

export async function filmsMount() {
  const { films } = await filmIndex();
  const MOST = 100;
  const draw = () => {
    const searching = filmQ.trim().length > 1;
    const found = findFilms(films, filmQ);
    $("#film-years").hidden = searching;
    $("#film-hits").hidden = !searching;
    $("#film-count").textContent = searching ? `${fmtNum(found.length)} movie${found.length === 1 ? "" : "s"}` : "";
    $("#film-hits").innerHTML = found.slice(0, MOST).map((f) => `<a class="item" href="${filmHref(f)}"><b>${esc(plain(f.title))}</b><small>${f.year}. ${esc(f.about)}</small></a>`).join("")
      + (found.length > MOST ? `<p class="none">The first ${MOST} are shown. Type more to narrow it down.</p>` : "")
      || `<p class="none">No entry mentions that. Check the spelling, or try a last name.</p>`;
  };
  $("#film-q").addEventListener("input", (e) => { filmQ = e.target.value; draw(); });
  draw();
}

export async function yearView(year) {
  const { films } = await filmIndex();
  const mine = films.filter((f) => f.year === +year);
  if (!mine.length) throw new Error("There are no movies written up for that year.");
  const years = [...new Set(films.map((f) => f.year))];
  const i = years.indexOf(+year);
  const step = (y, name) => (y ? `<a class="btn" href="#/films/${y}">${name} ${y}</a>` : "");
  return `
    <div class="crumbs row between"><span><a href="#/films">Movies</a></span><span>${mine.length} films</span></div>
    <article class="paper"><div class="overview films">
      <h1>${esc(year)}</h1><p class="sub">Roughly in order of importance</p>
      ${mine.map((f) => `<h2>${inline(f.title)}</h2><p class="sub">${esc(f.about)}</p>${facts(f)}${f.clues.length ? `<div class="pairs even">${f.clues.map((c) => row(...c)).join("")}</div>` : ""}${course(f)}`).join("")}
    </div></article>
    <div class="steps">${step(years[i - 1], "Back to")}${step(years[i + 1], "On to")}</div>`;
}

export async function filmView(key) {
  const { films } = await filmIndex();
  const f = films.find((x) => x.key === key);
  if (!f) throw new Error("That movie doesn't have an entry yet.");
  const others = films.filter((x) => x !== f && x.title === f.title);
  return `
    <div class="crumbs"><a href="#/films">Movies</a></div>
    <article class="paper entry"><div class="overview">
      <h1>${inline(f.title)}</h1><p class="sub">${f.year}. ${esc(f.about)}</p>
      ${facts(f)}
      ${f.clues.length ? `<h2>Clues to expect</h2><div class="pairs even">${f.clues.map((c) => row(...c)).join("")}</div>` : ""}
      ${course(f)}
      ${others.map((x) => `<p><a href="${filmHref(x)}">The ${x.year} version</a></p>`).join("")}
    </div></article>
    <a class="btn wide after" href="#/films/${f.year}">More from ${f.year}</a>`;
}

// ------------------------------------------------------------------ one show

let open = null;

export async function showView(id) {
  const look = SHOWS.find((s) => s.id === id);
  open = null;
  if (!look) {
    const s = (await index()).shows.find((x) => x.key === id);
    if (!s) throw new Error("That show doesn't have an entry yet.");
    return `
      <div class="crumbs"><a href="#/shows">Back to the list</a></div>
      <article class="paper entry"><div class="overview">
        <h1>${inline(s.title)}</h1><p class="sub">${esc(s.about)}</p>
        ${facts(s)}
        ${s.clues.length ? `<h2>Clues to expect</h2><div class="pairs even">${s.clues.map((c) => row(...c)).join("")}</div>` : ""}
      </div></article>`;
  }
  const s = await getJSON(`data/abridged/shows/${enc(id)}.json`);
  open = s;
  const quick = minutes(s.quick), deep = minutes(s.deep);
  const quizBtn = `<a class="btn primary wide" data-quiz href="${quizHref("show:" + id)}">Quiz me on ${s.clues.length} real clues</a>`;
  return `
    <div class="crumbs row between"><span><a href="#/abridged">Abridged</a></span><span>${quick} min, or ${quick + deep} in full</span></div>
    <article class="paper">
      <header class="cover ${look.color}"><h1>${inline(s.title)}</h1><p>${esc(s.about)}${/since \d{4}\.|everything after/.test(s.about) ? "" : " This gives away the ending."}</p>${showIcon(look)}</header>
      <div class="overview">${overviewHTML(s.quick)}<p class="checked">${esc(s.checked)}</p>${quizBtn}</div>
      <div class="cover band ${look.color}"><h2>Going deeper</h2><p>Another ${deep} minutes, for the harder clues and for bar trivia.</p></div>
      <div class="overview">${overviewHTML(s.deep)}${quizBtn}<button class="btn wide" id="mark-read">${srs.lessonState("show/" + id) ? "Read" : "Mark as read"}</button></div>
    </article>`;
}

export function showMount() {
  if (!open) return;
  const id = "show/" + open.id;
  $("#mark-read").addEventListener("click", (e) => { srs.markLessonRead(id, "show"); e.target.textContent = "Read"; });
  $$("[data-quiz]").forEach((a) => a.addEventListener("click", () => srs.markLessonRead(id, "show")));
}
