import { useAtomValue } from 'jotai'
import { Link, Outlet } from 'react-router'
import { supabase } from '@/lib/supabase'
import { sessionAtom } from '@/state/auth'

export function Layout() {
  const session = useAtomValue(sessionAtom)

  return (
    <div className="min-h-dvh">
      <header className="border-b border-stone-800 bg-stone-900/80">
        <div className="mx-auto flex max-w-5xl items-center gap-4 px-4 py-3">
          <Link to="/" className="font-display text-xl tracking-wide text-amber-400">
            Arcane Arsenal
          </Link>
          <span className="flex-1" />
          {session && (
            <>
              <span className="hidden text-sm text-stone-400 sm:inline">{session.user.email}</span>
              <button
                type="button"
                className="rounded px-3 py-1 text-sm text-stone-300 hover:bg-stone-800"
                onClick={() => supabase.auth.signOut()}
              >
                Sign out
              </button>
            </>
          )}
        </div>
      </header>
      <main className="mx-auto max-w-5xl px-4 py-8">
        <Outlet />
      </main>
    </div>
  )
}
