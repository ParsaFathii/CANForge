// CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
// Copyright © 2026 Parsa Fathi
// SPDX-License-Identifier: Apache-2.0

import { create } from 'zustand'
import type { Ecu, EcuStatus } from '@/types/canforge'

export interface EcuState {
  ecus: Ecu[]
  applyStatuses: (statuses: readonly EcuStatus[]) => void
  setEcus: (ecus: readonly Ecu[]) => void
}

/**
 * ECU registry: base data from GET /api/v1/ecus, live counters merged from
 * the ws `ecu_status` channel (updates about once per second).
 */
export const useEcuStore = create<EcuState>()((set) => ({
  ecus: [],
  setEcus: (ecus) => set({ ecus: ecus.map((ecu) => ({ ...ecu })) }),
  applyStatuses: (statuses) =>
    set((state) => {
      let changed = false
      const next = state.ecus.map((ecu) => {
        const status = statuses.find((candidate) => candidate.name === ecu.name)
        if (!status) {
          return ecu
        }
        changed = true
        return {
          ...ecu,
          bus: status.bus ?? ecu.bus,
          status: status.status,
          tx_count: status.tx_count,
          rx_count: status.rx_count,
        }
      })
      return changed ? { ecus: next } : state
    }),
}))
