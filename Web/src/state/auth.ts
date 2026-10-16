import type { Session } from '@supabase/supabase-js'
import { atom } from 'jotai'

/** Current Supabase session, kept in sync by <AuthSync />. */
export const sessionAtom = atom<Session | null>(null)

/** False until the initial session lookup finishes (avoids a sign-in flash on reload). */
export const authReadyAtom = atom(false)
