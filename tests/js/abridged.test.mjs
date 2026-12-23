import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
globalThis.localStorage ??= { getItem: () => null, setItem() {}, removeItem() {} };
const { findFilms, findBooks } = await import("../../docs/js/abridged.js");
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
