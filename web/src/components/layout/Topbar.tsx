// CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
// Copyright © 2026 Parsa Fathi
// SPDX-License-Identifier: Apache-2.0

import { useLocation } from 'react-router-dom'
import { Menu, Moon, Play, Square, Sun } from 'lucide-react'
import ConnectionBadge from '@/components/ui/ConnectionBadge'
import { titleForPath } from '@/components/layout/nav'
import { useSimulationControl } from '@/hooks/useSimulationControl'
import { useSettingsStore } from '@/store/useSettingsStore'
import { Spinner } from '@/components/ui/Feedback'

export interface TopbarProps {
  onMenu: () => void
}

/** Sticky top bar: page title, connection badge, simulation control, theme. */
export function Topbar({ onMenu }: TopbarProps): React.JSX.Element {
  const { pathname } = useLocation()
  const theme = useSettingsStore((state) => state.theme)
  const toggleTheme = useSettingsStore((state) => state.toggleTheme)
  const simulation = useSimulationControl()

  return (
    <header className="sticky top-0 z-20 border-b border-line bg-bg/85 backdrop-blur">
      <div className="flex h-14 items-center gap-2 px-3 sm:px-5">
        <button
          type="button"
          className="btn btn-ghost size-9 p-0 lg:hidden"
          onClick={onMenu}
          aria-label="Open navigation"
        >
          <Menu className="size-4.5" />
        </button>
        <h2 className="min-w-0 truncate text-sm font-semibold tracking-tight sm:text-base">
          {titleForPath(pathname)}
        </h2>

        <div className="ml-auto flex items-center gap-2">
          <ConnectionBadge />
          <button
            type="button"
            className={`btn ${simulation.running ? 'btn-danger' : 'btn-solid'}`}
            onClick={() => {
              void (simulation.running ? simulation.stop() : simulation.start())
            }}
            disabled={simulation.busy}
            title={
              simulation.running
                ? 'Stop the simulation session'
                : 'Start the simulation session'
            }
          >
            {simulation.busy ? (
              <Spinner className="size-4" />
            ) : simulation.running ? (
              <Square className="size-4" aria-hidden />
            ) : (
              <Play className="size-4" aria-hidden />
            )}
            <span className="hidden sm:inline">
              {simulation.running ? 'Stop sim' : 'Start sim'}
            </span>
          </button>
          <button
            type="button"
            className="btn btn-ghost size-9 p-0"
            onClick={toggleTheme}
            aria-label={theme === 'dark' ? 'Switch to light theme' : 'Switch to dark theme'}
            title={theme === 'dark' ? 'Light theme' : 'Dark theme'}
          >
            {theme === 'dark' ? <Sun className="size-4.5" /> : <Moon className="size-4.5" />}
          </button>
        </div>
      </div>
      {simulation.message !== null && (
        <div className="border-t border-line bg-panel/60 px-4 py-1.5 text-xs text-muted">
          <div className="mx-auto flex max-w-[1500px] items-center justify-between gap-3">
            <span className="mono truncate">{simulation.message}</span>
            <button
              type="button"
              className="shrink-0 text-muted hover:text-fg"
              onClick={simulation.clearMessage}
            >
              Dismiss
            </button>
          </div>
        </div>
      )}
    </header>
  )
}

export default Topbar
