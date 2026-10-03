// CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
// Copyright © 2026 Parsa Fathi
// SPDX-License-Identifier: Apache-2.0

/** Minimal strictly-typed event emitter. */
export class Emitter<Events extends object> {
  private listeners = new Map<keyof Events, Set<(payload: unknown) => void>>()

  on<K extends keyof Events>(event: K, listener: (payload: Events[K]) => void): () => void {
    let set = this.listeners.get(event)
    if (!set) {
      set = new Set()
      this.listeners.set(event, set)
    }
    const wrapped = listener as (payload: unknown) => void
    set.add(wrapped)
    return () => {
      set?.delete(wrapped)
    }
  }

  emit<K extends keyof Events>(event: K, payload: Events[K]): void {
    const set = this.listeners.get(event)
    if (!set) {
      return
    }
    for (const listener of [...set]) {
      try {
        listener(payload)
      } catch (err) {
        // A faulty listener must not break the dispatch chain.
        console.error('[feed] listener error', err)
      }
    }
  }

  clear(): void {
    this.listeners.clear()
  }
}
