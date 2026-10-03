// CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
// Copyright © 2026 Parsa Fathi
// SPDX-License-Identifier: Apache-2.0

import type {
  DecodedSignal,
  Frame,
  MessageDefinition,
  SignalDefinition,
} from '@/types/canforge'
import { formatNumberValue } from '@/utils/format'

/**
 * Local signal decoding following the shared contract:
 *   physical = raw * scale + offset
 *   in_range  = minimum <= physical <= maximum (when bounds present)
 * Intel numbering: start_bit counts from the LSB of byte 0 upward.
 * Motorola numbering: start_bit is the MSB position in standard DBC numbering.
 */

/** Map a DBC Motorola bit number to a linear (byte, bit-in-byte) position. */
function motorolaSequence(startBit: number, length: number): number[] {
  const indices: number[] = []
  let current = startBit
  for (let i = 0; i < length; i++) {
    indices.push(current)
    const bitInByte = current & 7
    if (bitInByte === 0) {
      current += 15 // LSB of byte b -> MSB of byte b+1
    } else {
      current -= 1
    }
  }
  return indices
}

/** Extract the unsigned raw value of a signal from a payload byte array. */
export function extractRawValue(
  data: readonly number[],
  signal: SignalDefinition,
): number {
  if (signal.bit_length <= 0 || signal.bit_length > 64) {
    throw new Error(`Invalid bit length for signal ${signal.name}`)
  }
  // Powers of two via multiplication: bit shifts are 32-bit only in JS.
  let raw = 0
  if (signal.byte_order === 'motorola') {
    const sequence = motorolaSequence(signal.start_bit, signal.bit_length)
    sequence.forEach((dbcIndex, significance) => {
      const byte = data[dbcIndex >> 3] ?? 0
      const bitInByte = dbcIndex & 7 // 7 = MSB of the byte
      const bit = (byte >> bitInByte) & 1
      // sequence[0] is the most significant bit of the signal
      raw += bit * 2 ** (signal.bit_length - 1 - significance)
    })
  } else {
    for (let i = 0; i < signal.bit_length; i++) {
      const absoluteBit = signal.start_bit + i
      const byte = data[absoluteBit >> 3] ?? 0
      const bit = (byte >> (absoluteBit & 7)) & 1
      raw += bit * 2 ** i
    }
  }
  if (raw > 0xffffffffffffffff) {
    raw = 0xffffffffffffffff
  }
  return raw
}

function applySigned(raw: number, bitLength: number, isSigned: boolean): number {
  if (!isSigned) {
    return raw
  }
  const signWeight = 2 ** (bitLength - 1)
  if (raw >= signWeight) {
    return raw - 2 * signWeight
  }
  return raw
}

/** Decode a single signal (raw extraction + scale/offset + range check). */
export function decodeSignal(
  data: readonly number[],
  signal: SignalDefinition,
): DecodedSignal {
  const unsignedRaw = extractRawValue(data, signal)
  const raw = applySigned(unsignedRaw, signal.bit_length, signal.is_signed)
  const physical = raw * signal.scale + signal.offset
  const inRange =
    signal.minimum === null || signal.maximum === null
      ? true
      : physical >= signal.minimum && physical <= signal.maximum
  return {
    name: signal.name,
    raw_value: raw,
    physical_value: physical,
    unit: signal.unit,
    in_range: inRange,
  }
}

export interface FrameDecodeResult {
  message: MessageDefinition | null
  signals: DecodedSignal[]
}

/** Decode all signals of a frame against a message database. */
export function decodeFrame(
  frame: Frame,
  messages: readonly MessageDefinition[],
): FrameDecodeResult {
  const message =
    messages.find((candidate) => candidate.can_id === frame.can_id) ?? null
  if (!message) {
    return { message: null, signals: [] }
  }
  return {
    message,
    signals: message.signals.map((signal) => decodeSignal(frame.data, signal)),
  }
}

/** Human label for a decoded physical value, e.g. "1000 rpm". */
export function formatDecodedValue(
  signal: DecodedSignal,
  maxFractionDigits = 2,
): string {
  const value = formatNumberValue(signal.physical_value, maxFractionDigits)
  return signal.unit ? `${value} ${signal.unit}` : value
}
