# Arcane Arsenal

A multi-platform D&D character builder (SRD 5.2 / 2024 rules) backed by Supabase.

```
Desktop/   Qt 6 / QML desktop app (C++20, CMake)
Mobile/    Qt 6 / QML app for Android & iOS (also runs on desktop for quick testing)
Web/       React 19 + TypeScript + Vite, Tailwind v4, React Router 7, Jotai, Vitest
Shared/
  data/srd-5.2/   Rules data as JSON (classes, species, backgrounds). Used by every client
  qt/             ArcaneCore: C++ model, rules, Supabase REST client and shared QML
                  (QML module `ArcaneArsenal.Core`), used by Desktop + Mobile
supabase/
  migrations/     Postgres schema: profiles, characters, RLS (owner-only)
```

Rules formulas exist twice: `Shared/qt/src/rules.cpp` and `Web/src/rules/srd.ts`.
Keep them in sync. `Web/src/rules/srd.test.ts` covers the expected values.

## Prerequisites

- Qt 6.8+ with Quick, QuickControls2 and Network (6.12 detected), plus **CMake ≥ 3.22** and Ninja
- **Node 20.19+ / 22.12+** and npm (or pnpm)
- **Supabase CLI** and Docker for the local stack (or a hosted Supabase project)

## Supabase

```sh
supabase init          # run in the repo root; creates supabase/config.toml and keeps migrations/
supabase start         # local stack; prints the API URL and anon/publishable key
supabase db reset      # applies supabase/migrations
```

For a hosted project: `supabase link --project-ref <ref>` then `supabase db push`.

## Web

```sh
cd Web
cp .env.example .env.local   # fill in VITE_SUPABASE_URL / VITE_SUPABASE_ANON_KEY
npm install
npm run dev                  # http://localhost:5173
npm run test                 # vitest
npm run lint && npm run format:check
npm run gen:types            # regenerate src/lib/database.types.ts from the local DB
```

## Desktop

```sh
cd Desktop
cmake --preset debug -DARCANE_SUPABASE_ANON_KEY=<key>
cmake --build --preset debug
./build/debug/arcane-arsenal
```

The URL and key are compiled in from CMake cache vars (`ARCANE_SUPABASE_URL`, default
`http://127.0.0.1:54321`, and `ARCANE_SUPABASE_ANON_KEY`). At runtime the environment
variables with the same names override them. To avoid passing `-D` every time, put the key in
a git-ignored `CMakeUserPresets.json`.

## Mobile

Same as Desktop for a desktop test run (`cd Mobile && cmake --preset debug ...`). To build for
devices, use a Qt for Android / iOS kit (Qt Creator is easiest). On a device, `127.0.0.1`
points at the phone itself, so set `ARCANE_SUPABASE_URL` to your machine's LAN IP or a hosted
project. The Android emulator reaches the host at `10.0.2.2`.

## Known gaps / next steps

- Qt client: no token refresh or session persistence yet (see TODOs in `supabaseclient.h`)
- Rules data is a starting subset: no class features, species traits, spells, feats or equipment yet
- Background ability score increases and the point-buy/standard array aren't implemented

SRD 5.2 attribution: see `Shared/data/srd-5.2/README.md`.
