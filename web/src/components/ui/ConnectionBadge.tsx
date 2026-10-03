// CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
// Copyright © 2026 Parsa Fathi
// SPDX-License-Identifier: Apache-2.0

import { Activity, CloudOff, Radio, TriangleAlert } from 'lucide-react'
import { useConnectionStore } from '@/store/useConnectionStore'
import type { FeedStatus } from '@/ws/types'

const LABELS: Record<FeedStatus, string> = {
  live: 'LIVE',
  connecting: 'CONNECTING',
  stale: 'STALE',
  demo: 'DEMO DATA (synthetic)',
}

/**
 * Connection indicator for the topbar: live / connecting / stale / demo.
 * Reads the connection store; tests may seed the store directly.
 */
export function ConnectionBadge(): React.JSX.Element {
  const status = useConnectionStore((state) => state.status)

  if (status === 'live') {
    return (
      <span className="badge badge-live" data-status="live" title="Connected to the CANForge backend">
        <span className="relative flex size-2">
          <span className="absolute inline-flex size-2 animate-ping rounded-full bg-current opacity-60" />
          <span className="relative inline-flex size-2 rounded-full bg-current" />
        </span>
        <Activity className="size-3" aria-hidden />
        {LABELS.live}
      </span>
    )
  }
  if (status === 'connecting') {
    return (
      <span className="badge badge-demo" data-status="connecting" title="Connecting…">
        <Radio className="size-3 animate-pulse" aria-hidden />
        {LABELS.connecting}
      </span>
    )
  }
  if (status === 'stale') {
    return (
      <span
        className="badge badge-demo"
        data-status="stale"
        title="Connected, but no messages for 5 s. Is the simulation running?"
      >
        <TriangleAlert className="size-3" aria-hidden />
        {LABELS.stale}
      </span>
    )
  }
  return (
    <span
      className="badge badge-demo"
      data-status="demo"
      title="Synthetic demo data (no live backend)"
    >
      <CloudOff className="size-3" aria-hidden />
      {LABELS.demo}
    </span>
  )
}

export default ConnectionBadge
