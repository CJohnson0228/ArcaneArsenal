import { Route, Routes } from 'react-router'
import { Layout } from '@/components/Layout'
import { AboutPage } from '@/pages/AboutPage'
import { BuilderPage } from '@/pages/BuilderPage'
import { CharactersPage } from '@/pages/CharactersPage'
import { LauncherPage } from '@/pages/LauncherPage'
import { ReceivePage } from '@/pages/ReceivePage'
import { SettingsPage } from '@/pages/SettingsPage'

export default function App() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route index element={<LauncherPage />} />
        <Route path="games/:gameId" element={<CharactersPage />} />
        <Route path="games/:gameId/new" element={<BuilderPage />} />
        <Route path="characters/:id" element={<BuilderPage />} />
        <Route path="receive" element={<ReceivePage />} />
        <Route path="settings" element={<SettingsPage />} />
        <Route path="about" element={<AboutPage />} />
      </Route>
    </Routes>
  )
}
