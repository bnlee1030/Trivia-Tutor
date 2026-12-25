// GitHub is the app's backend:
//  - the "library" branch stores your notes and subtopics (one JSON file per topic)
import { getSettings } from "./settings.js";

const LIB_BRANCH = "library";
const API = "https://api.github.com";

async function gh(path, opts = {}) {
  const { repo, githubToken } = getSettings();
  if (!githubToken || !repo) throw new Error("Add your GitHub token in Settings first.");
  const res = await fetch(`${API}/repos/${repo}${path}`, {
    cache: "no-store", // GitHub lets browsers reuse a reply for a minute, which would hide our own last save
    ...opts,
    headers: {
      Accept: "application/vnd.github+json",
      Authorization: `Bearer ${githubToken}`,
      "X-GitHub-Api-Version": "2022-11-28",
      ...(opts.body ? { "Content-Type": "application/json" } : {}),
    },
  });
  if (res.status === 404 && !opts.method) return null; // nothing there yet; for a write it means no access
  if (!res.ok) {
    let detail = "";
    try { detail = (await res.json()).message; } catch {}
    throw Object.assign(new Error(`GitHub ${res.status}: ${detail || res.statusText}`), { status: res.status });
  }
  return res.status === 204 ? {} : res.json();
}

function b64encode(str) {
  const bytes = new TextEncoder().encode(str);
  let bin = "";
  for (let i = 0; i < bytes.length; i += 0x8000) bin += String.fromCharCode(...bytes.subarray(i, i + 0x8000));
  return btoa(bin);
}
const b64decode = (b64) => new TextDecoder().decode(Uint8Array.from(atob(b64.replace(/\n/g, "")), (c) => c.charCodeAt(0)));

export async function checkAccess() {
  const repo = await gh("");
  if (!repo) throw new Error("Repository not found, or the token can't see it.");
  return repo;
}

async function defaultBranch() {
  return (await gh(""))?.default_branch || "main";
}

let branchReady = null;
async function ensureLibraryBranch() {
  if (!branchReady) {
    branchReady = (async () => {
      if (await gh(`/git/ref/heads/${LIB_BRANCH}`)) return;
      const base = await gh(`/git/ref/heads/${await defaultBranch()}`);
      if (!base) throw new Error("Repository not found, or the token can't see it.");
      await gh("/git/refs", { method: "POST", body: JSON.stringify({ ref: `refs/heads/${LIB_BRANCH}`, sha: base.object.sha }) })
        .catch((e) => { if (e.status !== 422) throw e; }); // another device just made it
    })().catch((e) => { branchReady = null; throw e; });
  }
  return branchReady;
}

// ---- files on the library branch

/** {data, sha} of a JSON file, or null if there isn't one. */
async function readFile(path) {
  const file = await gh(`/contents/library/${path}?ref=${LIB_BRANCH}`);
  if (!file) return null;
  // Over 1 MB, GitHub leaves the content out and it has to be fetched as a blob.
  const content = file.content || file.size === 0 ? file.content : (await gh(`/git/blobs/${file.sha}`))?.content;
  if (!content) throw new Error(`Couldn't read ${path} from GitHub.`);
  return { data: JSON.parse(b64decode(content)), sha: file.sha };
}

/**
 * Change a JSON file: change(what's there now, or null) returns the new contents, or undefined to leave it alone.
 * If someone else saves in between, it starts again from their version. If the read fails, nothing is written.
 */
export async function updateLibraryJSON(path, change, message, indent = 0) {
  if (!getSettings().githubToken) return null;
  await ensureLibraryBranch();
  for (let attempt = 1; ; attempt++) {
    const file = await readFile(path);
    const next = change(file ? file.data : null);
    if (next === undefined) return file?.data;
    try {
      await gh(`/contents/library/${path}`, {
        method: "PUT",
        body: JSON.stringify({
          message: message || `Library: ${path}`,
          content: b64encode(JSON.stringify(next, null, indent)),
          branch: LIB_BRANCH,
          ...(file ? { sha: file.sha } : {}),
        }),
      });
      return next;
    } catch (e) {
      if (attempt === 4 || ![409, 422].includes(e.status)) throw e;
      await new Promise((r) => setTimeout(r, 250 * attempt));
    }
  }
}

// ---- library entries: { path: [...], notes, notesAt, children: [...], updated }

const local = {
  get(key) { try { return JSON.parse(localStorage.getItem("tt-lib:" + key) || "null"); } catch { return null; } },
  set(key, v) {
    try {
      localStorage.setItem("tt-lib:" + key, JSON.stringify(v));
      const recent = JSON.parse(localStorage.getItem("tt-recent") || "[]").filter((r) => r.key !== key);
      recent.unshift({ key, path: v.path, updated: v.updated });
      localStorage.setItem("tt-recent", JSON.stringify(recent.slice(0, 30)));
    } catch {}
  },
};

export const recentEntries = () => { try { return JSON.parse(localStorage.getItem("tt-recent") || "[]"); } catch { return []; } };
export const cachedEntry = (key) => local.get(key);

const notesAt = (e) => (e.notes ? e.notesAt || e.updated || "" : "");

/** Two copies of an entry: the newer notes, and every subtopic from both. */
export function mergeEntry(a, b) {
  if (!a || !b) return a || b;
  const from = notesAt(b) > notesAt(a) ? b : a;
  return {
    ...b, ...a, notes: from.notes || "", notesAt: notesAt(from),
    children: [...new Set([...(a.children || []), ...(b.children || [])])],
    updated: (a.updated || "") > (b.updated || "") ? a.updated : b.updated,
  };
}
const sameEntry = (a, b) => a.notes === b.notes && (a.children || []).length === (b.children || []).length;

export async function loadEntry(key) {
  if (!getSettings().githubToken) return local.get(key);
  try {
    const remote = (await readFile(`${key}.json`))?.data;
    const cached = local.get(key); // read after the wait, in case something was saved meanwhile
    const entry = mergeEntry(cached, remote);
    if (!entry) return null;
    if (remote) local.set(key, entry);
    // This phone has something GitHub doesn't, such as notes written offline.
    if (cached && (!remote || !sameEntry(entry, remote))) pushEntry(key, entry).catch(() => {});
    return entry;
  } catch {
    return local.get(key); // offline: fall back to what this phone last saw
  }
}

async function pushEntry(key, entry) {
  const saved = await updateLibraryJSON(`${key}.json`, (remote) => mergeEntry(entry, remote), `Library: ${entry.path.join(" > ")}`, 1);
  const now = mergeEntry(local.get(key), saved);
  local.set(key, now);
  return now;
}

/** Saved on this phone first, so nothing is lost if GitHub can't be reached. */
export async function saveEntry(key, entry) {
  const data = { ...entry, notesAt: notesAt(entry), updated: new Date().toISOString() };
  local.set(key, data);
  return getSettings().githubToken ? pushEntry(key, data) : data;
}

// ---- generic JSON files on the library branch (generated decks)

export async function readLibraryJSON(path) {
  if (!getSettings().githubToken) return null;
  return (await readFile(path))?.data ?? null;
}

export const writeLibraryJSON = (path, obj, message) => updateLibraryJSON(path, () => obj, message);

export async function deleteLibraryFile(path) {
  if (!getSettings().githubToken) return;
  const existing = await gh(`/contents/library/${path}?ref=${LIB_BRANCH}`);
  if (!existing) return;
  await gh(`/contents/library/${path}`, {
    method: "DELETE",
    body: JSON.stringify({ message: `Library: remove ${path}`, sha: existing.sha, branch: LIB_BRANCH }),
  });
}

export async function listLibraryDir(dir) {
  if (!getSettings().githubToken) return [];
  const items = await gh(`/contents/library/${dir}?ref=${LIB_BRANCH}`);
  return Array.isArray(items) ? items.filter((i) => i.type === "file").map((i) => i.name) : [];
}
