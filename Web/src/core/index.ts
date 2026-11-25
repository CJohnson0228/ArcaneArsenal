// The shared C++ core, compiled to WebAssembly (Shared/engine). The same code runs natively in
// the Qt apps, so formulas, dice and the bundle format behave identically everywhere.
import createArcaneCore, { type ArcaneCoreModule } from '@/wasm/generated/arcane_core.mjs'
// ?url lets Vite fingerprint the file and rewrite the path in production builds.
import coreWasmUrl from '@/wasm/generated/arcane_core.wasm?url'
import type {
  DiceInfo,
  DiceRoll,
  FormulaResult,
  ImportPlan,
  Installed,
  Manifest,
  Rounding,
  Variables,
} from './types'

export * from './types'

export class CoreError extends Error {
  /** 0-based offset into the formula or dice text, when known. */
  readonly position?: number
  constructor(message: string, position?: number) {
    super(message)
    this.name = 'CoreError'
    this.position = position
  }
}

type Reply<T> = ({ ok: true } & T) | { ok: false; error: string; position?: number }

function unwrap<T>(json: string): T {
  const reply = JSON.parse(json) as Reply<T>
  if (!reply.ok) throw new CoreError(reply.error, reply.position)
  const { ok: _ok, ...rest } = reply
  return rest as T
}

export class Core {
  readonly #m: ArcaneCoreModule

  constructor(module: ArcaneCoreModule) {
    this.#m = module
  }

  evaluate(formula: string, vars: Variables = {}, rounding: Rounding = 'down'): FormulaResult {
    return unwrap<FormulaResult>(this.#m.formulaEvaluate(formula, JSON.stringify(vars), rounding))
  }

  variables(formula: string): string[] {
    return unwrap<{ variables: string[] }>(this.#m.formulaVariables(formula)).variables
  }

  diceInfo(notation: string, vars: Variables = {}): DiceInfo {
    return unwrap<DiceInfo>(this.#m.diceInfo(notation, JSON.stringify(vars)))
  }

  /** Rolls with a secure random source, or replays `scripted` die results (tests, replays). */
  roll(notation: string, vars: Variables = {}, scripted: number[] = []): DiceRoll {
    return unwrap<DiceRoll>(
      this.#m.diceRoll(notation, JSON.stringify(vars), JSON.stringify(scripted)),
    )
  }

  writeBundle(manifest: Manifest, files: Record<string, Uint8Array>): Uint8Array {
    const reply = this.#m.bundleWrite(JSON.stringify(manifest), files)
    if (!reply.ok || !reply.bytes) throw new CoreError(reply.error ?? 'Couldn’t write the bundle')
    return reply.bytes
  }

  readBundle(bytes: Uint8Array): { manifest: Manifest; files: Record<string, Uint8Array> } {
    const reply = this.#m.bundleRead(bytes)
    if (!reply.ok || !reply.manifest || !reply.files) {
      throw new CoreError(reply.error ?? 'Couldn’t read the bundle')
    }
    return { manifest: JSON.parse(reply.manifest) as Manifest, files: reply.files }
  }

  analyzeImport(
    manifest: Manifest,
    installed: Record<string, Installed>,
    localAuthorId: string,
  ): ImportPlan {
    return unwrap<ImportPlan>(
      this.#m.importAnalyze(JSON.stringify(manifest), JSON.stringify(installed), localAuthorId),
    )
  }

  sha256(bytes: Uint8Array): string {
    return this.#m.sha256(bytes)
  }
}

let loading: Promise<Core> | null = null

/**
 * Loads the core once. The browser fetches the .wasm from the app's own origin; tests pass
 * the bytes directly with `wasmBinary`.
 */
export function loadCore(options?: { wasmBinary?: Uint8Array }): Promise<Core> {
  loading ??= (async () => {
    const module = options?.wasmBinary
      ? await createArcaneCore({ wasmBinary: options.wasmBinary })
      : await createArcaneCore({ locateFile: () => coreWasmUrl })
    return new Core(module)
  })()
  return loading
}
