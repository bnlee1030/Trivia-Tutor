import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
globalThis.localStorage ??= { getItem: () => null, setItem() {}, removeItem() {} };
const { findFilms, findBooks, LIBS } = await import("../../docs/js/abridged.js");
const { films } = JSON.parse(readFileSync(new URL("../../docs/data/abridged/films.json", import.meta.url)));
const top = (q) => { const f = findFilms(films, q)[0]; return f && `${f.title} ${f.year}`; };

test("a movie can be found by title, person or line", () => {
  for (const [q, want] of [["titanic", "Titanic 1997"], ["godfather", "The Godfather 1972"], ["amelie", "Amélie 2001"], ["mash", "M\\*A\\*S\\*H 1970"],
    ["rick blaine", "Casablanca 1942"], ["it", "It 2017"], ["schindler's list", "Schindler’s List 1993"]]) assert.equal(top(q), want, q);
  assert.ok(findFilms(films, "meryl streep").length > 15);
  assert.equal(findFilms(films, "1994").every((f) => f.year === 1994), true);
  assert.deepEqual(findFilms(films, "zzyxqua"), []);
  assert.deepEqual(findFilms(films, "a"), []);
});

test("a book can be found by title, author or character", () => {
  const { books } = JSON.parse(readFileSync(new URL("../../docs/data/abridged/books.json", import.meta.url)));
  for (const [q, want] of [["miss havisham", "Great Expectations"], ["emma", "Emma"], ["les miserables", "Les Misérables"], ["call me ishmael", "Moby-Dick"],
    ["atticus", "To Kill a Mockingbird"], ["uriah heep", "David Copperfield"], ["great gatsby", "The Great Gatsby"]]) assert.equal(findBooks(books, q)[0]?.title, want, q);
  assert.ok(findBooks(books, "dickens").slice(0, 16).every((b) => b.by === "Charles Dickens"));
  assert.deepEqual(findBooks(books, "zzyxqua"), []);
});

test("a stage work can be found by title, song or character", () => {
  const { books } = JSON.parse(readFileSync(new URL("../../docs/data/abridged/stage.json", import.meta.url)));
  for (const [q, want] of [["hamlet", "Hamlet"], ["blanche dubois", "A Streetcar Named Desire"], ["defying gravity", "Wicked"], ["la boheme", "La Bohème"], ["nessun dorma", "Turandot"],
    ["sugar plum", "The Nutcracker"], ["willy loman", "Death of a Salesman"]]) assert.equal(findBooks(books, q)[0]?.title, want, q);
  assert.ok(findBooks(books, "sondheim").slice(0, 14).every((b) => b.by.includes("Stephen Sondheim")));
});

test("works in the other libraries can be found by what clues mention", () => {
  const want = {
    poems: [["water, every where", "The Rime of the Ancient Mariner"], ["miles to go", "Stopping by Woods on a Snowy Evening"], ["nevermore", "The Raven"]],
    art: [["melting watches", "The Persistence of Memory"], ["pitchfork", "American Gothic"], ["whistler's mother", "Whistler’s Mother"]],
    albums: [["billie jean", "Thriller"], ["bohemian rhapsody", "A Night at the Opera"], ["wonderwall", "(What’s the Story) Morning Glory?"]],
    classical: [["hallelujah chorus", "Messiah"], ["2001: a space odyssey", "The Blue Danube"], ["mars", "The Planets"]],
    games: [["lara croft", "Tomb Raider"], ["peppermint patty", "Peanuts"], ["colonel mustard", "Clue"]],
    songs: [["marilyn monroe", "Candle in the Wind"], ["rosa's cantina", "El Paso"], ["under pressure", "Under Pressure"]],
    myths: [["snakes for hair", "Medusa"], ["lumberjack", "Paul Bunyan"], ["mjolnir", "Thor"]],
    tales: [["walter mitty", "The Secret Life of Walter Mitty"], ["grapes", "The Fox and the Grapes"], ["stockton", "The Lady, or the Tiger?"]],
    ads: [["just do it", "Nike"], ["mr. whipple", "Charmin"], ["tippecanoe", "Tippecanoe and Tyler Too"]],
  };
  assert.deepEqual(Object.keys(LIBS), ["books", "stage", ...Object.keys(want)]);
  for (const [lib, pairs] of Object.entries(want)) {
    const { books } = JSON.parse(readFileSync(new URL(`../../docs/data/abridged/${lib}.json`, import.meta.url)));
    for (const [q, title] of pairs) assert.ok(findBooks(books, q).slice(0, 3).some((b) => b.title === title), `${q}: ${findBooks(books, q).slice(0, 3).map((b) => b.title)}`);
  }
});
