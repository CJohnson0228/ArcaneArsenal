import { useEffect, useState } from 'react'
import { Link } from 'react-router'
import { type CharacterRow, listCharacters } from '@/api/characters'
import { classes, species } from '@/rules/srd'

const nameOf = (list: { id: string; name: string }[], id: string | null) =>
  list.find((x) => x.id === id)?.name ?? ''

export function CharactersPage() {
  const [characters, setCharacters] = useState<CharacterRow[] | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    listCharacters()
      .then(setCharacters)
      .catch((e: Error) => setError(e.message))
  }, [])

  return (
    <section className="flex flex-col gap-6">
      <div className="flex items-center justify-between">
        <h1 className="font-display text-3xl">Your characters</h1>
        <Link
          to="/characters/new"
          className="rounded bg-amber-500 px-4 py-2 font-semibold text-stone-950 hover:bg-amber-400"
        >
          New character
        </Link>
      </div>

      {error && <p className="text-red-400">{error}</p>}
      {!characters && !error && <p className="text-stone-400">Loading…</p>}
      {characters?.length === 0 && <p className="text-stone-400">No characters yet.</p>}

      <ul className="grid gap-3 sm:grid-cols-2">
        {characters?.map((c) => (
          <li key={c.id}>
            <Link
              to={`/characters/${c.id}`}
              className="block rounded-lg border border-stone-800 bg-stone-900 p-4 hover:border-amber-500/60"
            >
              <div className="font-semibold">{c.name}</div>
              <div className="text-sm text-stone-400">
                Level {c.level} {nameOf(species, c.species_id)} {nameOf(classes, c.class_id)}
              </div>
            </Link>
          </li>
        ))}
      </ul>
    </section>
  )
}
