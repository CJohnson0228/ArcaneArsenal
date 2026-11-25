import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useState,
  useSyncExternalStore,
} from 'react'
import type { Core } from '@/core'
import type { NetworkGate } from '@/net/gate'
import type { Library } from '@/storage/library'

export interface Services {
  library: Library
  core: Core
  gate: NetworkGate
}

const ServicesContext = createContext<Services | null>(null)
export const ServicesProvider = ServicesContext.Provider

export function useServices(): Services {
  const services = useContext(ServicesContext)
  if (!services) throw new Error('useServices outside <ServicesProvider>')
  return services
}

/** A number that changes whenever `target` fires `event`; use it as an effect dependency. */
export function useVersion(target: EventTarget, event = 'change'): number {
  const [version, setVersion] = useState(0)
  const subscribe = useCallback(
    (notify: () => void) => {
      const handler = () => {
        setVersion((v) => v + 1)
        notify()
      }
      target.addEventListener(event, handler)
      return () => target.removeEventListener(event, handler)
    },
    [target, event],
  )
  useSyncExternalStore(subscribe, () => version)
  return version
}

/** Runs an async loader and re-runs it when `deps` change. */
export function useLoad<T>(
  load: () => Promise<T>,
  deps: unknown[],
): { data: T | undefined; error: string | null } {
  const [state, setState] = useState<{ data: T | undefined; error: string | null }>({
    data: undefined,
    error: null,
  })
  useEffect(() => {
    let live = true
    load().then(
      (data) => live && setState({ data, error: null }),
      (e: Error) => live && setState({ data: undefined, error: e.message }),
    )
    return () => {
      live = false
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps)
  return state
}
