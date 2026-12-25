// Keeps your progress the same on every device, through library/user/study.json on GitHub.
// Every save reads the copy on GitHub first and merges it in, and nothing is written if that read fails.
import { hasGitHub } from "./settings.js";
import * as gh from "./github.js";
import * as srs from "./srs.js";

const FILE = "user/study.json";
const WAIT = 20e3, RETRY = 60e3; // after your last answer, and after a failed try
const PARTS = ["cards", "tags", "topics", "lessons", "days"]; // what srs.merge covers; the rest belongs to this device

let timer = null, running = null, dirty = false, merging = false, started = false;
export const status = { at: 0, error: "" };

function same(a, b) {
  if (a === b) return true;
  if (!a || !b || typeof a !== "object" || typeof b !== "object") return false;
  const ka = Object.keys(a), kb = Object.keys(b);
  return ka.length === kb.length && ka.every((k) => same(a[k], b[k]));
}

function later(ms) {
  clearTimeout(timer);
  timer = setTimeout(syncNow, ms);
}

async function run() {
  dirty = false;
  try {
    await gh.updateLibraryJSON(FILE, (remote) => {
      merging = true;
      try { if (remote) srs.merge(remote); } finally { merging = false; }
      const mine = srs.snapshot();
      return remote && PARTS.every((p) => same(mine[p], remote[p] || {})) ? undefined : mine;
    }, "Study progress");
    status.at = Date.now();
    status.error = "";
  } catch (e) {
    dirty = true;
    status.error = e.message;
  }
  running = null;
  if (dirty) later(status.error ? RETRY : WAIT);
}

/** Merge with GitHub now. Calls made while one is under way share it. */
export function syncNow() {
  if (!hasGitHub()) return Promise.resolve();
  clearTimeout(timer);
  return (running ??= run());
}

/** Safe to call again, for instance once a token has been added in Settings. */
export function startSync() {
  if (!hasGitHub()) return Promise.resolve();
  if (!started) {
    started = true;
    srs.onChange(() => {
      if (merging) return;
      dirty = true;
      if (!running) later(WAIT);
    });
    // Leaving the app saves what's waiting; coming back picks up what other devices did.
    globalThis.document?.addEventListener("visibilitychange", () => {
      if (document.hidden ? dirty : Date.now() - status.at > RETRY) syncNow();
    });
  }
  return syncNow();
}
