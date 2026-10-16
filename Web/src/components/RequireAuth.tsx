import { useAtomValue } from 'jotai'
import { Navigate, Outlet, useLocation } from 'react-router'
import { authReadyAtom, sessionAtom } from '@/state/auth'

export function RequireAuth() {
  const ready = useAtomValue(authReadyAtom)
  const session = useAtomValue(sessionAtom)
  const location = useLocation()

  if (!ready) return <p className="p-8 text-stone-400">Loading…</p>
  if (!session) return <Navigate to="/sign-in" replace state={{ from: location }} />
  return <Outlet />
}
