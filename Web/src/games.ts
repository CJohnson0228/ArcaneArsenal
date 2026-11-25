// The games in the suite. Mirrors Theme.games in Shared/qt/qml/Theme.qml.
// User-facing names avoid publishers' trademarks: the SRD allows "5E compatible", and Chaosium
// asks ORC users to credit "Powered by BRP". Internal IDs are unaffected.
export interface Game {
  id: string
  name: string
  subtitle: string
  description: string
  available: boolean
}

export const GAMES: Game[] = [
  {
    id: 'dnd-5.2',
    name: 'Fifth Edition',
    subtitle: 'SRD 5.2.1 · 2024 rules · 5E compatible',
    description:
      'Build, level and play fifth-edition characters, with homebrew species, classes, spells and more.',
    available: true,
  },
  {
    id: 'brp-uge',
    name: 'Universal Game Engine',
    subtitle: 'Powered by BRP · d100',
    description:
      'Design your own tabletop RPG in any genre, then create and play characters in it.',
    available: false,
  },
]

export const gameById = (id: string): Game =>
  GAMES.find((g) => g.id === id) ?? {
    id,
    name: id,
    subtitle: '',
    description: '',
    available: false,
  }
