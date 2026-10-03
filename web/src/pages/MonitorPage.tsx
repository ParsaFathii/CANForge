// CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
// Copyright © 2026 Parsa Fathi
// SPDX-License-Identifier: Apache-2.0

import { useState } from 'react'
import { Pause, Play, Search } from 'lucide-react'
import FrameDrawer from '@/components/can/FrameDrawer'
import FrameTable from '@/components/can/FrameTable'
import PageHeader from '@/components/ui/PageHeader'
import { useFrames, useFreezeWhenPaused } from '@/hooks/useAppData'
import { useConnectionStore } from '@/store/useConnectionStore'
import type { Frame } from '@/types/canforge'
import type { FrameFilter } from '@/utils/filters'
import { formatCount, parseHexId } from '@/utils/format'

/**
 * Live CAN frame stream: rolling 300-frame window, pause/resume,
 * filtering by CAN id / direction / text search, detail drawer.
 */
export function MonitorPage(): React.JSX.Element {
  const status = useConnectionStore((state) => state.status)
  const reason = useConnectionStore((state) => state.reason)
  const frames = useFrames()
  const [paused, setPaused] = useState(false)
  const [filter, setFilter] = useState<FrameFilter>({
    canId: '',
    direction: 'all',
    search: '',
  })
  const [selected, setSelected] = useState<Frame | null>(null)

  const displayFrames = useFreezeWhenPaused(paused, frames)
  const canIdInvalid =
    filter.canId !== undefined &&
    filter.canId.trim() !== '' &&
    parseHexId(filter.canId) === null

  return (
    <div>
      <PageHeader
        title="CAN Monitor"
        description="Live frame stream (rolling window of 300). Click a row for raw + decoded details."
        demo={status === 'demo'}
        actions={
          <button
            type="button"
            className={`btn ${paused ? 'btn-primary' : ''}`}
            onClick={() => {
              setPaused((value) => !value)
            }}
            aria-pressed={paused}
          >
            {paused ? <Play className="size-4" aria-hidden /> : <Pause className="size-4" aria-hidden />}
            {paused ? 'Resume stream' : 'Pause stream'}
          </button>
        }
      />

      <div className="card mb-4 card-pad">
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <div>
            <label className="label" htmlFor="monitor-can-id">
              CAN ID (hex)
            </label>
            <input
              id="monitor-can-id"
              className="input mono"
              placeholder="0x100"
              value={filter.canId ?? ''}
              aria-invalid={canIdInvalid}
              onChange={(event) => {
                setFilter((value) => ({ ...value, canId: event.target.value }))
              }}
            />
            {canIdInvalid && (
              <p className="mt-1 text-xs text-danger">Invalid hex CAN id (e.g. 0x100 or 100)</p>
            )}
          </div>
          <div>
            <label className="label" htmlFor="monitor-direction">
              Direction
            </label>
            <select
              id="monitor-direction"
              className="input"
              value={filter.direction ?? 'all'}
              onChange={(event) => {
                setFilter((value) => ({
                  ...value,
                  direction: event.target.value as FrameFilter['direction'],
                }))
              }}
            >
              <option value="all">All</option>
              <option value="tx">TX</option>
              <option value="rx">RX</option>
            </select>
          </div>
          <div className="sm:col-span-2">
            <label className="label" htmlFor="monitor-search">
              Text search
            </label>
            <div className="relative">
              <Search className="absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted" aria-hidden />
              <input
                id="monitor-search"
                className="input mono pl-9"
                placeholder="Search payload hex, id, direction…"
                value={filter.search ?? ''}
                onChange={(event) => {
                  setFilter((value) => ({ ...value, search: event.target.value }))
                }}
              />
            </div>
          </div>
        </div>
        <div className="mt-3 flex flex-wrap items-center justify-between gap-2 text-xs text-muted">
          <span>
            Buffer: {formatCount(frames.length)} / 300 frames ·{' '}
            {paused ? (
              <span className="font-semibold text-warn">stream paused</span>
            ) : (
              <span className="font-semibold text-ok">streaming live</span>
            )}
          </span>
          <span title={reason}>{status === 'demo' ? 'Synthetic demo data' : 'Backend feed'}</span>
        </div>
      </div>

      <div className="card">
        <FrameTable
          frames={displayFrames}
          filter={filter}
          onSelect={setSelected}
          emptyLabel={
            paused
              ? 'Stream is paused — resume to continue.'
              : 'Waiting for frames — start the simulation.'
          }
        />
      </div>

      <FrameDrawer frame={selected} onClose={() => setSelected(null)} />
    </div>
  )
}

export default MonitorPage
