// CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
// Copyright © 2026 Parsa Fathi
// SPDX-License-Identifier: Apache-2.0

import { create } from 'zustand'
import type { Statistics } from '@/types/canforge'

export interface SimulationState {
  statistics: Statistics | null
  simulationRunning: boolean
  sessionId: string | null
  engineMode: string | null
  setStatistics: (statistics: Statistics) => void
  setSimulationRunning: (running: boolean) => void
  setServerStatus: (payload: { simulation_running: boolean; engine_mode: string }) => void
  setSessionId: (sessionId: string | null) => void
}

export const useSimulationStore = create<SimulationState>()((set) => ({
  statistics: null,
  simulationRunning: false,
  sessionId: null,
  engineMode: null,
  setStatistics: (statistics) => set({ statistics }),
  setSimulationRunning: (simulationRunning) => set({ simulationRunning }),
  setServerStatus: (payload) =>
    set({
      simulationRunning: payload.simulation_running,
      engineMode: payload.engine_mode,
    }),
  setSessionId: (sessionId) => set({ sessionId }),
}))
