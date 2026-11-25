import { useEffect, useState } from 'react'
import { useLoad, useServices, useVersion } from '@/app/services'
import { FEATURES, type Feature, type Permission } from '@/net/gate'

const FEATURE_INFO: Record<Feature, { label: string; help: string }> = {
  catalog: { label: 'Pack catalog', help: 'Download new content packs.' },
  hub: { label: 'Community hub', help: 'Browse and share with other Arcane Arsenal users.' },
  lan: {
    label: 'Table sharing (local Wi-Fi)',
    help: 'Exchange characters and campaigns with players nearby.',
  },
}

const box = 'flex flex-col gap-3 rounded-lg border border-stone-800 bg-stone-900 p-4'

export function SettingsPage() {
  const { library, gate } = useServices()
  useVersion(gate)
  const settingsVersion = useVersion(library, 'settings')
  const [name, setName] = useState(library.authorName)
  const { data: dice } = useLoad(() => library.setting('dice', { mode: 'app' }), [settingsVersion])
  const { offline, permissions } = gate.settings

  useEffect(() => setName(library.authorName), [library.authorName])

  return (
    <section className="flex max-w-2xl flex-col gap-6">
      <h1 className="font-display text-3xl">Settings</h1>

      <div className={box}>
        <h2 className="font-semibold">You</h2>
        <p className="text-sm text-stone-400">
          Your name is shown on characters and homebrew you share. There’s no account: this device
          keeps a private author ID.
        </p>
        <input
          value={name}
          maxLength={100}
          placeholder="Your name"
          onChange={(e) => setName(e.target.value)}
          onBlur={() => library.setAuthorName(name)}
          className="rounded border border-stone-700 bg-stone-950 px-3 py-2"
        />
      </div>

      <div className={box}>
        <h2 className="font-semibold">Dice</h2>
        {[
          { mode: 'app', label: 'Roll in the app: click a roll to roll it' },
          { mode: 'manual', label: 'I roll real dice: let me type the results' },
        ].map((o) => (
          <label key={o.mode} className="flex items-center gap-2">
            <input
              type="radio"
              name="dice"
              checked={(dice as { mode?: string } | undefined)?.mode === o.mode}
              onChange={() => library.setSetting('dice', { mode: o.mode })}
              className="accent-amber-500"
            />
            {o.label}
          </label>
        ))}
        <p className="text-sm text-stone-400">
          Either way, you can always do the other for a single roll.
        </p>
      </div>

      <div className={box}>
        <h2 className="font-semibold">Internet</h2>
        <label className="flex items-center gap-2">
          <input
            type="checkbox"
            checked={offline}
            onChange={(e) => gate.setOffline(e.target.checked)}
            className="accent-amber-500"
          />
          Offline mode
        </label>
        <p className="text-sm text-stone-400">
          {offline
            ? 'Arcane Arsenal won’t connect to anything. Everything you make stays on this device; share it by exporting files.'
            : 'Features below may connect only if you allow them. This version has no online features yet.'}
        </p>
        {FEATURES.map((f) => (
          <div key={f} className={`flex items-center gap-4 ${offline ? 'opacity-50' : ''}`}>
            <div className="flex-1">
              <div>{FEATURE_INFO[f].label}</div>
              <div className="text-xs text-stone-400">{FEATURE_INFO[f].help}</div>
            </div>
            <select
              disabled={offline}
              value={permissions[f]}
              onChange={(e) => gate.setPermission(f, e.target.value as Permission)}
              className="rounded border border-stone-700 bg-stone-950 px-2 py-1"
            >
              <option value="ask">Ask first</option>
              <option value="allow">Allow</option>
              <option value="deny">Never</option>
            </select>
          </div>
        ))}
      </div>
    </section>
  )
}
