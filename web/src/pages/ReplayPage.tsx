// CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
// Copyright © 2026 Parsa Fathi
// SPDX-License-Identifier: Apache-2.0

import { useState } from 'react'
import { Gauge, Pause, Play, Square } from 'lucide-react'
import FrameTable from '@/components/can/FrameTable'
import PageHeader from '@/components/ui/PageHeader'
import { Spinner } from '@/components/ui/Feedback'
import { dataSource } from '@/api/dataSource'
import { describeApiError } from '@/api/client'
import { useCapturedFrames, useFrameCounter } from '@/hooks/useAppData'
import type { ReplayStartResponse, ReplayState } from '@/types/canforge'

/**
 * Replay: start a sample/session replay with a speed slider (0.1–10),
 * pause/resume/stop controls, progress and a preview of replayed frames.
 */
export function ReplayPage(): React.JSX.Element {
  const [source, setSource] = useState<'sample' | 'session'>('sample')
  const [speed, setSpeed] = useState(1)
  const [starting, setStarting] = useState(false)
  const [info, setInfo] = useState<ReplayStartResponse | null>(null)
  const [demo, setDemo] = useState(false)
  const [state, setState] = useState<ReplayState>('stopped')
  const [errors, setErrors] = useState<string[]>([])
  const [controlBusy, setControlBusy] = useState(false)
  const [runId, setRunId] = useState(0)

  const rawActive = state === 'running' || state === 'paused'
  const counted = useFrameCounter(rawActive, runId)
  const captured = useCapturedFrames(rawActive, runId)
  const progress =
    info !== null && info.frame_count > 0
      ? Math.min(100, (counted / info.frame_count) * 100)
      : 0
  // Completion is derived: once every replayed frame has been received the
  // effective state is "stopped" (no effect needed).
  const completed =
    info !== null && info.frame_count > 0 && counted >= info.frame_count
  const effectiveState: ReplayState =
    completed && state === 'running' ? 'stopped' : state
  const active = effectiveState === 'running' || effectiveState === 'paused'

  const startReplay = async (): Promise<void> => {
    setStarting(true)
    setErrors([])
    try {
      const response = await dataSource.startReplay({ source, speed })
      setInfo(response.data)
      setDemo(response.demo)
      setState('running')
      setRunId((value) => value + 1)
    } catch (err) {
      setInfo(null)
      setState('stopped')
      setErrors(describeApiError(err))
    } finally {
      setStarting(false)
    }
  }

  const control = async (action: 'pause' | 'resume' | 'stop'): Promise<void> => {
    setControlBusy(true)
    setErrors([])
    try {
      const response = await dataSource.controlReplay({ action })
      setState(response.data.state)
    } catch (err) {
      setErrors(describeApiError(err))
    } finally {
      setControlBusy(false)
    }
  }

  return (
    <div className="space-y-5">
      <PageHeader
        title="Replay"
        description="Replay recorded traffic onto the simulated bus at an adjustable speed."
        demo={demo}
      />

      <section className="card card-pad space-y-4">
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3 lg:items-end">
          <div>
            <label className="label" htmlFor="replay-source">
              Source
            </label>
            <select
              id="replay-source"
              className="input"
              value={source}
              disabled={active}
              onChange={(event) => {
                setSource(event.target.value as 'sample' | 'session')
              }}
            >
              <option value="sample">Built-in sample (demo schedule)</option>
              <option value="session">Current session buffer</option>
            </select>
          </div>
          <div>
            <label className="label flex items-center gap-2" htmlFor="replay-speed">
              <Gauge className="size-3.5" aria-hidden />
              Speed: <span className="mono text-accent">{speed.toFixed(1)}×</span>
            </label>
            <input
              id="replay-speed"
              type="range"
              min={0.1}
              max={10}
              step={0.1}
              value={speed}
              disabled={active}
              onChange={(event) => {
                setSpeed(Number.parseFloat(event.target.value))
              }}
              className="w-full accent-[var(--app-accent)]"
            />
            <div className="mono flex justify-between text-[10px] text-muted">
              <span>0.1×</span>
              <span>1×</span>
              <span>10×</span>
            </div>
          </div>
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              className="btn btn-solid"
              onClick={() => {
                void startReplay()
              }}
              disabled={starting || active}
            >
              {starting ? <Spinner /> : <Play className="size-4" aria-hidden />}
              Start replay
            </button>
            <button
              type="button"
              className="btn"
              onClick={() => {
                void control('pause')
              }}
              disabled={controlBusy || effectiveState !== 'running'}
            >
              <Pause className="size-4" aria-hidden />
              Pause
            </button>
            <button
              type="button"
              className="btn btn-primary"
              onClick={() => {
                void control('resume')
              }}
              disabled={controlBusy || effectiveState !== 'paused'}
            >
              <Play className="size-4" aria-hidden />
              Resume
            </button>
            <button
              type="button"
              className="btn btn-danger"
              onClick={() => {
                void control('stop')
              }}
              disabled={controlBusy || !active}
            >
              <Square className="size-4" aria-hidden />
              Stop
            </button>
          </div>
        </div>

        {errors.length > 0 && (
          <div className="rounded-lg border border-danger/40 bg-danger/10 px-3 py-2 text-sm text-danger">
            {errors.map((line) => (
              <p key={line}>✗ {line}</p>
            ))}
          </div>
        )}

        {info !== null && (
          <div className="space-y-3">
            <div className="mono flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-muted">
              <span>
                id: <span className="text-fg">{info.replay_id}</span>
              </span>
              <span>
                frames: <span className="text-fg">{info.frame_count}</span>
              </span>
              <span>
                speed: <span className="text-fg">{info.speed.toFixed(1)}×</span>
              </span>
              <span>
                received: <span className="text-fg">{counted}</span>
              </span>
              <span className={`badge ${effectiveState === 'running' ? 'badge-live' : effectiveState === 'paused' ? 'badge-demo' : 'badge-neutral'}`}>
                {effectiveState.toUpperCase()}
              </span>
            </div>
            <div
              className="h-2.5 w-full overflow-hidden rounded-full bg-panel2"
              role="progressbar"
              aria-valuenow={Math.round(progress)}
              aria-valuemin={0}
              aria-valuemax={100}
              aria-label="Replay progress"
            >
              <div
                className="h-full rounded-full bg-accent transition-[width] duration-200"
                style={{ width: `${progress}%` }}
              />
            </div>
            <p className="text-xs text-muted">
              Progress counts frames received on the live feed during the replay
              (best used with the simulation stopped).
            </p>
          </div>
        )}
      </section>

      <section className="card">
        <div className="flex items-center justify-between gap-2 border-b border-line px-4 py-3">
          <h2 className="text-sm font-semibold">Replayed frames preview</h2>
          <span className="text-xs text-muted">{captured.length} captured</span>
        </div>
        <FrameTable
          frames={[...captured].reverse()}
          maxRows={50}
          emptyLabel="Start a replay to see replayed frames here."
        />
      </section>
    </div>
  )
}

export default ReplayPage
