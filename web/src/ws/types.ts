// CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
// Copyright © 2026 Parsa Fathi
// SPDX-License-Identifier: Apache-2.0

import type {
  EcuStatus,
  Frame,
  Statistics,
} from '@/types/canforge'

/**
 * Feed status as observed by the UI.
 * - live: WebSocket connected and messages flowing
 * - connecting: WebSocket connecting / reconnecting
 * - stale: connected but no message received for > 5 s
 * - demo: synthetic data source (demo mode enabled or backend unreachable)
 */
export type FeedStatus = 'live' | 'connecting' | 'stale' | 'demo'

export type FeedChannel = 'frames' | 'statistics' | 'ecu_status'

export const FEED_CHANNELS: FeedChannel[] = [
  'frames',
  'statistics',
  'ecu_status',
]

export interface WsServerStatusData {
  connected: boolean
  engine_mode: string
  simulation_running: boolean
}

/** Server -> client messages over /ws. */
export type ServerMessage =
  | { channel: 'frames'; data: Frame[] }
  | { channel: 'statistics'; data: Statistics }
  | { channel: 'ecu_status'; data: EcuStatus[] }
  | { channel: 'status'; data: WsServerStatusData }
  | { type: 'pong' }

/** Client -> server messages over /ws. */
export type ClientMessage =
  | { type: 'subscribe'; channels: FeedChannel[] }
  | { type: 'unsubscribe'; channels: FeedChannel[] }
  | { type: 'ping' }

export interface FeedClientEvents {
  status: FeedStatus
  frames: Frame[]
  statistics: Statistics
  ecuStatus: EcuStatus[]
  serverStatus: WsServerStatusData
  /** Emitted when the live socket is deemed unreachable (switch to demo). */
  unreachable: void
}

/** Common interface shared by the live WebSocket client and the demo feed. */
export interface FeedClient {
  on<K extends keyof FeedClientEvents>(
    event: K,
    listener: (payload: FeedClientEvents[K]) => void,
  ): () => void
  start(): void
  stop(): void
}

/** Manager-level status event, adds the reason for demo/stale states. */
export interface ManagerStatusEvent {
  status: FeedStatus
  reason: string
}

export interface FeedManagerEvents {
  status: ManagerStatusEvent
  frames: Frame[]
  statistics: Statistics
  ecuStatus: EcuStatus[]
  serverStatus: WsServerStatusData
}

const VALID_CHANNELS: ReadonlySet<string> = new Set([
  'frames',
  'statistics',
  'ecu_status',
  'status',
])

/** Narrow an unknown parsed JSON value into a ServerMessage. */
export function isServerMessage(value: unknown): value is ServerMessage {
  if (typeof value !== 'object' || value === null) {
    return false
  }
  const record = value as Record<string, unknown>
  if (typeof record.type === 'string') {
    return record.type === 'pong'
  }
  return (
    typeof record.channel === 'string' && VALID_CHANNELS.has(record.channel)
  )
}
