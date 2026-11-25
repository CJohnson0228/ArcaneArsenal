// Types for the Emscripten module built from Shared/engine/wasm/bindings.cpp.
declare module '@/wasm/generated/arcane_core.mjs' {
  export interface ArcaneCoreModule {
    formulaEvaluate(formula: string, varsJson: string, rounding: string): string
    formulaVariables(formula: string): string
    diceInfo(notation: string, varsJson: string): string
    diceRoll(notation: string, varsJson: string, scriptedJson: string): string
    bundleWrite(
      manifestJson: string,
      files: Record<string, Uint8Array>,
    ): { ok: boolean; bytes?: Uint8Array; error?: string }
    bundleRead(bytes: Uint8Array): {
      ok: boolean
      manifest?: string
      files?: Record<string, Uint8Array>
      error?: string
    }
    importAnalyze(manifestJson: string, installedJson: string, localAuthorId: string): string
    sha256(bytes: Uint8Array): string
  }
  export default function createArcaneCore(options?: {
    locateFile?: (path: string) => string
    wasmBinary?: ArrayBuffer | Uint8Array
  }): Promise<ArcaneCoreModule>
}
