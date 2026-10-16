import { Route, Routes } from 'react-router'
import { AuthSync } from '@/components/AuthSync'
import { Layout } from '@/components/Layout'
import { RequireAuth } from '@/components/RequireAuth'
import { BuilderPage } from '@/pages/BuilderPage'
import { CharactersPage } from '@/pages/CharactersPage'
import { SignInPage } from '@/pages/SignInPage'

export default function App() {
  return (
    <>
      <AuthSync />
      <Routes>
        <Route element={<Layout />}>
          <Route path="sign-in" element={<SignInPage />} />
          <Route element={<RequireAuth />}>
            <Route index element={<CharactersPage />} />
            <Route path="characters/new" element={<BuilderPage />} />
            <Route path="characters/:id" element={<BuilderPage />} />
          </Route>
        </Route>
      </Routes>
    </>
  )
}
