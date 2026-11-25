# Arcane Arsenal

A suite of tabletop RPG apps for openly licensed games: create, edit and play characters (and
later adventures and campaigns), with homebrew built into each game's rules. Phase 1:

- **Fifth Edition** (SRD 5.2.1, 5E compatible), with homebrew
- **Universal Game Engine** (Powered by BRP, ORC licence): design your own TTRPG

It is **local-first**: everything works offline, data stays on the device, and people share by
exchanging `.aa` files. Nothing connects to the internet unless the user allows it. See
[docs/DESIGN.md](docs/DESIGN.md) for the design and milestones.

```
Desktop/          Qt 6 / QML desktop app (C++20, CMake)
Mobile/           Qt 6 / QML app for Android (also runs on desktop for testing)
Web/              React 19 + TypeScript + Vite, Tailwind 4: installable, offline web app
Shared/
  engine/         Plain C++20 core, no Qt: formulas, dice, .aa bundles, import rules.
                  Linked natively by the Qt apps, compiled to WebAssembly for the web app
  qt/             ArcaneCore: Qt storage (SQLite), network gate, bundles, shared QML
  storage/        SQLite schema (migrations) used by every client
  schema/         JSON Schemas for the bundle format
  fixtures/       Conformance cases every build of the core must pass
  data/           Built-in rules data and pack list
sources/          Openly licensed source documents (SRD 5.2.1, BRP ORC document)
tools/            Checks and the SRD converter (dev-only)
```

### How the three apps share one rules engine

The game rules are written once, in C++ (`Shared/engine`). The Qt desktop and mobile apps
link that code directly. The web app is still a normal React + Vite app for its screens, but it
doesn't reimplement the rules in TypeScript: Emscripten compiles the same C++ to a WebAssembly
module, which React calls through a thin wrapper (`Web/src/core`). So every app computes the
same results from the same code, and the shared fixtures in `Shared/fixtures` check that.

There is no server and no account. Desktop and mobile store data in SQLite through Qt; the web
app stores it in SQLite compiled to WebAssembly, saved in the browser's private file storage
(OPFS).

## Prerequisites

- **Qt 6.8+** with Quick, QuickControls2, Network and Sql, plus **CMake ≥ 3.22** and Ninja
- **Node 20.19+ / 22.12+** and npm
- **Emscripten** for the web app's WebAssembly core (Arch: `pacman -S emscripten`)
- Internet access the first time CMake configures, to fetch pinned dependencies
  (nlohmann/json, miniz, PicoSHA2, doctest)

## Shared C++ core

```sh
cd Shared/engine
cmake --preset debug && cmake --build --preset debug   # ASan/UBSan debug build
ctest --preset debug                                    # unit tests + shared fixtures
cmake --preset wasm && cmake --build --preset wasm      # WebAssembly (the web app does this for you)
```

## Desktop

```sh
cd Desktop
cmake --preset debug && cmake --build --preset debug
./build/debug/arcane-arsenal
ctest --test-dir build/debug                            # Qt tests + network gate check
```

`ARCANE_DATA_DIR=<dir>` puts the library somewhere else (handy for testing). With
`QT_QPA_PLATFORM=offscreen ARCANE_DEV_SHOTS=<dir>`, the app saves a PNG of each main screen
and quits.

## Mobile

Same as Desktop for a desktop test run (`cd Mobile && cmake --preset debug ...`). Android builds
use a Qt for Android kit (Qt Creator is easiest).

## Web

```sh
cd Web
npm install
npm run dev          # builds the WebAssembly core first; http://localhost:5173
npm run test:run     # vitest (core fixtures via WebAssembly, storage, bundles)
npm run lint && npm run format:check
npm run build        # production build, with a strict Content-Security-Policy
```

The web app stores its library in the browser (SQLite in the Origin Private File System). One
tab at a time owns it; a second tab waits until the first closes.

## Rules for contributors

- **No network access outside the gates.** Qt: only `Shared/qt/src/networkgate.*`. Web: only
  `Web/src/net/`. `tools/check-network-gate.sh` (run by CTest) and ESLint enforce this.
- **Never edit a shipped migration** in `Shared/storage/migrations`; add the next number.
- **Only openly licensed content ships.** The PHB/DMG are rules references only and are
  git-ignored. See docs/DESIGN.md §1.

## Attribution

This work includes material from the System Reference Document 5.2.1 ("SRD 5.2.1") by Wizards
of the Coast LLC, available at https://www.dndbeyond.com/srd. The SRD 5.2.1 is licensed under
the Creative Commons Attribution 4.0 International License, available at
https://creativecommons.org/licenses/by/4.0/legalcode.

Basic Roleplaying: Universal Game Engine material is © Chaosium Inc. and used under the ORC
License (www.chaosium.com/orclicense). Powered by BRP.
