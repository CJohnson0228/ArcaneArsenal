import { Link } from 'react-router'
import { GAMES } from '@/games'

export function LauncherPage() {
  return (
    <section className="flex flex-col gap-6">
      <h1 className="font-display text-3xl">Choose a game</h1>
      <ul className="grid gap-4 sm:grid-cols-2">
        {GAMES.map((game) => {
          const body = (
            <>
              <div
                className={`font-display text-2xl ${game.available ? 'text-amber-400' : 'text-stone-500'}`}
              >
                {game.name}
              </div>
              <div className="text-sm text-stone-400">{game.subtitle}</div>
              <p className={`mt-2 ${game.available ? '' : 'text-stone-500'}`}>{game.description}</p>
              {!game.available && <p className="mt-3 text-sm text-stone-500 italic">Coming soon</p>}
            </>
          )
          return (
            <li key={game.id}>
              {game.available ? (
                <Link
                  to={`/games/${game.id}`}
                  className="block h-full rounded-lg border border-stone-800 bg-stone-900 p-5 hover:border-amber-500/60"
                >
                  {body}
                </Link>
              ) : (
                <div className="h-full rounded-lg border border-stone-800 bg-stone-900 p-5">
                  {body}
                </div>
              )}
            </li>
          )
        })}
      </ul>
    </section>
  )
}
