import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
globalThis.localStorage ??= { getItem: () => null, setItem() {}, removeItem() {} };
const { search } = await import("../../docs/js/crash.js");
const list = JSON.parse(readFileSync(new URL("../../docs/data/crash/find.json", import.meta.url)));
const top = (q) => search(list, q)[0]?.title;

test("looking up a name finds its page", () => {
  for (const [q, title] of [["Mark Twain", "Mark Twain"], ["twain", "Mark Twain"], ["mark tw", "Mark Twain"], ["samuel clemens", "Mark Twain"],
    ["my antonia", "My Ántonia"], ["jd salinger", "J.D. Salinger"], ["scarlett ohara", "Scarlett O’Hara"], ["becky thatcher", "Tom Sawyer"], ["catch 22", "Catch-22"]]) assert.equal(top(q), title, q);
  assert.deepEqual(search(list, "cassowary"), []);
  assert.deepEqual(search(list, " "), []);
});
