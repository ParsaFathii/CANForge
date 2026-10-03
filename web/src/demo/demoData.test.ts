// CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
// Copyright © 2026 Parsa Fathi
// SPDX-License-Identifier: Apache-2.0

import { describe, expect, it } from 'vitest'
import { DEMO_EPOCH, DemoEngine } from '@/demo/demoEngine'
import { patternBytes } from '@/demo/patterns'
import type { Frame } from '@/types/canforge'
import { formatDataHex, formatHexId } from '@/utils/format'

function makeEngineAndRun(): Frame[] {
  const engine = new DemoEngine()
  engine.startSession()
  engine.advanceTo(5000)
  return [...engine.sessionFrames()]
}

describe('demo payload patterns (contract formulas)', () => {
  it('rpm_sweep computes the documented bytes at t = 2.5 s', () => {
    // raw rpm = round((800 + 700*sin(π/2)) / 0.25) = 6000 -> LE 70 17
    // coolant = 90 + 5 = 95 -> 5F, throttle = 20 + round(-12.99) = 7 -> 07
    expect(patternBytes('rpm_sweep', 2.5, 0)).toEqual([
      0x70, 0x17, 0x5f, 0x07, 0x00, 0x00, 0x00, 0x00,
    ])
  })

  it('speed_profile computes the documented bytes at t = 30 s', () => {
    // speed 50 km/h -> raw 5000 -> 88 13; odo 12347.1 km -> raw 123471 (0x1E24F)
    // -> LE 4F E2 01 00; fuel = round(74.7) = 75 -> 4B
    expect(patternBytes('speed_profile', 30, 0)).toEqual([
      0x88, 0x13, 0x4f, 0xe2, 0x01, 0x00, 0x4b, 0x00,
    ])
  })

  it('counter and toggle depend only on the emission counter', () => {
    expect(patternBytes('counter', 999, 258)).toEqual([
      0x02, 0x01, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
    ])
    expect(patternBytes('toggle', 999, 1)).toEqual([0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff])
    expect(patternBytes('toggle', 999, 2)).toEqual([0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00])
  })
})

describe('demo engine determinism', () => {
  it('the same seed produces identical first 50 frames', () => {
    const first = makeEngineAndRun().slice(0, 50)
    const second = makeEngineAndRun().slice(0, 50)
    expect(first).toEqual(second)
    expect(first.length).toBe(50)
  })

  it('every generated frame is valid per the contract', () => {
    const frames = makeEngineAndRun().slice(0, 100)
    for (const frame of frames) {
      expect(frame.can_id_hex).toBe(formatHexId(frame.can_id))
      expect(frame.data.length).toBe(frame.dlc)
      expect(frame.data_hex).toBe(formatDataHex(frame.data))
      expect(frame.data.every((byte) => byte >= 0 && byte <= 255)).toBe(true)
      expect(frame.direction).toBe('tx')
      expect(frame.flags).toEqual({ rtr: false, error: false })
      expect(frame.channel).toBe(0)
      expect(frame.extended).toBe(false)
      expect(frame.timestamp).toBeGreaterThanOrEqual(DEMO_EPOCH)
    }
    // First emission happens at t = 0 with the fixed demo epoch.
    expect(frames[0].timestamp).toBeCloseTo(DEMO_EPOCH, 3)
    // Emission order is schedule-driven: the 10 ms EngineStatus frame dominates.
    expect(frames[0].can_id).toBe(0x100)
  })

  it('statistics snapshot reports per-id counts and a 1 s window', () => {
    const engine = new DemoEngine()
    engine.startSession()
    engine.advanceTo(2000)
    const stats = engine.snapshotStats()
    expect(stats.total_frames).toBeGreaterThan(0)
    expect(stats.active_ecu_count).toBe(4)
    expect(stats.uptime_s).toBeCloseTo(2, 6)
    expect(Object.keys(stats.per_id_counts).sort()).toEqual(['0x100', '0x200', '0x300', '0x400'])
    // Frame rate: ~135 frames/s for the demo schedule (100 + 20 + 10 + 5).
    expect(stats.frames_per_second).toBeGreaterThanOrEqual(100)
    expect(stats.history.length).toBeGreaterThanOrEqual(2)
    expect(stats.history[0].t).toBeCloseTo(1, 6)
  })
})
