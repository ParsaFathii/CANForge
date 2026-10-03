// CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
// Copyright © 2026 Parsa Fathi
// SPDX-License-Identifier: Apache-2.0

import { useCallback, useState } from 'react'
import { dataSource } from '@/api/dataSource'
import { describeApiError } from '@/api/client'
import { useSimulationStore } from '@/store/useSimulationStore'

export interface SimulationControl {
  running: boolean
  busy: boolean
  message: string | null
  demo: boolean
  start: () => Promise<void>
  stop: () => Promise<void>
  clearMessage: () => void
}

/**
 * Start/stop control for the simulation session. Works against the live
 * backend or the demo engine via the data source facade.
 */
export function useSimulationControl(): SimulationControl {
  const running = useSimulationStore((state) => state.simulationRunning)
  const setRunning = useSimulationStore((state) => state.setSimulationRunning)
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState<string | null>(null)
  const [demo, setDemo] = useState(false)

  const start = useCallback(async () => {
    setBusy(true)
    try {
      const result = await dataSource.startSimulation()
      setDemo(result.demo)
      setRunning(true)
      setMessage(`Simulation started — session ${result.data.session_id}`)
    } catch (err) {
      setMessage(describeApiError(err)[0] ?? 'Failed to start the simulation')
    } finally {
      setBusy(false)
    }
  }, [setRunning])

  const stop = useCallback(async () => {
    setBusy(true)
    try {
      const result = await dataSource.stopSimulation()
      setDemo(result.demo)
      setRunning(false)
      const summary = result.data.summary
      setMessage(
        `Stopped — ${summary.total_frames} frames in ${summary.duration_s.toFixed(1)} s (avg ${summary.avg_frames_per_second.toFixed(1)} fps)`,
      )
    } catch (err) {
      setMessage(describeApiError(err)[0] ?? 'Failed to stop the simulation')
    } finally {
      setBusy(false)
    }
  }, [setRunning])

  const clearMessage = useCallback(() => {
    setMessage(null)
  }, [])

  return { running, busy, message, demo, start, stop, clearMessage }
}
