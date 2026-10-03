// CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
// Copyright © 2026 Parsa Fathi
// SPDX-License-Identifier: Apache-2.0

import { useEffect } from 'react'
import { useConnectionStore } from '@/store/useConnectionStore'
import { useEcuStore } from '@/store/useEcuStore'
import { useFramesStore } from '@/store/useFramesStore'
import { useSettingsStore } from '@/store/useSettingsStore'
import { useSimulationStore } from '@/store/useSimulationStore'
import { feedManager } from '@/ws/feedManager'
import type { FeedStatus } from '@/ws/types'

/**
 * Boots the feed manager and pipes its events into the zustand stores.
 * Mounted once at the app root; re-applies when relevant settings change.
 */
export function useFeedBinding(): void {
  const demoMode = useSettingsStore((state) => state.demoMode)
  const baseUrl = useSettingsStore((state) => state.baseUrl)

  useEffect(() => {
    feedManager.apply()
  }, [demoMode, baseUrl])

  useEffect(() => {
    let previousStatus: FeedStatus | null = null
    const unbindStatus = feedManager.on('status', ({ status, reason }) => {
      const connection = useConnectionStore.getState()
      if (previousStatus !== null && previousStatus !== status) {
        // Switching data sources — start from a clean stream.
        useFramesStore.getState().reset()
      }
      previousStatus = status
      connection.setStatus(status, reason)
    })
    const unbindFrames = feedManager.on('frames', (batch) => {
      useFramesStore.getState().pushFrames(batch)
    })
    const unbindStatistics = feedManager.on('statistics', (statistics) => {
      useSimulationStore.getState().setStatistics(statistics)
    })
    const unbindEcuStatus = feedManager.on('ecuStatus', (statuses) => {
      useEcuStore.getState().applyStatuses(statuses)
    })
    const unbindServerStatus = feedManager.on('serverStatus', (serverStatus) => {
      useConnectionStore.getState().setServerStatus(serverStatus)
      useSimulationStore.getState().setServerStatus(serverStatus)
    })
    return () => {
      unbindStatus()
      unbindFrames()
      unbindStatistics()
      unbindEcuStatus()
      unbindServerStatus()
    }
  }, [])
}
