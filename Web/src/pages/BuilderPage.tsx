import { useAtom, useAtomValue, useSetAtom } from 'jotai'
import { useEffect, useState } from 'react'
import { Link, useLocation, useNavigate, useParams } from 'react-router'
import { useServices } from '@/app/services'
import { AbilityScoreGrid } from '@/components/AbilityScoreGrid'
import { RulesSelect } from '@/components/RulesSelect'
import { exportCharacter } from '@/platform/bundles'
import { downloadFile } from '@/platform/download'
import { backgrounds, classes, species } from '@/rules/srd'
import {
  draftAtom,
  draftToInput,
  emptyDraft,
  maxHitPointsAtom,
  proficiencyBonusAtom,
  recordToDraft,
  selectedClassAtom,
  updateDraftAtom,
} from '@/state/character'

type Status = { kind: 'error' | 'info'; text: string } | null

export function BuilderPage() {
  const { id, gameId } = useParams()
  const navigate = useNavigate()
  const location = useLocation()
  const { library, core } = useServices()
  const [draft, setDraft] = useAtom(draftAtom)
  const update = useSetAtom(updateDraftAtom)
  const profBonus = useAtomValue(proficiencyBonusAtom)
  const hitPoints = useAtomValue(maxHitPointsAtom)
  const selectedClass = useAtomValue(selectedClassAtom)
  const [status, setStatus] = useState<Status>(null)
  const [confirmDelete, setConfirmDelete] = useState(false)

  useEffect(() => {
    // A message carried over from the previous page (e.g. "Saved." after creating).
    setStatus((location.state as { status?: Status } | null)?.status ?? null)
    setConfirmDelete(false)
    if (!id) {
      setDraft(emptyDraft(gameId))
      return
    }
    library.character(id).then(
      (record) =>
        record
          ? setDraft(recordToDraft(record))
          : setStatus({ kind: 'error', text: 'Character not found.' }),
      (e: Error) => setStatus({ kind: 'error', text: e.message }),
    )
    // location.state is read once per character, not on every navigation.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id, gameId, library, setDraft])

  const saved = !!draft.record
  const readOnly = saved && !library.isMine(draft.record!)
  const run = async (action: () => Promise<void>) => {
    setStatus(null)
    try {
      await action()
    } catch (e) {
      setStatus({ kind: 'error', text: (e as Error).message })
    }
  }

  const save = () =>
    run(async () => {
      const record = await library.saveCharacter(draftToInput(draft))
      setDraft(recordToDraft(record))
      const saved: Status = { kind: 'info', text: 'Saved.' }
      if (id) setStatus(saved)
      else navigate(`/characters/${record.id}`, { replace: true, state: { status: saved } })
    })

  const share = () =>
    run(async () => {
      const { bytes, fileName } = await exportCharacter(library, core, draft.record!.id)
      downloadFile(bytes, fileName)
      setStatus({
        kind: 'info',
        text: `Downloaded ${fileName}. Send this file to share the character.`,
      })
    })

  const duplicate = () =>
    run(async () => {
      const copy = await library.duplicateCharacter(draft.record!.id)
      navigate(`/characters/${copy.id}`, {
        state: { status: { kind: 'info', text: 'Copied. This one is yours to edit.' } },
      })
    })

  const remove = () =>
    run(async () => {
      await library.deleteCharacter(draft.record!.id)
      navigate(`/games/${draft.system}`)
    })

  return (
    <section className="flex flex-col gap-6">
      <Link to={`/games/${draft.system}`} className="text-sm text-stone-400 hover:text-amber-400">
        ‹ Characters
      </Link>

      {readOnly && (
        <div className="flex flex-wrap items-center gap-4 rounded-lg border border-amber-500/60 bg-stone-900 p-4">
          <p className="flex-1">
            Made by {draft.record!.owner_name || 'someone else'}. This copy is read-only; it updates
            when you import a newer version.
          </p>
          <button
            type="button"
            onClick={duplicate}
            className="rounded border border-stone-600 px-3 py-1 hover:bg-stone-800"
          >
            Make my own copy
          </button>
        </div>
      )}

      <input
        value={draft.name}
        readOnly={readOnly}
        onChange={(e) => update({ name: e.target.value })}
        placeholder="Character name"
        className="border-b border-stone-700 bg-transparent pb-2 font-display text-3xl outline-none focus:border-amber-500"
      />

      <fieldset disabled={readOnly} className="grid gap-4 sm:grid-cols-3">
        <RulesSelect
          label="Class"
          options={classes}
          value={draft.classId}
          onChange={(classId) => update({ classId })}
        />
        <RulesSelect
          label="Species"
          options={species}
          value={draft.speciesId}
          onChange={(speciesId) => update({ speciesId })}
        />
        <RulesSelect
          label="Background"
          options={backgrounds}
          value={draft.backgroundId}
          onChange={(backgroundId) => update({ backgroundId })}
        />
      </fieldset>

      <div className="flex flex-wrap items-center gap-6 text-sm">
        <label className="flex items-center gap-2">
          <span className="text-stone-400">Level</span>
          <input
            type="number"
            min={1}
            max={20}
            value={draft.level}
            disabled={readOnly}
            onChange={(e) =>
              update({ level: Math.min(20, Math.max(1, Number(e.target.value) || 1)) })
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
        <AbilityScoreGrid readOnly={readOnly} />
      </div>

      {status && (
        <p className={status.kind === 'error' ? 'text-red-400' : 'text-stone-400'}>{status.text}</p>
      )}

      <div className="flex flex-wrap items-center justify-end gap-3">
        {saved && !confirmDelete && (
          <button
            type="button"
            onClick={() => setConfirmDelete(true)}
            className="px-3 py-2 text-stone-400 hover:text-red-400"
          >
            Delete
          </button>
        )}
        {confirmDelete && (
          <span className="flex items-center gap-2">
            Delete {draft.name}?
            <button
              type="button"
              onClick={remove}
              className="rounded bg-red-600 px-3 py-1 text-white hover:bg-red-500"
            >
              Delete
            </button>
            <button
              type="button"
              onClick={() => setConfirmDelete(false)}
              className="px-3 py-1 text-stone-400"
            >
              Cancel
            </button>
          </span>
        )}
        {saved && !readOnly && (
          <button
            type="button"
            onClick={duplicate}
            className="px-3 py-2 text-stone-300 hover:text-amber-400"
          >
            Duplicate
          </button>
        )}
        {saved && (
          <button
            type="button"
            onClick={share}
            disabled={draft.dirty}
            title={draft.dirty ? 'Save your changes first' : undefined}
            className="rounded border border-stone-600 px-4 py-2 hover:bg-stone-800 disabled:opacity-50"
          >
            Share…
          </button>
        )}
        {!readOnly && (
          <button
            type="button"
            disabled={draft.name.trim().length === 0 || (saved && !draft.dirty)}
            onClick={save}
            className="rounded bg-amber-500 px-4 py-2 font-semibold text-stone-950 hover:bg-amber-400 disabled:opacity-50"
          >
            {saved ? 'Save changes' : 'Create character'}
          </button>
        )}
      </div>
    </section>
  )
}
