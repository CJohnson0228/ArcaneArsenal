import { Link, useParams } from 'react-router'
import { useLoad, useServices, useVersion } from '@/app/services'
import { gameById } from '@/games'
import { classes, species } from '@/rules/srd'

const nameOf = (list: { id: string; name: string }[], id: unknown) =>
  list.find((x) => x.id === id)?.name ?? ''

export function CharactersPage() {
  const { gameId = '' } = useParams()
  const { library } = useServices()
  const version = useVersion(library, 'characters')
  const { data: characters, error } = useLoad(() => library.characters(gameId), [gameId, version])
  const game = gameById(gameId)

  return (
    <section className="flex flex-col gap-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <Link to="/" className="text-sm text-stone-400 hover:text-amber-400">
            ‹ Games
          </Link>
          <h1 className="font-display text-3xl">{game.name}</h1>
        </div>
        <Link
          to={`/games/${gameId}/new`}
          className="rounded bg-amber-500 px-4 py-2 font-semibold text-stone-950 hover:bg-amber-400"
        >
          New character
        </Link>
      </div>

      {error && <p className="text-red-400">{error}</p>}
      {characters?.length === 0 && <p className="text-stone-400">No characters yet.</p>}

      <ul className="grid gap-3 sm:grid-cols-2">
        {characters?.map((c) => (
          <li key={c.id}>
            <Link
              to={`/characters/${c.id}`}
              className="block rounded-lg border border-stone-800 bg-stone-900 p-4 hover:border-amber-500/60"
            >
              <div className="flex items-baseline justify-between gap-2">
                <span className="font-semibold">{c.name}</span>
                {!library.isMine(c) && (
                  <span className="text-xs text-stone-500">from {c.owner_name || 'someone'}</span>
                )}
              </div>
              <div className="text-sm text-stone-400">
                Level {Number(c.build.level ?? 1)} {nameOf(species, c.build.speciesId)}{' '}
                {nameOf(classes, c.build.classId)}
              </div>
            </Link>
          </li>
        ))}
      </ul>
    </section>
  )
}
