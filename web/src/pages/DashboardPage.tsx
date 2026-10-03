// CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
// Copyright © 2026 Parsa Fathi
// SPDX-License-Identifier: Apache-2.0

import { useState } from 'react'
import {
  Activity,
  AlertOctagon,
  Cpu,
  Gauge,
  Radio,
  Timer,
} from 'lucide-react'
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import FrameDrawer from '@/components/can/FrameDrawer'
import FrameTable from '@/components/can/FrameTable'
import PageHeader from '@/components/ui/PageHeader'
import StatCard from '@/components/ui/StatCard'
import { EmptyState, LoadingBlock } from '@/components/ui/Feedback'
import { DEMO_MESSAGES } from '@/demo/demoDatabase'
import { useChartColors, useFrames } from '@/hooks/useAppData'
import { useSimulationControl } from '@/hooks/useSimulationControl'
import { useConnectionStore } from '@/store/useConnectionStore'
import { useSimulationStore } from '@/store/useSimulationStore'
import type { Frame } from '@/types/canforge'
import { decodeFrame } from '@/utils/decode'
import { formatCount, formatDuration, formatNumberValue, formatPercent } from '@/utils/format'

function FrameRateChart(): React.JSX.Element {
  const statistics = useSimulationStore((state) => state.statistics)
  const colors = useChartColors()
  const data = (statistics?.history ?? []).slice(-120)
  if (data.length === 0) {
    return <EmptyState title="Collecting samples…" hint="Frames-per-second history appears after a few seconds of traffic." />
  }
  return (
    <div className="h-56 w-full">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data} margin={{ top: 8, right: 8, bottom: 0, left: -18 }}>
          <CartesianGrid stroke={colors.grid} strokeDasharray="3 3" vertical={false} />
          <XAxis
            dataKey="t"
            stroke={colors.axis}
            tick={{ fontSize: 11 }}
            tickFormatter={(value: number) => `${Math.round(value)}s`}
          />
          <YAxis stroke={colors.axis} tick={{ fontSize: 11 }} width={44} />
          <Tooltip
            contentStyle={{
              background: 'var(--app-panel)',
              border: '1px solid var(--app-border)',
              borderRadius: 8,
              color: 'var(--app-fg)',
              fontSize: 12,
            }}
            formatter={(value) => [`${Number(value).toFixed(0)} frames/s`, 'Rate']}
            labelFormatter={(label) => `t = ${Number(label).toFixed(0)} s`}
          />
          <Bar dataKey="fps" fill={colors.line} radius={[3, 3, 0, 0]} isAnimationActive={false} />
        </BarChart>
      </ResponsiveContainer>
    </div>
  )
}

function IdDistributionChart(): React.JSX.Element {
  const statistics = useSimulationStore((state) => state.statistics)
  const colors = useChartColors()
  const entries = Object.entries(statistics?.per_id_counts ?? {})
    .map(([canId, count]) => ({ canId, count }))
    .sort((a, b) => b.count - a.count)
    .slice(0, 8)
  if (entries.length === 0) {
    return <EmptyState title="No frames yet" hint="Per-ID counts appear once traffic flows." />
  }
  return (
    <div className="h-56 w-full">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={entries} margin={{ top: 8, right: 8, bottom: 0, left: -18 }}>
          <CartesianGrid stroke={colors.grid} strokeDasharray="3 3" vertical={false} />
          <XAxis dataKey="canId" stroke={colors.axis} tick={{ fontSize: 11 }} />
          <YAxis stroke={colors.axis} tick={{ fontSize: 11 }} width={44} />
          <Tooltip
            contentStyle={{
              background: 'var(--app-panel)',
              border: '1px solid var(--app-border)',
              borderRadius: 8,
              color: 'var(--app-fg)',
              fontSize: 12,
            }}
            formatter={(value) => [`${Number(value).toLocaleString('en-US')} frames`, 'Count']}
          />
          <Bar dataKey="count" fill={colors.line2} radius={[3, 3, 0, 0]} isAnimationActive={false} />
        </BarChart>
      </ResponsiveContainer>
    </div>
  )
}

/** Latest decoded values per known message (from the rolling frame buffer). */
function SignalHighlights({ onSelect }: { onSelect: (frame: Frame) => void }): React.JSX.Element {
  const frames = useFrames()
  const cards = DEMO_MESSAGES.map((message) => {
    const latest = frames.find((frame) => frame.can_id === message.can_id) ?? null
    const decoded = latest ? decodeFrame(latest, DEMO_MESSAGES) : null
    return { message, latest, decoded }
  })
  return (
    <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">
      {cards.map(({ message, latest, decoded }) => (
        <button
          type="button"
          key={message.can_id}
          className="card card-pad text-left transition-colors hover:border-accent/50 disabled:cursor-default"
          disabled={latest === null}
          onClick={() => {
            if (latest) {
              onSelect(latest)
            }
          }}
        >
          <div className="flex items-baseline justify-between gap-2">
            <p className="truncate text-sm font-semibold">{message.name}</p>
            <p className="mono shrink-0 text-xs text-accent">
              0x{message.can_id.toString(16).toUpperCase()}
            </p>
          </div>
          {decoded === null || decoded.signals.length === 0 ? (
            <p className="mt-2 text-xs text-muted">Waiting for frames…</p>
          ) : (
            <dl className="mono mt-2 space-y-1 text-xs">
              {decoded.signals.slice(0, 3).map((signal) => (
                <div key={signal.name} className="flex items-baseline justify-between gap-2">
                  <dt className="truncate text-muted">{signal.name}</dt>
                  <dd className="shrink-0 tabular-nums">
                    {formatNumberValue(signal.physical_value, 1)}
                    {signal.unit !== '' && <span className="ml-1 text-muted">{signal.unit}</span>}
                  </dd>
                </div>
              ))}
            </dl>
          )}
        </button>
      ))}
    </div>
  )
}

/** Session panel: running state, engine mode, uptime + start/stop controls. */
function SessionPanel(): React.JSX.Element {
  const simulation = useSimulationControl()
  const engineMode = useSimulationStore((state) => state.engineMode)
  const statistics = useSimulationStore((state) => state.statistics)
  return (
    <div className="card card-pad">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <p className="label mb-0">Simulation session</p>
          <div className="mt-1 flex flex-wrap items-center gap-2">
            <span className={`badge ${simulation.running ? 'badge-live' : 'badge-neutral'}`}>
              {simulation.running ? 'RUNNING' : 'IDLE'}
            </span>
            {engineMode !== null && (
              <span className="badge badge-neutral">engine: {engineMode}</span>
            )}
          </div>
          <p className="mt-2 text-xs text-muted">
            {statistics === null
              ? 'No statistics received yet.'
              : `Uptime ${formatDuration(statistics.uptime_s)} · ${formatCount(statistics.total_frames)} frames this session`}
          </p>
        </div>
        <div className="flex gap-2">
          <button
            type="button"
            className={`btn ${simulation.running ? 'btn-danger' : 'btn-solid'}`}
            onClick={() => {
              void (simulation.running ? simulation.stop() : simulation.start())
            }}
            disabled={simulation.busy}
          >
            {simulation.running ? 'Stop' : 'Start'}
          </button>
        </div>
      </div>
      {simulation.message !== null && (
        <p className="mono mt-3 rounded-md bg-panel2 px-3 py-2 text-xs text-muted">
          {simulation.message}
        </p>
      )}
    </div>
  )
}

/** Main dashboard: KPI cards, charts, recent frames, signal highlights. */
export function DashboardPage(): React.JSX.Element {
  const status = useConnectionStore((state) => state.status)
  const statistics = useSimulationStore((state) => state.statistics)
  const frames = useFrames()
  const [selected, setSelected] = useState<Frame | null>(null)
  const loading = statistics === null && status === 'connecting'

  return (
    <div>
      <PageHeader
        title="Dashboard"
        description="Live overview of the simulated CAN bus: traffic, signals and session state."
        demo={status === 'demo'}
      />

      {loading ? (
        <LoadingBlock label="Connecting to the CANForge backend…" />
      ) : (
        <div className="space-y-5">
          <section
            aria-label="Key metrics"
            className="grid grid-cols-2 gap-3 sm:grid-cols-3 xl:grid-cols-6"
          >
            <StatCard
              label="Frame rate"
              value={statistics ? formatNumberValue(statistics.frames_per_second, 1) : '—'}
              unit="frames/s"
              icon={Activity}
              tone="accent"
              loading={statistics === null}
            />
            <StatCard
              label="Total frames"
              value={statistics ? formatCount(statistics.total_frames) : '—'}
              icon={Radio}
              tone="teal"
              loading={statistics === null}
            />
            <StatCard
              label="Active ECUs"
              value={statistics ? String(statistics.active_ecu_count) : '—'}
              icon={Cpu}
              tone="accent"
              loading={statistics === null}
            />
            <StatCard
              label="Bus utilization"
              value={statistics ? formatPercent(statistics.bus_utilization_pct) : '—'}
              icon={Gauge}
              tone="teal"
              loading={statistics === null}
            />
            <StatCard
              label="Error frames"
              value={statistics ? formatCount(statistics.error_frames) : '—'}
              icon={AlertOctagon}
              tone={statistics && statistics.error_frames > 0 ? 'danger' : 'neutral'}
              loading={statistics === null}
            />
            <StatCard
              label="Uptime"
              value={statistics ? formatDuration(statistics.uptime_s) : '—'}
              icon={Timer}
              tone="neutral"
              loading={statistics === null}
            />
          </section>

          <SessionPanel />

          <section className="grid grid-cols-1 gap-4 xl:grid-cols-2">
            <div className="card card-pad">
              <h2 className="mb-3 text-sm font-semibold">Frames per second</h2>
              <FrameRateChart />
            </div>
            <div className="card card-pad">
              <h2 className="mb-3 text-sm font-semibold">CAN ID distribution (top 8)</h2>
              <IdDistributionChart />
            </div>
          </section>

          <section aria-label="Decoded signal highlights">
            <h2 className="mb-3 text-sm font-semibold">Decoded signal highlights</h2>
            <SignalHighlights onSelect={setSelected} />
          </section>

          <section className="card">
            <div className="flex items-center justify-between gap-3 border-b border-line px-4 py-3">
              <h2 className="text-sm font-semibold">Recent frames</h2>
              <span className="text-xs text-muted">last {Math.min(20, frames.length)} of buffer (300)</span>
            </div>
            <FrameTable frames={frames} maxRows={20} onSelect={setSelected} />
          </section>
        </div>
      )}

      <FrameDrawer frame={selected} onClose={() => setSelected(null)} />
    </div>
  )
}

export default DashboardPage
