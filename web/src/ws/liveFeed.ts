// CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
// Copyright © 2026 Parsa Fathi
// SPDX-License-Identifier: Apache-2.0

import { Emitter } from '@/utils/emitter'
import {
  FEED_CHANNELS,
  isServerMessage,
  type ClientMessage,
  type FeedClient,
  type FeedClientEvents,
  type ServerMessage,
} from '@/ws/types'

const OPEN_TIMEOUT_MS = 4000
const STALE_AFTER_MS = 5000
const PING_INTERVAL_MS = 15000
const MAX_BACKOFF_MS = 30000
const INITIAL_BACKOFF_MS = 1000
/** Consecutive failed connections before the backend is deemed unreachable. */
const FAILURES_BEFORE_UNREACHABLE = 3

/** Resolve a base URL (possibly '' = same origin) into a WebSocket URL. */
export function resolveWsUrl(baseUrl: string, path = '/ws'): string {
  const trimmed = baseUrl.trim()
  let url: string
  if (trimmed.startsWith('ws://') || trimmed.startsWith('wss://')) {
    url = trimmed
  } else if (trimmed.startsWith('https://')) {
    url = `wss://${trimmed.slice('https://'.length)}`
  } else if (trimmed.startsWith('http://')) {
    url = `ws://${trimmed.slice('http://'.length)}`
  } else if (trimmed === '') {
    const protocol =
      globalThis.location?.protocol === 'https:' ? 'wss:' : 'ws:'
    url = `${protocol}//${globalThis.location?.host ?? 'localhost'}`
  } else {
    url = `ws://${trimmed}`
  }
  const normalized = url.replace(/\/+$/, '')
  return normalized.endsWith(path) ? normalized : `${normalized}${path}`
}

/**
 * Live WebSocket client for the /ws endpoint.
 * - subscribes to frames + statistics + ecu_status on connect
 * - exponential backoff reconnect (1 s -> 30 s)
 * - stale detection: no message for 5 s while open => 'stale'
 * - emits 'unreachable' after 3 consecutive failed connects
 */
export class LiveFeedClient implements FeedClient {
  private readonly url: string
  private emitter = new Emitter<FeedClientEvents>()
  private socket: WebSocket | null = null
  private backoffMs = INITIAL_BACKOFF_MS
  private consecutiveFailures = 0
  private unreachableEmitted = false
  private manuallyStopped = false
  private openTimer: ReturnType<typeof setTimeout> | null = null
  private reconnectTimer: ReturnType<typeof setTimeout> | null = null
  private staleTimer: ReturnType<typeof setInterval> | null = null
  private pingTimer: ReturnType<typeof setInterval> | null = null
  private lastMessageAt = 0
  private status: 'connecting' | 'live' | 'stale' = 'connecting'

  constructor(url: string) {
    this.url = url
  }

  on<K extends keyof FeedClientEvents>(
    event: K,
    listener: (payload: FeedClientEvents[K]) => void,
  ): () => void {
    return this.emitter.on(event, listener)
  }

  start(): void {
    this.manuallyStopped = false
    this.connect()
  }

  stop(): void {
    this.manuallyStopped = true
    this.clearTimers()
    if (this.socket !== null) {
      this.socket.onopen = null
      this.socket.onmessage = null
      this.socket.onerror = null
      this.socket.onclose = null
      try {
        this.socket.close()
      } catch {
        /* ignore close errors */
      }
      this.socket = null
    }
  }

  private setStatus(status: 'connecting' | 'live' | 'stale'): void {
    if (this.status !== status) {
      this.status = status
      this.emitter.emit('status', status)
    }
  }

  private connect(): void {
    if (this.manuallyStopped) {
      return
    }
    this.clearTimers()
    this.setStatus('connecting')
    const socket = new WebSocket(this.url)
    this.socket = socket
    this.openTimer = setTimeout(() => {
      if (socket.readyState !== WebSocket.OPEN) {
        // Connection attempt stalled — force the failure path.
        try {
          socket.close()
        } catch {
          /* ignore */
        }
      }
    }, OPEN_TIMEOUT_MS)

    socket.onopen = () => {
      if (this.socket !== socket) {
        return
      }
      this.consecutiveFailures = 0
      this.backoffMs = INITIAL_BACKOFF_MS
      this.lastMessageAt = Date.now()
      this.send({ type: 'subscribe', channels: [...FEED_CHANNELS] })
      this.setStatus('live')
      this.startWatchdog()
      this.pingTimer = setInterval(() => {
        this.send({ type: 'ping' })
      }, PING_INTERVAL_MS)
    }

    socket.onmessage = (event: MessageEvent) => {
      if (this.socket !== socket) {
        return
      }
      this.lastMessageAt = Date.now()
      if (this.status === 'stale') {
        this.setStatus('live')
      }
      let parsed: unknown
      try {
        parsed = JSON.parse(typeof event.data === 'string' ? event.data : '')
      } catch {
        return
      }
      if (!isServerMessage(parsed)) {
        return
      }
      this.dispatch(parsed)
    }

    socket.onerror = () => {
      // onclose always follows; handled there.
    }

    socket.onclose = () => {
      if (this.socket !== socket) {
        return
      }
      this.socket = null
      this.clearTimers()
      if (this.manuallyStopped) {
        return
      }
      this.consecutiveFailures += 1
      if (
        !this.unreachableEmitted &&
        this.consecutiveFailures >= FAILURES_BEFORE_UNREACHABLE
      ) {
        this.unreachableEmitted = true
        this.emitter.emit('unreachable', undefined)
        return
      }
      if (this.unreachableEmitted) {
        // The manager owns recovery (health probes); stop retrying.
        return
      }
      this.setStatus('connecting')
      this.reconnectTimer = setTimeout(() => {
        this.connect()
      }, this.backoffMs)
      this.backoffMs = Math.min(this.backoffMs * 2, MAX_BACKOFF_MS)
    }
  }

  private dispatch(message: ServerMessage): void {
    if ('type' in message) {
      return // pong — only freshness matters
    }
    switch (message.channel) {
      case 'frames':
        this.emitter.emit('frames', message.data)
        break
      case 'statistics':
        this.emitter.emit('statistics', message.data)
        break
      case 'ecu_status':
        this.emitter.emit('ecuStatus', message.data)
        break
      case 'status':
        this.emitter.emit('serverStatus', message.data)
        break
    }
  }

  private send(message: ClientMessage): void {
    if (this.socket?.readyState === WebSocket.OPEN) {
      this.socket.send(JSON.stringify(message))
    }
  }

  private startWatchdog(): void {
    this.staleTimer = setInterval(() => {
      if (
        this.socket?.readyState === WebSocket.OPEN &&
        Date.now() - this.lastMessageAt > STALE_AFTER_MS
      ) {
        this.setStatus('stale')
      }
    }, 1000)
  }

  private clearTimers(): void {
    if (this.openTimer !== null) {
      clearTimeout(this.openTimer)
      this.openTimer = null
    }
    if (this.reconnectTimer !== null) {
      clearTimeout(this.reconnectTimer)
      this.reconnectTimer = null
    }
    if (this.staleTimer !== null) {
      clearInterval(this.staleTimer)
      this.staleTimer = null
    }
    if (this.pingTimer !== null) {
      clearInterval(this.pingTimer)
      this.pingTimer = null
    }
  }
}
