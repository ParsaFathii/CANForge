// CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
// Copyright © 2026 Parsa Fathi
// SPDX-License-Identifier: Apache-2.0

import { DemoFeedClient } from '@/demo/demoFeed'
import { getDemoEngine } from '@/demo/engineInstance'
import { useSettingsStore } from '@/store/useSettingsStore'
import { Emitter } from '@/utils/emitter'
import { LiveFeedClient, resolveWsUrl } from '@/ws/liveFeed'
import type { FeedClient, FeedManagerEvents, FeedStatus } from '@/ws/types'

const HEALTH_PROBE_MS = 15000

type ManagerMode = 'idle' | 'live' | 'demo-forced' | 'demo-auto'

/**
 * Decides which feed backs the UI: the live WebSocket or the deterministic
 * demo engine. Demo is used when demo mode is enabled (forced) or when the
 * backend cannot be reached (auto fallback + periodic health probes).
 */
class FeedManager {
  private emitter = new Emitter<FeedManagerEvents>()
  private client: FeedClient | null = null
  private detach: Array<() => void> = []
  private mode: ManagerMode = 'idle'
  private probeTimer: ReturnType<typeof setInterval> | null = null
  private probeBaseUrl = ''

  on<K extends keyof FeedManagerEvents>(
    event: K,
    listener: (payload: FeedManagerEvents[K]) => void,
  ): () => void {
    return this.emitter.on(event, listener)
  }

  getMode(): ManagerMode {
    return this.mode
  }

  /** (Re)evaluate settings and start the appropriate feed. */
  apply(): void {
    this.stopClient()
    this.stopProbe()
    const { demoMode, baseUrl } = useSettingsStore.getState()
    if (demoMode) {
      this.startDemo('demo-forced', 'Demo mode is enabled in Settings')
      return
    }
    this.startLive(baseUrl)
  }

  /** REST layer hint: the backend just failed a network request. */
  reportBackendDown(): void {
    if (this.mode === 'demo-auto') {
      // Probe again soon instead of waiting for the full interval.
      this.probeOnce()
    }
  }

  private startLive(baseUrl: string): void {
    this.mode = 'live'
    this.emitStatus('connecting', 'Connecting to the CANForge backend…')
    const client = new LiveFeedClient(resolveWsUrl(baseUrl))
    this.attach(client)
    this.probeBaseUrl = baseUrl
    client.start()
  }

  private startDemo(mode: 'demo-forced' | 'demo-auto', reason: string): void {
    this.mode = mode
    const client = new DemoFeedClient(getDemoEngine())
    this.attach(client)
    this.emitStatus('demo', reason)
    client.start()
    if (mode === 'demo-auto') {
      this.startProbe()
    }
  }

  private attach(client: FeedClient): void {
    this.stopClient()
    this.client = client
    this.detach = [
      client.on('frames', (frames) => this.emitter.emit('frames', frames)),
      client.on('statistics', (statistics) =>
        this.emitter.emit('statistics', statistics),
      ),
      client.on('ecuStatus', (ecuStatus) =>
        this.emitter.emit('ecuStatus', ecuStatus),
      ),
      client.on('serverStatus', (serverStatus) =>
        this.emitter.emit('serverStatus', serverStatus),
      ),
      client.on('status', (status) => this.onClientStatus(status)),
      client.on('unreachable', () => {
        if (this.mode === 'live') {
          this.fallbackToDemo()
        }
      }),
    ]
  }

  private onClientStatus(status: FeedStatus): void {
    const reason =
      status === 'stale'
        ? 'Connected, but no data received for 5 s — is the simulation running?'
        : this.mode === 'demo-auto'
          ? 'Backend unreachable — showing synthetic demo data'
          : status === 'demo'
            ? 'Demo mode — synthetic data'
            : 'Connecting to the CANForge backend…'
    this.emitStatus(status, reason)
  }

  private fallbackToDemo(): void {
    this.stopClient()
    this.stopProbe()
    this.startDemo(
      'demo-auto',
      'Backend unreachable — showing synthetic demo data',
    )
  }

  private startProbe(): void {
    this.stopProbe()
    this.probeTimer = setInterval(() => {
      void this.probeOnce()
    }, HEALTH_PROBE_MS)
  }

  private async probeOnce(): Promise<void> {
    if (this.mode !== 'demo-auto' || useSettingsStore.getState().demoMode) {
      return
    }
    try {
      const response = await fetch(`${this.probeBaseUrl}/api/v1/health`)
      if (response.ok) {
        this.apply() // backend is back — reconnect live
      }
    } catch {
      /* still down */
    }
  }

  private stopProbe(): void {
    if (this.probeTimer !== null) {
      clearInterval(this.probeTimer)
      this.probeTimer = null
    }
  }

  private stopClient(): void {
    for (const detach of this.detach) {
      detach()
    }
    this.detach = []
    this.client?.stop()
    this.client = null
  }

  private emitStatus(status: FeedStatus, reason: string): void {
    this.emitter.emit('status', { status, reason })
  }
}

export const feedManager = new FeedManager()
