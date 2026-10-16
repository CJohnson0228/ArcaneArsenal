import { useSetAtom } from 'jotai'
import { useEffect } from 'react'
import { supabase } from '@/lib/supabase'
import { authReadyAtom, sessionAtom } from '@/state/auth'

/** Mirrors Supabase auth state into Jotai. Render once near the root. */
export function AuthSync() {
  const setSession = useSetAtom(sessionAtom)
  const setReady = useSetAtom(authReadyAtom)

  useEffect(() => {
    supabase.auth.getSession().then(({ data }) => {
      setSession(data.session)
      setReady(true)
    })
    const { data } = supabase.auth.onAuthStateChange((_event, session) => setSession(session))
    return () => data.subscription.unsubscribe()
  }, [setSession, setReady])

  return null
}
