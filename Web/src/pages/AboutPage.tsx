import { useLoad, useServices, useVersion } from '@/app/services'

const SOFTWARE = [
  { name: 'React', licence: 'MIT', url: 'https://react.dev' },
  {
    name: 'SQLite (sqlite-wasm)',
    licence: 'Public domain',
    url: 'https://sqlite.org/copyright.html',
  },
  { name: 'nlohmann/json', licence: 'MIT', url: 'https://github.com/nlohmann/json' },
  { name: 'miniz', licence: 'MIT', url: 'https://github.com/richgel999/miniz' },
  { name: 'PicoSHA2', licence: 'MIT', url: 'https://github.com/okdshin/PicoSHA2' },
  { name: 'Tailwind CSS', licence: 'MIT', url: 'https://tailwindcss.com' },
  {
    name: 'Cinzel font',
    licence: 'SIL Open Font License 1.1',
    url: 'https://github.com/NDISCOVER/Cinzel',
  },
]

export function AboutPage() {
  const { library } = useServices()
  const version = useVersion(library, 'packs')
  const { data: packs } = useLoad(() => library.packs(), [version])

  return (
    <section className="flex max-w-3xl flex-col gap-4">
      <h1 className="font-display text-3xl">About &amp; licences</h1>
      <p className="text-stone-400">
        Arcane Arsenal only includes openly licensed game content. Content you create or import
        belongs to its author.
      </p>
      <h2 className="font-display text-xl text-amber-400">Game content</h2>
      {packs
        ?.filter((p) => p.builtin || p.attribution)
        .map((p) => (
          <div key={p.id} className="rounded-lg border border-stone-800 bg-stone-900 p-4">
            <div className="font-semibold">
              {p.name} · {p.license}
            </div>
            <p className="mt-1 text-sm text-stone-400">{p.attribution}</p>
          </div>
        ))}
      <h2 className="font-display text-xl text-amber-400">Software</h2>
      <ul className="text-sm">
        {SOFTWARE.map((s) => (
          <li key={s.name}>
            {s.name}: {s.licence} ({s.url})
          </li>
        ))}
      </ul>
    </section>
  )
}
