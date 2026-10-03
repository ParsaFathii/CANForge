// CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
// Copyright © 2026 Parsa Fathi
// SPDX-License-Identifier: Apache-2.0

/**
 * Formatting helpers: hex values, timestamps, durations, byte rates.
 * All functions are pure and deterministic (locale pinned to en-US).
 */

const UPPER_HEX = '0123456789ABCDEF'

/** Format a CAN id as uppercase hex with 0x prefix, e.g. 256 -> "0x100". */
export function formatHexId(canId: number): string {
  return `0x${canId.toString(16).toUpperCase()}`
}

function hexDigit(value: number): string {
  return UPPER_HEX[value & 0xf]
}

function toHexByte(value: number): string {
  return `${hexDigit(value >> 4)}${hexDigit(value)}`
}

/**
 * Parse a CAN id given as hex text ("0x100", "100", "1FF") or decimal text.
 * Returns null when the input is not a valid id (0..0x1FFFFFFF).
 */
export function parseHexId(input: string): number | null {
  const trimmed = input.trim()
  if (trimmed === '') {
    return null
  }
  const normalized = trimmed.toLowerCase().replace(/^0x/, '')
  if (!/^[0-9a-f]+$/.test(normalized)) {
    return null
  }
  const value = Number.parseInt(normalized, 16)
  if (!Number.isSafeInteger(value) || value < 0 || value > 0x1fffffff) {
    return null
  }
  return value
}

/** Byte array -> space separated uppercase hex, e.g. [16,39] -> "10 27". */
export function formatDataHex(data: readonly number[]): string {
  return data.map(toHexByte).join(' ')
}

/**
 * Parse a hex byte string into a byte array.
 * Accepts "10 27 00", "10,27,00", "10:27:00" and "102700" (even-length runs).
 * Returns null for invalid input (odd-length run, non-hex chars, > 0xFF).
 */
export function parseDataHex(input: string): number[] | null {
  const trimmed = input.trim()
  if (trimmed === '') {
    return null
  }
  const tokens = trimmed.split(/[\s,:;-]+/).filter((token) => token !== '')
  const bytes: number[] = []
  for (const token of tokens) {
    if (!/^[0-9a-fA-F]+$/.test(token)) {
      return null
    }
    if (token.length <= 2) {
      bytes.push(Number.parseInt(token, 16))
    } else if (token.length % 2 === 0) {
      for (let i = 0; i < token.length; i += 2) {
        bytes.push(Number.parseInt(token.slice(i, i + 2), 16))
      }
    } else {
      return null
    }
  }
  if (bytes.some((byte) => !Number.isInteger(byte) || byte < 0 || byte > 0xff)) {
    return null
  }
  return bytes
}

/** Epoch seconds -> "HH:MM:SS.mmm" (local time). */
export function formatTimestamp(timestampSeconds: number): string {
  const date = new Date(timestampSeconds * 1000)
  const hh = String(date.getHours()).padStart(2, '0')
  const mm = String(date.getMinutes()).padStart(2, '0')
  const ss = String(date.getSeconds()).padStart(2, '0')
  const ms = String(date.getMilliseconds()).padStart(3, '0')
  return `${hh}:${mm}:${ss}.${ms}`
}

/** Seconds -> "1h 04m 03s" / "4m 05s" / "12.5s" / "0s". */
export function formatDuration(totalSeconds: number): string {
  if (!Number.isFinite(totalSeconds) || totalSeconds < 0) {
    return '—'
  }
  const total = Math.floor(totalSeconds)
  const hours = Math.floor(total / 3600)
  const minutes = Math.floor((total % 3600) / 60)
  const seconds = total % 60
  if (hours > 0) {
    return `${hours}h ${String(minutes).padStart(2, '0')}m ${String(seconds).padStart(2, '0')}s`
  }
  if (minutes > 0) {
    return `${minutes}m ${String(seconds).padStart(2, '0')}s`
  }
  if (totalSeconds < 10) {
    return `${totalSeconds.toFixed(1)}s`
  }
  return `${seconds}s`
}

const numberFormatter = new Intl.NumberFormat('en-US', {
  maximumFractionDigits: 0,
})

/** Grouped integer formatting (en-US), e.g. 12345 -> "12,345". */
export function formatCount(value: number): string {
  return numberFormatter.format(Math.round(value))
}

/** Fixed decimals without trailing zeros for display, e.g. 1000 -> "1000", 12.50 -> "12.5". */
export function formatNumberValue(value: number, maxFractionDigits = 2): string {
  if (!Number.isFinite(value)) {
    return '—'
  }
  const fixed = value.toFixed(maxFractionDigits)
  if (!fixed.includes('.')) {
    return fixed
  }
  // Trim trailing fractional zeros and a dangling decimal point.
  return fixed.replace(/0+$/, '').replace(/\.$/, '')
}

/** Bytes-per-second rate -> "987 B/s", "12.3 kB/s", "1.2 MB/s". */
export function formatBytesPerSecond(bytesPerSecond: number): string {
  if (!Number.isFinite(bytesPerSecond) || bytesPerSecond < 0) {
    return '—'
  }
  if (bytesPerSecond < 1000) {
    return `${Math.round(bytesPerSecond)} B/s`
  }
  if (bytesPerSecond < 1_000_000) {
    return `${(bytesPerSecond / 1000).toFixed(1)} kB/s`
  }
  return `${(bytesPerSecond / 1_000_000).toFixed(1)} MB/s`
}

/** Percentage with up to 3 decimals, trimming trailing zeros, e.g. 0.16 -> "0.16%". */
export function formatPercent(value: number): string {
  if (!Number.isFinite(value)) {
    return '—'
  }
  return `${formatNumberValue(value, 3)}%`
}

/** Bitrate, e.g. 500000 -> "500 kbit/s". */
export function formatBitrate(bitsPerSecond: number): string {
  if (bitsPerSecond >= 1_000_000) {
    return `${(bitsPerSecond / 1_000_000).toFixed(bitsPerSecond % 1_000_000 === 0 ? 0 : 1)} Mbit/s`
  }
  return `${Math.round(bitsPerSecond / 1000)} kbit/s`
}
