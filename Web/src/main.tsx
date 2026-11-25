import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter } from 'react-router'
import App from './App.tsx'
import { ServicesProvider } from './app/services'
import { loadCore } from './core'
import './index.css'
import { NetworkGate } from './net/gate'
import { Library } from './storage/library'
import { acquireLibraryLock, openWorkerDriver } from './storage/workerDriver'

const root = createRoot(document.getElementById('root')!)

async function start() {
  // Ask the browser not to evict the library under storage pressure. Local only.
  void navigator.storage?.persist?.()

  // One tab at a time owns the library (browser storage allows a single connection).
  await acquireLibraryLock(() =>
    root.render(
      <div className="mx-auto max-w-xl p-8">
        <h1 className="font-display text-2xl text-amber-400">
          Arcane Arsenal is open in another tab
        </h1>
        <p className="mt-4 text-stone-300">
          Close the other tab or window and this one will continue automatically.
        </p>
      </div>,
    ),
  )
  const [library, core] = await Promise.all([openWorkerDriver().then(Library.open), loadCore()])
  const gate = new NetworkGate(library)
  await gate.load()

  root.render(
    <StrictMode>
      <ServicesProvider value={{ library, core, gate }}>
        <BrowserRouter>
          <App />
        </BrowserRouter>
      </ServicesProvider>
    </StrictMode>,
  )
}

start().catch((error: Error) => {
  root.render(
    <div className="mx-auto max-w-xl p-8">
      <h1 className="font-display text-2xl text-amber-400">Arcane Arsenal couldn’t start</h1>
      <p className="mt-4 text-stone-300">{error.message}</p>
    </div>,
  )
})
