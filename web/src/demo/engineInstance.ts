// CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
// Copyright © 2026 Parsa Fathi
// SPDX-License-Identifier: Apache-2.0

import { DemoEngine } from '@/demo/demoEngine'

let singleton: DemoEngine | null = null

/**
 * Shared demo engine singleton. Both the demo feed and the REST fallback
 * layer read from the same engine so the whole UI shows one consistent
 * (deterministic, seeded) simulation.
 */
export function getDemoEngine(): DemoEngine {
  if (!singleton) {
    singleton = new DemoEngine()
  }
  return singleton
}

/** Test helper: reset the singleton so a fresh engine is created. */
export function resetDemoEngine(): DemoEngine {
  singleton = new DemoEngine()
  return singleton
}
