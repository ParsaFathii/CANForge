// CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
// Copyright © 2026 Parsa Fathi
// SPDX-License-Identifier: Apache-2.0

import { create } from 'zustand'
import type { Frame } from '@/types/canforge'

/** Rolling frame window size (newest first). */
export const FRAME_BUFFER_CAP = 300

export interface FramesState {
  frames: Frame[]
  totalReceived: number
  pushFrames: (batch: readonly Frame[]) => void
  reset: () => void
}

/**
 * Ring buffer of the most recent frames (cap 300, newest first).
 * Batches arrive oldest -> newest and are prepended in reversed order.
 */
export const useFramesStore = create<FramesState>()((set) => ({
  frames: [],
  totalReceived: 0,
  pushFrames: (batch) => {
    if (batch.length === 0) {
      return
    }
    set((state) => {
      const newestFirst = [...batch]
      newestFirst.reverse()
      return {
        frames: [...newestFirst, ...state.frames].slice(0, FRAME_BUFFER_CAP),
        totalReceived: state.totalReceived + batch.length,
      }
    })
  },
  reset: () => set({ frames: [], totalReceived: 0 }),
}))
