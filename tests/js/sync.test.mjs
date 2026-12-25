// Progress and notes against a stand-in for GitHub. Run with: node --test tests/js/*.mjs
import test, { beforeEach } from "node:test";
import assert from "node:assert/strict";
import { readFileSync, readdirSync } from "node:fs";

globalThis.localStorage = { _d: {}, getItem(k) { return this._d[k] ?? null; }, setItem(k, v) { this._d[k] = String(v); }, removeItem(k) { delete this._d[k]; } };
localStorage.setItem("tt-settings", JSON.stringify({ repo: "o/r", githubToken: "t" }));

const hub = { files: {}, n: 0, down: false, puts: 0, beforePut: null };
const put = (path, obj) => { hub.files[path] = { text: JSON.stringify(obj), sha: `s${++hub.n}` }; };
const get = (path) => hub.files[path] && JSON.parse(hub.files[path].text);
const reply = (status, body) => ({ status, ok: status < 300, statusText: "", json: async () => body });
globalThis.fetch = async (url, opts = {}) => {
  assert.equal(opts.cache, "no-store");
  if (hub.down) throw new TypeError("Failed to fetch");
  const path = new URL(url).pathname.replace("/repos/o/r", "");
  if (path.startsWith("/git/ref/")) return reply(200, { object: { sha: "x" } });
  if (path.startsWith("/git/blobs/")) {
    const f = Object.values(hub.files).find((x) => x.sha === path.slice(11));
    return reply(200, { content: Buffer.from(f.text).toString("base64") });
  }
  const name = path.replace("/contents/library/", "");
  if (opts.method === "PUT") {
    hub.puts++;
    const race = hub.beforePut; hub.beforePut = null; race?.();
    const body = JSON.parse(opts.body);
    if (hub.files[name]?.sha !== body.sha) return reply(409, { message: "does not match" });
    put(name, JSON.parse(Buffer.from(body.content, "base64").toString()));
    return reply(200, {});
  }
  const f = hub.files[name];
  if (!f) return reply(404, {});
  const big = f.text.length > 1e6;
  return reply(200, { sha: f.sha, size: f.text.length, encoding: big ? "none" : "base64", content: big ? "" : Buffer.from(f.text).toString("base64") });
};

const srs = await import("../../docs/js/srs.js");
const gh = await import("../../docs/js/github.js");
const sync = await import("../../docs/js/sync.js");
const STUDY = "user/study.json";
const state = (last, pad = "") => ({ ivl: 5, ease: 2.5, reps: 3, lapses: 0, step: -1, due: 1, last, card: { deck: "d", front: "f" + pad, back: "b", meta: {} } });
const remote = (cards) => ({ cards, tags: {}, topics: {}, lessons: {}, days: {} });

beforeEach(() => { Object.assign(hub, { files: {}, down: false, puts: 0, beforePut: null }); srs.getStore().cards = {}; });

test("a new phone adds to a big progress file instead of replacing it", async () => {
  put(STUDY, remote(Object.fromEntries([...Array(2500)].map((_, i) => [`c${i}`, state(1, "x".repeat(400))]))));
  assert.ok(hub.files[STUDY].text.length > 1e6);
  srs.getStore().cards.mine = state(2);
  await sync.syncNow();
  assert.equal(sync.status.error, "");
  assert.equal(Object.keys(get(STUDY).cards).length, 2501);
  assert.equal(Object.keys(srs.getStore().cards).length, 2501);
});

test("nothing is written when GitHub can't be read, and the next try catches up", async (t) => {
  t.mock.timers.enable({ apis: ["setTimeout"] });
  put(STUDY, remote({ old: state(1) }));
  srs.getStore().cards.mine = state(2);
  hub.down = true;
  await sync.syncNow();
  assert.match(sync.status.error, /fetch/);
  assert.equal(hub.puts, 0);
  hub.down = false;
  await sync.syncNow();
  assert.deepEqual(Object.keys(get(STUDY).cards).sort(), ["mine", "old"]);
});

test("a save from another device in between is kept", async () => {
  put(STUDY, remote({ a: state(1) }));
  srs.getStore().cards.mine = state(2);
  hub.beforePut = () => put(STUDY, remote({ a: state(1), b: state(1) }));
  await sync.syncNow();
  assert.deepEqual(Object.keys(get(STUDY).cards).sort(), ["a", "b", "mine"]);
  const puts = hub.puts;
  await sync.syncNow();
  assert.equal(hub.puts, puts, "nothing new, so nothing to save");
});

test("notes that couldn't be saved survive reopening the page, and reach GitHub", async () => {
  put("k.json", { path: ["K"], notes: "old", children: ["from laptop"], updated: "2020-01-01" });
  hub.down = true;
  await assert.rejects(gh.saveEntry("k", { path: ["K"], notes: "new", notesAt: new Date().toISOString(), children: ["from phone"] }));
  hub.down = false;
  const e = await gh.loadEntry("k");
  assert.equal(e.notes, "new");
  assert.deepEqual([...e.children].sort(), ["from laptop", "from phone"]);
  for (let i = 0; i < 50 && get("k.json").notes !== "new"; i++) await new Promise((r) => setTimeout(r, 10));
  assert.equal(get("k.json").notes, "new");
  assert.equal(get("k.json").children.length, 2);
});

test("adding a subtopic to an old copy doesn't bring old notes back", () => {
  const phone = { notes: "old", notesAt: "2024-01-01", children: ["x"], updated: "2026-01-01" };
  const laptop = { notes: "new", notesAt: "2025-01-01", children: [], updated: "2025-01-01" };
  for (const m of [gh.mergeEntry(phone, laptop), gh.mergeEntry(laptop, phone)]) { assert.equal(m.notes, "new"); assert.deepEqual(m.children, ["x"]); }
});

test("a full device says so", () => {
  let told = 0;
  srs.onStorageFull(() => told++);
  const { setItem } = localStorage;
  localStorage.setItem = () => { throw new Error("QuotaExceededError"); };
  try { srs.setSetting("newPerDay", 20); } finally { localStorage.setItem = setItem; }
  assert.equal(told, 1);
});

test("every script is saved for offline use", () => {
  const sw = readFileSync(new URL("../../docs/sw.js", import.meta.url), "utf8");
  for (const f of readdirSync(new URL("../../docs/js/", import.meta.url))) assert.ok(sw.includes(`"js/${f}"`), f);
});
