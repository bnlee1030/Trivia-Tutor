// GitHub is the app's backend:
//  - the "library" branch stores your notes and subtopics (one JSON file per topic)
//  - workflow_dispatch starts podcast jobs on GitHub Actions
//  - the Actions runs list shows job progress
import { getSettings } from "./settings.js";

const LIB_BRANCH = "library";
const API = "https://api.github.com";

async function gh(path, opts = {}) {
  const { repo, githubToken } = getSettings();
  if (!githubToken || !repo) throw new Error("Add your GitHub token in Settings first.");
  const res = await fetch(`${API}/repos/${repo}${path}`, {
    ...opts,
    headers: {
      Accept: "application/vnd.github+json",
      Authorization: `Bearer ${githubToken}`,
      "X-GitHub-Api-Version": "2022-11-28",
      ...(opts.body ? { "Content-Type": "application/json" } : {}),
    },
  });
  if (res.status === 404) return null;
  if (!res.ok) {
    let detail = "";
    try { detail = (await res.json()).message; } catch {}
    throw new Error(`GitHub ${res.status}: ${detail || res.statusText}`);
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
      await gh("/git/refs", { method: "POST", body: JSON.stringify({ ref: `refs/heads/${LIB_BRANCH}`, sha: base.object.sha }) });
    })().catch((e) => { branchReady = null; throw e; });
  }
  return branchReady;
}

// ---- library entries: { path: [...], notes, children: [...], updated }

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

export async function loadEntry(key) {
  const cached = local.get(key);
  if (!getSettings().githubToken) return cached;
  try {
    const file = await gh(`/contents/library/${key}.json?ref=${LIB_BRANCH}`);
    if (!file) return cached;
    const entry = { ...JSON.parse(b64decode(file.content)), _sha: file.sha };
    local.set(key, entry);
    return entry;
  } catch {
    return cached; // offline: fall back to what this phone last saw
  }
}

export async function saveEntry(key, entry) {
  const data = { ...entry, updated: new Date().toISOString() };
  delete data._sha;
  local.set(key, data);
  if (!getSettings().githubToken) return data;
  await ensureLibraryBranch();
  const existing = await gh(`/contents/library/${key}.json?ref=${LIB_BRANCH}`);
  const res = await gh(`/contents/library/${key}.json`, {
    method: "PUT",
    body: JSON.stringify({
      message: `Library: ${data.path.join(" > ")}`,
      content: b64encode(JSON.stringify(data, null, 1)),
      branch: LIB_BRANCH,
      ...(existing ? { sha: existing.sha } : {}),
    }),
  });
  return { ...data, _sha: res?.content?.sha };
}

// ---- podcast jobs

export async function startTopicPodcast({ topic, context = "", topicId = "", minutes = 15 }) {
  const ref = await defaultBranch();
  await gh("/actions/workflows/topic-episode.yml/dispatches", {
    method: "POST",
    body: JSON.stringify({ ref, inputs: { topic, context, topic_id: topicId, minutes: String(minutes) } }),
  });
}

export async function startJeopardyPodcast({ date = "", gameId = "", minutes = 30 }) {
  const ref = await defaultBranch();
  await gh("/actions/workflows/daily-jeopardy.yml/dispatches", {
    method: "POST",
    body: JSON.stringify({ ref, inputs: { date, game_id: String(gameId || ""), minutes: String(minutes) } }),
  });
}

export async function recentRuns() {
  const res = await gh("/actions/runs?per_page=20");
  return (res?.workflow_runs || []).filter((r) => /episode/i.test(r.path || ""));
}

export async function episodesFromRepo() {
  const file = await gh(`/contents/docs/episodes.json?ref=${await defaultBranch()}`);
  return file ? JSON.parse(b64decode(file.content)) : null;
}
