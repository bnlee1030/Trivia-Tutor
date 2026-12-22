// The page behind an underlined answer: a crash course on it, then every past clue it answered.
// Text comes from crash/ in the repo, clues from the archive (trivia-tutor crash).
import { $, esc, fmtDate, fmtNum, getJSON, pathToHash } from "./util.js";
import { inline, overviewHTML } from "./abridged.js";
import { BOOKS } from "./look.js";
import { lessonHref } from "./train.js";
import { normAnswer } from "./decks.js";

const FIRST = 10; // clues shown before "Show all"
let open = null;
const termHref = (id) => `#/term/${encodeURIComponent(id)}`;

const clueHTML = ([clue, category, date, value]) =>
  `<p class="sample">${esc(clue)}<br><small class="muted">${esc(category)} · ${esc(fmtDate(date))}${value ? ` · $${esc(value)}` : ""}</small></p>`;

const findList = () => getJSON("data/crash/find.json").catch(() => []);
const plain = (t) => t.normalize("NFD").replace(/[\u0300-\u036f'’.]/g, "").toLowerCase();
const wordsOf = (t) => plain(t).split(/[^a-z0-9]+/).filter(Boolean);
const matches = (text, words) => { const ws = wordsOf(text); return words.every((w) => ws.some((x) => x.startsWith(w))); };

/** Pages for what someone typed: by title first, then by a name the page teaches. Most asked first. */
export function search(list, query) {
  const words = wordsOf(query);
  if (!words.length || plain(query).trim().length < 2) return [];
  const hits = [];
  for (const [id, title, about, clues, names] of list) {
    const via = matches(title, words) ? "" : names.find((n) => matches(n, words));
    if (via !== undefined) hits.push({ id, title, about, clues, via, rank: wordsOf(title).join() === words.join() ? 0 : via ? 2 : 1 });
  }
  return hits.sort((a, b) => a.rank - b.rank || b.clues - a.clues);
}

/** Shows matching pages in `box` while someone types in `input`. Returns a function giving the current matches. */
export function searchBox(input, box, footer = () => "") {
  let hits = [], list = [];
  const draw = () => {
    const q = input.value.trim();
    hits = search(list, q);
    box.innerHTML = hits.slice(0, 6).map((h) => `<a class="item" href="${termHref(h.id)}"><b>${esc(h.title)}</b><small>${esc(h.about)}${h.via ? `. Covers ${esc(h.via)}` : ""}</small></a>`).join("") + (q ? footer(q, hits) : "");
    box.hidden = !box.innerHTML;
  };
  input.addEventListener("input", draw);
  findList().then((x) => { list = x; if (input.isConnected) draw(); });
  return () => search(list, input.value);
}

/** Key words that have a page of their own become links to it. */
const linked = (html, pages, self) => html.replace(/<span class="key">(.*?)<\/span>/g, (all, words) => {
  const page = pages[normAnswer(words.replace(/<[^>]+>|&[^;]+;/g, ""))];
  return page && page !== self ? `<a href="${termHref(page)}">${words}</a>` : all;
});

export async function termView(id) {
  open = null;
  const [t, { lessons }] = await Promise.all([getJSON(`data/crash/pages/${encodeURIComponent(id)}.json`), getJSON("data/crash/index.json")]);
  open = t;
  const n = t.clues.length;
  return `
    <div class="crumbs row between"><span><a href="${lessonHref(t.lesson[0])}">${esc(t.lesson[1])}</a></span><span>${fmtNum(n)} clue${n === 1 ? "" : "s"}</span></div>
    <article class="paper term">
      <header class="cover band ${BOOKS[t.area]?.color || "ox"}"><h1>${esc(t.title)}</h1><p>${inline(t.about)}</p></header>
      <div class="overview" id="term-body">${linked(overviewHTML(t.body), lessons[t.lesson[0]] || {}, id)}
        ${t.related.length ? `<h2>Read next</h2><div class="chips">${t.related.map(([to, name]) => `<a class="chip" href="${termHref(to)}">${esc(name)}</a>`).join("")}</div>` : ""}
        <h2>${n === 1 ? "The one clue it answered" : `All ${fmtNum(n)} clues it answered`}</h2>
        <div id="clues">${t.clues.slice(0, FIRST).map(clueHTML).join("")}</div>
        ${n > FIRST ? `<button class="btn wide" id="more-clues">Show all ${fmtNum(n)}</button>` : ""}
        <p class="more"><a href="${pathToHash([t.title])}">Make your own notes or a podcast on this</a></p>
      </div>
    </article>`;
}

export function termMount() {
  const more = $("#more-clues");
  more?.addEventListener("click", () => {
    $("#clues").innerHTML = open.clues.map(clueHTML).join("");
    more.hidden = true;
  });
}
