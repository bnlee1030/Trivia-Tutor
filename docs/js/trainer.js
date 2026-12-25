// What to study next, and which clues to ask. No DOM here, so it can be tested on its own.
//
// Lessons are organised by subject, because facts stick when they're learned next to related ones.
// What you do next is chosen by payoff (how often Jeopardy! asks it) times weakness (how often you miss it).
// Quizzes mix subjects, because that's what a real board does and it makes recall harder in a useful way.
import * as srs from "./srs.js";
import { clueId, clueLevel, clueToCard } from "./decks.js";
import { getJSON } from "./util.js";

export const START_HERE = "how-to-read-clues";
export const QUIZ_SIZE = 10;
const MAX_PER_AREA = 2; // in a mixed quiz

// ------------------------------------------------------------------ data

let lessonsP = null;
export const lessonIndex = () => (lessonsP ??= getJSON("data/lessons/index.json").catch((e) => { lessonsP = null; throw e; }));
export const lesson = (id) => getJSON(`data/lessons/${encodeURIComponent(id)}.json`);
export const practice = (topicId) => getJSON(`data/practice/${topicId.replace("/", "--")}.json`);

const unpack = ([clue, answer, category, date, round, value, dd, topic], topics) =>
  ({ clue, answer, category, date, round, value, dd: Boolean(dd), topic: topics[topic || 0] });

// ------------------------------------------------------------------ how strong you are

/** 0 to 1 from your last 20 answers in a topic; 0.5 when there's nothing to go on yet. */
export function strength(state) {
  const recent = state?.recent || "";
  const right = [...recent].filter((c) => c === "1").length;
  return (right + 1) / (recent.length + 2);
}

/** Share right across several topics, or null if none has been tried. */
export function accuracy(topicIds, get = srs.topicState) {
  let right = 0, total = 0;
  for (const id of topicIds) {
    const r = get(id)?.recent || "";
    total += r.length;
    right += [...r].filter((c) => c === "1").length;
  }
  return total ? { right, total, share: right / total } : null;
}

// ------------------------------------------------------------------ what's next

const payoff = (l) => l.clues + 2 * l.recent;

/** Unread lessons, best next one first. When all are read, the ones to revisit: shaky or long ago. */
export function rankLessons(lessons, { get = srs.lessonState, topic = srs.topicState, now = Date.now() } = {}) {
  const unread = lessons.filter((l) => !get(l.id));
  const top = Math.max(1, ...lessons.map(payoff));
  const weakness = (l) => 1.25 - l.topics.reduce((a, t) => a + strength(topic(t)), 0) / l.topics.length;
  if (!unread.length) {
    const need = (l) => { const s = get(l.id); return (1.2 - (s.total ? s.right / s.total : 0.5)) * Math.min(60, (now - s.t) / 86400e3); };
    return [...lessons].sort((a, b) => need(b) - need(a));
  }
  const last = lessons.filter((l) => get(l.id)).sort((a, b) => get(b.id).t - get(a.id).t)[0];
  const score = (l) => (l.id === START_HERE ? 100 : 1)
    * Math.sqrt(payoff(l) / top) * weakness(l)
    * (last && last.area === l.area ? 0.5 : 1); // change subject from one lesson to the next
  return unread.sort((a, b) => score(b) - score(a));
}

/** Topics for a mixed quiz: drawn at random, weighted by how much each one is asked and how shaky you are on it. */
export function pickTopics(topics, n, { rand = Math.random, state = srs.topicState, maxPerArea = MAX_PER_AREA } = {}) {
  const pool = topics.map((t) => ({ t, w: Math.max(t.score, 1e-6) * (1.4 - strength(state(t.id))) }));
  const out = [], perArea = {};
  while (out.length < n && pool.length) {
    let x = rand() * pool.reduce((a, p) => a + p.w, 0);
    let i = pool.findIndex((p) => (x -= p.w) <= 0);
    if (i < 0) i = pool.length - 1;
    const [{ t }] = pool.splice(i, 1);
    if ((perArea[t.parent] || 0) >= maxPerArea) continue;
    perArea[t.parent] = (perArea[t.parent] || 0) + 1;
    out.push(t);
  }
  return out;
}

/** Pick n clues: ones you haven't seen first (oldest seen after that), aimed at your level. */
export function pickClues(clues, n, { rand = Math.random, state = srs.topicState } = {}) {
  const scored = clues.map((c) => {
    const st = state(c.topic);
    const seenAt = st?.seen?.indexOf(clueId(c)) ?? -1;
    const target = 1 + 4 * strength(st); // 50% right aims at level 3; the better you do, the harder it gets
    return { c, seenAt, fit: Math.abs(clueLevel(c) - target) + rand() * 3 };
  });
  scored.sort((a, b) => a.seenAt - b.seenAt || a.fit - b.fit);
  const out = [], answers = new Set();
  for (const { c } of scored) {
    if (out.length === n) break;
    const k = c.answer.toLowerCase();
    if (answers.has(k)) continue; // never the same answer twice in one quiz
    answers.add(k);
    out.push(c);
  }
  return out;
}

const byLevel = (a, b) => clueLevel(a) - clueLevel(b);

/**
 * Build a quiz. key: "mixed", "area:<area name>", "topic:<topic id>", "lesson:<lesson id>" or "show:<show id>".
 * Returns {title, kind, id, clues} with clues easiest first, like working down the board.
 */
export async function buildQuiz(key, topics, n = QUIZ_SIZE) {
  const [kind, ...rest] = key.split(":");
  const id = rest.join(":");
  if (kind === "lesson") {
    const l = await lesson(id);
    return { title: l.title, kind, id, clues: pickClues(l.practice.map((p) => unpack(p, l.topics)), n).sort(byLevel) };
  }
  if (kind === "show") { // hand-picked clues that the overview answers, always the same ones
    const s = await getJSON(`data/abridged/shows/${encodeURIComponent(id)}.json`);
    const topic = /sitcom|comedy/i.test(s.about) ? "television/sitcoms" : "television/tv-shows";
    return { title: s.title.replace(/\\\*/g, "*"), kind, id, clues: s.clues.slice(0, n).map(([clue, answer, category, date, round, value]) => ({ clue, answer, category, date, round, value, dd: false, topic })) };
  }
  if (kind === "topic") {
    const t = topics.find((x) => x.id === id);
    return { title: t?.name || id, kind, id, clues: pickClues((await practice(id)).map((p) => unpack(p, [id])), n).sort(byLevel) };
  }
  const pool = kind === "area" ? topics.filter((t) => t.parent === id) : topics;
  const perArea = kind === "area" ? Infinity : MAX_PER_AREA;
  const chosen = pickTopics(pool, n, { maxPerArea: perArea });
  const each = Math.ceil(n / Math.max(1, chosen.length)); // a small area has fewer topics than questions
  const lists = await Promise.all(chosen.map((t) =>
    practice(t.id).then((ps) => pickClues(ps.map((p) => unpack(p, [t.id])), each)).catch(() => [])));
  const clues = [];
  for (let i = 0; i < each; i++) for (const list of lists) if (list[i] && clues.length < n) clues.push(list[i]);
  if (!clues.length) throw new Error("Couldn't load any clues. Check your connection and try again.");
  return { title: kind === "area" ? id : "Mixed quiz", kind, id, clues: clues.sort(byLevel) };
}

/** Score one answer: updates the topic, and a miss becomes a flashcard that comes back until it sticks. */
export function answer(clue, right) {
  const card = clueToCard(clue, "missed", clue.topic);
  srs.recordAnswer(clue.topic, card.id, right);
  const st = srs.cardState(card.id);
  const mine = { ...card, deck: st?.card?.deck || "missed" }; // a card you study in a deck stays in that deck
  if (!right) srs.grade(mine, "again");
  else if (st && srs.isDue(st)) srs.grade(mine, "good");
}
