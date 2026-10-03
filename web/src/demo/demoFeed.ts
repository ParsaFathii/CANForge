// CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
// Copyright © 2026 Parsa Fathi
// SPDX-License-Identifier: Apache-2.0

import type { DemoEngine } from '@/demo/demoEngine'
import { Emitter } from '@/utils/emitter'
import type { FeedClient, FeedClientEvents } from '@/ws/types'

const TICK_MS = 100
const SLOW_TICKS = 10 // statistics / ecu_status cadence ≈ 1 s

/**
 * Feed client backed by the deterministic demo engine. Emits the same typed
 * events as the live WebSocket client (frames batches every ~100 ms,
 * statistics + ecu_status every ~1 s, server status every ~1 s).
 */
export class DemoFeedClient implements FeedClient {
  private readonly engine: DemoEngine
  private emitter = new Emitter<FeedClientEvents>()
  private timer: ReturnType<typeof setInterval> | null = null
  private tickCount = 0

  constructor(engine: DemoEngine) {
    this.engine = engine
  }

  on<K extends keyof FeedClientEvents>(
    event: K,
    listener: (payload: FeedClientEvents[K]) => void,
  ): () => void {
    return this.emitter.on(event, listener)
  }

  start(): void {
    if (this.timer !== null) {
      return
    }
    // A demo session always produces data immediately.
    if (!this.engine.isRunning()) {
      this.engine.startSession()
    }
    this.emitter.emit('status', 'demo')
    this.emitter.emit('serverStatus', this.engine.getServerStatus())
    this.timer = setInterval(() => {
      this.engine.step(TICK_MS)
      const batch = this.engine.drainPending()
      if (batch.length > 0) {
        this.emitter.emit('frames', batch)
      }
      this.tickCount += 1
      if (this.tickCount % SLOW_TICKS === 0) {
        this.emitter.emit('statistics', this.engine.snapshotStats())
        this.emitter.emit('ecuStatus', this.engine.ecuStatuses())
        this.emitter.emit('serverStatus', this.engine.getServerStatus())
      }
    }, TICK_MS)
  }

  stop(): void {
    if (this.timer !== null) {
      clearInterval(this.timer)
      this.timer = null
    }
  }
}
