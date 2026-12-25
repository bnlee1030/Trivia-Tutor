// Searching the downloaded archive. Run with: node --test tests/js/*.mjs
import test from "node:test";
import assert from "node:assert/strict";

globalThis.location = { href: "http://x/", origin: "http://x" };
const store = new Map(), abs = (u) => new URL(u.url || u, location.href).href;
const cache = {
  async match(u, { ignoreSearch } = {}) {
    const k = abs(u), hit = ignoreSearch ? [...store.keys()].find((x) => x.split("?")[0] === k.split("?")[0]) : k;
    return store.get(hit)?.clone();
  },
  async put(u, res) { store.set(abs(u), res); },
  async keys() { return [...store.keys()].map((url) => ({ url })); },
  async delete(u) { return store.delete(abs(u)); },
};
globalThis.caches = { open: async () => cache };

const row = (clue, answer, date = "2024-01-01") => ["1", date, "J", "MIX", "200", "", clue, answer].join("\t");
let online = true, hash = "h1";
const seasons = { h1: [row("A moon of Jupiter", "Io"), row("It's a trio", "Radio"), row("Bono's band", "U2"), row("Brazil’s No. 10", "Pelé"), row("Pelican state", "Louisiana")].join("\n") };
seasons.h2 = seasons.h1 + "\n" + row("Io is one of its moons", "Jupiter", "2024-02-02");
globalThis.fetch = async (url) => {
  if (!online) throw new TypeError("Failed to fetch");
  return String(url).includes("manifest.json") ? new Response(JSON.stringify({ files: [{ file: "s1.tsv", hash, bytes: 1 }] })) : new Response(seasons[hash]);
};
const archive = await import("../../docs/js/archive.js");
const answers = async (q) => (await archive.search(q)).results.map((r) => r.answer);

test("short names and accents are searched", async () => {
  await archive.download();
  assert.deepEqual(await answers("Io"), ["Io"]);
  assert.deepEqual(await answers("U2"), ["U2"]);
  assert.deepEqual(await answers("Pelé"), ["Pelé"]);
  assert.deepEqual(await answers("pele"), ["Pelé"]);
  assert.deepEqual(await answers("Brazil's"), ["Pelé"]);
  assert.deepEqual(archive.searchWords("The Lord of the Rings"), ["the", "lord", "the", "rings"]);
  assert.deepEqual(archive.searchWords("It"), ["it"]);
});

test("a season stays searchable offline and while an update waits", async () => {
  hash = "h2";
  const fresh = await import("../../docs/js/archive.js?2"); // the app, opened again
  let st = await fresh.downloadStatus();
  assert.deepEqual([st.have, st.outdated], [1, 1]);
  assert.equal((await fresh.search("Io")).count, 1);
  await fresh.download();
  st = await fresh.downloadStatus();
  assert.deepEqual([st.have, st.outdated], [1, 0]);
  assert.equal(store.size, 2, "the old version is gone");
  online = false;
  const offline = await import("../../docs/js/archive.js?3");
  assert.equal((await offline.downloadStatus()).files, 1);
  assert.equal((await offline.search("Io")).count, 2);
});
