// The only door to the network in the web app (docs/DESIGN.md §7.5 rule 5). ESLint forbids
// fetch/XMLHttpRequest/WebSocket/EventSource/sendBeacon everywhere else, and the production
// build sets a Content-Security-Policy with connect-src 'self', so even a mistake can't reach
// another site. When an online feature ships, its origin is added to that policy here.
import type { JsonObject, Library } from '@/storage/library'

export const FEATURES = ['catalog', 'hub', 'lan'] as const
export type Feature = (typeof FEATURES)[number]
export type Permission = 'ask' | 'allow' | 'deny'

export interface NetworkSettings {
  offline: boolean
  permissions: Record<Feature, Permission>
}

export class NetworkBlockedError extends Error {
  readonly feature: Feature
  constructor(feature: Feature) {
    super(`The ${feature} feature isn't allowed to connect`)
    this.name = 'NetworkBlockedError'
    this.feature = feature
  }
}

const isPermission = (v: unknown): v is Permission => v === 'ask' || v === 'allow' || v === 'deny'

export class NetworkGate extends EventTarget {
  #settings: NetworkSettings = {
    offline: true,
    permissions: { catalog: 'ask', hub: 'ask', lan: 'ask' },
  }

  private readonly library: Library

  constructor(library: Library) {
    super()
    this.library = library
  }

  async load() {
    const stored = await this.library.setting<JsonObject>('network', {})
    this.#settings = {
      offline: stored.offline !== false,
      permissions: Object.fromEntries(
        FEATURES.map((f) => [f, isPermission(stored[f]) ? stored[f] : 'ask']),
      ) as Record<Feature, Permission>,
    }
  }

  get settings(): NetworkSettings {
    return this.#settings
  }

  mayConnect(feature: Feature) {
    return !this.#settings.offline && this.#settings.permissions[feature] === 'allow'
  }

  async setOffline(offline: boolean) {
    this.#settings = { ...this.#settings, offline }
    await this.#save()
  }

  async setPermission(feature: Feature, permission: Permission) {
    this.#settings = {
      ...this.#settings,
      permissions: { ...this.#settings.permissions, [feature]: permission },
    }
    await this.#save()
  }

  /** The only fetch in the app. Throws NetworkBlockedError unless the feature may connect. */
  async fetch(feature: Feature, url: string | URL, init?: RequestInit): Promise<Response> {
    if (!this.mayConnect(feature)) throw new NetworkBlockedError(feature)
    return fetch(url, init)
  }

  async #save() {
    await this.library.setSetting('network', {
      offline: this.#settings.offline,
      ...this.#settings.permissions,
    })
    this.dispatchEvent(new Event('change'))
  }
}
