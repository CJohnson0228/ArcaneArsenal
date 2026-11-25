// Loads the WebAssembly core in Node tests by passing the bytes directly.
import { readFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import { loadCore } from '@/core'

export function loadTestCore() {
  const path = fileURLToPath(new URL('../wasm/generated/arcane_core.wasm', import.meta.url))
  return loadCore({ wasmBinary: new Uint8Array(readFileSync(path)) })
}
