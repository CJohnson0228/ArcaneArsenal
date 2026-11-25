import { useAtomValue, useSetAtom } from 'jotai'
import { ABILITIES, abilityModifier, formatModifier } from '@/rules/srd'
import { draftAtom, setAbilityScoreAtom } from '@/state/character'

export function AbilityScoreGrid({ readOnly = false }: { readOnly?: boolean }) {
  const { abilityScores: scores } = useAtomValue(draftAtom)
  const setScore = useSetAtom(setAbilityScoreAtom)

  return (
    <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
      {ABILITIES.map(({ key, label }) => (
        <label
          key={key}
          className="flex flex-col items-center gap-1 rounded-lg border border-stone-800 bg-stone-900 p-3"
        >
          <span className="text-xs font-semibold tracking-wider text-stone-400 uppercase">
            {label}
          </span>
          <span className="text-2xl font-bold text-amber-400">
            {formatModifier(abilityModifier(scores[key]))}
          </span>
          <input
            type="number"
            min={1}
            max={30}
            value={scores[key]}
            disabled={readOnly}
            onChange={(e) => setScore({ key, value: Number(e.target.value) })}
            className="w-16 rounded border border-stone-700 bg-stone-950 px-2 py-1 text-center disabled:opacity-60"
          />
        </label>
      ))}
    </div>
  )
}
