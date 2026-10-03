// CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
// Copyright © 2026 Parsa Fathi
// SPDX-License-Identifier: Apache-2.0

import { useMemo, useState } from 'react'
import { ArrowDown, ArrowUp, ArrowUpDown, ChevronRight } from 'lucide-react'
import DirectionBadge from '@/components/ui/DirectionBadge'
import type { Frame } from '@/types/canforge'
import { applyFrameFilter, type FrameFilter } from '@/utils/filters'
import { formatTimestamp } from '@/utils/format'

type SortKey = 'timestamp' | 'can_id' | 'dlc' | 'direction'
type SortDir = 'asc' | 'desc'

export interface FrameTableProps {
  frames: readonly Frame[]
  /** Optional client-side filter (can id hex, direction, text search). */
  filter?: FrameFilter
  onSelect?: (frame: Frame) => void
  /** Enable sortable column headers. */
  sortable?: boolean
  maxRows?: number
  emptyLabel?: string
}

function compareFrames(key: SortKey, dir: SortDir, a: Frame, b: Frame): number {
  const factor = dir === 'asc' ? 1 : -1
  switch (key) {
    case 'timestamp':
      return (a.timestamp - b.timestamp) * factor
    case 'can_id':
      return (a.can_id - b.can_id) * factor
    case 'dlc':
      return (a.dlc - b.dlc) * factor
    case 'direction':
      return a.direction.localeCompare(b.direction) * factor
  }
}

/**
 * CAN frame table with zebra rows, monospace hex payload, direction badges,
 * optional filtering and sorting. Rows are clickable when `onSelect` is set.
 */
export function FrameTable({
  frames,
  filter,
  onSelect,
  sortable = false,
  maxRows,
  emptyLabel = 'No frames yet — start the simulation to see traffic.',
}: FrameTableProps): React.JSX.Element {
  const [sortKey, setSortKey] = useState<SortKey | null>(null)
  const [sortDir, setSortDir] = useState<SortDir>('desc')

  const rows = useMemo(() => {
    let result = applyFrameFilter(frames, filter)
    if (maxRows !== undefined && sortKey === null) {
      result = result.slice(0, maxRows)
    }
    if (sortKey !== null) {
      result = [...result].sort((a, b) => compareFrames(sortKey, sortDir, a, b))
      if (maxRows !== undefined) {
        result = result.slice(0, maxRows)
      }
    }
    return result
  }, [frames, filter, sortKey, sortDir, maxRows])

  const toggleSort = (key: SortKey): void => {
    if (sortKey !== key) {
      setSortKey(key)
      setSortDir('desc')
    } else if (sortDir === 'desc') {
      setSortDir('asc')
    } else {
      setSortKey(null)
    }
  }

  const header = (key: SortKey, label: string): React.JSX.Element => {
    if (!sortable) {
      return <th scope="col">{label}</th>
    }
    const Icon =
      sortKey === key ? (sortDir === 'desc' ? ArrowDown : ArrowUp) : ArrowUpDown
    return (
      <th scope="col">
        <button
          type="button"
          className="inline-flex items-center gap-1 uppercase transition-colors hover:text-fg"
          onClick={() => {
            toggleSort(key)
          }}
          aria-label={`Sort by ${label}`}
        >
          {label}
          <Icon className="size-3" aria-hidden />
        </button>
      </th>
    )
  }

  return (
    <div className="overflow-x-auto">
      <table className="data-table mono text-[13px]">
        <thead>
          <tr>
            {header('timestamp', 'Time')}
            {header('can_id', 'CAN ID')}
            {header('direction', 'Dir')}
            {header('dlc', 'DLC')}
            <th scope="col">Data</th>
            <th scope="col">Flags</th>
            {onSelect !== undefined && <th scope="col" className="w-8" aria-label="Details" />}
          </tr>
        </thead>
        <tbody>
          {rows.map((frame, index) => (
            <tr
              key={`${frame.timestamp}-${frame.can_id}-${index}`}
              onClick={
                onSelect !== undefined
                  ? () => {
                      onSelect(frame)
                    }
                  : undefined
              }
              className={onSelect !== undefined ? 'cursor-pointer' : undefined}
            >
              <td className="text-muted">{formatTimestamp(frame.timestamp)}</td>
              <td className="font-semibold text-accent">{frame.can_id_hex}</td>
              <td>
                <DirectionBadge direction={frame.direction} />
              </td>
              <td className="tabular-nums">{frame.dlc}</td>
              <td className="max-w-[13rem] truncate" title={frame.data_hex}>
                {frame.data_hex}
              </td>
              <td>
                <span className="flex gap-1">
                  {frame.flags.error && <span className="badge badge-danger">ERR</span>}
                  {frame.flags.rtr && <span className="badge badge-neutral">RTR</span>}
                  {frame.extended && <span className="badge badge-neutral">EXT</span>}
                </span>
              </td>
              {onSelect !== undefined && (
                <td className="text-muted">
                  <ChevronRight className="size-4" aria-hidden />
                </td>
              )}
            </tr>
          ))}
        </tbody>
      </table>
      {rows.length === 0 && (
        <p className="py-8 text-center text-sm text-muted">{emptyLabel}</p>
      )}
    </div>
  )
}

export default FrameTable
