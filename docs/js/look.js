// The look of "the study": line icons, book spines, the candle and the pressed leaf. No data and no state here.
import { esc } from "./util.js";

const ICONS = {
  "today": "<path d=\"M9 21h6M10 21V11h4v10M12 11V9M12 9c-2-2-1.500-4 0-6 1.500 2 2 4 0 6z\"/>",
  "learn": "<path d=\"M4 20V5h4v15zM8 20V3h4v17zM12.500 6.500l3.800-1 3.700 14-3.800 1zM4 8h4M8 7h4M8 16h4M4 17h4\"/>",
  "pop": "<path d=\"M12 7v11M12 10C10 5 6 4 3 5c0 4 2 7 9 7M12 10c2-5 6-6 9-5 0 4-2 7-9 7M12 12c-4 0-6 2-6 6 3 1 5-1 6-4M12 12c4 0 6 2 6 6-3 1-5-1-6-4M12 7l-2-3M12 7l2-3\"/>",
  "practice": "<path d=\"M4 9h13v11H4zM7 9V6h13v11h-3M7 13h7M7 16h5\"/>",
  "jeopardy": "<path d=\"M4 9l8-5 8 5zM6 9v8M10 9v8M14 9v8M18 9v8M4 20h16M5 17h14\"/>",
  "listen": "<path d=\"M4 16v-3a8 8 0 0 1 16 0v3\"/><rect x=\"3\" y=\"14\" width=\"4.500\" height=\"6.500\" rx=\"1.500\"/><rect x=\"16.500\" y=\"14\" width=\"4.500\" height=\"6.500\" rx=\"1.500\"/>",
};
const line = (paths, size, width) => `<svg aria-hidden="true" width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="${width}" stroke-linecap="round" stroke-linejoin="round">${paths}</svg>`;
export const icon = (name, size = 24, width = 1.3) => line(ICONS[name] || "", size, width);

// Colors are class names: ox (oxblood), sg (sage), tp (taupe), si (sienna), bk (black), vl (vellum).
export const BOOKS = {
  "Words & Language": { art: "words", color: "ox", w: 50, h: 181, size: 16.5 },
  "History": { art: "history", color: "bk", w: 45, h: 167, size: 17 },
  "Science & Nature": { art: "science", color: "sg", w: 50, h: 184, size: 17 },
  "Geography": { art: "geography", color: "vl", w: 47, h: 174, size: 15.5, ink: true },
  "Literature": { art: "literature", color: "si", w: 48, h: 177, size: 16 },
  "People & Culture": { art: "people", color: "tp", w: 57, h: 175, size: 17 },
  "Film": { art: "film", color: "bk", w: 51, h: 163, size: 17 },
  "Music": { art: "music", color: "ox", w: 52, h: 183, size: 17 },
  "Fine Arts": { art: "arts", color: "sg", w: 53, h: 168, size: 17 },
  "Food & Drink": { art: "food", color: "si", w: 55, h: 172, size: 17 },
  "Government & Law": { art: "gov", color: "bk", w: 56, h: 184, size: 15.5 },
  "Technology & Math": { art: "tech", color: "vl", w: 54, h: 175, size: 14.5 },
  "Sports & Games": { art: "sports", color: "sg", w: 53, h: 182, size: 17 },
  "Religion & Mythology": { art: "religion", color: "ox", w: 56, h: 182, size: 15.5 },
  "Television": { art: "tv", color: "tp", w: 50, h: 171, size: 15 },
  "Business & Economics": { art: "business", color: "si", w: 57, h: 184, size: 16 },
};
export const areaColor = (area) => BOOKS[area]?.color || "ox";

export const SHOWS = [
  {"id": "cheers", "shelf": "Comedies", "n": 71, "w": 306, "h": 46, "size": 20, "dx": -12, "color": "sg", "pale": false, "icon": "<path d=\"M6 7h10v13H6zM16 10h4v7h-4M6 7c0-4 10-4 10 0M9 11v6M13 11v6\"/>"},
  {"id": "mash", "shelf": "Comedies", "n": 67, "w": 318, "h": 46, "size": 20, "dx": 8, "color": "tp", "pale": false, "icon": "<path d=\"M9 4h6v5h5v6h-5v5H9v-5H4V9h5z\"/>"},
  {"id": "frasier", "shelf": "Comedies", "n": 63, "w": 314, "h": 48, "size": 20, "dx": -6, "color": "bk", "pale": false, "icon": "<rect x=\"8.500\" y=\"3\" width=\"7\" height=\"11\" rx=\"3.500\"/><path d=\"M5.500 11a6.500 6.500 0 0 0 13 0M12 17.500V21M8.500 21h7M8.500 7h3M8.500 10h3\"/>"},
  {"id": "simpsons", "shelf": "Comedies", "n": 62, "w": 344, "h": 54, "size": 21, "dx": 0, "color": "vl", "pale": true, "icon": "<circle cx=\"12\" cy=\"12\" r=\"8.500\"/><circle cx=\"12\" cy=\"12\" r=\"3\"/><path d=\"M8 7l1 1M15 6.500l-.5 1.300M17.500 11h-1.300M7 14l-1 .8M10.500 18l.4-1.300M16 15.500l-1-.6\"/>"},
  {"id": "seinfeld", "shelf": "Comedies", "n": 59, "w": 326, "h": 48, "size": 20, "dx": 8, "color": "tp", "pale": false, "icon": "<path d=\"M3 12h18a9 8 0 0 1-6 7.500H9A9 8 0 0 1 3 12zM8 21h8M9 4c-1.500 1.500 1.500 2.500 0 4.500M14 4c-1.500 1.500 1.500 2.500 0 4.500\"/>"},
  {"id": "friends", "shelf": "Comedies", "n": 56, "w": 338, "h": 52, "size": 21, "dx": -3, "color": "si", "pale": false, "icon": "<path d=\"M4 9h12v5a5 5 0 0 1-5 5H9a5 5 0 0 1-5-5zM16 10.500h2a2 2 0 0 1 0 5h-2.300M8 3c-1.500 1.500 1.500 2 0 3.500M12 3c-1.500 1.500 1.500 2 0 3.500\"/>"},
  {"id": "bigbang", "shelf": "Comedies", "n": 34, "w": 344, "h": 48, "size": 18, "dx": 6, "color": "ox", "pale": false, "icon": "<circle cx=\"12\" cy=\"12\" r=\"1.500\"/><ellipse cx=\"12\" cy=\"12\" rx=\"9.500\" ry=\"3.800\"/><ellipse cx=\"12\" cy=\"12\" rx=\"9.500\" ry=\"3.800\" transform=\"rotate(60 12 12)\"/><ellipse cx=\"12\" cy=\"12\" rx=\"9.500\" ry=\"3.800\" transform=\"rotate(120 12 12)\"/>"},
  {"id": "office", "shelf": "Comedies", "n": 32, "w": 330, "h": 48, "size": 20, "dx": -8, "color": "sg", "pale": false, "icon": "<path d=\"M3 19h18v-2.500H3zM4 16.500l1.500-4.500L18 7.500a2 2 0 0 1 2.500 2.500L20 12 8 14.500M5.500 12l1 2.500\"/>"},
  {"id": "lucy", "shelf": "Comedies", "n": 30, "w": 312, "h": 48, "size": 20, "dx": 4, "color": "vl", "pale": true, "icon": "<path d=\"M12 20C5 15 3 11.500 3 8.500a4.500 4.500 0 0 1 9-1 4.500 4.500 0 0 1 9 1c0 3-2 6.500-9 11.500z\"/>"},
  {"id": "himym", "shelf": "Comedies", "n": 29, "w": 346, "h": 52, "size": 17.5, "dx": 0, "color": "ox", "pale": false, "icon": "<path d=\"M9 3h6l-1.500 4h-3zM10.500 7L8 17l4 4 4-4-2.500-10M9 13l5-4\"/>"},
  {"id": "sopranos", "shelf": "Dramas", "n": 52, "w": 326, "h": 48, "size": 20, "dx": -6, "color": "ox", "pale": false, "icon": "<path d=\"M2 16c3 3 17 3 20 0-1.500-1-3-1.500-4.500-1.500L16 7c-1.500-2-2.500-.5-4-.5S9.500 5 8 7l-1.500 7.500C5 14.500 3.500 15 2 16zM7 12.500c3 1.300 7 1.300 10 0\"/>"},
  {"id": "westwing", "shelf": "Dramas", "n": 42, "w": 340, "h": 50, "size": 20, "dx": 4, "color": "vl", "pale": true, "icon": "<path d=\"M3 21h18M5 21v-6h14v6M8 21v-4M12 21v-4M16 21v-4M7 15a5 5.500 0 0 1 10 0M12 9.500V5M10.500 6.500h3M12 5V3\"/>"},
  {"id": "lost", "shelf": "Dramas", "n": 41, "w": 300, "h": 46, "size": 20, "dx": -4, "color": "tp", "pale": false, "icon": "<path d=\"M11 21c0-5 .5-8 2-11.500M12.800 9.500C10 6 6.500 6 4 8.500c3-.5 6 0 8.800 1zM12.800 9.500C13 5.500 16 4 20 5.500c-3 .3-5 1.500-7.200 4zM12.800 9.500c3.500-.5 6 1.500 6.500 5-2-2.500-3.500-4-6.500-5zM12.800 9.500c-3 .5-5 2.500-5 5.500M4 21h16\"/>"},
  {"id": "trek", "shelf": "Dramas", "n": 39, "w": 318, "h": 50, "size": 20, "dx": 8, "color": "bk", "pale": false, "icon": "<path d=\"M12 2.500C15 9 17.500 15 19 21c-3-3.500-5-5-7-5s-4.500 2-7.500 5C6 14.500 8.500 8.500 12 2.500zM12 8v5M9.500 10.500h5\"/>"},
  {"id": "xfiles", "shelf": "Dramas", "n": 39, "w": 314, "h": 48, "size": 20, "dx": -8, "color": "si", "pale": false, "icon": "<path d=\"M7.500 9a4.500 4.500 0 0 1 9 0M2.500 11c0-1.500 4-2.300 9.500-2.300s9.500.8 9.500 2.300-4 2.500-9.500 2.500S2.500 12.500 2.500 11zM8.500 14.500L6 21M15.500 14.500L18 21M12 15v5\"/>"},
  {"id": "greys", "shelf": "Dramas", "n": 35, "w": 328, "h": 48, "size": 19, "dx": 2, "color": "sg", "pale": false, "icon": "<path d=\"M6 3H4.500v6a4.500 4.500 0 0 0 9 0V3H12M9 13.500V16a5 5 0 0 0 10 0v-2.500\"/><circle cx=\"19\" cy=\"11\" r=\"2.300\"/>"},
  {"id": "madmen", "shelf": "Dramas", "n": 31, "w": 322, "h": 48, "size": 20, "dx": -4, "color": "bk", "pale": false, "icon": "<path d=\"M4 4h16l-8 9zM12 13v7.500M8 20.500h8M7 7.500h10M15 6.500L19 2.500\"/>"},
  {"id": "breakingbad", "shelf": "Dramas", "n": 27, "w": 338, "h": 50, "size": 20, "dx": 2, "color": "sg", "pale": false, "icon": "<path d=\"M9 3h6M10 3v6L4.500 18.500A1.800 1.800 0 0 0 6 21h12a1.800 1.800 0 0 0 1.500-2.500L14 9V3M7 15h10M10 18h.1M13.500 17.500h.1\"/>"},
  {"id": "got", "shelf": "Dramas", "n": 21, "w": 346, "h": 52, "size": 18, "dx": 0, "color": "si", "pale": false, "icon": "<path d=\"M4 18L3 7l5 4.500L12 5l4 6.500L21 7l-1 11zM4 21h16\"/>"},
];

const SPRIG = `<g fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M0 0C4-40-6-84 4-140"/><g transform="translate(1.5 -20) rotate(62)"><path d="M0 0C3.13 -5.8 0 -6.96 0 -9.28C15.66 -17.4 15.66 -41.76 0 -58C-15.66 -41.76 -15.66 -17.4 0 -9.28" fill="currentColor" fill-opacity=".14"/><path d="M0 -9.28V-53.94"/><path d="M0 -16.8L7.7 -21.2M0 -16.8L-7.7 -21.2" stroke-width=".8"/><path d="M0 -22.3L9.5 -26.7M0 -22.3L-9.5 -26.7" stroke-width=".8"/><path d="M0 -27.8L10.3 -32.2M0 -27.8L-10.3 -32.2" stroke-width=".8"/><path d="M0 -33.3L9.9 -37.7M0 -33.3L-9.9 -37.7" stroke-width=".8"/><path d="M0 -38.9L8.5 -43.2M0 -38.9L-8.5 -43.2" stroke-width=".8"/><path d="M0 -44.4L6.3 -48.7M0 -44.4L-6.3 -48.7" stroke-width=".8"/><path d="M0 -49.9L3.3 -54.2M0 -49.9L-3.3 -54.2" stroke-width=".8"/></g><g transform="translate(1 -34) rotate(-60)"><path d="M0 0C3.24 -6.0 0 -7.2 0 -9.6C16.2 -18.0 16.2 -43.2 0 -60C-16.2 -43.2 -16.2 -18.0 0 -9.6" fill="currentColor" fill-opacity=".14"/><path d="M0 -9.6V-55.8"/><path d="M0 -17.4L8.0 -21.9M0 -17.4L-8.0 -21.9" stroke-width=".8"/><path d="M0 -23.1L9.8 -27.6M0 -23.1L-9.8 -27.6" stroke-width=".8"/><path d="M0 -28.8L10.6 -33.3M0 -28.8L-10.6 -33.3" stroke-width=".8"/><path d="M0 -34.5L10.3 -39.0M0 -34.5L-10.3 -39.0" stroke-width=".8"/><path d="M0 -40.2L8.8 -44.7M0 -40.2L-8.8 -44.7" stroke-width=".8"/><path d="M0 -45.9L6.5 -50.4M0 -45.9L-6.5 -50.4" stroke-width=".8"/><path d="M0 -51.6L3.4 -56.1M0 -51.6L-3.4 -56.1" stroke-width=".8"/></g><g transform="translate(-0.5 -58) rotate(54)"><path d="M0 0C3.02 -5.6 0 -6.72 0 -8.96C15.12 -16.8 15.12 -40.32 0 -56C-15.12 -40.32 -15.12 -16.8 0 -8.96" fill="currentColor" fill-opacity=".14"/><path d="M0 -8.96V-52.08"/><path d="M0 -16.2L7.5 -20.4M0 -16.2L-7.5 -20.4" stroke-width=".8"/><path d="M0 -21.6L9.2 -25.8M0 -21.6L-9.2 -25.8" stroke-width=".8"/><path d="M0 -26.9L9.9 -31.1M0 -26.9L-9.9 -31.1" stroke-width=".8"/><path d="M0 -32.2L9.6 -36.4M0 -32.2L-9.6 -36.4" stroke-width=".8"/><path d="M0 -37.5L8.2 -41.7M0 -37.5L-8.2 -41.7" stroke-width=".8"/><path d="M0 -42.8L6.0 -47.0M0 -42.8L-6.0 -47.0" stroke-width=".8"/><path d="M0 -48.2L3.2 -52.4M0 -48.2L-3.2 -52.4" stroke-width=".8"/></g><g transform="translate(-1 -72) rotate(-52)"><path d="M0 0C2.92 -5.4 0 -6.48 0 -8.64C14.58 -16.2 14.58 -38.88 0 -54C-14.58 -38.88 -14.58 -16.2 0 -8.64" fill="currentColor" fill-opacity=".14"/><path d="M0 -8.64V-50.22"/><path d="M0 -15.7L7.2 -19.7M0 -15.7L-7.2 -19.7" stroke-width=".8"/><path d="M0 -20.8L8.8 -24.8M0 -20.8L-8.8 -24.8" stroke-width=".8"/><path d="M0 -25.9L9.5 -30.0M0 -25.9L-9.5 -30.0" stroke-width=".8"/><path d="M0 -31.0L9.2 -35.1M0 -31.0L-9.2 -35.1" stroke-width=".8"/><path d="M0 -36.2L8.0 -40.2M0 -36.2L-8.0 -40.2" stroke-width=".8"/><path d="M0 -41.3L5.8 -45.4M0 -41.3L-5.8 -45.4" stroke-width=".8"/><path d="M0 -46.4L3.1 -50.5M0 -46.4L-3.1 -50.5" stroke-width=".8"/></g><g transform="translate(-0.5 -94) rotate(46)"><path d="M0 0C2.48 -4.6 0 -5.52 0 -7.36C12.42 -13.8 12.42 -33.12 0 -46C-12.42 -33.12 -12.42 -13.8 0 -7.36" fill="currentColor" fill-opacity=".14"/><path d="M0 -7.36V-42.78"/><path d="M0 -13.3L6.1 -16.8M0 -13.3L-6.1 -16.8" stroke-width=".8"/><path d="M0 -17.7L7.5 -21.2M0 -17.7L-7.5 -21.2" stroke-width=".8"/><path d="M0 -22.1L8.1 -25.5M0 -22.1L-8.1 -25.5" stroke-width=".8"/><path d="M0 -26.4L7.9 -29.9M0 -26.4L-7.9 -29.9" stroke-width=".8"/><path d="M0 -30.8L6.8 -34.3M0 -30.8L-6.8 -34.3" stroke-width=".8"/><path d="M0 -35.2L5.0 -38.6M0 -35.2L-5.0 -38.6" stroke-width=".8"/><path d="M0 -39.6L2.6 -43.0M0 -39.6L-2.6 -43.0" stroke-width=".8"/></g><g transform="translate(0.5 -106) rotate(-42)"><path d="M0 0C2.38 -4.4 0 -5.28 0 -7.04C11.88 -13.2 11.88 -31.68 0 -44C-11.88 -31.68 -11.88 -13.2 0 -7.04" fill="currentColor" fill-opacity=".14"/><path d="M0 -7.04V-40.92"/><path d="M0 -12.8L5.9 -16.1M0 -12.8L-5.9 -16.1" stroke-width=".8"/><path d="M0 -16.9L7.2 -20.2M0 -16.9L-7.2 -20.2" stroke-width=".8"/><path d="M0 -21.1L7.8 -24.4M0 -21.1L-7.8 -24.4" stroke-width=".8"/><path d="M0 -25.3L7.5 -28.6M0 -25.3L-7.5 -28.6" stroke-width=".8"/><path d="M0 -29.5L6.5 -32.8M0 -29.5L-6.5 -32.8" stroke-width=".8"/><path d="M0 -33.7L4.7 -37.0M0 -33.7L-4.7 -37.0" stroke-width=".8"/><path d="M0 -37.8L2.5 -41.1M0 -37.8L-2.5 -41.1" stroke-width=".8"/></g><g transform="translate(4 -138) rotate(4)"><path d="M0 0C2.38 -4.4 0 -5.28 0 -7.04C11.88 -13.2 11.88 -31.68 0 -44C-11.88 -31.68 -11.88 -13.2 0 -7.04" fill="currentColor" fill-opacity=".14"/><path d="M0 -7.04V-40.92"/><path d="M0 -12.8L5.9 -16.1M0 -12.8L-5.9 -16.1" stroke-width=".8"/><path d="M0 -16.9L7.2 -20.2M0 -16.9L-7.2 -20.2" stroke-width=".8"/><path d="M0 -21.1L7.8 -24.4M0 -21.1L-7.8 -24.4" stroke-width=".8"/><path d="M0 -25.3L7.5 -28.6M0 -25.3L-7.5 -28.6" stroke-width=".8"/><path d="M0 -29.5L6.5 -32.8M0 -29.5L-6.5 -32.8" stroke-width=".8"/><path d="M0 -33.7L4.7 -37.0M0 -33.7L-4.7 -37.0" stroke-width=".8"/><path d="M0 -37.8L2.5 -41.1M0 -37.8L-2.5 -41.1" stroke-width=".8"/></g></g>`;
export const sprig = () => `<svg class="sprig" aria-hidden="true" viewBox="-62 -190 124 196">${SPRIG}</svg>`;

/** A candle. `left` (0 to 1) is how much wax remains, so it burns down over a quiz. */
export const candle = (left = 1, cls = "") => `<div class="candle ${cls}" aria-hidden="true">
  <svg viewBox="0 0 20 34"><path d="M10 1C15 11 18 16 18 22a8 8 0 0 1-16 0C2 16 7 11 10 1z" fill="#E9A84A"/><path d="M10 11c3 6 5 8 5 12a5 5 0 0 1-10 0c0-4 3-6 5-12z" fill="#FBE9B4"/><path d="M10 23v11" stroke="#1D1612" stroke-width="1.5"/></svg>
  <i class="wax" style="--left:${Math.max(0, Math.min(1, left))}"></i><i class="dish"></i><i class="stem"></i><i class="foot"></i></div>`;

/** The top of any quiz: where you came from, what it is, how far along, and the candle. */
export const quizTop = (back, title) => `<header class="quiz-top"><div><div class="crumbs">${back}</div>
  <h1>${esc(title)}</h1><p id="quiz-at"></p></div><div id="quiz-candle">${candle(1)}</div></header>`;
export function quizAt(label, at, of) {
  const p = document.querySelector("#quiz-at"), wax = document.querySelector("#quiz-candle .wax");
  if (p) p.textContent = label;
  wax?.style.setProperty("--left", of ? 1 - at / of : 0);
}
export const moth = `<img class="moth" src="art/moth.webp" alt="">`;

const span = (w, h, size) => `--w:${w};--h:${h};--size:${size}`;

/** An upright book on the subjects shelf. */
export function areaSpine(area, href, foot, label) {
  const b = BOOKS[area];
  const name = esc(area).replace(/ &amp; /, /Law|Math/.test(area) ? "<br>&amp; " : " &amp;<br>");
  return `<a class="spine ${b.ink ? "pale" : ""}" style="${span(b.w, b.h, b.size)}" href="${href}" aria-label="${esc(label)}">
    <img src="art/spine-${b.art}.webp" alt=""><span class="spine-name">${name}</span><span class="spine-foot">${esc(foot)}</span></a>`;
}

/** A book lying flat in the Abridged pile. */
export const showSpine = (s, title, href) => `<a class="flat ${s.pale ? "pale" : ""}" style="${span(s.w, s.h, s.size)};--dx:${s.dx}" href="${href}" aria-label="${esc(title)}, the answer ${s.n} times">
  <img src="art/show-${s.id}.webp" alt=""><span class="flat-name">${esc(title)}</span><span class="flat-n">${s.n}</span></a>`;
export const showIcon = (s) => line(s.icon, 74, 0.8);
