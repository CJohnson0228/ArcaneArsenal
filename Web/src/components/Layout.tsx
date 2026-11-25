import { Link, NavLink, Outlet } from 'react-router'
import { useServices, useVersion } from '@/app/services'

const navClass = ({ isActive }: { isActive: boolean }) =>
  `rounded px-3 py-1 text-sm hover:bg-stone-800 ${isActive ? 'text-amber-400' : 'text-stone-300'}`

export function Layout() {
  const { gate, library } = useServices()
  useVersion(gate)

  return (
    <div className="min-h-dvh">
      <header className="border-b border-stone-800 bg-stone-900/80">
        <div className="mx-auto flex max-w-5xl flex-wrap items-center gap-2 px-4 py-3">
          <Link to="/" className="font-display text-xl tracking-wide text-amber-400">
            Arcane Arsenal
          </Link>
          <span className="flex-1" />
          {gate.settings.offline && <span className="px-2 text-sm text-stone-500">Offline</span>}
          <NavLink to="/receive" className={navClass}>
            Receive…
          </NavLink>
          <NavLink to="/settings" className={navClass}>
            Settings
          </NavLink>
          <NavLink to="/about" className={navClass}>
            About
          </NavLink>
        </div>
      </header>
      {!library.persistent && (
        <p className="bg-red-950/60 px-4 py-2 text-center text-sm text-red-200">
          This browser isn’t letting Arcane Arsenal save data, so everything will be lost when you
          close the page. Export your characters to keep them, or try another browser.
        </p>
      )}
      <main className="mx-auto max-w-5xl px-4 py-8">
        <Outlet />
      </main>
    </div>
  )
}
