// The J-Archive clue archive, as per-season TSV files under data/archive/.
// "Download for search" stores them in Cache Storage so searching works offline.
import { getJSON } from "./util.js";

const CACHE = "tt-archive";
const BASE = "data/archive/";
const MANIFEST = BASE + "manifest.json";
const openCache = async () => (globalThis.caches ? caches.open(CACHE).catch(() => null) : null);
const COLS = ["gameId", "date", "round", "category", "value", "dd", "clue", "answer"];

export const parseLine = (line) => {
  const p = line.split("\t");
  if (p.length !== 8) return null;
  const o = Object.fromEntries(COLS.map((k, i) => [k, p[i]]));
  o.gameId = +o.gameId;
  o.dd = o.dd === "1";
  return o;
};

let manifestP = null;
/** The list of season files. A copy is kept with the downloaded seasons, so they can be read offline. */
export function manifest() {
  return (manifestP ??= getJSON(MANIFEST, { fresh: true }).then(async (m) => {
    await (await openCache())?.put(MANIFEST, new Response(JSON.stringify(m))).catch(() => {});
    return m;
  }).catch(async () => {
    manifestP = null; // try the network again next time
    const saved = await (await openCache())?.match(MANIFEST);
    return saved ? saved.json() : { files: [] };
  }));
}

let gamesP = null;
export function gamesIndex() {
  gamesP ??= getJSON("data/games.json", { fresh: true }).catch(() => { gamesP = null; return { seasons: {} }; });
  return gamesP;
}

let downloads = 0;
export const version = () => downloads; // goes up when the downloaded seasons change

const fileUrl = (f) => `${BASE}${f.file}?v=${f.hash}`;

/** This phone's copy of a season: the current one, or else the one from before the last update. */
async function savedSeason(cache, f) {
  const hit = await cache.match(fileUrl(f));
  if (hit) return { res: hit, current: true };
  const old = await cache.match(BASE + f.file, { ignoreSearch: true });
  return old ? { res: old, current: false } : null;
}

/** have: seasons that can be searched. outdated: how many of those have newer clues to download. */
export async function downloadStatus() {
  const { files } = await manifest();
  const cache = files.length ? await openCache() : null;
  let have = 0, outdated = 0, bytes = 0;
  if (cache) for (const f of files) {
    const s = await savedSeason(cache, f);
    if (s) { have++; bytes += f.bytes; outdated += !s.current; }
  }
  return { files: files.length, have, outdated, bytes, total: files.reduce((a, f) => a + f.bytes, 0) };
}

export async function download(onProgress) {
  manifestP = null; // look for new games, even if the app has been open for days
  const { files } = await manifest();
  const cache = await caches.open(CACHE);
  let done = 0;
  for (const f of files) {
    const url = fileUrl(f);
    if (!(await cache.match(url))) {
      const res = await fetch(url);
      if (!res.ok) throw new Error(`Download failed: ${f.file}`);
      await cache.put(url, res);
      downloads++;
    }
    onProgress?.(++done, files.length);
  }
  // Older versions go last, so there's always one to search.
  const wanted = new Set([MANIFEST, ...files.map(fileUrl)].map((u) => new URL(u, location.href).href));
  if (files.length) for (const req of await cache.keys()) if (!wanted.has(req.url)) await cache.delete(req);
}

async function seasonText(f, { allowNetwork = true } = {}) {
  const cache = await openCache();
  const saved = cache && (await savedSeason(cache, f));
  if (allowNetwork && !saved?.current) {
    const res = await fetch(fileUrl(f)).catch(() => null);
    if (res?.ok) return res.text();
  }
  return saved ? saved.res.text() : null;
}

const SMALL = new Set("a an as at by in is it of on or to".split(" "));
const plain = (t) => { const l = t.toLowerCase(); return /[^\x00-\x7f]/.test(l) ? l.normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/[‘’]/g, "'") : l; };

/** The words to look for. Little ones like "of" don't count, unless that's all there is. */
export function searchWords(query) {
  const all = plain(query).match(/[a-z0-9']+/g) || [];
  const main = all.filter((w) => w.length > 2 || (w.length === 2 && !SMALL.has(w)));
  return main.length ? main : all;
}

// Search every downloaded season for clues mentioning all the query words, ignoring accents.
// Words match from their start ("dog" finds "dogs"), but one or two letters have to be the whole word.
export async function search(query, { limit = 60 } = {}) {
  const words = searchWords(query);
  const { files } = await manifest();
  const results = [];
  let searched = 0;
  if (!words.length) return { results, count: 0, searched, total: files.length };
  const res = words.map((w) => new RegExp(`\\b${w}${w.length < 3 ? "\\b" : ""}`));
  for (const f of files) {
    const text = await seasonText(f, { allowNetwork: false });
    if (text == null) continue;
    searched++;
    for (const line of text.split("\n")) {
      const l = plain(line);
      if (!words.every((w) => l.includes(w))) continue;
      const row = parseLine(line);
      if (!row) continue;
      const said = plain(`${row.clue} ${row.answer} ${row.category}`);
      if (res.every((r) => r.test(said))) results.push(row);
    }
  }
  results.sort((a, b) => (a.date < b.date ? 1 : -1));
  return { results: results.slice(0, limit), count: results.length, searched, total: files.length };
}

/** Call fn(row) for every clue in the downloaded seasons. */
export async function scan(fn) {
  const { files } = await manifest();
  for (const f of files) {
    const text = await seasonText(f, { allowNetwork: false });
    if (text == null) continue;
    for (const line of text.split("\n")) {
      const row = parseLine(line);
      if (row) fn(row);
    }
  }
}

export async function gameClues(gameId) {
  const idx = await gamesIndex();
  let season = null, meta = null;
  for (const [s, games] of Object.entries(idx.seasons)) {
    const g = games.find((g) => g[0] === +gameId);
    if (g) { season = s; meta = { id: g[0], date: g[1], show: g[2], season: s }; break; }
  }
  if (!season) return null;
  const { files } = await manifest();
  const f = files.find((f) => f.file === `s${String(season).padStart(2, "0")}.tsv`);
  const text = f && (await seasonText(f));
  if (!text) return { meta, clues: [] };
  const prefix = `${gameId}\t`;
  const clues = text.split("\n").filter((l) => l.startsWith(prefix)).map(parseLine).filter(Boolean);
  return { meta, clues };
}
