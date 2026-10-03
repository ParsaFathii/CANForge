// CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
// Copyright © 2026 Parsa Fathi
// SPDX-License-Identifier: Apache-2.0

import { describe, expect, it } from 'vitest'
import {
  formatBytesPerSecond,
  formatCount,
  formatDataHex,
  formatDuration,
  formatHexId,
  formatPercent,
  formatTimestamp,
  parseDataHex,
  parseHexId,
} from '@/utils/format'

describe('hex formatting', () => {
  it('formatHexId renders uppercase hex with 0x prefix', () => {
    expect(formatHexId(256)).toBe('0x100')
    expect(formatHexId(0x1abc)).toBe('0x1ABC')
    expect(formatHexId(0)).toBe('0x0')
  })

  it('parseHexId accepts 0x-prefixed, bare hex and rejects invalid input', () => {
    expect(parseHexId('0x100')).toBe(0x100)
    expect(parseHexId('100')).toBe(0x100)
    expect(parseHexId(' 0x1ff ')).toBe(0x1ff)
    expect(parseHexId('0x1FFFFFFF')).toBe(0x1fffffff)
    expect(parseHexId('')).toBeNull()
    expect(parseHexId('hello')).toBeNull()
    expect(parseHexId('0x20000000')).toBeNull() // beyond 29-bit range
  })

  it('formatDataHex renders space separated uppercase bytes', () => {
    expect(formatDataHex([16, 39, 0, 255])).toBe('10 27 00 FF')
    expect(formatDataHex([])).toBe('')
  })

  it('parseDataHex parses separators and even-length runs', () => {
    expect(parseDataHex('10 27 00')).toEqual([0x10, 0x27, 0x00])
    expect(parseDataHex('10,27:00')).toEqual([0x10, 0x27, 0x00])
    expect(parseDataHex('102700')).toEqual([0x10, 0x27, 0x00])
    expect(parseDataHex('')).toBeNull()
    expect(parseDataHex('10 27Z')).toBeNull()
    expect(parseDataHex('102')).toBeNull() // odd-length run
  })
})

describe('timestamp and duration formatting', () => {
  it('formatTimestamp renders HH:MM:SS.mmm', () => {
    const value = formatTimestamp(1767225600.123)
    expect(value).toMatch(/^\d{2}:\d{2}:\d{2}\.123$/)
  })

  it('formatDuration renders human readable durations', () => {
    expect(formatDuration(0)).toBe('0.0s')
    expect(formatDuration(8.94)).toBe('8.9s')
    expect(formatDuration(12.34)).toBe('12s')
    expect(formatDuration(59)).toBe('59s')
    expect(formatDuration(65)).toBe('1m 05s')
    expect(formatDuration(3723)).toBe('1h 02m 03s')
    expect(formatDuration(-5)).toBe('—')
  })
})

describe('number formatting', () => {
  it('formatCount groups thousands (en-US)', () => {
    expect(formatCount(1234567)).toBe('1,234,567')
    expect(formatCount(0)).toBe('0')
  })

  it('formatBytesPerSecond renders B/s, kB/s and MB/s', () => {
    expect(formatBytesPerSecond(987)).toBe('987 B/s')
    expect(formatBytesPerSecond(1234)).toBe('1.2 kB/s')
    expect(formatBytesPerSecond(1500000)).toBe('1.5 MB/s')
  })

  it('formatPercent trims trailing zeros', () => {
    expect(formatPercent(0.16)).toBe('0.16%')
    expect(formatPercent(3.5)).toBe('3.5%')
    expect(formatPercent(2)).toBe('2%')
  })
})
