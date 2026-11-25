// Builds the shared C++ core to WebAssembly (Shared/engine, preset "wasm") and copies the
// module into src/wasm/generated. Needs Emscripten (Arch: pacman -S emscripten).
import { execFileSync } from 'node:child_process'
import { copyFileSync, existsSync, mkdirSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'

const web = join(dirname(fileURLToPath(import.meta.url)), '..')
const engine = join(web, '..', 'Shared', 'engine')
const out = join(web, 'src', 'wasm', 'generated')

// /etc/profile.d adds Emscripten to PATH only in login shells.
const env = { ...process.env, PATH: `${process.env.PATH}:/usr/lib/emscripten` }
const run = (args) => execFileSync('cmake', args, { cwd: engine, stdio: 'inherit', env })

if (!existsSync(join(engine, 'build', 'wasm', 'build.ninja'))) run(['--preset', 'wasm'])
run(['--build', '--preset', 'wasm'])

mkdirSync(out, { recursive: true })
for (const file of ['arcane_core.mjs', 'arcane_core.wasm']) {
  copyFileSync(join(engine, 'build', 'wasm', 'wasm', file), join(out, file))
}
console.log('wasm: copied arcane_core.{mjs,wasm} to src/wasm/generated')
