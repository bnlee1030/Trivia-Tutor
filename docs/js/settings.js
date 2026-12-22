// Settings live in this device's localStorage. Nothing here is sent anywhere except
// the API it belongs to (GitHub token -> api.github.com, Anthropic key -> api.anthropic.com).

const KEY = "tt-settings";

function guessRepo() {
  const m = location.hostname.match(/^([^.]+)\.github\.io$/);
  const repo = location.pathname.split("/").filter(Boolean)[0];
  return m && repo ? `${m[1]}/${repo}` : "";
}

const DEFAULTS = {
  repo: "",
  githubToken: "",
  anthropicKey: "",
  model: "claude-opus-5-5",
  podcastMinutes: 15,
};

export function getSettings() {
  let saved = {};
  try { saved = JSON.parse(localStorage.getItem(KEY) || "{}"); } catch {}
  const s = { ...DEFAULTS, ...saved };
  if (!s.repo) s.repo = guessRepo();
  return s;
}

export function saveSettings(patch) {
  const next = { ...getSettings(), ...patch };
  try { localStorage.setItem(KEY, JSON.stringify(next)); } catch {}
  return next;
}

export const hasGitHub = () => { const s = getSettings(); return Boolean(s.githubToken && s.repo); };
export const hasClaude = () => Boolean(getSettings().anthropicKey);
