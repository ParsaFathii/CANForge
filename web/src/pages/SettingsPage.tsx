// CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
// Copyright © 2026 Parsa Fathi
// SPDX-License-Identifier: Apache-2.0

import { useState } from 'react'
import { Moon, RefreshCw, Sun } from 'lucide-react'
import ConnectionBadge from '@/components/ui/ConnectionBadge'
import PageHeader from '@/components/ui/PageHeader'
import ToggleSwitch from '@/components/ui/ToggleSwitch'
import { Spinner } from '@/components/ui/Feedback'
import { dataSource } from '@/api/dataSource'
import { useSourced } from '@/hooks/useAppData'
import { useConnectionStore } from '@/store/useConnectionStore'
import { useSettingsStore } from '@/store/useSettingsStore'
import { formatDuration } from '@/utils/format'

/** Settings: backend URL, theme, demo mode, connection & health status. */
export function SettingsPage(): React.JSX.Element {
  const baseUrl = useSettingsStore((state) => state.baseUrl)
  const setBaseUrl = useSettingsStore((state) => state.setBaseUrl)
  const theme = useSettingsStore((state) => state.theme)
  const setTheme = useSettingsStore((state) => state.setTheme)
  const demoMode = useSettingsStore((state) => state.demoMode)
  const setDemoMode = useSettingsStore((state) => state.setDemoMode)

  const connectionStatus = useConnectionStore((state) => state.status)
  const connectionReason = useConnectionStore((state) => state.reason)
  const serverStatus = useConnectionStore((state) => state.serverStatus)

  const [urlDraft, setUrlDraft] = useState(baseUrl)

  const health = useSourced(() => dataSource.getHealth(), [])

  return (
    <div className="space-y-5">
      <PageHeader title="Settings" description="Dashboard preferences — persisted in your browser." />

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <section className="card card-pad space-y-5">
          <div>
            <h2 className="mb-1 text-sm font-semibold">Backend base URL</h2>
            <p className="mb-3 text-xs text-muted">
              Empty = same origin. In development, the Vite server proxies{' '}
              <span className="mono">/api</span> and <span className="mono">/ws</span> to{' '}
              <span className="mono">http://localhost:8000</span>.
            </p>
            <form
              className="flex flex-wrap gap-2"
              onSubmit={(event) => {
                event.preventDefault()
                setBaseUrl(urlDraft)
              }}
            >
              <input
                className="input mono flex-1"
                placeholder="(same origin — proxied)"
                value={urlDraft}
                aria-label="Backend base URL"
                onChange={(event) => {
                  setUrlDraft(event.target.value)
                }}
              />
              <button type="submit" className="btn btn-primary">
                Apply
              </button>
            </form>
            <p className="mono mt-2 text-xs text-muted">
              current: {baseUrl === '' ? '(same origin)' : baseUrl}
            </p>
          </div>

          <div className="flex items-center justify-between gap-4 border-t border-line pt-4">
            <div>
              <h2 className="text-sm font-semibold">Theme</h2>
              <p className="text-xs text-muted">Dark is the default.</p>
            </div>
            <div className="flex gap-1.5">
              <button
                type="button"
                className={`btn ${theme === 'dark' ? 'btn-solid' : ''}`}
                onClick={() => {
                  setTheme('dark')
                }}
                aria-pressed={theme === 'dark'}
              >
                <Moon className="size-4" aria-hidden />
                Dark
              </button>
              <button
                type="button"
                className={`btn ${theme === 'light' ? 'btn-solid' : ''}`}
                onClick={() => {
                  setTheme('light')
                }}
                aria-pressed={theme === 'light'}
              >
                <Sun className="size-4" aria-hidden />
                Light
              </button>
            </div>
          </div>

          <div className="flex items-center justify-between gap-4 border-t border-line pt-4">
            <div>
              <h2 className="text-sm font-semibold">Demo mode</h2>
              <p className="text-xs text-muted">
                Force the seeded, deterministic demo data source (offline-safe).
                Without it, demo data is only used when the backend is
                unreachable.
              </p>
            </div>
            <ToggleSwitch
              checked={demoMode}
              onChange={setDemoMode}
              label="Demo mode"
            />
          </div>
        </section>

        <section className="card card-pad space-y-4">
          <div className="flex items-center justify-between gap-3">
            <h2 className="text-sm font-semibold">Connection status</h2>
            <ConnectionBadge />
          </div>
          <dl className="space-y-2 text-sm">
            <div className="flex justify-between gap-3">
              <dt className="text-muted">Feed</dt>
              <dd className="mono">{connectionStatus}</dd>
            </div>
            <div className="flex justify-between gap-3">
              <dt className="text-muted">Reason</dt>
              <dd className="max-w-[60%] text-right text-xs">{connectionReason}</dd>
            </div>
            <div className="flex justify-between gap-3">
              <dt className="text-muted">Engine mode (ws)</dt>
              <dd className="mono">{serverStatus?.engine_mode ?? '—'}</dd>
            </div>
            <div className="flex justify-between gap-3">
              <dt className="text-muted">Simulation running</dt>
              <dd className="mono">
                {serverStatus === null ? '—' : serverStatus.simulation_running ? 'yes' : 'no'}
              </dd>
            </div>
          </dl>

          <div className="border-t border-line pt-4">
            <div className="mb-2 flex items-center justify-between gap-3">
              <h2 className="text-sm font-semibold">Backend health</h2>
              <button
                type="button"
                className="btn btn-ghost px-2 py-1 text-xs"
                onClick={health.reload}
                disabled={health.loading}
              >
                {health.loading ? (
                  <Spinner className="size-3.5" />
                ) : (
                  <RefreshCw className="size-3.5" aria-hidden />
                )}
                Refresh
              </button>
            </div>
            {health.error !== null && (
              <p className="text-sm text-danger">{health.error}</p>
            )}
            {health.loading && health.data === null && (
              <p className="text-sm text-muted">Checking…</p>
            )}
            {health.data !== null && (
              <dl className="space-y-2 text-sm">
                {(
                  [
                    ['Status', health.data.status],
                    ['Version', health.data.version],
                    ['Engine', health.data.engine.mode],
                    ['Backend uptime', formatDuration(health.data.uptime_s)],
                    ['Source', health.demo ? 'demo fallback' : 'live backend'],
                  ] as ReadonlyArray<[string, string]>
                ).map(([label, value]) => (
                  <div key={label} className="flex justify-between gap-3">
                    <dt className="text-muted">{label}</dt>
                    <dd className="mono">{value}</dd>
                  </div>
                ))}
              </dl>
            )}
            {health.demo && (
              <p className="mt-2 text-xs text-warn">
                Health response generated from demo data (backend unreachable or
                demo mode enabled).
              </p>
            )}
          </div>
        </section>
      </div>

      <p className="text-xs text-muted">
        CANForge web dashboard · v1.0.0 · Apache-2.0 © 2026 Parsa Fathi —
        educational simulator, synthetic data only.
      </p>
    </div>
  )
}

export default SettingsPage
