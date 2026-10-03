// CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
// Copyright © 2026 Parsa Fathi
// SPDX-License-Identifier: Apache-2.0

import {
  Activity,
  AlertOctagon,
  Gauge,
  HardDrive,
  Radio,
  Timer,
} from 'lucide-react'
import {
  Area,
  AreaChart,
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import PageHeader from '@/components/ui/PageHeader'
import StatCard from '@/components/ui/StatCard'
import { EmptyState } from '@/components/ui/Feedback'
import { useChartColors } from '@/hooks/useAppData'
import { useConnectionStore } from '@/store/useConnectionStore'
import { useSimulationStore } from '@/store/useSimulationStore'
import {
  formatBytesPerSecond,
  formatCount,
  formatDuration,
  formatNumberValue,
  formatPercent,
} from '@/utils/format'

const TOOLTIP_STYLE = {
  background: 'var(--app-panel)',
  border: '1px solid var(--app-border)',
  borderRadius: 8,
  color: 'var(--app-fg)',
  fontSize: 12,
} as const

const BUS_BITRATE = 500000

/** Statistics: fps / bytes-per-second time series, utilization, per-ID table. */
export function StatisticsPage(): React.JSX.Element {
  const status = useConnectionStore((state) => state.status)
  const statistics = useSimulationStore((state) => state.statistics)
  const colors = useChartColors()
  const history = (statistics?.history ?? [])
    .slice(-600)
    .map((sample) => ({
      ...sample,
      util: ((47 * sample.fps + 8 * sample.bytes_per_second) / BUS_BITRATE) * 100,
    }))

  const perIdRows = Object.entries(statistics?.per_id_counts ?? {})
    .map(([canId, count]) => ({ canId, count }))
    .sort((a, b) => b.count - a.count)
  const perIdTotal = perIdRows.reduce((sum, row) => sum + row.count, 0)

  return (
    <div className="space-y-5">
      <PageHeader
        title="Statistics"
        description="Bus statistics sampled once per second (history keeps the last 600 samples)."
        demo={status === 'demo'}
      />

      <section className="grid grid-cols-2 gap-3 sm:grid-cols-3 xl:grid-cols-6">
        <StatCard
          label="Frame rate"
          value={statistics ? formatNumberValue(statistics.frames_per_second, 1) : '—'}
          unit="frames/s"
          icon={Activity}
          loading={statistics === null}
        />
        <StatCard
          label="Throughput"
          value={statistics ? formatBytesPerSecond(statistics.bytes_per_second) : '—'}
          icon={HardDrive}
          tone="teal"
          loading={statistics === null}
        />
        <StatCard
          label="Utilization"
          value={statistics ? formatPercent(statistics.bus_utilization_pct) : '—'}
          icon={Gauge}
          tone="teal"
          loading={statistics === null}
        />
        <StatCard
          label="Total frames"
          value={statistics ? formatCount(statistics.total_frames) : '—'}
          icon={Radio}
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

      {history.length === 0 ? (
        <div className="card card-pad">
          <EmptyState
            title="No history yet"
            hint="Statistics samples appear after a few seconds of bus traffic."
          />
        </div>
      ) : (
        <section className="grid grid-cols-1 gap-4 xl:grid-cols-2">
          <div className="card card-pad">
            <h2 className="mb-3 text-sm font-semibold">Frames per second</h2>
            <div className="h-56">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={history} margin={{ top: 8, right: 8, bottom: 0, left: -18 }}>
                  <CartesianGrid stroke={colors.grid} strokeDasharray="3 3" vertical={false} />
                  <XAxis
                    dataKey="t"
                    stroke={colors.axis}
                    tick={{ fontSize: 11 }}
                    tickFormatter={(value: number) => `${Math.round(value)}s`}
                  />
                  <YAxis stroke={colors.axis} tick={{ fontSize: 11 }} width={44} />
                  <Tooltip
                    contentStyle={TOOLTIP_STYLE}
                    formatter={(value) => [`${Number(value).toFixed(0)} frames/s`, 'Rate']}
                    labelFormatter={(label) => `t = ${Number(label).toFixed(0)} s`}
                  />
                  <Line
                    type="monotone"
                    dataKey="fps"
                    stroke={colors.line}
                    strokeWidth={2}
                    dot={false}
                    isAnimationActive={false}
                  />
                </LineChart>
              </ResponsiveContainer>
            </div>
          </div>
          <div className="card card-pad">
            <h2 className="mb-3 text-sm font-semibold">Bytes per second</h2>
            <div className="h-56">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={history} margin={{ top: 8, right: 8, bottom: 0, left: -8 }}>
                  <defs>
                    <linearGradient id="bytesFill" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="0%" stopColor={colors.fill} stopOpacity={0.35} />
                      <stop offset="100%" stopColor={colors.fill} stopOpacity={0.02} />
                    </linearGradient>
                  </defs>
                  <CartesianGrid stroke={colors.grid} strokeDasharray="3 3" vertical={false} />
                  <XAxis
                    dataKey="t"
                    stroke={colors.axis}
                    tick={{ fontSize: 11 }}
                    tickFormatter={(value: number) => `${Math.round(value)}s`}
                  />
                  <YAxis
                    stroke={colors.axis}
                    tick={{ fontSize: 11 }}
                    width={56}
                    tickFormatter={(value: number) => formatBytesPerSecond(value)}
                  />
                  <Tooltip
                    contentStyle={TOOLTIP_STYLE}
                    formatter={(value) => [formatBytesPerSecond(Number(value)), 'Throughput']}
                    labelFormatter={(label) => `t = ${Number(label).toFixed(0)} s`}
                  />
                  <Area
                    type="monotone"
                    dataKey="bytes_per_second"
                    stroke={colors.line2}
                    strokeWidth={2}
                    fill="url(#bytesFill)"
                    isAnimationActive={false}
                  />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          </div>
          <div className="card card-pad">
            <h2 className="mb-3 text-sm font-semibold">Bus utilization (derived)</h2>
            <div className="h-56">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={history} margin={{ top: 8, right: 8, bottom: 0, left: -8 }}>
                  <CartesianGrid stroke={colors.grid} strokeDasharray="3 3" vertical={false} />
                  <XAxis
                    dataKey="t"
                    stroke={colors.axis}
                    tick={{ fontSize: 11 }}
                    tickFormatter={(value: number) => `${Math.round(value)}s`}
                  />
                  <YAxis
                    stroke={colors.axis}
                    tick={{ fontSize: 11 }}
                    width={48}
                    tickFormatter={(value: number) => `${value.toFixed(1)}%`}
                  />
                  <Tooltip
                    contentStyle={TOOLTIP_STYLE}
                    formatter={(value) => [
                      `${formatPercent(Number(value))} (of 500 kbit/s)`,
                      'Utilization',
                    ]}
                    labelFormatter={(label) => `t = ${Number(label).toFixed(0)} s`}
                  />
                  <Line
                    type="monotone"
                    dataKey="util"
                    stroke={colors.line}
                    strokeWidth={2}
                    dot={false}
                    isAnimationActive={false}
                  />
                </LineChart>
              </ResponsiveContainer>
            </div>
            <p className="mt-1 text-xs text-muted">
              Derived from history samples: wire bits ≈ 47 × frames + 8 × payload
              bytes, relative to the 500&nbsp;kbit/s bus rate.
            </p>
          </div>
          <div className="card">
            <div className="border-b border-line px-4 py-3">
              <h2 className="text-sm font-semibold">Frames per CAN ID</h2>
            </div>
            <div className="overflow-x-auto">
              <table className="data-table">
                <thead>
                  <tr>
                    <th scope="col">CAN ID</th>
                    <th scope="col">Frames</th>
                    <th scope="col">Share</th>
                  </tr>
                </thead>
                <tbody>
                  {perIdRows.map((row) => (
                    <tr key={row.canId}>
                      <td className="mono font-semibold text-accent">{row.canId}</td>
                      <td className="mono tabular-nums">{formatCount(row.count)}</td>
                      <td>
                        <div className="flex items-center gap-2">
                          <div className="h-1.5 w-24 overflow-hidden rounded-full bg-panel2">
                            <div
                              className="h-full rounded-full bg-accent"
                              style={{
                                width: `${
                                  perIdTotal > 0 ? Math.round((row.count / perIdTotal) * 100) : 0
                                }%`,
                              }}
                            />
                          </div>
                          <span className="mono text-xs text-muted tabular-nums">
                            {perIdTotal > 0 ? ((row.count / perIdTotal) * 100).toFixed(1) : '0.0'}%
                          </span>
                        </div>
                      </td>
                    </tr>
                  ))}
                  {perIdRows.length === 0 && (
                    <tr>
                      <td colSpan={3} className="py-6 text-center text-muted">
                        No frames counted yet.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </div>
        </section>
      )}

      <p className="text-xs text-muted">
        Error frames: {statistics ? formatCount(statistics.error_frames) : '—'} (the demo
        vehicle transmits valid frames only, so errors remain zero in simulation).
      </p>
    </div>
  )
}

export default StatisticsPage
