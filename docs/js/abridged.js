// Abridged: overviews of TV shows, movies, books, stage works, poems, art, albums, classical music and games. Lives inside the Learn tab.
// Nineteen shows have a full overview and a quiz; the rest are short entries, and so is every movie, listed by year,
// and everything else (see LIBS), listed by shelf and by who made it. Text comes from abridged/ in the repo.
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
  const [{ shows }, counts] = await Promise.all([index(), getJSON("data/abridged/counts.json")]);
  const byId = Object.fromEntries(shows.filter((s) => s.id).map((s) => [s.id, s]));
  const big = SHOWS.filter((s) => byId[s.id]);
  const pile = (name) => big.filter((s) => s.shelf === name).map((s) => showSpine(s, plain(byId[s.id].title), showHref(s))).join("");
  return `
    ${learnHead("abridged")}
    <a class="find" href="#/shows">Find any of ${fmtNum(shows.length)} TV shows</a>
    <div class="list">
      <a class="item" href="#/films"><b>Movies</b><small>${fmtNum(counts.films)} movies, year by year since 1930</small></a>
      ${Object.entries(LIBS).map(([lib, L]) => `<a class="item" href="#/${lib}"><b>${L.card}</b><small>${count(lib, counts[lib])}${L.about}</small></a>`).join("\n      ")}
    </div>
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

/** How well a title fits a search: 0 is the exact name, 1 starts with it, 2 has it somewhere. */
const fit = (title, want) => { const full = fold(title), t = full.replace(/^(the|a|an) (?=.)/, ""); return t === want || full === want ? 0 : t.startsWith(want) || full.startsWith(want) ? 1 : 2; };

/** Title matches first (names that start with it, newest first), then movies that mention it: an actor, a character, a quote. */
export function findFilms(films, q) {
  const want = fold(q).trim();
  if (want.length < 2) return [];
  if (/^(19|20)\d\d$/.test(want)) return films.filter((f) => f.year === +want || fold(f.title).includes(want));
  const rank = (f) => fit(f.title, want);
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

// ------------------------------------------------------------------ books, stage works and the rest

// All are lists of entries on shelves, so they share these pages. A library's name here is also its address and its data file.
export const LIBS = {
  books: {
    title: "Books", one: "book", many: "books", entry: "book", by: "By author", ask: "A book, an author or a character",
    card: "Books", about: ", from Gilgamesh to now",
    intro: "For books you’ll never read: the plot with the ending, who’s who, and what clues tend to ask.",
  },
  stage: {
    title: "On stage", one: "work", many: "works", entry: "work", by: "By writer or composer", ask: "A title, a writer, a song or a character",
    card: "Plays, musicals, opera and ballet", about: ", from the Greeks to Broadway now",
    intro: "Plays, musicals, operas and ballets you’ll never see: the plot with the ending, who’s who, the famous songs, and what clues tend to ask.",
  },
  poems: {
    title: "Poems", one: "poem", many: "poems", entry: "poem", by: "By poet", ask: "A title, a poet or a line",
    card: "Poems and nursery rhymes", about: ": the lines that get quoted",
    intro: "The lines that get quoted, what each poem is about, and who wrote it. Books of poems are here too.",
  },
  art: {
    title: "Art", one: "work", many: "works", entry: "artwork", by: "By artist", ask: "A title, an artist, a museum or a detail",
    card: "Paintings and sculpture", about: ", from cave walls to a taped banana",
    intro: "What’s in the picture, the story behind it, and where it hangs. Search for a museum to see what it has.",
  },
  albums: {
    title: "Albums", one: "album", many: "albums", entry: "album", by: "By artist", ask: "An album, an artist or a song",
    card: "Albums", about: ": the hits, the cover, the story",
    intro: "The hits, the cover, and the story behind each one.",
  },
  classical: {
    title: "Classical music", one: "piece", many: "pieces", entry: "piece", by: "By composer", ask: "A piece, a composer, a nickname or a film",
    card: "Classical music", about: ": the nicknames, and the films that used them",
    intro: "Nicknames, the stories behind them, and the films that used them. Operas and ballets are under Plays, musicals, opera and ballet.",
  },
  games: {
    title: "Games and comics", one: "entry", many: "entries", entry: "title", by: "By maker", ask: "A game, a comic or a character",
    card: "Games and comics", about: ": video games, heroes, strips and board games",
    intro: "Video games, comic books, comic strips and board games, with who’s who and what clues tend to ask.",
  },
  songs: {
    title: "Songs", one: "song", many: "songs", entry: "song", by: "By singer", ask: "A song, a singer, a writer or a film",
    card: "Songs", about: ", from folk songs and carols to last year’s hits",
    intro: "Who sang it, who wrote it, what it’s about, and where it turned up. Songs from shows are under Plays, musicals, opera and ballet.",
  },
  myths: {
    title: "Myths and legends", one: "entry", many: "entries", entry: "myth", by: "By teller", ask: "A god, a hero, a monster or a place",
    card: "Myths and legends", about: ", from Zeus to Bigfoot",
    intro: "Gods, heroes, monsters and tall tales: the story with the ending, and what clues tend to ask.",
  },
  tales: {
    title: "Tales and short stories", one: "tale", many: "tales", entry: "tale", by: "By author", ask: "A story, a writer or a character",
    card: "Fairy tales, fables and short stories", about: ", with the endings",
    intro: "Fairy tales, fables with their morals, and short stories, with the endings. More by Poe, London and others is under Books.",
  },
  ads: {
    title: "Ads and slogans", one: "entry", many: "entries", entry: "brand", by: "By advertiser", ask: "A brand, a slogan or a mascot",
    card: "Ads, slogans and mascots", about: ": brands, famous commercials and campaigns",
    intro: "Brands with their slogans and mascots, the commercials people remember, and slogans from politics. Search any words of a slogan.",
  },
};
const libP = {};
const libIndex = (lib) => (libP[lib] ??= getJSON(`data/abridged/${lib}.json`).catch((e) => { libP[lib] = null; throw e; }));
const count = (lib, n) => `${fmtNum(n)} ${n === 1 ? LIBS[lib].one : LIBS[lib].many}`;
const bookHref = (lib, b) => `#/${LIBS[lib].entry}/${enc(b.key)}`;
const authorHref = (lib, a) => `#/${lib}/by/${enc(a.key)}`;
const wrote = (a, b) => (b.who ? b.who.includes(a.name) : b.by === a.name);
const aboutWhen = (b, about = b.about) => esc(about) + (b.when ? `, ${esc(b.when)}` : ""); // myths and brands have no year
const bookItems = (lib, list) => list.map((b) => `<a class="item" href="${bookHref(lib, b)}"><b>${esc(plain(b.title))}</b><small>${aboutWhen(b)}</small></a>`).join("");
const bookQ = Object.fromEntries(Object.keys(LIBS).map((lib) => [lib, ""])); // kept while you look at an entry and come back

/** Title matches first, then the author's books, then who's in it: a character's name, then any mention. */
export function findBooks(books, q) {
  const want = fold(q).trim();
  if (want.length < 2) return [];
  const words = (t) => ` ${fold(t).replace(/[^a-z0-9']+/g, " ")} `;
  const rank = (b) => {
    if (fold(b.title).includes(want)) return fit(b.title, want);
    if (words(b.by).includes(` ${want} `)) return 3;
    return b.cast.some((c) => words(c[0]).includes(words(want))) ? 4 : 5;
  };
  return books.filter((b) => hay(b).includes(want)).map((b) => [rank(b), b]).sort((a, b) => a[0] - b[0]).map((x) => x[1]);
}

export async function libView(lib) {
  const { books, shelves, authors } = await libIndex(lib);
  const L = LIBS[lib];
  return `
    <div class="crumbs row between"><span><a href="#/abridged">Abridged</a></span><span id="book-count"></span></div>
    <input id="book-q" type="search" class="filter" placeholder="${L.ask}" aria-label="Find a ${L.one}" autocomplete="off" value="${esc(bookQ[lib])}">
    <div class="list" id="book-hits" hidden></div>
    <div id="book-browse">
      <h1>${L.title}</h1>
      <p class="muted">${L.intro}</p>
      <h2>By shelf</h2>
      <div class="list">${shelves.map((s, i) => `<a class="item" href="#/${lib}/${i + 1}"><b>${esc(s)}</b><small>${count(lib, books.filter((b) => b.shelf === s).length)}</small></a>`).join("")}</div>
      ${authors.some((a) => a.books > 1) ? `<h2>${L.by}</h2>
      <p class="muted">Everyone with two or more ${L.many} here. Search for the rest.</p>
      <div class="years names">${authors.filter((a) => a.books > 1).map((a) => `<a href="${authorHref(lib, a)}">${esc(a.name)}</a>`).join("")}</div>` : ""}
    </div>`;
}

export async function libMount(lib) {
  const { books } = await libIndex(lib);
  const MOST = 100;
  const draw = () => {
    const searching = bookQ[lib].trim().length > 1;
    const found = findBooks(books, bookQ[lib]);
    $("#book-browse").hidden = searching;
    $("#book-hits").hidden = !searching;
    $("#book-count").textContent = searching ? count(lib, found.length) : "";
    $("#book-hits").innerHTML = bookItems(lib, found.slice(0, MOST))
      + (found.length > MOST ? `<p class="none">The first ${MOST} are shown. Type more to narrow it down.</p>` : "")
      || `<p class="none">No entry mentions that. Check the spelling, or try a last name.</p>`;
  };
  $("#book-q").addEventListener("input", (e) => { bookQ[lib] = e.target.value; draw(); });
  draw();
}

export async function libShelfView(lib, n) {
  const { books, shelves } = await libIndex(lib);
  const mine = books.filter((b) => b.shelf === shelves[n - 1]);
  if (!mine.length) throw new Error("There's no such shelf.");
  const step = (i, name) => (shelves[i - 1] ? `<a class="btn" href="#/${lib}/${i}">${name}</a>` : "");
  return `
    <div class="crumbs row between"><span><a href="#/${lib}">${LIBS[lib].title}</a></span><span>${count(lib, mine.length)}</span></div>
    <h1>${esc(shelves[n - 1])}</h1>${mine.every((b) => b.when) ? `<p class="muted">Oldest first</p>` : ""}
    <div class="list">${bookItems(lib, mine)}</div>
    <div class="steps">${step(+n - 1, "Shelf before")}${step(+n + 1, "Next shelf")}</div>`;
}

const bookClues = (b) => `<div class="pairs even">${b.clues.map((c) => row(...c)).join("")}</div>`;

export async function libAuthorView(lib, key) {
  const { books, authors } = await libIndex(lib);
  const a = authors.find((x) => x.key === key);
  if (!a) throw new Error("That name isn't here yet.");
  const mine = books.filter((b) => wrote(a, b));
  return `
    <div class="crumbs row between"><span><a href="#/${lib}">${LIBS[lib].title}</a></span><span>${count(lib, mine.length)}</span></div>
    <article class="paper"><div class="overview films">
      <h1>${esc(a.name)}</h1>
      ${a.term ? `<p><a href="#/term/${enc(a.term)}">Crash course on ${esc(a.name)}</a></p>` : ""}
      ${mine.map((b) => `<h2>${inline(b.title)}</h2><p class="sub">${aboutWhen(b, b.who ? b.about : b.about.replace(` by ${b.by}`, ""))}</p>${facts(b)}${b.clues.length ? bookClues(b) : ""}${course(b)}`).join("")}
    </div></article>`;
}

export async function libEntryView(lib, key) {
  const { books, shelves, authors } = await libIndex(lib);
  const b = books.find((x) => x.key === key);
  if (!b) throw new Error("That one doesn't have an entry yet.");
  const next = authors.filter((a) => wrote(a, b)).map((a) => (a.books > 1 ? `<a class="btn wide after" href="${authorHref(lib, a)}">All ${a.books} by ${esc(a.name)}</a>`
    : a.term ? `<a class="btn wide after" href="#/term/${enc(a.term)}">Crash course on ${esc(a.name)}</a>` : "")).join("");
  return `
    <div class="crumbs row between"><span><a href="#/${lib}">${LIBS[lib].title}</a></span><span><a href="#/${lib}/${shelves.indexOf(b.shelf) + 1}">${esc(b.shelf)}</a></span></div>
    <article class="paper entry"><div class="overview">
      <h1>${inline(b.title)}</h1><p class="sub">${aboutWhen(b)}</p>
      ${facts(b)}
      ${b.clues.length ? `<h2>Clues to expect</h2>${bookClues(b)}` : ""}
      ${course(b)}
    </div></article>
    ${next}`;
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
