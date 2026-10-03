// CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
// Copyright © 2026 Parsa Fathi
// SPDX-License-Identifier: Apache-2.0

/**
 * Payload pattern generators with semantics IDENTICAL to the contract
 * (C++ engine and Python fallback implement the same formulas):
 *   t = simulation uptime in seconds, seq = per-message emission counter.
 */

import type { DemoPattern } from '@/demo/demoDatabase'

const TWO_PI = Math.PI * 2

function u16leBytes(value: number): [number, number] {
  const clamped = value & 0xffff
  return [clamped & 0xff, (clamped >> 8) & 0xff]
}

function u32leBytes(value: number): [number, number, number, number] {
  const clamped = value % 0x100000000
  return [
    clamped & 0xff,
    (clamped >>> 8) & 0xff,
    (clamped >>> 16) & 0xff,
    (clamped >>> 24) & 0xff,
  ]
}

function byte(value: number): number {
  return value & 0xff
}

/**
 * Compute the 8 payload bytes for a pattern.
 * - counter / toggle depend only on `seq`
 * - rpm_sweep / speed_profile depend only on `t`
 */
export function patternBytes(pattern: DemoPattern, t: number, seq: number): number[] {
  switch (pattern) {
    case 'counter': {
      const data = new Array<number>(8).fill(0)
      data[0] = byte(seq)
      data[1] = byte(seq >> 8)
      return data
    }
    case 'toggle': {
      const fill = seq % 2 === 0 ? 0x00 : 0xff
      return new Array<number>(8).fill(fill)
    }
    case 'rpm_sweep': {
      const rpmRaw = Math.round((800 + 700 * Math.sin((TWO_PI * t) / 10)) / 0.25)
      const coolant = 90 + Math.round(5 * Math.sin((TWO_PI * t) / 10))
      const throttle = 20 + Math.round(15 * Math.sin((TWO_PI * t) / 3))
      const [rpmLow, rpmHigh] = u16leBytes(rpmRaw)
      return [rpmLow, rpmHigh, byte(coolant), byte(throttle), 0, 0, 0, 0]
    }
    case 'speed_profile': {
      const speedKmh = 50 + 50 * Math.sin((TWO_PI * t) / 30)
      const speedRaw = Math.round(speedKmh / 0.01)
      const odoKm = 12345.6 + t * 0.05
      const odoRaw = Math.round(odoKm / 0.1)
      const fuel = Math.max(0, 75 - t * 0.01)
      const [speedLow, speedHigh] = u16leBytes(speedRaw)
      const [odo0, odo1, odo2, odo3] = u32leBytes(odoRaw)
      return [speedLow, speedHigh, odo0, odo1, odo2, odo3, byte(Math.round(fuel)), 0]
    }
    default: {
      // Exhaustive switch guard — a new pattern must be handled explicitly.
      const exhaustive: never = pattern
      throw new Error(`Unknown demo pattern: ${String(exhaustive)}`)
    }
  }
}
