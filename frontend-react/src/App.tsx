import { lazy, Suspense, useEffect } from 'react'
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import { AppShell } from './components/AppShell'
const HomePage = lazy(() => import('./pages/Home').then((module) => ({ default: module.HomePage })))
const DocumentsPage = lazy(() => import('./pages/Documents').then((module) => ({ default: module.DocumentsPage })))
const AssistantPage = lazy(() => import('./pages/Assistant').then((module) => ({ default: module.AssistantPage })))
const EvaluationPage = lazy(() => import('./pages/Evaluation').then((module) => ({ default: module.EvaluationPage })))
const InsightsPage = lazy(() => import('./pages/Insights').then((module) => ({ default: module.InsightsPage })))
const SettingsPage = lazy(() => import('./pages/Settings').then((module) => ({ default: module.SettingsPage })))

export default function App() {
  useEffect(() => {
    const theme = localStorage.getItem('knowly-theme') === 'dark' ? 'dark' : 'light'
    document.documentElement.dataset.theme = theme
  }, [])

  return (
    <BrowserRouter>
      <Routes>
        <Route element={<AppShell />}>
          <Route index element={<Suspense fallback={<div className="route-loading" />}><HomePage /></Suspense>} />
          <Route path="ask" element={<Suspense fallback={<div className="route-loading" />}><AssistantPage /></Suspense>} />
          <Route path="documents" element={<Suspense fallback={<div className="route-loading" />}><DocumentsPage /></Suspense>} />
          <Route path="evaluation" element={<Suspense fallback={<div className="route-loading" />}><EvaluationPage /></Suspense>} />
          <Route path="insights" element={<Suspense fallback={<div className="route-loading" />}><InsightsPage /></Suspense>} />
          <Route path="settings" element={<Suspense fallback={<div className="route-loading" />}><SettingsPage /></Suspense>} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Route>
      </Routes>
    </BrowserRouter>
  )
}
