import { useAtom, useAtomValue } from 'jotai'
import { useEffect, useState } from 'react'
import { useNavigate, useParams } from 'react-router'
import { getCharacter, rowToDraft, saveCharacter } from '@/api/characters'
import { AbilityScoreGrid } from '@/components/AbilityScoreGrid'
import { RulesSelect } from '@/components/RulesSelect'
import { backgrounds, classes, species } from '@/rules/srd'
import {
  draftAtom,
  emptyDraft,
  maxHitPointsAtom,
  proficiencyBonusAtom,
  selectedClassAtom,
} from '@/state/character'

export function BuilderPage() {
  const { id } = useParams()
  const navigate = useNavigate()
  const [draft, setDraft] = useAtom(draftAtom)
  const profBonus = useAtomValue(proficiencyBonusAtom)
  const hitPoints = useAtomValue(maxHitPointsAtom)
  const selectedClass = useAtomValue(selectedClassAtom)
  const [status, setStatus] = useState<{ kind: 'error' | 'info'; text: string } | null>(null)
  const [saving, setSaving] = useState(false)

  useEffect(() => {
    if (!id) {
      setDraft(emptyDraft())
      return
    }
    if (draft.id === id) return
    getCharacter(id)
      .then((row) => setDraft(rowToDraft(row)))
      .catch((e: Error) => setStatus({ kind: 'error', text: e.message }))
    // Only reload when the route changes, not on every edit.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id])

  async function save() {
    setSaving(true)
    setStatus(null)
    try {
      const row = await saveCharacter(draft)
      setDraft(rowToDraft(row))
      setStatus({ kind: 'info', text: 'Saved.' })
      if (!id) navigate(`/characters/${row.id}`, { replace: true })
    } catch (e) {
      setStatus({ kind: 'error', text: (e as Error).message })
    } finally {
      setSaving(false)
    }
  }

  return (
    <section className="flex flex-col gap-6">
      <input
        value={draft.name}
        onChange={(e) => setDraft({ ...draft, name: e.target.value })}
        placeholder="Character name"
        className="border-b border-stone-700 bg-transparent pb-2 font-display text-3xl outline-none focus:border-amber-500"
      />

      <div className="grid gap-4 sm:grid-cols-3">
        <RulesSelect
          label="Class"
          options={classes}
          value={draft.class_id}
          onChange={(class_id) => setDraft({ ...draft, class_id })}
        />
        <RulesSelect
          label="Species"
          options={species}
          value={draft.species_id}
          onChange={(species_id) => setDraft({ ...draft, species_id })}
        />
        <RulesSelect
          label="Background"
          options={backgrounds}
          value={draft.background_id}
          onChange={(background_id) => setDraft({ ...draft, background_id })}
        />
      </div>

      <div className="flex flex-wrap items-center gap-6 text-sm">
        <label className="flex items-center gap-2">
          <span className="text-stone-400">Level</span>
          <input
            type="number"
            min={1}
            max={20}
            value={draft.level}
            onChange={(e) =>
              setDraft({ ...draft, level: Math.min(20, Math.max(1, Number(e.target.value))) })
            }
            className="w-16 rounded border border-stone-700 bg-stone-900 px-2 py-1 text-center"
          />
        </label>
        <span>
          Proficiency <strong className="text-amber-400">+{profBonus}</strong>
        </span>
        {selectedClass && hitPoints !== null && (
          <span>
            HP <strong className="text-amber-400">{hitPoints}</strong>{' '}
            <span className="text-stone-500">(d{selectedClass.hitDie})</span>
          </span>
        )}
      </div>

      <div className="flex flex-col gap-2">
        <h2 className="text-lg font-semibold">Ability Scores</h2>
        <AbilityScoreGrid />
      </div>

      <div className="flex items-center justify-end gap-4">
        {status && (
          <span className={status.kind === 'error' ? 'text-red-400' : 'text-stone-400'}>
            {status.text}
          </span>
        )}
        <button
          type="button"
          disabled={saving || draft.name.trim().length === 0}
          onClick={save}
          className="rounded bg-amber-500 px-4 py-2 font-semibold text-stone-950 hover:bg-amber-400 disabled:opacity-50"
        >
          {draft.id ? 'Save changes' : 'Create character'}
        </button>
      </div>
    </section>
  )
}
