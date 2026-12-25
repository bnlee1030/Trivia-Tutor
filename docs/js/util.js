// Small helpers shared by every view.

export const esc = (s) =>
  String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);

export const $ = (sel, root = document) => root.querySelector(sel);
export const $$ = (sel, root = document) => [...root.querySelectorAll(sel)];

export function slug(text, n = 80) {
  return String(text).toLowerCase().replace(/&/g, "and").replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "").slice(0, n) || "topic";
}

// A topic path like ["Science & Nature", "Birds", "Cassowary"] <-> "#/t/Science%20%26%20Nature/Birds/Cassowary"
export const pathToHash = (path) => "#/t/" + path.map(encodeURIComponent).join("/");
export const pathKey = (path) => path.map((p) => slug(p, 40)).join("--").slice(0, 180);

/** Whether a key press belongs to a text box or an open sheet, not to the quiz behind it. */
export const typing = (e) => e.metaKey || e.ctrlKey || e.altKey || Boolean(document.querySelector(".sheet")) || Boolean(e.target?.closest?.("input, textarea, select"));

export function toast(msg, ms = 3500) {
  let t = $("#toast");
  t.textContent = msg;
  t.classList.add("show");
  clearTimeout(t._timer);
  t._timer = setTimeout(() => t.classList.remove("show"), ms);
}

export function fmtDate(iso) {
  if (!iso) return "";
  const d = new Date(iso.length === 10 ? iso + "T12:00:00" : iso);
  return d.toLocaleDateString(undefined, { year: "numeric", month: "short", day: "numeric" });
}

export const fmtNum = (n) => Number(n || 0).toLocaleString();

// Minimal Markdown for Claude's notes: headings, bold/italic, bullet and numbered lists, paragraphs.
export function md(src) {
  const inline = (s) =>
    esc(s)
      .replace(/\\\*/g, "&#42;")
      .replace(/\*\*\*(.+?)\*\*\*/g, "<strong><em>$1</em></strong>")
      .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
      .replace(/(^|[^*])\*(?!\s)(.+?)\*(?!\*)/g, "$1<em>$2</em>");
  const out = [];
  let list = null;
  const close = () => { if (list) { out.push(`</${list}>`); list = null; } };
  for (const raw of String(src || "").split("\n")) {
    const line = raw.trimEnd();
    let m;
    if (!line.trim()) { close(); continue; }
    if ((m = line.match(/^(#{1,4})\s+(.*)$/))) {
      close();
      const lvl = Math.min(4, m[1].length + 1);
      out.push(`<h${lvl}>${inline(m[2])}</h${lvl}>`);
    } else if ((m = line.match(/^\s*[-*•]\s+(.*)$/))) {
      if (list !== "ul") { close(); out.push("<ul>"); list = "ul"; }
      out.push(`<li>${inline(m[1])}</li>`);
    } else if ((m = line.match(/^\s*\d+[.)]\s+(.*)$/))) {
      if (list !== "ol") { close(); out.push("<ol>"); list = "ol"; }
      out.push(`<li>${inline(m[1])}</li>`);
    } else {
      close();
      out.push(`<p>${inline(line)}</p>`);
    }
  }
  close();
  return out.join("");
}

export async function getJSON(url, { fresh = false } = {}) {
  const res = await fetch(url + (fresh ? (url.includes("?") ? "&" : "?") + "t=" + Date.now() : ""), {
    cache: fresh ? "no-store" : "default",
  });
  if (!res.ok) throw new Error(`${res.status} loading ${url}`);
  return res.json();
}
