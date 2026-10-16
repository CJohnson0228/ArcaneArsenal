interface RulesSelectProps {
  label: string
  options: { id: string; name: string }[]
  value: string | null
  onChange: (id: string | null) => void
}

export function RulesSelect({ label, options, value, onChange }: RulesSelectProps) {
  return (
    <label className="flex flex-col gap-1 text-sm">
      <span className="text-stone-400">{label}</span>
      <select
        value={value ?? ''}
        onChange={(e) => onChange(e.target.value || null)}
        className="rounded border border-stone-700 bg-stone-900 px-3 py-2"
      >
        <option value="">Choose…</option>
        {options.map((o) => (
          <option key={o.id} value={o.id}>
            {o.name}
          </option>
        ))}
      </select>
    </label>
  )
}
