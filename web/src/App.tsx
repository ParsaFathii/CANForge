// CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
// Copyright © 2026 Parsa Fathi
// SPDX-License-Identifier: Apache-2.0

import { BrowserRouter, Link, Route, Routes } from 'react-router-dom'
import Layout from '@/components/layout/Layout'
import { useFeedBinding } from '@/hooks/useFeedBinding'
import { useTheme } from '@/hooks/useAppData'
import DashboardPage from '@/pages/DashboardPage'
import MonitorPage from '@/pages/MonitorPage'
import FramesPage from '@/pages/FramesPage'
import SignalsPage from '@/pages/SignalsPage'
import ECUsPage from '@/pages/ECUsPage'
import ReplayPage from '@/pages/ReplayPage'
import DiagnosticsPage from '@/pages/DiagnosticsPage'
import StatisticsPage from '@/pages/StatisticsPage'
import LogsPage from '@/pages/LogsPage'
import SettingsPage from '@/pages/SettingsPage'

function NotFoundPage(): React.JSX.Element {
  return (
    <div className="card card-pad flex flex-col items-center gap-3 py-16 text-center">
      <p className="mono text-5xl font-bold text-accent">404</p>
      <p className="text-sm text-muted">
        This route does not exist on the CAN bus.
      </p>
      <Link to="/" className="btn btn-primary">
        Back to the dashboard
      </Link>
    </div>
  )
}

/** CANForge dashboard SPA: routing + global feed/theme wiring. */
export default function App(): React.JSX.Element {
  useTheme()
  useFeedBinding()

  return (
    <BrowserRouter>
      <Routes>
        <Route element={<Layout />}>
          <Route index element={<DashboardPage />} />
          <Route path="monitor" element={<MonitorPage />} />
          <Route path="frames" element={<FramesPage />} />
          <Route path="signals" element={<SignalsPage />} />
          <Route path="ecus" element={<ECUsPage />} />
          <Route path="replay" element={<ReplayPage />} />
          <Route path="diagnostics" element={<DiagnosticsPage />} />
          <Route path="statistics" element={<StatisticsPage />} />
          <Route path="logs" element={<LogsPage />} />
          <Route path="settings" element={<SettingsPage />} />
          <Route path="*" element={<NotFoundPage />} />
        </Route>
      </Routes>
    </BrowserRouter>
  )
}
