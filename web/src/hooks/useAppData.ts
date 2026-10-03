// CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
// Copyright © 2026 Parsa Fathi
// SPDX-License-Identifier: Apache-2.0

import { useCallback, useEffect, useRef, useState } from 'react'
import type { Sourced } from '@/api/dataSource'
import { useFramesStore } from '@/store/useFramesStore'
import { useSettingsStore } from '@/store/useSettingsStore'
import type { Frame } from '@/types/canforge'

/** Apply the persisted theme class to <html>. */
export function useTheme(): void {
  const theme = useSettingsStore((state) => state.theme)
  useEffect(() => {
    document.documentElement.classList.toggle('dark', theme === 'dark')
  }, [theme])
}

export interface SourcedResult<T> {
  data: T | null
  demo: boolean
  loading: boolean
  error: string | null
  reload: () => void
}

/**
 * Async loader for dataSource calls with loading / error / demo state.
 * `deps` behaves like useEffect dependencies.
 */
export function useSourced<T>(
  loader: () => Promise<Sourced<T>>,
  deps: readonly unknown[],
): SourcedResult<T> {
  const [data, setData] = useState<T | null>(null)
  const [demo, setDemo] = useState(false)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [nonce, setNonce] = useState(0)
  const loaderRef = useRef(loader)
  loaderRef.current = loader

  useEffect(() => {
    let cancelled = false
    setLoading(true)
    setError(null)
    loaderRef
      .current()
      .then((result) => {
        if (cancelled) {
          return
        }
        setData(result.data)
        setDemo(result.demo)
        setLoading(false)
      })
      .catch((err: unknown) => {
        if (cancelled) {
          return
        }
        setError(err instanceof Error ? err.message : String(err))
        setLoading(false)
      })
    return () => {
      cancelled = true
    }
    // Reloadable async loader; deps provided by the caller.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [...deps, nonce])

  const reload = useCallback(() => {
    setNonce((value) => value + 1)
  }, [])

  return { data, demo, loading, error, reload }
}

/** Whole rolling frame buffer (newest first), re-rendering on every batch. */
export function useFrames(): Frame[] {
  return useFramesStore((state) => state.frames)
}

/** Latest frame for a CAN id from the rolling buffer, or null. */
export function useLatestFrameForId(canId: number): Frame | null {
  const frames = useFramesStore((state) => state.frames)
  return frames.find((frame) => frame.can_id === canId) ?? null
}

/**
 * Freeze a live value while `paused` is true. The underlying store keeps
 * buffering; the returned snapshot simply stops updating while paused.
 */
export function useFreezeWhenPaused<T>(paused: boolean, value: T): T {
  const [state, setState] = useState<{ paused: boolean; value: T } | null>(null)
  // Capture the value at the moment the stream is paused (render-adjust
  // pattern — no effect, no ref access during render).
  if (state === null || state.paused !== paused) {
    setState({ paused, value })
  }
  if (paused) {
    return state?.value ?? value
  }
  return value
}

/**
 * Count frames received from the feed while `active` is true.
 * Resets whenever `active` flips or `resetKey` changes.
 */
export function useFrameCounter(active: boolean, resetKey: unknown = 0): number {
  const total = useFramesStore((state) => state.totalReceived)
  const [anchor, setAnchor] = useState<{ active: boolean; base: number; key: unknown } | null>(
    null,
  )
  // Adjusting state during render (React-sanctioned) keeps this effect-free.
  if (
    anchor === null ||
    anchor.active !== active ||
    !Object.is(anchor.key, resetKey)
  ) {
    setAnchor({ active, base: total, key: resetKey })
  }
  if (!active) {
    return 0
  }
  return Math.max(0, total - (anchor?.base ?? total))
}

/**
 * Capture frames received while `active` is true (oldest first).
 * The capture persists after `active` turns false; it is cleared when a new
 * capture starts (or `resetKey` changes). Used for the replay preview.
 */
export function useCapturedFrames(active: boolean, resetKey: unknown = 0): Frame[] {
  const total = useFramesStore((state) => state.totalReceived)
  const buffer = useFramesStore((state) => state.frames)
  const [capture, setCapture] = useState<{
    active: boolean
    base: number
    key: unknown
    frames: Frame[]
  } | null>(null)

  if (
    capture === null ||
    capture.active !== active ||
    !Object.is(capture.key, resetKey)
  ) {
    setCapture({
      active,
      base: total,
      key: resetKey,
      frames: active ? [] : (capture?.frames ?? []),
    })
  }
  if (!active || capture === null) {
    return capture?.frames ?? []
  }
  const delta = total - capture.base
  if (delta > 0) {
    const fresh = buffer.slice(0, delta).reverse()
    const next = [...capture.frames, ...fresh]
    setCapture({ active: true, base: total, key: resetKey, frames: next })
    return next
  }
  return capture.frames
}

export interface ChartColors {
  grid: string
  axis: string
  line: string
  line2: string
  fill: string
}

/** Theme-aware chart colors (emerald/teal accents, no indigo/blue). */
export function useChartColors(): ChartColors {
  const theme = useSettingsStore((state) => state.theme)
  return theme === 'dark'
    ? {
        grid: '#1e293b',
        axis: '#94a3b8',
        line: '#34d399',
        line2: '#2dd4bf',
        fill: '#10b981',
      }
    : {
        grid: '#e2e8f0',
        axis: '#64748b',
        line: '#059669',
        line2: '#0d9488',
        fill: '#059669',
      }
}
