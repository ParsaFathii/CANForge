// CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
// Copyright © 2026 Parsa Fathi
// SPDX-License-Identifier: Apache-2.0

import { create } from 'zustand'
import type { FeedStatus, WsServerStatusData } from '@/ws/types'

export interface ConnectionState {
  status: FeedStatus
  /** Human-readable explanation for demo/stale/connecting states. */
  reason: string
  serverStatus: WsServerStatusData | null
  lastChangedAt: number
  setStatus: (status: FeedStatus, reason?: string) => void
  setServerStatus: (serverStatus: WsServerStatusData) => void
}

export const useConnectionStore = create<ConnectionState>()((set) => ({
  status: 'connecting',
  reason: 'Connecting to the CANForge backend…',
  serverStatus: null,
  lastChangedAt: Date.now(),
  setStatus: (status, reason = '') =>
    set({ status, reason, lastChangedAt: Date.now() }),
  setServerStatus: (serverStatus) => set({ serverStatus }),
}))
