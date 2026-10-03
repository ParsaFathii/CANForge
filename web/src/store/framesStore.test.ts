// CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
// Copyright © 2026 Parsa Fathi
// SPDX-License-Identifier: Apache-2.0

import { beforeEach, describe, expect, it } from 'vitest'
import {
  FRAME_BUFFER_CAP,
  useFramesStore,
} from '@/store/useFramesStore'
import { buildFrame, DEMO_EPOCH } from '@/demo/demoEngine'
import type { Frame } from '@/types/canforge'

function makeFrame(index: number, canId = 0x100): Frame {
  return buildFrame(canId, 8, [index & 0xff, 0, 0, 0, 0, 0, 0, 0], 'tx', index * 10)
}

describe('frames ring buffer store', () => {
  beforeEach(() => {
    useFramesStore.getState().reset()
  })

  it('caps the buffer at 300 frames and keeps the newest first', () => {
    const store = useFramesStore.getState()
    // Push 350 frames in batches of 10 (batches arrive oldest -> newest).
    for (let batch = 0; batch < 35; batch++) {
      const frames: Frame[] = []
      for (let offset = 0; offset < 10; offset++) {
        frames.push(makeFrame(batch * 10 + offset))
      }
      store.pushFrames(frames)
    }
    const state = useFramesStore.getState()
    expect(state.frames.length).toBe(FRAME_BUFFER_CAP)
    expect(state.totalReceived).toBe(350)
    // Head is the newest frame (index 349); tail is the 300th newest (index 349 - 299).
    expect(state.frames[0].data[0]).toBe(349 & 0xff)
    expect(state.frames[FRAME_BUFFER_CAP - 1].data[0]).toBe(50 & 0xff)
    // Timestamps are ordered newest -> oldest.
    const timestamps = state.frames.map((frame) => frame.timestamp)
    const sorted = [...timestamps].sort((a, b) => b - a)
    expect(timestamps).toEqual(sorted)
    expect(state.frames[0].timestamp).toBeCloseTo(DEMO_EPOCH + 3.49, 3)
  })

  it('ignores empty batches and resets cleanly', () => {
    const store = useFramesStore.getState()
    store.pushFrames([])
    expect(useFramesStore.getState().frames.length).toBe(0)
    store.pushFrames([makeFrame(0)])
    expect(useFramesStore.getState().frames.length).toBe(1)
    useFramesStore.getState().reset()
    const state = useFramesStore.getState()
    expect(state.frames).toEqual([])
    expect(state.totalReceived).toBe(0)
  })
})
