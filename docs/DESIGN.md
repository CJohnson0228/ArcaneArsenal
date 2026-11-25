# Arcane Arsenal — Design

Status: **agreed direction, ready for M0** (2026-11-25).
Nothing here is built yet. Decisions and remaining questions are in
[section 9](#9-decisions-and-open-questions).

## 1. Goal

Arcane Arsenal is a suite of tabletop RPG apps: create, edit and play characters, adventures and
campaigns for **games whose content is openly licensed**, with a homebrew creator inside each
game's rules. It also includes a **design-your-own-TTRPG** app built on the Basic Roleplaying
Universal Game Engine (ORC). Only legally released open content ships with the app; the rules
of each game drive creation and play.

**Phase 1** (this document):

1. **D&D 5.2** from the SRD 5.2.1, with D&D homebrew (§1.1).
2. **Basic Roleplaying: Universal Game Engine (BRP)** from Chaosium's ORC Content Document, as a
   game-design kit, demonstrated with the user's own **Veyralis** world (§7.4).

**Later, one game at a time** (each its own app in the suite; licences re-checked before starting):

| Game | Licence | Notes |
|---|---|---|
| Pathfinder 2e (remaster) | ORC | Full ruleset; likely first after phase 1 |
| Starfinder 2e | ORC | Shares much of PF2e's engine, so it pairs well with Pathfinder |
| Daggerheart | Darrington Press Community Gaming License (DPCGL) | Not an open licence like ORC/CC: SRD content only, required logo and attribution wording, no book art. The publisher can revise the licence at any time. Needs a careful read first |
| OSRIC | OGL 1.0a plus the OSRIC licence | AD&D 1e retro-clone. (Old-School Essentials' SRD is a different, B/X-based game, also OGL) |
| Lancer | Massif Press Third Party License | Allows building on the *mechanics*; Massif's text and art need permission. Content would likely be user-entered. Needs research |
| Fate Condensed | CC-BY-3.0 | Easy licence; a very different, narrative-first game |

### 1.1 The D&D app

A D&D 2024 (5.2) character app for our table, in the spirit of D&D Beyond:

- **Create** characters with a builder that only offers valid choices.
- **Edit** and level up (1–20, multiclassing included), with every number computed.
- **Play** from the sheet: HP, temp HP, hit dice, rests, spell slots, limited-use features,
  conditions, death saves, inventory.
- **Homebrew**: species, classes, subclasses, backgrounds, feats, spells, magic items and
  monsters that behave exactly like official content.
- Runs on laptops (native Qt desktop), tablets and phones (Qt mobile and/or the web app as an
  installable PWA), **fully offline**. No server is needed. Data stays on the user's device and
  moves between devices as files (§7.2).

Later: campaign and adventure tools for the DM (DMG chapters 4–5), encounters and monsters.

Each game is its own app within the suite. The shared platform (local storage, packs, homebrew
framework, dice, import/export) knows nothing about any game's rules (§3.1).

### Content and licensing rules

| Source | How we use it |
|---|---|
| SRD 5.2.1 (CC-BY-4.0) | Converted into the built-in `srd-5.2` content pack. Text may be shown and shipped. The attribution statement must appear in the app (About screen) and in the pack. |
| PHB 2024 / DMG 2024 (owned copies) | **Reference only.** We implement their *methods* (CR calculation, spell and item design guidance, level structure) as our own code, checks and help text. No book text, tables or non-SRD content (named creatures, lore, subclasses, places) goes into the repo or the app. Code comments may cite a page. The PDFs are git-ignored. |
| Homebrew | Belongs to whoever made it. Stored on the user's device, exportable as files. |
| BRP Universal Game Engine ORC Content Document (Chaosium, ORC) | Converted into the built-in `brp-uge` pack from the RTF version. Text may be shown and shipped, except the few trademarked terms the notice excludes ("Basic Roleplaying" is a Chaosium trademark). Show the ORC notice, and credit Chaosium as the document asks. The "Powered by BRP" logo is used only if Chaosium's logo terms allow it. |
| Veyralis | The user's own world. Under ORC, setting, names and lore can be designated Reserved Material and stay yours; new *mechanics* published under ORC would be open. This only matters if Veyralis is ever published. |
| Later games | Each licence is read in full before work on that game starts (table above). |

## 2. Where the code was before M0

*(Kept for history; M0 replaced the Supabase parts and M1 the hand-typed data.)* The October scaffold is small (~1,000 lines) and worth keeping:

- `Shared/qt` (ArcaneCore): `Character` QObject, `Rules` singleton with three formulas,
  a Supabase REST client, shared QML forms.
- `Web`: React 19, Router 7, Jotai, Tailwind 4, Vitest. Sign-in, character list, a builder page.
- `Shared/data/srd-5.2`: hand-typed names and core stats for 12 classes, 9 species and 4 backgrounds.
- `supabase/migrations`: `profiles` and `characters` (owner-only RLS), plus a `data jsonb` catch-all.
- No `supabase/config.toml` yet.

The scaffold stores columns such as `class_id` and `level`, so it can't hold a multiclass
character. The README notes that the formulas exist twice (C++ and TS). This design replaces
both of those patterns, and replaces Supabase with local storage (§7.2). The Qt and React
app structure, tooling and QML components are kept.

## 3. Architecture

```
                 Shared/schema/*.schema.json   (one definition of the content format)
                              │
  SRD_CC_v5.2.1.pdf ──► tools/srd-convert ──► Shared/data/packs/srd-5.2/*.json
                              ▲                          │
                 annotations/ (hand-written effects)     │ + homebrew / downloaded packs
                                                         ▼
                                              ┌─────────────────────┐
             character choices + play state ─►│   Rules engine      │─► computed sheet
                                              │   (see §6)          │   (values + breakdowns)
                                              └─────────────────────┘
                                                ▲               ▲
                                     Desktop / Mobile (Qt)    Web (React)
```

The engine is the only place rules live. Clients store **choices** (species X, Fighter 3 /
Wizard 2, took feat Y, chose skills A and B) and **play state** (HP lost, slots spent). They
never store derived numbers such as AC or attack bonuses. The engine recomputes those on
every change, so a homebrew fix or a corrected SRD entry flows into every character that uses it.

### 3.1 Game systems

Arcane Arsenal is a **suite**: each game is its own app inside it, with its own rules engine,
content format, builder, sheets and homebrew editors. You pick the game from a launcher (or a
switcher in the header), and everything below that is the game's own. The games share the
**platform**, not the rules:

| Platform (shared by every game) | Game app (`dnd-5.2` and `brp-uge` first, later `pf2e`, `sf2e`…) |
|---|---|
| Local storage (SQLite), import/export, pack catalog downloads | Its rules engine and data model, written for that game only: AC and spell slots (D&D), d100 skills, hit locations and power points (BRP), TEML proficiency and three actions (PF2e) |
| Launcher/shell, theme, shared UI components (dialogs, lists, steppers, the dice roller) | Its builder, level-up, sheets and play screens |
| Pack storage, import/export, versioning, sharing and permissions | Its pack schemas and content kinds (spells, professions, powers, ancestries…) |
| Homebrew editor *framework*: forms from a schema, live validation, preview | Its editors' fields and design checks (CR calculator, spell damage guidance…) |
| Toolkit library games may use: formula evaluator, dice notation (`2d6`, `1d100`, `1d6+1d4`), modifier breakdowns, resource/track counters | Its effects vocabulary (§5 is the D&D one), converter and fixtures |

Nothing in one game's rules has to fit another game. Each game's engine sits in its own folder
(`Shared/engine/dnd-5.2/`) and depends only on the toolkit, so a game can be built or dropped
without touching the others.

Each pack and each character records its game (`"system": "dnd-5.2"`); a pack can only depend on
packs of the same game, and the platform shows each game only its own packs and characters.

## 4. Content packs

A pack is a folder (stored as one record in the local database, and exported as one `.aapack` file) containing:

```jsonc
// pack.json
{
  "id": "srd-5.2",
  "system": "dnd-5.2",
  "name": "System Reference Document 5.2.1",
  "version": "5.2.1",
  "license": "CC-BY-4.0",
  "attribution": "This work includes material from the System Reference Document 5.2.1 …",
  "readOnly": true,
  "dependsOn": []
}
```

…plus one file per kind: `species`, `classes`, `subclasses`, `backgrounds`, `feats`, `spells`,
`items` (weapons, armor, gear, magic items), `monsters`, `conditions`, `rules` (shared tables
such as multiclass spell slots and the XP table).

A homebrew pack looks the same, with `"dependsOn": ["srd-5.2"]` and `"readOnly": false`.

### IDs

Every entry has a stable ID of the form `pack:kind/slug`, for example `srd:spell/shield` or
`srd:item/shield`. The kind is in the ID because names collide: *Shield* is both a spell and
an item. Characters and other content refer to entries only by ID, so a homebrew subclass works
anywhere an SRD subclass does. A homebrew pack can **add** entries and can **extend** a
list it depends on, for example adding a homebrew spell to `srd:class/wizard`'s spell list. It
cannot edit SRD entries in place; it can copy one and change the copy.

### Example entries

A spell (structured header plus the mechanical parts the sheet uses; the description text is kept as-is):

```jsonc
{
  "id": "srd:spell/fireball",
  "name": "Fireball",
  "level": 3,
  "school": "evocation",
  "castingTime": { "unit": "action" },
  "range": { "feet": 150 },
  "area": { "shape": "sphere", "radius": 20 },
  "components": { "v": true, "s": true, "m": "a ball of bat guano and sulfur" },
  "duration": { "unit": "instantaneous" },
  "lists": ["srd:class/sorcerer", "srd:class/wizard"],
  "save": { "ability": "dex", "onSuccess": "half" },
  "damage": [{ "dice": "8d6", "type": "fire" }],
  "upcast": { "perSlotLevel": { "dice": "1d6" } },
  "text": "A bright streak flashes from you …"
}
```

A class feature using the effects vocabulary (§5). Class table columns are data, too:

```jsonc
// in srd:class/barbarian
"table": {
  "rages":       [2,2,3,3,3,4,4,4,4,4,4,5,5,5,5,5,6,6,6,6],
  "rageDamage":  [2,2,2,2,2,2,2,2,3,3,3,3,3,3,3,4,4,4,4,4],
  "weaponMastery": [2,2,2,3,3,3,3,3,3,4,4,4,4,4,4,4,4,4,4,4]
},
"features": [
  {
    "id": "srd:feature/barbarian-rage",
    "name": "Rage",
    "level": 1,
    "text": "You can imbue yourself with a primal power called Rage …",
    "effects": [
      { "type": "resource", "id": "rage", "name": "Rage", "max": "col.rages",
        "recharge": [{ "on": "short", "amount": 1 }, { "on": "long", "amount": "all" }] },
      { "type": "toggle", "id": "raging", "name": "Raging", "spend": "rage",
        "requires": { "armorNot": "heavy" },
        "effects": [
          { "type": "resistance", "damage": ["bludgeoning", "piercing", "slashing"] },
          { "type": "damageBonus", "attacks": "str-based", "amount": "col.rageDamage" },
          { "type": "advantage", "on": ["check:str", "save:str"] }
        ] }
    ]
  },
  {
    "id": "srd:feature/barbarian-unarmored-defense",
    "name": "Unarmored Defense",
    "level": 1,
    "effects": [
      { "type": "acFormula", "formula": "10 + dex + con", "when": { "armor": "none" }, "shield": true }
    ]
  }
]
```

## 5. Effects vocabulary

This is what makes features *compute* rather than just display. The same effect types are used
for SRD content and homebrew, so homebrew can do anything official content does.

| Effect | Covers |
|---|---|
| `proficiency` | skills, saves, weapons, armor, tools, languages |
| `expertise` | double proficiency on chosen skills or tools |
| `abilityScore` | fixed increase, choose-N increase, set a minimum (e.g. "becomes 19"), raise the max (Epic Boons) |
| `acFormula`, `acBonus` | Unarmored Defense, Mage Armor, natural armor, +1 shields, Defense fighting style |
| `speed`, `sense` | walking/fly/swim/climb speeds, darkvision, blindsight… |
| `resistance`, `immunity`, `vulnerability`, `conditionImmunity` | damage and condition defenses |
| `hpBonus` | flat or per level (e.g. Dwarven Toughness) |
| `resource` | limited uses: max as a formula, recharge on short/long rest or dawn |
| `spellcasting` | ability, progression (full, half, third, pact), spells prepared formula, spell list, focus |
| `grantSpell` | always prepared, known, at will, N per long rest, cast with a resource |
| `attack`, `damageBonus`, `extraAttack`, `weaponMastery` | sheet actions, scaling cantrip/feature dice |
| `advantage`, `disadvantage`, `rollBonus` | on checks, saves, attacks, initiative |
| `choice` | "choose N of these": skills, a fighting style feat, Metamagic, Eldritch Invocations, a species lineage. Each option is itself a list of effects |
| `toggle` | a state the player switches on (Raging, Wild Shape, a stance), optionally spending a resource; its nested effects apply only while it's on |
| `action` | something shown in the Actions list (Bonus Action, Reaction…) with its cost and text |
| `text` | escape hatch: shown on the sheet, not computed. Optional manual counter |

Values that vary are **formulas** in a tiny expression language shared by every client:
numbers, `+ - * /` (division rounds down), `min`, `max`, `floor`, `ceil`, and variables:
`str`…`cha` (modifiers), `score.str`, `pb`, `level` (total), `level.<class>`, `col.<column>`
(the current row of the owning class table), plus dice strings such as `"2d6"`. Any effect can
carry a `when` condition (armor worn, toggle on, level ≥ N, wielding a shield…).

Every computed value keeps a **breakdown** ("AC 16 = 10 + DEX 3 + CON 3, Unarmored Defense").
D&D Beyond shows these on hover, and they're the main debugging tool for homebrew.

The vocabulary will grow while the SRD is encoded. New effect types are added to the schema,
the engine and the conformance fixtures together, and anything that can't be modelled yet uses `text`.

## 6. The rules engines

Each game has its own engine (§3.1), so this choice is made per game. Phase 1 has two: `dnd-5.2`
and `brp-uge`. The D&D engine is the biggest single piece of logic in the project: an effects
interpreter, a formula evaluator, spell-slot and multiclass tables, rests and choice validation.
Keeping two hand-written copies of it (C++ and TypeScript) in sync is what the README already
warns about, and it gets much harder at this size. Options:

| | Option | Pros | Cons |
|---|---|---|---|
| **A** (**chosen**) | **One C++20 engine per game** with no Qt dependency (`Shared/engine/<game>`, plus `Shared/engine/toolkit`, nlohmann/json). Linked natively into Desktop/Mobile through ArcaneCore; compiled to **WebAssembly** (Emscripten) for Web. | Native C++ as you prefer; one source of truth per game; fast everywhere. | Emscripten build step for Web; TS calls it through a thin JSON-in/JSON-out wrapper. Web bundle grows a few hundred KB per game, loaded only when that game is opened. |
| B | **Two engines per game** (C++ and TS) kept equal by a shared conformance suite (§8). | No WASM toolchain; each app is fully native to its stack. | Every rule written twice, for every game; drift is caught by tests, not prevented. |
| C | **One TypeScript engine per game**, run by Web directly and inside Qt through `QJSEngine`. | Simplest single engine; shares types with React. | Rules aren't C++ on desktop/mobile; debugging through QJSEngine is clumsier. |

Whichever we choose, every game's engine has the same API: `computeSheet(character, packs) → sheet`
and `availableChoices(character, packs) → options`, both pure functions over JSON. The
platform only ever calls those two.

## 7. Converters, storage and homebrew

### 7.1 SRD converter (`tools/srd-convert`)

Same approach as Lone Wolf: generate data once, commit it, and fix mistakes in hand-written
files rather than editing the output. The converter is a dev-only Python (uv) project; only
its output, `Shared/packs/srd-5.2/`, ships.

- **Two independent readings.** The primary input is a community Markdown edition of the
  SRD (`sources/srd-5.2.1-markdown`, CC-BY-4.0, pinned to a commit): cleaned by hand, with
  HTML tables that keep their structure. The official PDF is read independently (PyMuPDF with
  fonts and positions; dev-only, AGPL, never shipped). The PDF reader alone wasn't accurate
  enough (anchored frames out of order, line-broken words, wrapped table cells), but it is a
  good check.
- **Cross-check** (`srd.crosscheck`): every section parser runs on both. Structured fields
  must match exactly; text is compared word by word; every Markdown table row must appear in
  the PDF text with its cells in order; entries the PDF reader can't structure are checked
  sentence by sentence against the PDF text. Each difference is reviewed against the PDF and
  recorded in `crosscheck-reviewed.json` with the source to ship. This is also the **licence
  guard**: it caught Player's Handbook wording in the Markdown's Telekinesis, which isn't SRD
  text and doesn't ship (pending a clarification asked of D&D Beyond).
- **Parsers per section**: spells, classes (core traits, the features table as per-level
  columns, `Level N: Feature` features, spell lists, option groups) and subclasses, species,
  backgrounds, feats, equipment; next the rules glossary and conditions, magic items and
  monster stat blocks.
- **Hand-written files** (`annotations/`): `text-fixes.json` records every edit to SRD text
  (CC-BY-4.0 requires indicating changes; the list ships in `pack.json` as `changes`), and the
  per-feature `effects` (§5). Turning "you regain one expended use when you finish a Short
  Rest" into effects is interpretation, so it's done by hand and reviewed. This is the bulk of
  the SRD work.
- **Checks** (`srd.build`, `uv run pytest`): the build refuses to write while the cross-check
  has unreviewed differences; every `srd:` reference must resolve; counts and spot values
  read off the SRD are tested; the committed pack must match a fresh build. Places where the
  SRD contradicts itself are recorded where they're resolved (for example, two spells whose
  headers name classes whose spell-list tables omit them: lists are the union).

### 7.2 Storage and distribution: local-first, no server required

Arcane Arsenal must keep working **forever, with no internet and no servers**, even if the
project's website disappears. Everything a user makes lives on their own device. The only
online part is downloading packs, and even that has an offline alternative.

**On the device**

- **SQLite** in every client: Qt's built-in SQLite driver on desktop and mobile, and SQLite
  compiled to WebAssembly with browser storage (OPFS) in the web app. One shared schema
  (`Shared/storage/schema.sql`), so every client stores the same thing:
  - `characters`: `id` (UUID), `system`, `name`, `build` (choices JSON), `state` (play-state
    JSON), `packs`, `created_at`, `updated_at`. The game app defines the JSON; the table
    doesn't change when a game is added.
  - `packs`: every installed pack (built-in, downloaded or homebrew) with its manifest, version
    and content.
  - Later: `campaigns`, `adventures`, `game_definitions` (BRP), all in the same pattern.
- No accounts and no sign-in. The device is the user's.
- **Built-in packs ship inside the app** (SRD 5.2.1, BRP UGE), so a fresh install works offline
  immediately.

**Sharing without a server**

Everything exports to a single bundle file and imports back with a preview. The same files
are the backup system. The bundle format, ownership rules and the path from files to LAN
sharing and the hub are in §7.5.

**Downloading packs**

- A **pack catalog** is a static `index.json` plus pack files, hosted on any free static host
  (GitHub Releases/Pages, Cloudflare Pages). No database, no server code, so it costs nothing
  and can't "go down" in a way that breaks installed apps. Packs are versioned and carry a
  checksum (later a signature) so the app can verify them.
- The app checks the catalog only when asked. If the catalog is gone, nothing breaks: users
  keep what they have and can still import pack files by hand.

**Community hub (later, optional)**

See §7.5. The apps work the same with or without it.

**The existing Supabase code** (schema, sign-in pages, Qt REST client) is removed in M0; it
stays in git history if the community service ever uses Supabase.

**Why not run Supabase inside the app?** Supabase is a set of server programs (Postgres, an
auth server, a REST server and more) normally run in Docker. That can't be embedded in a phone
app or a web page, and would be heavy on laptops. SQLite gives the same "real database" on
every device, with no setup for the user.

### Clients and devices

| Device | App | Offline | Notes |
|---|---|---|---|
| Windows / Linux / macOS laptops | Qt desktop (native C++) | Yes | Main app |
| Android phones and tablets | Qt mobile | Yes | APK can be side-loaded for free; Play Store optional |
| iPhone / iPad | **Web app, installed as a PWA** ("Add to Home Screen") | Yes, after first load | A native iOS build needs an Apple developer account ($99/year) and App Store/TestFlight review; the PWA avoids that. Qt iOS remains possible later |
| Anything else with a browser | Web app | Yes, after first load | Hosted as static files for free; no backend |

The web app becomes a fully offline **PWA**: a service worker caches the app, the engines
(WASM) and the built-in packs; data lives in its local SQLite. Hosting it is the same free
static hosting as the pack catalog.

### 7.3 D&D homebrew editors

Forms generated from the schema, with live validation and a live preview of a character using
the content. Packs import and export as `.json` files.

| Editor | Design help (from PHB/DMG methods, written in our own words) |
|---|---|
| Spell | DMG "Creating a Spell": damage expected by spell level, area and save vs attack, upcasting |
| Background | SRD 5.2.1 "Creating a Background" (in the SRD itself, p. 192) |
| Feat | Structure of SRD feats: category, prerequisites, level |
| Subclass | Must place features at the parent class's subclass levels; shows how SRD subclasses spend those levels |
| Species and lineages | Size, speed, traits, and sub-options such as the SRD's elven lineages or fiendish legacies (a `choice` inside the species); shows how SRD species compare |
| Class | Hit die, proficiencies, 20-level feature table, spellcasting progression; heaviest checks |
| Magic item | DMG "Creating a Magic Item": rarity, attunement, charges |
| Monster | DMG "Creating a Creature": a CR calculator from HP, AC, damage and attack/save bonus |

The DMG has no section on homebrew classes, subclasses or species, so those editors check
*structure* (complete level table, features at valid levels, formulas that evaluate) and show
SRD comparisons, rather than enforce a balance formula.

### 7.4 The BRP app: design your own TTRPG

BRP isn't one game. It's a toolkit of core rules plus many optional ones, and the GM chooses
which to use before play (the document says so in its introduction, and Chapter 9 lists every
optional rule). So the BRP app has three layers:

| Layer | What it holds | Who edits it |
|---|---|---|
| **BRP rules** (`brp-uge` pack, read-only) | Characteristics (STR, CON, SIZ, INT, POW, DEX, CHA) and derived values; d100 resolution with critical, special and fumble; skills and base chances; professions; the five power types (magic, mutations, psychic abilities, sorcery, superpowers); combat; spot rules; equipment; creatures; every optional rule | Converted from the ORC document |
| **Game definition** (a homebrew pack, e.g. `veyralis`) | Name and genre; power level (normal, heroic, epic, superhuman); which optional rules are on (hit locations, fatigue, sanity, allegiance, passions…); how characteristics are generated; the skill list (rename, add, remove, categories); professions, cultures/species, which power types exist and their content (spells, mutations…); equipment, creatures, setting text | The game's designer, in the **game designer** editor |
| **Characters, adventures, campaigns** | Characters built and played under one game definition | Players and the GM |

The BRP engine reads the game definition to decide which rules apply: a character in a game
with hit locations gets per-location HP on its sheet; a game without powers has no powers step
in its builder. **Veyralis is the demo**: the user designs it in the game designer, which tests
every layer end to end.

**Converter (`tools/brp-convert`)**: the ORC document comes as RTF as well as PDF, and the RTF
is far easier. It marks every heading level (130 chapter-level headings, 751 sections, 134
subsections) and every table (about 1,600 table rows), so the parser reads structure directly
instead of guessing from fonts. As with the SRD, structured mechanics (a skill's base chance,
a power's cost, an optional rule's effect on the sheet) come from hand-written annotations,
and the text is kept verbatim.

### 7.5 Sharing and connectivity: building toward the hub

**End goal:** a website hub where the community publishes and downloads homebrew, games,
adventures and characters (in the spirit of DriveThruRPG for open content), and apps that
connect to it, and to each other over local Wi-Fi, *when available and allowed*. The apps
always stay fully usable offline.

Each step below adds a new way to *move* things. None of them changes what the things are, so
the format and data rules are fixed now and the transports are added later.

#### Fixed from M0 (cheap now, expensive to retrofit)

1. **One bundle format for everything.** A `.aa` bundle (zip) holds a `manifest.json` and the
   content, plus any images. The same file is used for file export, OS share sheets, LAN
   transfer, the catalog and the hub. Manifest fields:
   - `kind` (character, pack, game definition, campaign, adventure), `system`, `id`, `version`
   - `author` (see 3), `license` and `attribution` (required for SRD/ORC-derived content, and
     what lets the hub show licensing correctly)
   - `dependsOn`: other bundles by `id` and minimum version, so a campaign can say it needs
     the GM's homebrew pack
   - `sha256` of the content, so a copy can be checked at any time
2. **Records are sync-ready.** Every object has a UUID, a version number that increases on each
   save, `updated_at`, an `origin` (made here / imported from file / LAN / catalog / hub, with
   the source), and deletes leave a tombstone. Later transports can then ask "what's new
   since version N?" without a migration.
3. **Local author identity, no account.** On first run the app creates an author ID and a
   display name, and from M5 a signing key pair (Ed25519, libsodium in C++ and WASM). Bundles
   are signed by their author. Updates can then be trusted over LAN or the hub ("this is a
   newer version of the pack you have, from the same author") without a central login. A future
   hub account just *links* to this key.
4. **One owner per object.** Whoever made a character, pack or campaign is the only one who
   edits it. Everyone else holds a **snapshot**, which an import of a newer version updates,
   and can make their own copy if they want to change it. This rule means there's never a merge
   conflict, and it keeps sharing simple on every transport:
   - Player → GM: the player shares a character snapshot; the GM's campaign roster shows the
     latest one received.
   - GM → players: the GM shares a campaign bundle, with its `dependsOn` packs included or
     offered.
5. **One network gate.** All network access goes through a single platform module, with one
   setting per feature (pack catalog, hub, LAN) and a master **Offline mode** switch. The
   default on first run is offline, and the app asks before its first connection. No other
   code may open a connection; a build check enforces this (for example, Qt's
   `QNetworkAccessManager` and the browser's `fetch` are only allowed inside that module).
6. **Share / Receive is one UI.** "Share…" picks what (with its dependencies) and then how.
   "Receive" shows a preview: what it is, the author, the version compared with what you have,
   missing dependencies, licence. Then you import. The "how" list grows over time; the screens don't.

#### Transports, added in order

| When | Transport | Notes |
|---|---|---|
| M0–M4 | **File** export/import | Desktop and laptop: files, USB sticks, email, Discord |
| M5 | **OS share sheet** | Phones and tablets share a bundle through the system sheet, which already offers AirDrop (Apple), Quick Share (Android), messaging apps and cloud drives. That covers phones at the table with no work from us. Small bundles such as a character can also be shown as a **QR code** |
| M5 | **Pack catalog** | Static `index.json` plus bundles on free static hosting (§7.2). Read-only, so effectively a mini hub. Signed bundles |
| After phase 1 | **LAN session** | The GM's app opens a session, and players join by scanning a QR code. Discovery uses mDNS on the local network. Players can send character snapshots and receive the campaign and packs. Native Qt apps can do this directly. **Web-app players need a design spike:** a browser can't discover devices or accept connections, and a page loaded over HTTPS can't call a plain-HTTP address on the LAN. One likely answer is for the GM's app to serve the web app itself on the LAN |
| Later | **Hub** | A website plus an API that accepts and serves the *same* bundles. Accounts are linked to author keys; browse, search, ratings, updates for things you've downloaded. Needs a licence declaration on upload and a report/takedown process, because users will try to upload non-open content |

Each transport is just another source or destination for bundles. The rest of the app (import
preview, ownership, versions) is already in place when it arrives.

## 8. Testing

- **Schema validation** of every pack, in CI and in the editors.
- **Conformance fixtures** (`Shared/fixtures/<game>/`): a character's choices plus the expected
  sheet, for example "Barbarian 5 with DEX 16 and CON 18, raging, no armor → AC 17, rage damage
  +2, 2 attacks, resistant to bludgeoning/piercing/slashing", or a BRP character whose damage
  modifier and hit points come from STR + SIZ and CON + SIZ. Every engine build runs them;
  under option B both engines must pass the same files.
- **Fuzz**: build random valid characters at every level, with every class and subclass for D&D
  (including multiclass and homebrew), and under random combinations of optional rules for BRP.
  Every computed value must evaluate, and no choice can be left unresolvable. This is the Lone
  Wolf play-through test applied to characters.

## 9. Decisions and open questions

**Decided (2026-11-25):**
- Engines: **option A**, one C++20 engine per game, compiled to WebAssembly for the web app.
- **Local-first, fully offline, no required server** (§7.2). Supabase is dropped.
- Connectivity grows toward a community hub through the fixed bundle format and transports in §7.5.
  Phase 1 ships with file sharing only; LAN sessions and the hub come later.
- **Dice: both.** Every roll on the sheet can be clicked to roll in the app (with the result
  and breakdown shown) or ignored by players using real dice. Results entered by hand are
  accepted anywhere a roll is asked for (HP at level-up, rolled ability scores). A setting picks
  the default per user, and the animated roller is shared by all games.
- **No release until D&D + homebrew and BRP are fully working.** Quality over speed, so the
  order inside phase 1 follows the milestones and both clients advance together.
- Veyralis is built by the user in the BRP game designer at their own pace; it doesn't gate
  the other milestones.
- **User-facing game names avoid publishers' trademarks** (decided while building M0): "Fifth
  Edition · 5E compatible", as the SRD's legal notice allows, and "Universal Game Engine ·
  Powered by BRP", the credit Chaosium asks ORC users to give. Internal IDs (`dnd-5.2`,
  `brp-uge`) and these design docs are unaffected.
- **The web build ships a strict Content-Security-Policy** (`connect-src 'self'`, no eval), so
  the browser itself blocks any connection the network gate didn't approve. Fonts and other
  assets are bundled; nothing is loaded from a CDN.

No open questions block M0.

## 10. Milestones

Each milestone ends with something usable.

**M0 — Platform.** ✅ Done 2026-11-25 (branch `m0-platform`). Remove the Supabase code; local SQLite storage with the shared schema in Qt
and web; pack and character schemas; the sync-ready record fields, local author ID, `.aa`
bundle format with file export/import and the Receive preview, and the network gate (offline by
default) from §7.5; shared C++ toolkit (formula
evaluator, dice notation, breakdowns) with its WebAssembly build wired into the web app;
conformance-fixture runner; the app shell with a game launcher; attribution/licences screen.

**M1 — D&D data.** SRD converter for classes, subclasses, species, backgrounds, feats, spells,
equipment and conditions, with annotations for every class, species and feat feature. Magic
items and monsters are converted as text and structured stats only (they don't affect sheets yet).

**M2 — D&D characters, end to end.** Builder (species → background → class → abilities with
standard array / point buy / rolling → choices → equipment), level-up including multiclassing,
and a playable sheet: HP, temp HP, hit dice, short/long rests, spell slots, prepared spells,
resources, toggles, conditions, death saves, inventory and attunement. Desktop and web advance together. Fuzz test green across all classes 1–20.

**M3 — BRP rules and characters.** BRP converter and engine; a built-in sample game definition
using the core rules; builder and playable sheet driven by the definition's optional rules.
This is the second game on the platform, so anything D&D-shaped that leaked into the platform
shows up here, before the homebrew framework is built on it.

**M4 — Homebrew.** The shared editor framework, then:
- **D&D editors**, in this order: spell, background, feat, subclass, species and lineages,
  magic item, monster (with CR calculator), class.
- **BRP game designer**: optional rules, characteristics, skills, professions, cultures, powers,
  equipment, creatures. **Veyralis** is built in it as the demo.

**M5 — The table.** Android build, PWA install and offline polish; OS share sheet and QR codes;
bundle signing; the pack catalog (static hosting). Phase 1 release after M5.

**M6 — Adventures and campaigns.** For both games: campaign and adventure tools (DMG chapters
4–5 and BRP's gamemastering chapter as reference), encounters with SRD, BRP and homebrew creatures.

**Later.** Further games one at a time, likely Pathfinder 2e and Starfinder 2e first (both ORC),
then the others in §1 once their licences are checked. Each is a new engine, pack and converter,
sheets and editors; the platform is reused. LAN sessions and the community hub (§7.5).
