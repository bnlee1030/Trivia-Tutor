"""Build the built-in memorization decks (docs/data/decks/*.json).

Every deck here is hand-written so it can be checked line by line. Edit the tables below and re-run:
    python scripts/make_decks.py

Card fields: front, back, note (optional), tier (1 = essentials ... 3 = tricky; taught in that order),
reverse_front/reverse_back (optional: the same fact quizzed the other way round, if the deck allows it).
"""

import json
import re
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "docs" / "data" / "decks"


def rows(text):
    """Parse 'a | b | c' lines, skipping blanks and comments."""
    for line in text.strip().splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            yield [p.strip() for p in line.split("|")]


DECKS = []


def deck(id, title, description, subject, cards, reverse=False, group="Memorize"):
    DECKS.append({"id": id, "title": title, "description": description, "subject": subject,
                  "reverse": reverse, "group": group, "cards": cards})


# ------------------------------------------------------------------ US state capitals

STATE_CAPITALS = """
# state | capital | tier (1 = capital is the famous/big city, 2 = Jeopardy's favorite trick: it isn't)
Alabama | Montgomery | 2
Alaska | Juneau | 2
Arizona | Phoenix | 1
Arkansas | Little Rock | 1
California | Sacramento | 2
Colorado | Denver | 1
Connecticut | Hartford | 2
Delaware | Dover | 2
Florida | Tallahassee | 2
Georgia | Atlanta | 1
Hawaii | Honolulu | 1
Idaho | Boise | 1
Illinois | Springfield | 2
Indiana | Indianapolis | 1
Iowa | Des Moines | 1
Kansas | Topeka | 2
Kentucky | Frankfort | 2
Louisiana | Baton Rouge | 2
Maine | Augusta | 2
Maryland | Annapolis | 2
Massachusetts | Boston | 1
Michigan | Lansing | 2
Minnesota | Saint Paul | 1
Mississippi | Jackson | 1
Missouri | Jefferson City | 2
Montana | Helena | 2
Nebraska | Lincoln | 2
Nevada | Carson City | 2
New Hampshire | Concord | 2
New Jersey | Trenton | 2
New Mexico | Santa Fe | 1
New York | Albany | 2
North Carolina | Raleigh | 1
North Dakota | Bismarck | 2
Ohio | Columbus | 1
Oklahoma | Oklahoma City | 1
Oregon | Salem | 2
Pennsylvania | Harrisburg | 2
Rhode Island | Providence | 1
South Carolina | Columbia | 2
South Dakota | Pierre | 2
Tennessee | Nashville | 1
Texas | Austin | 1
Utah | Salt Lake City | 1
Vermont | Montpelier | 2
Virginia | Richmond | 1
Washington | Olympia | 2
West Virginia | Charleston | 2
Wisconsin | Madison | 2
Wyoming | Cheyenne | 1
"""
deck("us-state-capitals", "US state capitals", "All 50, with the ones that aren't the state's biggest city in tier 2.",
     "geography/us-states",
     [{"front": f"Capital of {s}", "back": c, "tier": int(t),
       "reverse_front": f"{c} is the capital of which state?", "reverse_back": s}
      for s, c, t in rows(STATE_CAPITALS)], reverse=True)

# ------------------------------------------------------------------ world capitals

WORLD_CAPITALS = """
# country | capital | note | tier
## Europe
Albania | Tirana | | 2
Andorra | Andorra la Vella | | 3
Austria | Vienna | | 1
Belarus | Minsk | | 2
Belgium | Brussels | | 1
Bosnia and Herzegovina | Sarajevo | | 2
Bulgaria | Sofia | | 2
Croatia | Zagreb | | 2
Cyprus | Nicosia | | 2
Czech Republic | Prague | | 1
Denmark | Copenhagen | | 1
Estonia | Tallinn | | 2
Finland | Helsinki | | 1
France | Paris | | 1
Germany | Berlin | | 1
Greece | Athens | | 1
Hungary | Budapest | | 1
Iceland | Reykjavik | | 1
Ireland | Dublin | | 1
Italy | Rome | | 1
Kosovo | Pristina | Independence not recognized by every country | 3
Latvia | Riga | | 2
Liechtenstein | Vaduz | | 3
Lithuania | Vilnius | | 2
Luxembourg | Luxembourg | | 2
Malta | Valletta | | 2
Moldova | Chisinau | | 3
Monaco | Monaco | | 2
Montenegro | Podgorica | | 3
Netherlands | Amsterdam | The government sits in The Hague | 1
North Macedonia | Skopje | | 3
Norway | Oslo | | 1
Poland | Warsaw | | 1
Portugal | Lisbon | | 1
Romania | Bucharest | | 2
Russia | Moscow | | 1
San Marino | San Marino | | 3
Serbia | Belgrade | | 2
Slovakia | Bratislava | | 2
Slovenia | Ljubljana | | 2
Spain | Madrid | | 1
Sweden | Stockholm | | 1
Switzerland | Bern | Not Zurich or Geneva | 1
Ukraine | Kyiv | | 1
United Kingdom | London | | 1
Vatican City | Vatican City | | 2
## Asia and the Middle East
Afghanistan | Kabul | | 1
Armenia | Yerevan | | 2
Azerbaijan | Baku | | 2
Bahrain | Manama | | 2
Bangladesh | Dhaka | | 2
Bhutan | Thimphu | | 3
Brunei | Bandar Seri Begawan | | 3
Cambodia | Phnom Penh | | 2
China | Beijing | | 1
Georgia | Tbilisi | | 2
India | New Delhi | | 1
Indonesia | Jakarta | A new capital, Nusantara, is being built on Borneo | 1
Iran | Tehran | | 1
Iraq | Baghdad | | 1
Israel | Jerusalem | Status disputed; many embassies are in Tel Aviv | 1
Japan | Tokyo | | 1
Jordan | Amman | | 1
Kazakhstan | Astana | Called Nur-Sultan 2019-2022; Almaty was capital until 1997 | 2
Kuwait | Kuwait City | | 2
Kyrgyzstan | Bishkek | | 3
Laos | Vientiane | | 2
Lebanon | Beirut | | 1
Malaysia | Kuala Lumpur | Many government offices are in Putrajaya | 1
Maldives | Male | | 3
Mongolia | Ulaanbaatar | | 2
Myanmar | Naypyidaw | Replaced Yangon (Rangoon) in 2005-06 | 2
Nepal | Kathmandu | | 2
North Korea | Pyongyang | | 1
Oman | Muscat | | 2
Pakistan | Islamabad | Not Karachi | 1
Philippines | Manila | | 1
Qatar | Doha | | 2
Saudi Arabia | Riyadh | | 1
Singapore | Singapore | | 2
South Korea | Seoul | | 1
Sri Lanka | Sri Jayawardenepura Kotte | Colombo is the commercial capital | 3
Syria | Damascus | | 1
Taiwan | Taipei | | 2
Tajikistan | Dushanbe | | 3
Thailand | Bangkok | | 1
Timor-Leste | Dili | | 3
Turkey | Ankara | Not Istanbul | 1
Turkmenistan | Ashgabat | | 3
United Arab Emirates | Abu Dhabi | Not Dubai | 2
Uzbekistan | Tashkent | | 2
Vietnam | Hanoi | | 1
Yemen | Sanaa | | 2
## Africa
Algeria | Algiers | | 2
Angola | Luanda | | 2
Benin | Porto-Novo | Cotonou is the seat of government | 3
Botswana | Gaborone | | 3
Burkina Faso | Ouagadougou | | 2
Burundi | Gitega | Replaced Bujumbura in 2019 | 3
Cabo Verde | Praia | | 3
Cameroon | Yaounde | | 3
Central African Republic | Bangui | | 3
Chad | N'Djamena | | 3
Comoros | Moroni | | 3
Democratic Republic of the Congo | Kinshasa | | 2
Republic of the Congo | Brazzaville | Faces Kinshasa across the Congo River | 2
Cote d'Ivoire | Yamoussoukro | Abidjan is the economic capital | 2
Djibouti | Djibouti | | 3
Egypt | Cairo | | 1
Equatorial Guinea | Malabo | | 3
Eritrea | Asmara | | 3
Eswatini | Mbabane | Lobamba is the royal and legislative capital | 3
Ethiopia | Addis Ababa | | 1
Gabon | Libreville | | 3
Gambia | Banjul | | 3
Ghana | Accra | | 2
Guinea | Conakry | | 3
Guinea-Bissau | Bissau | | 3
Kenya | Nairobi | | 1
Lesotho | Maseru | | 3
Liberia | Monrovia | Named for President James Monroe | 2
Libya | Tripoli | | 2
Madagascar | Antananarivo | | 2
Malawi | Lilongwe | | 3
Mali | Bamako | | 2
Mauritania | Nouakchott | | 3
Mauritius | Port Louis | | 3
Morocco | Rabat | Not Casablanca | 1
Mozambique | Maputo | | 2
Namibia | Windhoek | | 3
Niger | Niamey | | 3
Nigeria | Abuja | Replaced Lagos in 1991 | 1
Rwanda | Kigali | | 2
Sao Tome and Principe | Sao Tome | | 3
Senegal | Dakar | | 2
Seychelles | Victoria | | 3
Sierra Leone | Freetown | | 2
Somalia | Mogadishu | | 2
South Africa | Pretoria | Three capitals: Pretoria (executive), Cape Town (legislative), Bloemfontein (judicial) | 1
South Sudan | Juba | | 3
Sudan | Khartoum | | 2
Tanzania | Dodoma | Dar es Salaam is the largest city | 2
Togo | Lome | | 3
Tunisia | Tunis | | 2
Uganda | Kampala | | 2
Zambia | Lusaka | | 2
Zimbabwe | Harare | Formerly Salisbury | 2
## The Americas
Antigua and Barbuda | Saint John's | | 3
Argentina | Buenos Aires | | 1
Bahamas | Nassau | | 2
Barbados | Bridgetown | | 3
Belize | Belmopan | | 3
Bolivia | Sucre | La Paz is the seat of government | 2
Brazil | Brasilia | Not Rio de Janeiro (capital until 1960) | 1
Canada | Ottawa | Not Toronto | 1
Chile | Santiago | | 1
Colombia | Bogota | | 1
Costa Rica | San Jose | | 2
Cuba | Havana | | 1
Dominica | Roseau | | 3
Dominican Republic | Santo Domingo | | 2
Ecuador | Quito | | 2
El Salvador | San Salvador | | 2
Grenada | Saint George's | | 3
Guatemala | Guatemala City | | 2
Guyana | Georgetown | | 3
Haiti | Port-au-Prince | | 2
Honduras | Tegucigalpa | | 2
Jamaica | Kingston | | 1
Mexico | Mexico City | | 1
Nicaragua | Managua | | 2
Panama | Panama City | | 2
Paraguay | Asuncion | | 2
Peru | Lima | | 1
Saint Kitts and Nevis | Basseterre | | 3
Saint Lucia | Castries | | 3
Saint Vincent and the Grenadines | Kingstown | | 3
Suriname | Paramaribo | | 3
Trinidad and Tobago | Port of Spain | | 2
United States | Washington, D.C. | | 1
Uruguay | Montevideo | | 2
Venezuela | Caracas | | 1
## Oceania
Australia | Canberra | Not Sydney or Melbourne | 1
Fiji | Suva | | 2
Kiribati | Tarawa | South Tarawa | 3
Marshall Islands | Majuro | | 3
Micronesia | Palikir | | 3
Nauru | Yaren | No official capital; Yaren is the seat of government | 3
New Zealand | Wellington | Not Auckland | 1
Palau | Ngerulmud | | 3
Papua New Guinea | Port Moresby | | 2
Samoa | Apia | | 3
Solomon Islands | Honiara | | 3
Tonga | Nuku'alofa | | 3
Tuvalu | Funafuti | | 3
Vanuatu | Port Vila | | 3
"""
deck("world-capitals", "World capitals", "Every country's capital, the big names first, the ones that trip people up called out.",
     "geography/world-capitals",
     [{"front": f"Capital of {c}", "back": cap, "note": note, "tier": int(t),
       "reverse_front": f"{cap} is the capital of which country?", "reverse_back": c}
      for c, cap, note, t in rows(WORLD_CAPITALS) if not c.startswith("##")], reverse=True)

# ------------------------------------------------------------------ US presidents

PRESIDENTS = """
1 | George Washington | 1789-1797 | 1
2 | John Adams | 1797-1801 | 1
3 | Thomas Jefferson | 1801-1809 | 1
4 | James Madison | 1809-1817 | 1
5 | James Monroe | 1817-1825 | 1
6 | John Quincy Adams | 1825-1829 | 2
7 | Andrew Jackson | 1829-1837 | 1
8 | Martin Van Buren | 1837-1841 | 2
9 | William Henry Harrison | 1841 | 2
10 | John Tyler | 1841-1845 | 3
11 | James K. Polk | 1845-1849 | 2
12 | Zachary Taylor | 1849-1850 | 3
13 | Millard Fillmore | 1850-1853 | 3
14 | Franklin Pierce | 1853-1857 | 3
15 | James Buchanan | 1857-1861 | 3
16 | Abraham Lincoln | 1861-1865 | 1
17 | Andrew Johnson | 1865-1869 | 2
18 | Ulysses S. Grant | 1869-1877 | 1
19 | Rutherford B. Hayes | 1877-1881 | 3
20 | James A. Garfield | 1881 | 3
21 | Chester A. Arthur | 1881-1885 | 3
22 | Grover Cleveland | 1885-1889 | 2
23 | Benjamin Harrison | 1889-1893 | 3
24 | Grover Cleveland | 1893-1897 | 2
25 | William McKinley | 1897-1901 | 2
26 | Theodore Roosevelt | 1901-1909 | 1
27 | William Howard Taft | 1909-1913 | 2
28 | Woodrow Wilson | 1913-1921 | 1
29 | Warren G. Harding | 1921-1923 | 2
30 | Calvin Coolidge | 1923-1929 | 2
31 | Herbert Hoover | 1929-1933 | 2
32 | Franklin D. Roosevelt | 1933-1945 | 1
33 | Harry S. Truman | 1945-1953 | 1
34 | Dwight D. Eisenhower | 1953-1961 | 1
35 | John F. Kennedy | 1961-1963 | 1
36 | Lyndon B. Johnson | 1963-1969 | 1
37 | Richard Nixon | 1969-1974 | 1
38 | Gerald Ford | 1974-1977 | 1
39 | Jimmy Carter | 1977-1981 | 1
40 | Ronald Reagan | 1981-1989 | 1
41 | George H. W. Bush | 1989-1993 | 1
42 | Bill Clinton | 1993-2001 | 1
43 | George W. Bush | 2001-2009 | 1
44 | Barack Obama | 2009-2017 | 1
45 | Donald Trump | 2017-2021 | 1
46 | Joe Biden | 2021-2025 | 1
47 | Donald Trump | 2025- | 1
"""


def ordinal(n):
    n = int(n)
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


pres = list(rows(PRESIDENTS))
numbers_by_name = {}
for n, name, _, _ in pres:
    numbers_by_name.setdefault(name, []).append(ordinal(n))
cards, reversed_names = [], set()
for n, name, years, t in pres:
    card = {"front": f"{ordinal(n)} U.S. president", "back": name, "note": years, "tier": int(t)}
    if name not in reversed_names:  # Cleveland and Trump get one reverse card listing both numbers
        reversed_names.add(name)
        card["reverse_front"] = f"{name} was which number president?"
        card["reverse_back"] = " and ".join(numbers_by_name[name])
    cards.append(card)
deck("us-presidents", "US presidents in order", "All 47 presidencies with years. Cleveland and Trump each served two non-consecutive terms.",
     "history/us-presidents", cards, reverse=True)

# ------------------------------------------------------------------ chemical elements

ELEMENTS = """H Hydrogen,He Helium,Li Lithium,Be Beryllium,B Boron,C Carbon,N Nitrogen,O Oxygen,F Fluorine,Ne Neon,
Na Sodium,Mg Magnesium,Al Aluminum,Si Silicon,P Phosphorus,S Sulfur,Cl Chlorine,Ar Argon,K Potassium,Ca Calcium,
Sc Scandium,Ti Titanium,V Vanadium,Cr Chromium,Mn Manganese,Fe Iron,Co Cobalt,Ni Nickel,Cu Copper,Zn Zinc,
Ga Gallium,Ge Germanium,As Arsenic,Se Selenium,Br Bromine,Kr Krypton,Rb Rubidium,Sr Strontium,Y Yttrium,Zr Zirconium,
Nb Niobium,Mo Molybdenum,Tc Technetium,Ru Ruthenium,Rh Rhodium,Pd Palladium,Ag Silver,Cd Cadmium,In Indium,Sn Tin,
Sb Antimony,Te Tellurium,I Iodine,Xe Xenon,Cs Cesium,Ba Barium,La Lanthanum,Ce Cerium,Pr Praseodymium,Nd Neodymium,
Pm Promethium,Sm Samarium,Eu Europium,Gd Gadolinium,Tb Terbium,Dy Dysprosium,Ho Holmium,Er Erbium,Tm Thulium,Yb Ytterbium,
Lu Lutetium,Hf Hafnium,Ta Tantalum,W Tungsten,Re Rhenium,Os Osmium,Ir Iridium,Pt Platinum,Au Gold,Hg Mercury,
Tl Thallium,Pb Lead,Bi Bismuth,Po Polonium,At Astatine,Rn Radon,Fr Francium,Ra Radium,Ac Actinium,Th Thorium,
Pa Protactinium,U Uranium,Np Neptunium,Pu Plutonium,Am Americium,Cm Curium,Bk Berkelium,Cf Californium,Es Einsteinium,Fm Fermium,
Md Mendelevium,No Nobelium,Lr Lawrencium,Rf Rutherfordium,Db Dubnium,Sg Seaborgium,Bh Bohrium,Hs Hassium,Mt Meitnerium,Ds Darmstadtium,
Rg Roentgenium,Cn Copernicium,Nh Nihonium,Fl Flerovium,Mc Moscovium,Lv Livermorium,Ts Tennessine,Og Oganesson"""
LATIN = {"Na": "natrium", "K": "kalium", "Fe": "ferrum", "Cu": "cuprum", "Ag": "argentum", "Sn": "stannum",
         "Sb": "stibium", "W": "wolfram (German/Swedish)", "Au": "aurum", "Hg": "hydrargyrum", "Pb": "plumbum"}
ESSENTIAL = set("H He Li Be B C N O F Ne Na Mg Al Si P S Cl Ar K Ca Fe Ni Cu Zn Ag Sn I Pt Au Hg Pb U Ra Pu W Ti Co Cr Mn".split())
elements = [e.split(" ", 1) for e in re.split(r",\s*", ELEMENTS)]
assert len(elements) == 118
cards = []
for i, (sym, name) in enumerate(elements, 1):
    tier = 1 if sym in ESSENTIAL else 3 if (57 <= i <= 71 or i >= 93) else 2
    note = f"Atomic number {i}" + (f"; symbol from Latin {LATIN[sym]}" if sym in LATIN else "")
    cards.append({"front": f"Element with symbol {sym}", "back": name, "note": note, "tier": tier,
                  "reverse_front": f"Chemical symbol for {name.lower()}", "reverse_back": sym})
deck("chemical-elements", "Chemical elements", "All 118 symbols. Watch the Latin ones: Na, K, Fe, Cu, Ag, Sn, Sb, W, Au, Hg, Pb.",
     "science-and-nature/chemistry-and-elements", cards, reverse=True)

# ------------------------------------------------------------------ rivers

RIVERS = """
# prompt | river | note | tier
River that flows through London | Thames | | 1
River that flows through Paris | Seine | | 1
River that flows through Rome | Tiber | | 1
River that flows through Cairo | Nile | | 1
River that flows through Baghdad | Tigris | The Euphrates is the other river of Mesopotamia | 1
River that flows through Vienna, Budapest and Belgrade | Danube | Europe's second-longest river; passes through four capitals | 1
River that flows through Washington, D.C. | Potomac | | 1
River that flows past New Orleans, Memphis and St. Louis | Mississippi | | 1
River on the west side of Manhattan | Hudson | | 1
River that flows through Cologne and Basel | Rhine | | 1
River that flows through Prague | Vltava | Called the Moldau in German (Smetana's tone poem) | 2
River that flows through Berlin | Spree | | 2
River that flows through Warsaw and Krakow | Vistula | Poland's longest river | 2
River that flows through Moscow | Moskva | | 2
River that flows through St. Petersburg | Neva | | 2
River that flows through Lisbon and Toledo | Tagus | Iberia's longest river (Tajo in Spanish) | 2
River that flows through Seville | Guadalquivir | | 3
River that flows through Florence and Pisa | Arno | | 2
River that flows through Dublin | Liffey | | 2
River that flows through Kyiv | Dnieper | | 2
River that flows past Wuhan, Nanjing and Chongqing | Yangtze | Asia's longest river; Three Gorges Dam | 1
River known as China's Sorrow for its floods | Yellow River | Huang He | 2
River that flows through Bangkok | Chao Phraya | | 3
River that flows through Phnom Penh and Vientiane | Mekong | | 2
Sacred river that flows past Varanasi | Ganges | | 1
River that flows past Delhi and the Taj Mahal at Agra | Yamuna | | 3
River that gave India its name | Indus | Flows mostly through Pakistan | 2
River that flows past Kinshasa and Brazzaville | Congo | The world's deepest river | 2
River that flows through Bamako and Niamey | Niger | | 3
River whose Blue and White branches meet at Khartoum | Nile | | 2
River that flows past Manaus and into the Atlantic | Amazon | Largest river by volume of water | 1
River that flows through Buenos Aires into the Atlantic | Rio de la Plata | An estuary, formed by the Parana and Uruguay rivers | 2
River that flows through Montreal and Quebec City | St. Lawrence | | 2
River that carved the Grand Canyon | Colorado | | 1
River that flows past Portland, Oregon | Willamette | Joins the Columbia just north of the city | 3
Rivers that meet at Pittsburgh to form the Ohio | Allegheny and Monongahela | | 2
River that forms much of the US-Mexico border | Rio Grande | Called the Rio Bravo in Mexico | 1
Longest river in Africa (and the world, by most measures) | Nile | | 1
Longest river in South America | Amazon | | 1
Longest river in Asia | Yangtze | | 1
Longest river in Europe | Volga | Flows into the Caspian Sea | 1
Longest river in the United States | Missouri | Slightly longer than the Mississippi | 2
Longest river in Australia | Murray | | 2
River that Caesar crossed in 49 B.C. | Rubicon | "The die is cast" | 1
River of the underworld in Greek myth | Styx | Charon ferries souls across (or across the Acheron) | 1
"""
deck("rivers", "Rivers of the world", "Which river runs through which city, and each continent's longest.",
     "geography/rivers-lakes-and-oceans",
     [{"front": f, "back": r, "note": n, "tier": int(t)} for f, r, n, t in rows(RIVERS)])

# ------------------------------------------------------------------ state nicknames

NICKNAMES = """
Alabama | Yellowhammer State | Also the Heart of Dixie | 2
Alaska | The Last Frontier | | 1
Arizona | Grand Canyon State | | 1
Arkansas | Natural State | | 2
California | Golden State | | 1
Colorado | Centennial State | Admitted in 1876, 100 years after independence | 1
Connecticut | Constitution State | Also the Nutmeg State | 2
Delaware | First State | First to ratify the Constitution | 1
Florida | Sunshine State | | 1
Georgia | Peach State | | 1
Hawaii | Aloha State | | 1
Idaho | Gem State | | 2
Illinois | Prairie State | Also the Land of Lincoln | 2
Indiana | Hoosier State | | 1
Iowa | Hawkeye State | | 2
Kansas | Sunflower State | | 2
Kentucky | Bluegrass State | | 1
Louisiana | Pelican State | | 2
Maine | Pine Tree State | | 2
Maryland | Old Line State | | 3
Massachusetts | Bay State | | 2
Michigan | Great Lakes State | Also the Wolverine State | 2
Minnesota | North Star State | Also Land of 10,000 Lakes, Gopher State | 2
Mississippi | Magnolia State | | 2
Missouri | Show-Me State | | 1
Montana | Treasure State | Also Big Sky Country | 2
Nebraska | Cornhusker State | | 2
Nevada | Silver State | Also Battle Born State | 2
New Hampshire | Granite State | | 2
New Jersey | Garden State | | 1
New Mexico | Land of Enchantment | | 2
New York | Empire State | | 1
North Carolina | Tar Heel State | | 2
North Dakota | Peace Garden State | | 3
Ohio | Buckeye State | | 1
Oklahoma | Sooner State | | 2
Oregon | Beaver State | | 2
Pennsylvania | Keystone State | | 1
Rhode Island | Ocean State | | 2
South Carolina | Palmetto State | | 2
South Dakota | Mount Rushmore State | | 2
Tennessee | Volunteer State | | 1
Texas | Lone Star State | | 1
Utah | Beehive State | | 2
Vermont | Green Mountain State | | 2
Virginia | Old Dominion | | 2
Washington | Evergreen State | | 2
West Virginia | Mountain State | | 2
Wisconsin | Badger State | | 2
Wyoming | Equality State | First to give women the vote (1869, as a territory); also Cowboy State | 2
"""
deck("us-state-nicknames", "US state nicknames", "The Show-Me State, the Hoosier State and the other 48.", "geography/us-states",
     [{"front": f"The {n}" if not n.startswith("The ") else n, "back": s, "note": note, "tier": int(t),
       "reverse_front": f"Nickname of {s}", "reverse_back": n}
      for s, n, note, t in rows(NICKNAMES)], reverse=True)

# ------------------------------------------------------------------ Shakespeare

SHAKESPEARE = """
# clue | play | tier
Mercutio, Tybalt, the feuding Capulets and Montagues of Verona | Romeo and Juliet | 1
Elsinore, Ophelia, Polonius and the skull of Yorick | Hamlet | 1
Three witches, Banquo's ghost and Birnam Wood | Macbeth | 1
Iago, Desdemona and a handkerchief | Othello | 1
A king divides his realm among Goneril, Regan and Cordelia | King Lear | 1
Shylock, Portia and a pound of flesh | The Merchant of Venice | 1
Prospero, Miranda, Caliban and the spirit Ariel | The Tempest | 1
Puck, Oberon, Titania and Bottom with a donkey's head | A Midsummer Night's Dream | 1
Brutus, Cassius and the Ides of March | Julius Caesar | 1
Petruchio woos Katherina | The Taming of the Shrew | 2
Beatrice and Benedick spar; Dogberry bumbles | Much Ado About Nothing | 2
Shipwrecked Viola in Illyria; Malvolio in yellow stockings | Twelfth Night | 2
Rosalind in the Forest of Arden | As You Like It | 2
Enobarbus describes a barge on the Nile | Antony and Cleopatra | 2
Prince Hal, Falstaff and Hotspur | Henry IV, Part 1 | 2
The Battle of Agincourt and the St. Crispin's Day speech | Henry V | 2
A hunchbacked king; the princes in the Tower | Richard III | 1
Falstaff woos two wives in Windsor | The Merry Wives of Windsor | 3
Leontes's jealousy; stage direction "Exit, pursued by a bear" | The Winter's Tale | 2
Pandarus and a Trojan prince's faithless lover | Troilus and Cressida | 3
Lavinia, Tamora and Aaron the Moor; Shakespeare's bloodiest play | Titus Andronicus | 3
Imogen disguises herself as the boy Fidele | Cymbeline | 3
A generous Athenian turns misanthrope | Timon of Athens | 3
Caius Martius earns his new name at Corioli | Coriolanus | 3
Angelo, Isabella and a strict ruler of Vienna | Measure for Measure | 3
Helena cures the king and wins Bertram | All's Well That Ends Well | 3
Two sets of identical twins, both pairs of servants named Dromio | The Comedy of Errors | 2
Proteus and Valentine, plus Launce's dog Crab | The Two Gentlemen of Verona | 3
The King of Navarre and his lords swear off women to study | Love's Labour's Lost | 3
"To be, or not to be: that is the question" | Hamlet | 1
"Out, damned spot!" (Lady Macbeth) | Macbeth | 1
"O Romeo, Romeo, wherefore art thou Romeo?" | Romeo and Juliet | 1
"Friends, Romans, countrymen, lend me your ears" (Mark Antony) | Julius Caesar | 1
"Et tu, Brute?" | Julius Caesar | 1
"The quality of mercy is not strained" (Portia) | The Merchant of Venice | 2
"Lord, what fools these mortals be!" (Puck) | A Midsummer Night's Dream | 2
"If music be the food of love, play on" (Orsino) | Twelfth Night | 2
"Some are born great, some achieve greatness, and some have greatness thrust upon 'em" | Twelfth Night | 2
"We are such stuff as dreams are made on" (Prospero) | The Tempest | 2
"The lady doth protest too much, methinks" (Gertrude) | Hamlet | 2
"Brevity is the soul of wit" (Polonius) | Hamlet | 2
"Double, double toil and trouble; fire burn and cauldron bubble" | Macbeth | 1
"A horse! a horse! my kingdom for a horse!" | Richard III | 1
"Now is the winter of our discontent" | Richard III | 2
"O, beware, my lord, of jealousy; it is the green-eyed monster" (Iago) | Othello | 2
"How sharper than a serpent's tooth it is to have a thankless child!" | King Lear | 3
"All the world's a stage" (Jaques) | As You Like It | 1
"Once more unto the breach, dear friends" | Henry V | 2
"The first thing we do, let's kill all the lawyers" | Henry VI, Part 2 | 3
"""
deck("shakespeare", "Shakespeare: which play?", "Characters, settings and famous lines: the Pavlovs that give each play away.",
     "literature/shakespeare", [{"front": f, "back": p, "tier": int(t)} for f, p, t in rows(SHAKESPEARE)])

# ------------------------------------------------------------------ mythology

GODS = """
# role | greek | roman | tier
king of the gods, god of the sky and thunder | Zeus | Jupiter | 1
queen of the gods, goddess of marriage | Hera | Juno | 1
god of the sea | Poseidon | Neptune | 1
god of the underworld | Hades | Pluto | 1
goddess of wisdom and war strategy | Athena | Minerva | 1
goddess of love and beauty | Aphrodite | Venus | 1
god of war | Ares | Mars | 1
messenger god, with winged sandals | Hermes | Mercury | 1
god of wine and revelry | Dionysus | Bacchus | 1
goddess of the hunt and the moon | Artemis | Diana | 1
god of the sun, music and prophecy | Apollo | Apollo | 1
god of fire and the forge | Hephaestus | Vulcan | 2
goddess of the harvest | Demeter | Ceres | 2
goddess of the hearth | Hestia | Vesta | 2
god of love, son of the love goddess | Eros | Cupid | 1
queen of the underworld, Demeter's daughter | Persephone | Proserpina | 2
Titan father of Zeus, god of time and harvest | Cronus | Saturn | 2
goddess of victory | Nike | Victoria | 2
goddess of the dawn | Eos | Aurora | 2
god of sleep | Hypnos | Somnus | 3
goat-legged god of shepherds and the wild | Pan | Faunus | 2
"""
cards = []
for role, greek, roman, t in rows(GODS):
    cards.append({"front": f"Greek {role}", "back": greek, "note": f"Roman: {roman}", "tier": int(t),
                  "reverse_front": f"Roman {role}", "reverse_back": roman})
for front, back, t in rows("""
Muse of epic poetry | Calliope | 2
Muse of history | Clio | 2
Muse of love poetry | Erato | 3
Muse of music and lyric poetry | Euterpe | 3
Muse of tragedy | Melpomene | 3
Muse of sacred song | Polyhymnia | 3
Muse of dance | Terpsichore | 2
Muse of comedy | Thalia | 3
Muse of astronomy | Urania | 3
Fate who spins the thread of life | Clotho | 3
Fate who measures the thread of life | Lachesis | 3
Fate who cuts the thread of life | Atropos | 3
Ferryman of the dead across the Styx | Charon | 1
Three-headed dog guarding the underworld | Cerberus | 1
Winged horse that sprang from Medusa | Pegasus | 1
Hero who killed Medusa | Perseus | 1
Hero who slew the Minotaur | Theseus | 1
Titan punished for giving fire to humans | Prometheus | 1
Titan who holds up the sky | Atlas | 1
"""):
    cards.append({"front": front, "back": back, "tier": int(t)})
deck("greek-roman-mythology", "Greek & Roman mythology", "Gods with their Roman names, the nine Muses, the Fates and the essential monsters and heroes.",
     "religion-and-mythology/greek-and-roman-mythology", cards, reverse=True)

# ------------------------------------------------------------------ English monarchs

MONARCHS = """
# name | house | reign | tier
William I (the Conqueror) | Norman | 1066-1087 | 1
William II (Rufus) | Norman | 1087-1100 | 3
Henry I | Norman | 1100-1135 | 3
Stephen | Blois | 1135-1154 | 3
Henry II | Plantagenet | 1154-1189 | 2
Richard I (the Lionheart) | Plantagenet | 1189-1199 | 1
John | Plantagenet | 1199-1216 | 1
Henry III | Plantagenet | 1216-1272 | 3
Edward I (Longshanks) | Plantagenet | 1272-1307 | 2
Edward II | Plantagenet | 1307-1327 | 3
Edward III | Plantagenet | 1327-1377 | 2
Richard II | Plantagenet | 1377-1399 | 3
Henry IV | Lancaster | 1399-1413 | 3
Henry V | Lancaster | 1413-1422 | 2
Henry VI | Lancaster | 1422-1461, 1470-1471 | 3
Edward IV | York | 1461-1470, 1471-1483 | 3
Edward V | York | 1483 | 3
Richard III | York | 1483-1485 | 1
Henry VII | Tudor | 1485-1509 | 1
Henry VIII | Tudor | 1509-1547 | 1
Edward VI | Tudor | 1547-1553 | 2
Mary I | Tudor | 1553-1558 | 1
Elizabeth I | Tudor | 1558-1603 | 1
James I | Stuart | 1603-1625 | 1
Charles I | Stuart | 1625-1649 | 1
Charles II | Stuart | 1660-1685 | 2
James II | Stuart | 1685-1688 | 2
William III and Mary II | Stuart (Orange) | 1689-1702 (Mary to 1694) | 2
Anne | Stuart | 1702-1714 | 2
George I | Hanover | 1714-1727 | 2
George II | Hanover | 1727-1760 | 3
George III | Hanover | 1760-1820 | 1
George IV | Hanover | 1820-1830 | 3
William IV | Hanover | 1830-1837 | 3
Victoria | Hanover | 1837-1901 | 1
Edward VII | Saxe-Coburg and Gotha | 1901-1910 | 2
George V | Windsor | 1910-1936 | 2
Edward VIII | Windsor | 1936 | 1
George VI | Windsor | 1936-1952 | 1
Elizabeth II | Windsor | 1952-2022 | 1
Charles III | Windsor | 2022- | 1
"""
mon = list(rows(MONARCHS))
cards = [{"front": f"English/British monarch after {mon[i - 1][0]}", "back": name, "note": f"House of {house}, reigned {reign}",
          "tier": int(t)} for i, (name, house, reign, t) in enumerate(mon) if i > 0]
cards.insert(0, {"front": "First Norman king of England, crowned 1066", "back": "William I (the Conqueror)", "tier": 1})
for f, b, t in rows("""
First Tudor monarch, victor at Bosworth Field | Henry VII | 1
Last Tudor monarch, the Virgin Queen | Elizabeth I | 1
First Stuart king of England, already James VI of Scotland | James I | 1
Only English monarch to be executed, in 1649 | Charles I | 1
Lord Protector during the Commonwealth (1653-1658) | Oliver Cromwell | 1
Monarch restored to the throne in 1660 | Charles II | 2
Monarchs installed by the Glorious Revolution of 1688 | William III and Mary II | 2
First Hanoverian king, who spoke little English | George I | 2
King during the American Revolution | George III | 1
King who changed the royal house name to Windsor in 1917 | George V | 2
King who abdicated in 1936 to marry Wallis Simpson | Edward VIII | 1
Last Plantagenet (Yorkist) king, killed at Bosworth | Richard III | 1
King who sealed Magna Carta in 1215 | John | 1
"Nine Days' Queen" in 1553 | Lady Jane Grey | 2
"""):
    cards.append({"front": f, "back": b, "tier": int(t)})
deck("english-monarchs", "Kings & queens of England", "The line from William the Conqueror to Charles III, with the royal houses and the famous firsts and lasts.",
     "history/royalty-and-monarchs", cards)

# ------------------------------------------------------------------ amendments

AMENDMENTS = """
1 | Freedom of religion, speech, press, assembly and petition | 1791 | 1
2 | Right to keep and bear arms | 1791 | 1
3 | No quartering of soldiers in private homes | 1791 | 2
4 | Protection from unreasonable searches and seizures | 1791 | 1
5 | Right against self-incrimination; no double jeopardy; due process | 1791 | 1
6 | Right to a speedy, public trial and to a lawyer | 1791 | 2
7 | Right to a jury trial in civil cases | 1791 | 3
8 | No excessive bail or cruel and unusual punishment | 1791 | 1
9 | Rights not listed are still retained by the people | 1791 | 3
10 | Powers not given to the federal government are reserved to the states or the people | 1791 | 2
11 | States can't be sued in federal court by citizens of other states | 1795 | 3
12 | Separate electoral votes for president and vice president | 1804 | 3
13 | Abolished slavery | 1865 | 1
14 | Citizenship for all born in the US; equal protection of the laws | 1868 | 1
15 | Voting rights regardless of race | 1870 | 1
16 | Federal income tax | 1913 | 1
17 | Direct election of senators | 1913 | 2
18 | Prohibition of alcohol | 1919 | 1
19 | Women's right to vote | 1920 | 1
20 | "Lame duck" amendment: moved inauguration to January 20 | 1933 | 3
21 | Repealed Prohibition | 1933 | 1
22 | Two-term limit for presidents | 1951 | 1
23 | Electoral votes for Washington, D.C. | 1961 | 3
24 | Banned poll taxes in federal elections | 1964 | 2
25 | Presidential succession and disability | 1967 | 2
26 | Voting age lowered to 18 | 1971 | 1
27 | Congressional pay raises take effect only after an election | 1992 | 3
"""
deck("constitutional-amendments", "Constitutional amendments", "All 27, with the Bill of Rights and the famous ones first.",
     "government-and-law/the-constitution-and-supreme-court",
     [{"front": text, "back": f"{ordinal(n)} Amendment", "note": f"Ratified {year}", "tier": int(t),
       "reverse_front": f"What the {ordinal(n)} Amendment does", "reverse_back": text}
      for n, text, year, t in rows(AMENDMENTS)], reverse=True)

# ------------------------------------------------------------------ operas

OPERAS = """
Carmen | Georges Bizet | 1
La Boheme | Giacomo Puccini | 1
Madama Butterfly | Giacomo Puccini | 1
Tosca | Giacomo Puccini | 1
Turandot | Giacomo Puccini | 2
Aida | Giuseppe Verdi | 1
La Traviata | Giuseppe Verdi | 1
Rigoletto | Giuseppe Verdi | 1
Il Trovatore | Giuseppe Verdi | 2
Otello | Giuseppe Verdi | 2
Falstaff | Giuseppe Verdi | 3
Nabucco | Giuseppe Verdi | 3
The Marriage of Figaro | Wolfgang Amadeus Mozart | 1
Don Giovanni | Wolfgang Amadeus Mozart | 1
The Magic Flute | Wolfgang Amadeus Mozart | 1
Cosi fan tutte | Wolfgang Amadeus Mozart | 2
The Barber of Seville | Gioachino Rossini | 1
William Tell | Gioachino Rossini | 2
Fidelio | Ludwig van Beethoven | 2
The Ring of the Nibelung (Ring cycle) | Richard Wagner | 1
Tristan und Isolde | Richard Wagner | 2
Lohengrin | Richard Wagner | 2
Tannhauser | Richard Wagner | 3
Parsifal | Richard Wagner | 3
The Flying Dutchman | Richard Wagner | 2
Salome | Richard Strauss | 2
Der Rosenkavalier | Richard Strauss | 3
Pagliacci | Ruggero Leoncavallo | 2
Cavalleria rusticana | Pietro Mascagni | 3
Lucia di Lammermoor | Gaetano Donizetti | 2
Norma | Vincenzo Bellini | 3
Eugene Onegin | Pyotr Ilyich Tchaikovsky | 2
Boris Godunov | Modest Mussorgsky | 3
Porgy and Bess | George Gershwin | 1
Faust | Charles Gounod | 2
Samson and Delilah | Camille Saint-Saens | 3
The Tales of Hoffmann | Jacques Offenbach | 3
Hansel and Gretel | Engelbert Humperdinck | 3
Peter Grimes | Benjamin Britten | 3
Nixon in China | John Adams | 3
"""
deck("operas", "Operas and their composers", "Jeopardy!'s favorite opera houses: Puccini, Verdi, Mozart, Wagner and friends.",
     "fine-arts/opera", [{"front": f"Composer of the opera {o}", "back": c, "tier": int(t)} for o, c, t in rows(OPERAS)])

# ------------------------------------------------------------------ books and authors

BOOKS = """
Pride and Prejudice | Jane Austen | | 1
Emma | Jane Austen | | 2
Sense and Sensibility | Jane Austen | | 2
Jane Eyre | Charlotte Bronte | | 1
Wuthering Heights | Emily Bronte | | 1
Moby-Dick | Herman Melville | Opens "Call me Ishmael" | 1
The Scarlet Letter | Nathaniel Hawthorne | | 1
The Great Gatsby | F. Scott Fitzgerald | | 1
To Kill a Mockingbird | Harper Lee | | 1
Nineteen Eighty-Four | George Orwell | | 1
Animal Farm | George Orwell | | 1
Brave New World | Aldous Huxley | | 1
The Catcher in the Rye | J.D. Salinger | | 1
Of Mice and Men | John Steinbeck | | 1
The Grapes of Wrath | John Steinbeck | | 1
East of Eden | John Steinbeck | | 2
The Sun Also Rises | Ernest Hemingway | | 1
A Farewell to Arms | Ernest Hemingway | | 2
For Whom the Bell Tolls | Ernest Hemingway | | 2
The Old Man and the Sea | Ernest Hemingway | | 1
Adventures of Huckleberry Finn | Mark Twain | | 1
The Adventures of Tom Sawyer | Mark Twain | | 1
Little Women | Louisa May Alcott | | 1
Frankenstein | Mary Shelley | | 1
Dracula | Bram Stoker | | 1
Great Expectations | Charles Dickens | | 1
A Tale of Two Cities | Charles Dickens | Opens "It was the best of times, it was the worst of times" | 1
Oliver Twist | Charles Dickens | | 1
David Copperfield | Charles Dickens | | 2
Bleak House | Charles Dickens | | 2
War and Peace | Leo Tolstoy | | 1
Anna Karenina | Leo Tolstoy | Opens "Happy families are all alike" | 1
Crime and Punishment | Fyodor Dostoevsky | | 1
The Brothers Karamazov | Fyodor Dostoevsky | | 2
Don Quixote | Miguel de Cervantes | | 1
Les Miserables | Victor Hugo | | 1
The Hunchback of Notre-Dame | Victor Hugo | | 2
The Count of Monte Cristo | Alexandre Dumas | | 1
The Three Musketeers | Alexandre Dumas | | 1
Madame Bovary | Gustave Flaubert | | 2
Ulysses | James Joyce | | 2
Mrs Dalloway | Virginia Woolf | | 2
To the Lighthouse | Virginia Woolf | | 3
One Hundred Years of Solitude | Gabriel Garcia Marquez | | 2
Beloved | Toni Morrison | | 2
Invisible Man | Ralph Ellison | | 2
Their Eyes Were Watching God | Zora Neale Hurston | | 2
The Sound and the Fury | William Faulkner | | 2
As I Lay Dying | William Faulkner | | 3
Catch-22 | Joseph Heller | | 1
Slaughterhouse-Five | Kurt Vonnegut | | 1
Fahrenheit 451 | Ray Bradbury | | 1
Lord of the Flies | William Golding | | 1
The Lord of the Rings | J.R.R. Tolkien | | 1
The Hobbit | J.R.R. Tolkien | | 1
Gulliver's Travels | Jonathan Swift | | 1
Robinson Crusoe | Daniel Defoe | | 1
Treasure Island | Robert Louis Stevenson | | 1
Strange Case of Dr Jekyll and Mr Hyde | Robert Louis Stevenson | | 1
The Picture of Dorian Gray | Oscar Wilde | | 1
Heart of Darkness | Joseph Conrad | | 2
Middlemarch | George Eliot | George Eliot was Mary Ann Evans | 2
Silas Marner | George Eliot | | 3
Tess of the d'Urbervilles | Thomas Hardy | | 2
Far from the Madding Crowd | Thomas Hardy | | 3
Vanity Fair | William Makepeace Thackeray | | 2
The Call of the Wild | Jack London | | 1
The Age of Innocence | Edith Wharton | | 2
Uncle Tom's Cabin | Harriet Beecher Stowe | | 1
The Jungle | Upton Sinclair | | 2
Babbitt | Sinclair Lewis | | 3
Main Street | Sinclair Lewis | | 3
Gone with the Wind | Margaret Mitchell | | 1
Lolita | Vladimir Nabokov | | 2
On the Road | Jack Kerouac | | 2
The Bell Jar | Sylvia Plath | | 2
Things Fall Apart | Chinua Achebe | | 2
The Handmaid's Tale | Margaret Atwood | | 1
The Color Purple | Alice Walker | | 2
The Stranger | Albert Camus | | 2
The Metamorphosis | Franz Kafka | Gregor Samsa wakes up as an insect | 1
In Search of Lost Time | Marcel Proust | The madeleine | 2
Candide | Voltaire | | 2
"""
deck("books-and-authors", "Classic books & authors", "The novels Jeopardy! asks about most, and who wrote them.",
     "literature/classic-novels", [{"front": f"Author of {b}", "back": a, "note": n, "tier": int(t)} for b, a, n, t in rows(BOOKS)])

# ------------------------------------------------------------------ animal names

ANIMALS = """
# front | back | tier
A group of lions | a pride | 1
A group of crows | a murder | 1
A group of owls | a parliament | 1
A group of whales or dolphins | a pod | 1
A group of geese on the ground | a gaggle | 1
A group of flamingos | a flamboyance | 2
A group of ravens | an unkindness | 2
A group of larks | an exaltation | 2
A group of starlings in swirling flight | a murmuration | 2
A group of rhinoceroses | a crash | 2
A group of giraffes | a tower | 2
A group of zebras | a dazzle | 3
A group of ferrets | a business | 3
A group of badgers | a cete | 3
A group of foxes | a skulk | 3
A group of kittens | a kindle | 3
Young kangaroo | joey | 1
Young swan | cygnet | 1
Young goat | kid | 1
Young deer | fawn | 1
Young goose | gosling | 1
Young horse | foal (colt if male, filly if female) | 1
Young hare | leveret | 2
Young eel | elver | 3
Young llama or alpaca | cria | 3
Young platypus or echidna | puggle | 3
Young pigeon | squab | 2
Male duck | drake | 1
Male goose | gander | 1
Male swan / female swan | cob / pen | 2
Male donkey / female donkey | jack / jenny | 2
Female sheep | ewe | 1
Male pig / female pig | boar / sow | 1
Female fox | vixen | 2
Adjective for cows and cattle | bovine | 1
Adjective for sheep | ovine | 2
Adjective for pigs | porcine | 1
Adjective for horses | equine | 1
Adjective for wolves | lupine | 1
Adjective for foxes | vulpine | 2
Adjective for bears | ursine | 2
Adjective for lions | leonine | 1
Adjective for eagles (and hooked noses) | aquiline | 2
Adjective for crows and ravens | corvine | 3
Adjective for fish | piscine | 2
Adjective for apes and monkeys | simian | 1
Adjective for goats | caprine (or hircine) | 3
Adjective for deer | cervine | 3
Adjective for geese | anserine | 3
Adjective for bees | apian | 3
Adjective for mice and rats | murine | 3
Adjective for donkeys (and fools) | asinine | 2
"""
deck("animal-names", "Animal groups, young & adjectives", "A murder of crows, a cygnet, ursine and vulpine: a classic Jeopardy! wordplay staple.",
     "science-and-nature/animals", [{"front": f, "back": b, "tier": int(t)} for f, b, t in rows(ANIMALS)])

# ------------------------------------------------------------------ anniversaries and birthstones

GIFTS = """
1 | Paper | 1
2 | Cotton | 2
3 | Leather | 2
4 | Fruit and flowers (modern: linen) | 3
5 | Wood | 1
6 | Iron (also sugar) | 3
7 | Wool or copper | 3
8 | Bronze | 3
9 | Pottery | 3
10 | Tin or aluminum | 2
15 | Crystal | 2
20 | China | 2
25 | Silver | 1
30 | Pearl | 1
35 | Coral | 2
40 | Ruby | 1
45 | Sapphire | 2
50 | Gold | 1
55 | Emerald | 2
60 | Diamond | 1
"""
STONES = """
January | Garnet | 1
February | Amethyst | 1
March | Aquamarine | 1
April | Diamond | 1
May | Emerald | 1
June | Pearl | 1
July | Ruby | 1
August | Peridot | 2
September | Sapphire | 1
October | Opal | 1
November | Topaz | 2
December | Turquoise | 2
"""
cards = [{"front": f"Traditional gift for a {ordinal(y)} anniversary", "back": g, "tier": int(t),
          "reverse_front": f"{g.split(' (')[0]} is the traditional gift for which anniversary?", "reverse_back": ordinal(y)}
         for y, g, t in rows(GIFTS)]
cards += [{"front": f"Birthstone for {m}", "back": s, "tier": int(t), "note": "Lists vary; this is the common modern one",
           "reverse_front": f"{s} is the birthstone for which month?", "reverse_back": m} for m, s, t in rows(STONES)]
deck("anniversaries-birthstones", "Anniversary gifts & birthstones", "Silver at 25, ruby at 40; garnet for January: easy points once memorized.",
     "people-and-culture/holidays-and-traditions", cards, reverse=True)

# ------------------------------------------------------------------ Greek alphabet

GREEK = "alpha beta gamma delta epsilon zeta eta theta iota kappa lambda mu nu xi omicron pi rho sigma tau upsilon phi chi psi omega".split()
deck("greek-alphabet", "The Greek alphabet", "All 24 letters in order. Jeopardy! loves 'the letter after...' clues.",
     "words-and-language/foreign-words-and-phrases",
     [{"front": f"Greek letter after {GREEK[i - 1]}", "back": g.capitalize(), "note": f"Letter {i + 1} of 24",
       "tier": 1 if i < 8 or g in ("pi", "sigma", "omega", "phi") else 2}
      for i, g in enumerate(GREEK) if i > 0]
     + [{"front": "First letter of the Greek alphabet", "back": "Alpha", "tier": 1},
        {"front": "Last letter of the Greek alphabet", "back": "Omega", "tier": 1}])

# ------------------------------------------------------------------ geography superlatives

SUPERLATIVES = """
Longest river in the world (by most measurements) | Nile | The Amazon is close and carries the most water | 1
Largest ocean | Pacific | | 1
Largest hot desert | Sahara | The largest desert of all is Antarctica | 1
Largest country by area | Russia | | 1
Smallest country | Vatican City | | 1
Most populous country | India | Passed China in 2023 | 1
Largest island (not counting continents) | Greenland | | 1
Highest mountain in the world | Mount Everest | 8,849 m, on the Nepal-China border | 1
Highest mountain in North America | Denali | Formerly Mount McKinley; in Alaska | 1
Highest mountain in South America | Aconcagua | In Argentina | 2
Highest mountain in Africa | Kilimanjaro | In Tanzania | 1
Highest mountain in Europe | Mount Elbrus | In Russia's Caucasus; Mont Blanc is the highest in the Alps | 2
Highest mountain in Antarctica | Vinson Massif | | 3
Highest mountain on mainland Australia | Mount Kosciuszko | | 3
Largest lake by area | Caspian Sea | | 1
Largest freshwater lake by area | Lake Superior | | 2
Deepest lake | Lake Baikal | In Siberia; holds about a fifth of the world's unfrozen fresh water | 1
Largest lake in Africa | Lake Victoria | | 2
Highest waterfall | Angel Falls | In Venezuela | 1
Lowest point on land | Dead Sea shore | | 1
Deepest point in the ocean | Challenger Deep | In the Mariana Trench | 1
Largest coral reef system | Great Barrier Reef | | 1
Longest mountain range on land | Andes | | 2
Largest country in Africa | Algeria | | 2
Largest country in South America | Brazil | | 1
Largest US state | Alaska | | 1
Smallest US state | Rhode Island | | 1
Continent with the most countries | Africa | 54 countries | 2
Driest nonpolar desert | Atacama | In Chile | 2
"""
deck("geography-superlatives", "Geography superlatives", "The highest, longest, largest and deepest: the 'world's biggest' facts every quiz asks.",
     "geography/mountains-deserts-and-landforms",
     [{"front": f, "back": b, "note": n, "tier": int(t)} for f, b, n, t in rows(SUPERLATIVES)])


# ------------------------------------------------------------------ write

def main():
    OUT.mkdir(parents=True, exist_ok=True)
    taxonomy = json.loads((OUT.parent / "taxonomy.json").read_text())
    subject_ids = {c["id"] for t in taxonomy["topics"] for c in t["children"]}
    index = []
    for d in DECKS:
        assert d["subject"] in subject_ids, f"{d['id']}: unknown subject {d['subject']}"
        fronts = [c["front"] for c in d["cards"]]
        dupes = {f for f in fronts if fronts.count(f) > 1}
        assert not dupes, f"{d['id']}: duplicate fronts {dupes}"
        for c in d["cards"]:
            if not c.get("note"):
                c.pop("note", None)
        (OUT / f"{d['id']}.json").write_text(json.dumps(d, indent=1, ensure_ascii=False) + "\n")
        index.append({k: d[k] for k in ("id", "title", "description", "subject", "reverse", "group")} | {"count": len(d["cards"])})
    (OUT / "index.json").write_text(json.dumps({"decks": index}, indent=1, ensure_ascii=False) + "\n")
    for d in index:
        print(f"{d['count']:4d}  {d['title']}")
    print(f"{sum(d['count'] for d in index):4d}  cards in {len(index)} decks")


if __name__ == "__main__":
    main()
