"""Build the Abridged shelf: overviews of TV shows, movies, books, stage works, poems, art, albums, classical music and games.

Everything is written by hand in abridged/ (see abridged/README.md for the formats). In tv/, big shows have a file each and
a ten-clue quiz in quizzes.json, and the rest are short entries in medium.md and brief/*.md. In film/, every movie is a
short entry under its year, and in every other folder under its shelf. This turns them into docs/data/abridged/ for the app. Free: no API calls.
"""

from __future__ import annotations

import json
import re
import unicodedata
from collections import Counter

from . import archive

SRC = archive.ROOT / "abridged" / "tv"
FILMS = archive.ROOT / "abridged" / "film"
BOOKS = archive.ROOT / "abridged" / "books"
STAGE = archive.ROOT / "abridged" / "stage"
OUT = archive.ROOT / "docs" / "data" / "abridged"
OTHER_TITLES = {"In Search of Lost Time": "Remembrance of Things Past"}  # what the crash course calls it
STAGE_PAGES = {  # crash courses whose heading doesn't say what kind of work it is
    "Henry IV, Part 1": "henry-iv", "Henry IV, Part 2": "henry-iv", "Mourning Becomes Electra": "mourning-becomes-electra", "Oklahoma!": "oklahoma-musical",
    "Guys and Dolls": "guys-and-dolls", "The Music Man": "music-man", "West Side Story": "west-side-story", "The Phantom of the Opera": "phantom-of-the-opera",
    "Sunset Boulevard": "sunset-boulevard", "Sweeney Todd": "sweeney-todd", "Into the Woods": "into-the-woods", "Miss Saigon": "miss-saigon", "Rent": "rent",
    "The Producers": "producers", "Wicked": "wicked", "Hadestown": "hadestown", "The Lion King": "lion-king", "Rigoletto": "rigoletto",
    "Madama Butterfly": "madame-butterfly", "La Bohème": "la-boh-me", "Tosca": "tosca", "Turandot": "turandot", "The Magic Flute": "magic-flute",
    "Lohengrin": "lohengrin", "The Pirates of Penzance": "pirates-of-penzance", "Boléro": "bolero",
}
NAME_PAGES = {  # crash courses on people, under a shorter name. None: the page with that name is about someone else
    "John Ford": None, "Tom Jones": None, "Robert E. Lee": None, "Bill Russell": None,
    "Adolphe Adam": "adam-composer", "Ludwig van Beethoven": "beethoven", "Irving Berlin": "irving-berlin", "Hector Berlioz": "berlioz", "Georges Bizet": "bizet",
    "Claude Debussy": "debussy", "George Gershwin": "george-gershwin", "Charles Gounod": "gounod", "George Frideric Handel": "handel",
    "Engelbert Humperdinck": "humperdinck-composer", "Ruggero Leoncavallo": "leoncavallo", "Niccolò Machiavelli": "machiavelli", "Wolfgang Amadeus Mozart": "mozart",
    "Modest Mussorgsky": "mussorgsky", "Vaslav Nijinsky": "nijinsky", "Sergei Prokofiev": "prokofiev", "Giacomo Puccini": "puccini", "Maurice Ravel": "ravel",
    "Nikolai Rimsky-Korsakov": "rimsky-korsakov", "Gioachino Rossini": "rossini", "Camille Saint-Saëns": "saint-sa-ns", "Igor Stravinsky": "stravinsky",
    "Pyotr Ilyich Tchaikovsky": "tchaikovsky", "Giuseppe Verdi": "verdi", "Richard Wagner": "richard-wagner",
}
# The other libraries, which are built the same way. "work" is what a crash course's description has to say for it to be about the
# work, "person" is the same for its maker, and "pages" and "people" are the exceptions, by title (or key) and name.
LIBRARIES = {
    "poems": {
        "work": r"^(poems?|sonnets?)\b|\bpoem\b",
        "person": r"\b(poet|writer|author|novelist|playwright)\b",
        "pages": {
            "The Canterbury Tales": "canterbury-tales",
            "Ode on a Grecian Urn": "grecian-urn", "To a Skylark": "skylark", "Ode to a Nightingale": "nightingale",
            "Auld Lang Syne": "auld-lang-syne",
        },
        "people": {
            "Dorothy Parker": "dorothy-parker", "Gertrude Stein": "gertrude-stein",
        },
    },
    "art": {
        "work": r"\b(painting|portrait|statue|mural|sculpture|fresco)\b",
        "person": r"\b(paint(er|ing)s?|sculptor|artist|printmaker|engraver|muralist|impressionist)\b",
        "pages": {
            "The Colossus of Rhodes": "colossus-of-rhodes", "The Bayeux Tapestry": "bayeux-tapestry", "david-1504": "david-statue", "Pietà": "piet",
            "Las Meninas": "las-meninas", "Girl with a Pearl Earring": "girl-with-a-pearl-earring",
            "Liberty Leading the People": "liberty-leading-the-people", "The Kiss": "kiss-klimt", "The Starry Night": "starry-night",
            "Haystacks": "haystacks", "The Thinker": "thinker", "Water Lilies": "water-lilies", "The Scream": "scream",
            "American Gothic": "american-gothic", "Mount Rushmore": "mount-rushmore", "Nighthawks": "nighthawks",
            "Christina's World": "christinas-world", "The Gateway Arch": "gateway-arch", "Vietnam Veterans Memorial": "vietnam-veterans-memorial",
            "the-last-supper-1594": None,
        },
        "people": {
            "Georges Braque": "braque", "Alexander Calder": "alexander-calder", "Salvador Dalí": "salvador-dal", "Albrecht Dürer": "albrecht-d-rer",
            "El Greco": "el-greco", "Paul Gauguin": "paul-gauguin", "Maya Lin": "maya-lin", "René Magritte": "rene-magritte",
            "Henri Matisse": "henri-matisse", "Pablo Picasso": "pablo-picasso", "Jackson Pollock": "jackson-pollock", "Rembrandt": "rembrandt",
            "Norman Rockwell": "norman-rockwell", "Eero Saarinen": "eero-saarinen", "Jan van Eyck": "jan-van-eyck",
            "Vincent van Gogh": "vincent-van-gogh", "Hans Holbein the Younger": "hans-holbein", "Christo and Jeanne-Claude": "christo",
        },
    },
    "albums": {
        "work": r"\balbum\b",
        "person": r"\b(singer|band|rapper|musician|songwriter|guitarist|trumpeter|saxophonist|duo|group|rockers?|trio|album|queen|king|star|voice)\b",
        "pages": {
            "A Love Supreme": "love-supreme", "Sgt. Pepper's Lonely Hearts Club Band": "sgt-peppers-lonely-hearts-club-band", "Tommy": "tommy-opera",
            "American Pie": "american-pie", "Jolene": "jolene", "The Gambler": "gambler", "The Bodyguard": "bodyguard",
        },
        "people": {
            "Aerosmith": "aerosmith", "Billy Joel": "billy-joel", "Bruce Springsteen": "bruce-springsteen", "Carrie Underwood": "carrie-underwood",
            "David Bowie": "david-bowie", "Duke Ellington": "duke-ellington", "Ella Fitzgerald": "ella-fitzgerald", "Elton John": "elton-john",
            "George Harrison": "george-harrison", "John Lennon": "john-lennon", "Johnny Cash": "johnny-cash", "Kelly Clarkson": "kelly-clarkson",
            "Madonna": "madonna-singer", "Pink Floyd": "pink-floyd", "Robert Johnson": "robert-johnson", "Thelonious Monk": "thelonious-monk",
            "Willie Nelson": "willie-nelson", "Woody Guthrie": "woody-guthrie", "Parliament": None,
        },
    },
    "classical": {
        "work": r"\b(symphony|concertos?|suite|tone poem|oratorio|waltz|march(es)?)\b",
        "person": r"\b(composer|symphony|march king|waltz king)\b",
        "pages": {
            "Brandenburg Concertos": "brandenburg", "Moonlight Sonata": "moonlight-sonata", "Eroica Symphony": "eroica", "Peer Gynt": "peer-gynt-art",
            "1812 Overture": "1812-overture", "New World Symphony": "new-world-symphony", "Clair de lune": "clair-de-lune", "Boléro": "bolero",
            "Peter and the Wolf": "peter-and-the-wolf",
        },
        "people": {
            "Leonard Bernstein": "leonard-bernstein", "Philip Glass": "philip-glass", "Scott Joplin": "scott-joplin", "Franz Liszt": "franz-liszt",
            "Wolfgang Amadeus Mozart": "mozart", "Niccolò Paganini": "paganini", "Robert Schumann": "schumann", "Antonio Vivaldi": "vivaldi",
            "Johann Strauss II": "johann-strauss", "Johann Strauss I": None,
        },
    },
    "games": {
        "work": r"\b(game|strip|superhero|arcade|comic)\b",
        "person": r"\b(cartoonist|designer)\b",
        "pages": {
            "Pong": "pong", "Donkey Kong": "donkey-kong", "Tetris": "tetris", "The Legend of Zelda": "legend-of-zelda",
            "Sonic the Hedgehog": "sonic-the-hedgehog", "Tamagotchi": "tamagotchi", "The Sims": "sims", "Halo": "halo-game", "Pokémon Go": "pokemon-go",
            "Fortnite": "fortnite", "Superman": "superman", "Batman": "batman", "The Flash": "flash", "Green Lantern": "green-lantern",
            "Wonder Woman": "wonder-woman", "Aquaman": "aquaman", "Captain America": "captain-america", "Mad": "mad-magazine",
            "Spider-Man": "spider-man", "Thor": "thor-comics", "Iron Man": "iron-man", "The X-Men": "x-men", "Daredevil": "daredevil",
            "Black Panther": "black-panther", "The Walking Dead": "walking-dead", "Dick Tracy": "dick-tracy", "Beetle Bailey": "beetle-bailey",
            "Garfield": "garfield-cat", "The Far Side": "far-side", "Calvin and Hobbes": "calvin-and-hobbes", "Dilbert": "dilbert",
            "Backgammon": "backgammon", "Clue": "clue", "Yahtzee": "yahtzee", "Operation": "operation-game", "Twister": "twister",
            "Battleship": "battleship", "Uno": "uno", "Rubik's Cube": "rubiks-cube", "Jenga": "jenga", "Gin Rummy": "gin-rummy",
        },
        "people": {
            "Al Capp": "al-capp", "Atari": "atari", "Garry Trudeau": "garry-trudeau", "Gary Larson": "gary-larson", "Microsoft": "microsoft",
            "Stan Lee": "stan-lee",
        },
    },
    "songs": {
        "work": r"\bsong\b",
        "person": r"\b(singer|band|rapper|musician|songwriter|guitarist|trumpeter|duo|group|rockers?|trio|queen|king|star|voice|composer)\b",
        "pages": {
            "Taps": "taps", "This Land Is Your Land": "this-land-is-your-land", "I Walk the Line": "i-walk-the-line",
            "The Twist": "the-twist-craze", "crazy-1961": "crazy-song", "Jolene": "jolene",
        },
        "people": {
            "Aerosmith": "aerosmith", "Billy Joel": "billy-joel", "Bob Hope": "bob-hope", "Bruce Springsteen": "bruce-springsteen",
            "Carrie Underwood": "carrie-underwood", "David Bowie": "david-bowie", "Duke Ellington": "duke-ellington",
            "Ella Fitzgerald": "ella-fitzgerald", "Elton John": "elton-john", "George Harrison": "george-harrison",
            "Glenn Miller": "glenn-miller", "John Lennon": "john-lennon", "Johnny Cash": "johnny-cash", "Kelly Clarkson": "kelly-clarkson",
            "Loretta Lynn": "loretta-lynn", "Paul McCartney": "paul-mccartney", "Pink Floyd": "pink-floyd", "Robert Johnson": "robert-johnson",
            "Willie Nelson": "willie-nelson", "Woody Guthrie": "woody-guthrie", "Madonna": "madonna-singer", "W.C. Handy": "wc-handy",
            "Berlin": None,
        },
    },
    "myths": {
        "loose": True,
        "work": r"\b(myth|myths|god|goddess|goddesses|monsters?|hero|legendary|legend|king|queen|underworld|sorceress|titan|giant|cowboy|river|princess|prophetess)\b",
        "person": r"$^",
        "pages": {
            "Hermes": "hermes", "Cronus": "cronus", "Achilles": "achilles", "Penelope": "penelope",
            "The Trojan Horse": "trojan-horse", "Agamemnon": "agamemnon", "Hector": "hector", "Sisyphus": "sisyphus", "Tantalus": "tantalus",
            "Arachne": "arachne", "Daphne": "daphne", "The Gordian Knot": "gordian-knot", "Aeneas": "aeneas",
            "Romulus and Remus": "romulus-and-remus", "Medusa": "medusa", "Pegasus": "pegasus", "The Hydra": "hydra", "Harpies": "harpies",
            "Sirens": "sirens", "Nymphs": "nymphs", "Circe": "circe", "Odin": "odin", "Frigg": "frigg", "Valhalla": "valhalla",
            "Valkyries": "valkyries", "Krishna": "krishna", "Lancelot": "lancelot", "Galahad": "galahad", "The Holy Grail": "holy-grail",
            "Lady Godiva": "lady-godiva", "Avalon": "avalon", "William Tell": "william-tell", "John Henry": "john-henry",
            "Casey Jones": "casey-jones", "Johnny Appleseed": "johnny-appleseed", "Davy Crockett": "davy-crockett",
            "Molly Pitcher": "molly-pitcher", "Groundhog Day": "groundhog-day", "Thor": "thor", "The Titans": "titans",
            "Mount Olympus": "olympus", "Antigone": "antigone-myth", "King Arthur": "arthur", "The Nine Muses": "muses",
            "Orpheus and Eurydice": "orpheus", "Leviathan": None, "Gilgamesh": "gilgamesh", "Trivia": None, "The River Styx": "styx", "Scylla and Charybdis": "scylla",
            "Tristan and Isolde": "tristan-and-isolde", "The Flying Dutchman": "flying-dutchman",
        },
        "people": {},
    },
    "tales": {
        "work": r"\b(story|tale|tales|fable|grimm|andersen|perrault)\b",
        "person": r"\b(writer|author|novelist|poet|playwright|tales)\b",
        "pages": {
            "Cinderella": "cinderella", "Rapunzel": "rapunzel", "Hansel and Gretel": "hansel-and-gretel", "Rumpelstiltskin": "rumpelstiltskin",
        },
        "people": {
            "Jacob and Wilhelm Grimm": "grimm", "Dorothy Parker": "dorothy-parker",
        },
    },
    "ads": {
        "loose": True,
        "work": r"\b(brand|maker|carmaker|company|chain|airline|slogan|mascot|store|soda|cereal|shoes?|sneakers?|cars?|beer|campaign|soup|candy)\b",
        "person": r"\b(president|candidate|senator|first lady|prime minister|speaker|lost to|orator|congress|louisiana|volunteers)\b|^(atlanta|german|oregon|golden|diamond|cupertino)",
        "pages": {
            "Coca-Cola": "coca-cola", "Maxwell House": "maxwell-house", "Guinness": "guinness", "Wheaties": "wheaties",
            "Rice Krispies": "rice-krispies", "McDonald's": "mcdonalds", "Burger King": "burger-king", "Taco Bell": "taco-bell",
            "Starbucks": "starbucks", "Dairy Queen": "dairy-queen", "IKEA": "ikea", "De Beers": "de-beers", "BMW": "bmw", "Mary Kay": "mary-kay",
            "Tupperware": "tupperware", "Teflon": "teflon", "Calvin Klein": "calvin-klein", "Ralph Lauren": "ralph-lauren", "Puma": "puma",
            "Rolex": "rolex", "IBM": "ibm", "Microsoft": "microsoft", "eBay": "ebay", "Polaroid": "polaroid", "Allstate": "allstate",
            "UPS": "ups", "FedEx": "fedex", "Hallmark": "hallmark", "Bic": "bic", "LEGO": "lego", "Play-Doh": "play-doh", "Slinky": "slinky",
            "Silly Putty": "silly-putty", "Mr. Potato Head": "mr-potato-head", "Rolling Stone": "rolling-stone", "Playboy": "playboy",
            "Wendy's": "wendys-food", "KFC": "kfc-food", "Yahoo!": "yahoo", "AT&T": "at-and-t", "G.I. Joe": "gi-joe",
            "The New York Times": "new-york-times", "The Washington Post": "washington-post", "The Wall Street Journal": "wall-street-journal",
            "Frosted Flakes": "tony-the-tiger",
        },
        "people": {},
    },
}
KINDS = ["Comedy", "Drama", "Cartoons & kids", "Reality & talk", "Miniseries & British"]


def curl(t: str) -> str:
    """Straight quotes to typographic ones."""
    t = re.sub(r'(^|[\s(\u2014])(\**)"', r"\1\2“", t).replace('"', "”")
    t = re.sub(r"(^|[\s(“])(\**)'(?=\w)", r"\1\2‘", t)
    return re.sub(r"‘(?=\d|em\b|bout\b)", "’", t).replace("'", "’")


def parse_short(text: str, file: str) -> list[dict]:
    out: list[dict] = []
    for line in filter(None, map(str.rstrip, text.splitlines())):
        if line.startswith("# "):
            title, _, about = line[2:].partition(" | ")
            out.append({"title": title, "about": about, "text": [], "cast": [], "clues": [], "file": file})
            continue
        cur = out[-1]
        if line.startswith("* "):
            cur["cast"].append([f.strip() for f in line[2:].split(" | ")])
        elif line.startswith("@ "):
            cur["cast"] += [x.split(" = ") for x in line[2:].split("; ")]
        elif line.startswith("- "):
            cur["clues"].append(line[2:].split(" | "))
        else:
            cur["text"].append(line)
        rows = cur["cast"][-1:] + cur["clues"][-1:]
        if line.count("**") % 2 or any(len(r) not in (2, 3) or not all(r) for r in rows):
            raise ValueError(f"{file}: {cur['title']}: can't read this line: {line}")
    return out


def parse_big(text: str) -> dict:
    head, _, body = text.partition("\n\n")
    title, *meta = head.splitlines()
    show = dict(m.split(": ", 1) for m in meta) | {"title": title.removeprefix("# ")}
    quick, deep = body.split("# Going deeper\n")
    return show | {"quick": quick.strip(), "deep": deep.strip()}


def kind(about: str, file: str) -> int:
    m = about.lower()
    british = file.startswith("anthology")
    if file.startswith("variety") or re.search("reality|sketch", m):
        return 4 if british else 3
    if file.startswith("animation") or re.search("animat|cartoon|children", m):
        return 2
    if british or "miniseries" in m:
        return 4
    return 0 if re.search("sitcom|comedy|satire|spoof", m) else 1


def sort_key(title: str) -> str:
    return re.sub(r"^(the|a) ", "", re.sub(r"[\"'“”‘’$.\\*]", "", title.lower()))


def load() -> tuple[list[dict], list[dict]]:
    big = [parse_big(p.read_text(encoding="utf-8")) for p in sorted(SRC.glob("*.md")) if p.name != "medium.md"]
    short = []
    for p in [SRC / "medium.md", *sorted((SRC / "brief").glob("*.md"))]:
        short += parse_short(p.read_text(encoding="utf-8"), p.name)
    return big, short


def load_films() -> list[dict]:
    films = []
    for p in sorted(FILMS.glob("*.md")):
        for part in re.split(r"^## ", p.read_text(encoding="utf-8"), flags=re.M)[1:]:
            year, _, text = part.partition("\n")
            for f in parse_short(text, f"{p.name} {year}"):
                genre, _, director = f["about"].partition(" | ")
                if not director:
                    raise ValueError(f"{p.name}: {f['title']} ({year}) needs a genre and a director")
                films.append(f | {"year": int(year), "about": film_about(genre, director), "key": film_key(f["title"], year)})
    return films


def film_about(genre: str, director: str) -> str:
    """"Drama, French" and "Jean Renoir" become "French drama by Jean Renoir"."""
    kind_, _, place = genre.partition(", ")
    if place:
        kind_ = f"{place} {kind_ if kind_[:7] in ('Western', 'Christm') or kind_[:2].isupper() else kind_[0].lower() + kind_[1:]}"
    return f"{kind_[0].upper()}{kind_[1:]} by {director}"


def film_key(title: str, year: str) -> str:
    plain = unicodedata.normalize("NFD", title.lower().replace("&", " and "))
    return re.sub(r"[^a-z0-9]+", "-", re.sub(r"[\u0300-\u036f'’.*\\]", "", plain)).strip("-") + f"-{year}"


def load_books(src=BOOKS) -> list[dict]:
    """Every book (or stage work), shelf by shelf, oldest first. A heading reads "# Title | Genre, Place | Author | Year".
    In the LIBRARIES that say so, the author and the year can be left out: myths and brands have neither."""
    loose = LIBRARIES.get(src.name, {}).get("loose")
    books = []
    for p in sorted(src.glob("*.md")):
        shelf, _, text = p.read_text(encoding="utf-8").removeprefix("## ").partition("\n")
        mine = []
        for b in parse_short(text, p.name):
            if loose and " | " not in b["about"]:
                b["about"] += " | unknown | 0"
            m = re.fullmatch(r"(.+?) \| (.+) \| ((?:about )?(\d+)( BC)?)", b["about"])
            if not m or not b["text"]:
                raise ValueError(f"{p.name}: {b['title']} needs a genre, an author, a year and some text")
            genre, by, when, year, bc = m.groups()
            about = film_about(genre, by).removesuffix(" by unknown")
            mine.append(b | {"shelf": shelf, "by": "" if by == "unknown" else by, "when": "" if when == "0" else when, "year": -int(year) if bc else int(year),
                             "about": about, "key": film_key(b["title"], "").strip("-") if src == BOOKS else film_key(b["title"], str(abs(int(year)))).removesuffix("-0")})
        # Brands have no year, so they go in alphabetical order. Undated myths keep the order they're written in.
        books += sorted(mine, key=lambda b: (b["year"], sort_key(b["title"]) if src.name == "ads" and not b["year"] else ""))
    twice = {k for k, n in Counter(b["key"] for b in books).items() if n > 1}
    for b in books:
        if b["key"] in twice and src not in (BOOKS, STAGE):  # two works of one year called The Kiss
            b["key"] += "-" + film_key(last_name(b["by"]), "").strip("-")
    return books


def plain_title(title: str) -> str:
    return re.sub("^(the|an|a)-", "", film_key(re.sub(r" \(.*\)$", "", title), "").strip("-"))


def book_terms(books: list[dict]) -> dict[str, str]:
    """Books with a crash course: key -> its page. The page has to name the author too, so a film's page can't match."""
    p = OUT.parent / "crash" / "find.json"
    pages = json.loads(p.read_text(encoding="utf-8")) if p.exists() else []
    out = {}
    for b in books:
        if not b["by"]:
            continue
        last, mine = last_name(b["by"]), plain_title(OTHER_TITLES.get(b["title"], b["title"]))
        theirs = [(plain_title(title), id_) for id_, title, about, *_ in pages
                  if curl(last) in about and not re.search(r"^(Film|Movie|Musical|TV)|\bfilms\b", about)]
        near = [id_ for t, id_ in theirs if t == mine] or [id_ for t, id_ in theirs if len(t) > 7 and mine.endswith("-" + t)]
        if near:
            out[b["key"]] = near[0]
    return out


# Teams that are known as one name. Other joint credits are split, so each person's works are listed together.
TEAMS = ["Rodgers and Hammerstein", "Rodgers and Hart", "Lerner and Loewe", "Kander and Ebb", "Comden and Green", "Gilbert and Sullivan", "Olsen and Johnson"]
SHARED = {"George and Ira Gershwin": ["George Gershwin", "Ira Gershwin"], "Ruth and Augustus Goetz": ["Ruth and Augustus Goetz"],
          "Karey and Wayne Kirkpatrick": ["Karey and Wayne Kirkpatrick"], "Gloria and Emilio Estefan": ["Gloria and Emilio Estefan"]}
NOBODY = ("", "Anonymous", "various songwriters", "Various artists")


def album_people(by: str) -> list[str]:
    """Bands have "and" in their names, so only these are split."""
    if by in ("Ella Fitzgerald and Louis Armstrong", "Stan Getz and João Gilberto", "John Lennon and Yoko Ono", "Robert Plant and Alison Krauss", "Lady Gaga and Bradley Cooper"):
        return by.split(" and ")
    return [] if by in NOBODY else [{"Prince and the Revolution": "Prince", "Tom Petty and the Heartbreakers": "Tom Petty"}.get(by, by)]


def makers(by: str) -> list[str]:
    return [by] if by in ("Alfred, Lord Tennyson", "Christo and Jeanne-Claude", "Jacob and Wilhelm Grimm", "Asbjørnsen and Moe", "Partnership for a Drug-Free America") else people(by)


def filed_under(name: str, lib: str) -> str:
    """Where a name goes in the list. Bands and game companies go by the whole name."""
    if lib in ("albums", "games", "songs") or name in ("Leonardo da Vinci", "El Greco"):
        return re.sub("^The ", "", name)
    if m := re.search(r"\bvan (Gogh|Dyck|Eyck|der Weyden)$", name):
        return m.group(0)
    return last_name(name.split(" and ")[0]) if name in TEAMS else last_name(name)


def people(by: str) -> list[str]:
    """"Leonard Bernstein, Comden and Green" is Bernstein, and Comden and Green."""
    if by in NOBODY:
        return []
    if by in SHARED:
        return SHARED[by]
    out = []
    for team in TEAMS:
        if team in by:
            out, by = [team], by.replace(team, "")
    return [n for n in re.split(r", | and ", by) if n.strip()] + out


def stage_terms(works: list[dict]) -> dict[str, str]:
    """Stage works with a crash course: key -> its page. The page has to be about that kind of work, so a film's or a king's can't match."""
    p = OUT.parent / "crash" / "find.json"
    pages = json.loads(p.read_text(encoding="utf-8")) if p.exists() else []
    ids = {id_ for id_, *_ in pages}
    by_title: dict[str, list] = {}
    for id_, title, about, *_ in pages:
        by_title.setdefault(plain_title(title), []).append((id_, about))
    want = {"play": r"\b(play|comedy|tragedy)\b", "opera": r"\b(opera|operetta|operas)\b", "musical": r"\b(musical|rock opera)\b", "ballet": "ballet"}
    out = {}
    for w in works:
        kind_ = next((k for k in ("ballet", "opera", "musical") if k in w["about"].lower().split(" by ")[0]), "play")
        theirs = [id_ for id_, about in by_title.get(plain_title(w["title"]), []) if re.search(want[kind_], about, re.I) and not re.match("Character|Film|Movie", about)]
        if page := STAGE_PAGES.get(w["title"] if w["by"] != "Luigi Pirandello" else ""):
            theirs = [page] if page in ids else []
        if theirs:
            out[w["key"]] = theirs[0]
    return out


def library_terms(works: list[dict], lib: dict) -> dict[str, str]:
    """Works in one of the LIBRARIES with a crash course: key -> its page."""
    p = OUT.parent / "crash" / "find.json"
    pages = json.loads(p.read_text(encoding="utf-8")) if p.exists() else []
    ids, titles = {row[0] for row in pages}, {}
    for id_, title, about, *_ in pages:
        if re.search(lib["work"], about, re.I) and not re.match("Character|Film|Movie", about):
            titles.setdefault(plain_title(title), id_)
    found = {w["key"]: lib["pages"].get(w["key"], lib["pages"].get(w["title"], titles.get(plain_title(w["title"])))) for w in works}
    return {k: id_ for k, id_ in found.items() if id_ in ids}


def maker_pages(names, lib: dict) -> dict[str, str]:
    """Poets, painters, bands and so on with a crash course, under the full name or the last. Its description has to fit."""
    p = OUT.parent / "crash" / "find.json"
    by_name: dict[str, str] = {}
    for id_, title, about, *_ in json.loads(p.read_text(encoding="utf-8")) if p.exists() else []:
        if re.search(lib["person"], about, re.I):
            by_name.setdefault(plain_title(title), id_)
    out = {}
    for name in names:
        page = lib["people"].get(name, by_name.get(plain_title(name), by_name.get(plain_title(last_name(name)))))
        if page:
            out[name] = page
    return out


def last_name(by: str) -> str:
    """"Ursula K. Le Guin" files under Le Guin."""
    by = re.sub(r" the (Elder|Younger)$", "", by)
    return re.search(r"(\b(?:[Ll]e|[Dd]u|Van|García) )?\S+$", re.sub(r",? (Jr\.|II?|fils)$", "", by)).group(0)


def film_terms() -> dict[str, str]:
    """Movies that also have a crash course: title -> its page."""
    p = OUT.parent / "crash" / "find.json"
    pages = json.loads(p.read_text(encoding="utf-8")) if p.exists() else []
    return {sort_key(title): id_ for id_, title, about, *_ in pages if re.search(r"\b(film|movie)\b", about)}


def lines(e: dict) -> dict:
    return {
        "text": [curl(p) for p in e["text"]],
        "cast": [[curl(c[0]), curl(", ".join(c[1:]))] for c in e["cast"]],
        "clues": [[curl(x) for x in c] for c in e["clues"]],
    }


def dump(x) -> str:
    return json.dumps(x, ensure_ascii=False, separators=(",", ":")) + "\n"


def unique(entries: list[dict]) -> None:
    keys = Counter(e["key"] for e in entries)
    if twice := [k for k, n in keys.items() if n > 1]:
        raise ValueError(f"Written up twice: {', '.join(sorted(twice))}")


def build_films() -> int:
    terms = film_terms()
    films = [{"title": curl(f["title"]), "year": f["year"], "about": curl(f["about"]), "key": f["key"]} | lines(f)
             | ({"term": terms[sort_key(f["title"])]} if sort_key(f["title"]) in terms else {}) for f in load_films()]
    unique(films)
    (OUT / "films.json").write_text(dump({"films": films}), encoding="utf-8")
    return len(films)


def build_books(src=BOOKS, name="books") -> int:
    """books.json, or another library's file, which has the same shape."""
    books = load_books(src)
    unique(books)
    lib = LIBRARIES.get(name)
    terms = library_terms(books, lib) if lib else book_terms(books) if src == BOOKS else stage_terms(books)
    credit = {"books": lambda by: [by] if by not in NOBODY else [], "stage": people, "albums": album_people, "songs": lambda by: [] if by in NOBODY else by.split(" with ")}.get(name, makers)
    written = Counter(a for b in books for a in credit(b["by"]))
    crash = OUT.parent / "crash" / "find.json"
    if lib:
        pages = {curl(a): page for a, page in maker_pages(written, lib).items()}
    else:
        pages = {row[1]: row[0] for row in json.loads(crash.read_text(encoding="utf-8"))} if crash.exists() else {}
    if pages and src == STAGE:
        pages |= {curl(name_): page for name_, page in NAME_PAGES.items()}
    out = [{"title": curl(b["title"]), "when": b["when"], "about": curl(b["about"]), "by": curl(b["by"]), "shelf": curl(b["shelf"]), "key": b["key"]}
           | lines(b) | ({"term": terms[b["key"]]} if b["key"] in terms else {})
           | ({"who": [curl(a) for a in credit(b["by"])]} if credit(b["by"]) not in ([], [b["by"]]) else {}) for b in books]
    authors = [{"name": curl(a), "key": film_key(a, "").strip("-"), "books": n} | ({"term": pages[curl(a)]} if pages.get(curl(a)) else {})
               for a, n in sorted(written.items(), key=lambda x: (film_key(filed_under(x[0], name), ""), x[0]))]
    unique(authors)
    (OUT / f"{name}.json").write_text(dump({"shelves": list(dict.fromkeys(b["shelf"] for b in out)), "authors": authors, "books": out}), encoding="utf-8")
    return len(books)


def build() -> dict:
    big, short = load()
    quizzes = json.loads((SRC / "quizzes.json").read_text(encoding="utf-8"))
    index = [{
        "title": curl(e["title"]), "about": curl(e["about"]), "kind": kind(e["about"], e["file"]), "key": sort_key(e["title"]),
    } | lines(e) for e in short]
    (OUT / "shows").mkdir(parents=True, exist_ok=True)
    for s in big:
        extra = quizzes[s["id"]]
        words = " ".join(re.sub(r"[*#|]", " ", s["quick"] + " " + s["deep"]).split())
        index.append({"title": curl(s["title"]), "about": curl(s["about"].rstrip(".")), "key": sort_key(s["title"]), "id": s["id"],
                      "kind": kind(s["about"], ""), "search": curl(words).lower()})
        page = {k: curl(s[k]) for k in ("title", "about", "quick", "deep")} | {"id": s["id"]} | extra
        (OUT / "shows" / f"{s['id']}.json").write_text(dump(page), encoding="utf-8")
    index.sort(key=lambda e: e["key"])
    unique(index)
    (OUT / "index.json").write_text(dump({"kinds": KINDS, "shows": index}), encoding="utf-8")
    counts = {"shows": len(index), "in_depth": len(big), "films": build_films(), "books": build_books(), "stage": build_books(STAGE, "stage")}
    counts |= {name: build_books(SRC.parent / name, name) for name in LIBRARIES}
    (OUT / "counts.json").write_text(dump(counts), encoding="utf-8")  # so the front page needn't load every library
    return counts
