// The J-Archive clue archive, as per-season TSV files under data/archive/.
// "Download for search" stores them in Cache Storage so searching works offline.
import { getJSON } from "./util.js";

const CACHE = "tt-archive";
const BASE = "data/archive/";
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
export function manifest() {
  manifestP ??= getJSON(BASE + "manifest.json", { fresh: true }).catch(() => ({ files: [] }));
  return manifestP;
}

let gamesP = null;
export function gamesIndex() {
  gamesP ??= getJSON("data/games.json", { fresh: true }).catch(() => ({ seasons: {} }));
  return gamesP;
}

const fileUrl = (f) => `${BASE}${f.file}?v=${f.hash}`;

export async function downloadStatus() {
  const { files } = await manifest();
  if (!files.length || !("caches" in window)) return { files: files.length, have: 0, bytes: 0, total: 0 };
  const cache = await caches.open(CACHE);
  let have = 0, bytes = 0;
  for (const f of files) if (await cache.match(fileUrl(f))) { have++; bytes += f.bytes; }
  return { files: files.length, have, bytes, total: files.reduce((a, f) => a + f.bytes, 0) };
}

export async function download(onProgress) {
  const { files } = await manifest();
  const cache = await caches.open(CACHE);
  const wanted = new Set(files.map((f) => new URL(fileUrl(f), location.href).href));
  for (const req of await cache.keys()) if (!wanted.has(req.url)) await cache.delete(req); // outdated versions
  let done = 0;
  for (const f of files) {
    const url = fileUrl(f);
    if (!(await cache.match(url))) {
      const res = await fetch(url);
      if (!res.ok) throw new Error(`Download failed: ${f.file}`);
      await cache.put(url, res);
    }
    onProgress?.(++done, files.length);
  }
}

async function seasonText(f, { allowNetwork = true } = {}) {
  const url = fileUrl(f);
  if ("caches" in window) {
    const hit = await (await caches.open(CACHE)).match(url);
    if (hit) return hit.text();
  }
  if (!allowNetwork) return null;
  const res = await fetch(url);
  return res.ok ? res.text() : null;
}

// Search every downloaded season for clues mentioning all the query words (word-prefix match).
export async function search(query, { limit = 60 } = {}) {
  const words = (query.toLowerCase().match(/[a-z0-9']+/g) || []).filter((w) => w.length > 2 || /^\d+$/.test(query.trim()));
  if (!words.length) return { results: [], searched: 0, total: 0 };
  const res = words.map((w) => new RegExp(`\\b${w.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}`, "i"));
  const { files } = await manifest();
  const results = [];
  let searched = 0;
  for (const f of files) {
    const text = await seasonText(f, { allowNetwork: false });
    if (text == null) continue;
    searched++;
    const lower = text.toLowerCase();
    if (!words.every((w) => lower.includes(w))) continue; // quick skip for whole seasons
    for (const line of text.split("\n")) {
      const l = line.toLowerCase();
      if (!words.every((w) => l.includes(w))) continue;
      const row = parseLine(line);
      if (row && res.every((r) => r.test(`${row.clue} ${row.answer} ${row.category}`))) results.push(row);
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
