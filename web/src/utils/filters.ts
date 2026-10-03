// CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
// Copyright © 2026 Parsa Fathi
// SPDX-License-Identifier: Apache-2.0

import type { Direction, Frame } from '@/types/canforge'
import { parseHexId } from '@/utils/format'

export interface FrameFilter {
  /** Hex CAN id text such as "0x100" or "100". Invalid text matches nothing. */
  canId?: string
  direction?: Direction | 'all'
  /** Case-insensitive substring across id hex, data hex, direction. */
  search?: string
}

/** Pure frame filtering used by the monitor and tables. */
export function applyFrameFilter(
  frames: readonly Frame[],
  filter: FrameFilter | undefined,
): Frame[] {
  if (!filter) {
    return [...frames]
  }
  const canId =
    filter.canId !== undefined && filter.canId.trim() !== ''
      ? parseHexId(filter.canId)
      : undefined
  // An invalid hex id intentionally matches nothing (the input shows an error).
  const matchesId = (frame: Frame): boolean =>
    canId === undefined ? true : frame.can_id === canId
  const matchesDirection = (frame: Frame): boolean =>
    !filter.direction || filter.direction === 'all'
      ? true
      : frame.direction === filter.direction
  const needle = filter.search?.trim().toLowerCase() ?? ''
  const matchesSearch = (frame: Frame): boolean => {
    if (needle === '') {
      return true
    }
    const haystack = [
      frame.can_id_hex,
      frame.data_hex,
      frame.direction,
      String(frame.timestamp),
    ]
    return haystack.some((field) => field.toLowerCase().includes(needle))
  }
  return frames.filter(
    (frame) =>
      matchesId(frame) && matchesDirection(frame) && matchesSearch(frame),
  )
}
