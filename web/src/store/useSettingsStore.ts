// CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
// Copyright © 2026 Parsa Fathi
// SPDX-License-Identifier: Apache-2.0

import { create } from 'zustand'
import { persist } from 'zustand/middleware'

export type Theme = 'dark' | 'light'

export interface SettingsState {
  /** Backend base URL. '' = same origin (Vite dev proxy handles /api and /ws). */
  baseUrl: string
  theme: Theme
  demoMode: boolean
  setBaseUrl: (baseUrl: string) => void
  setTheme: (theme: Theme) => void
  toggleTheme: () => void
  setDemoMode: (demoMode: boolean) => void
}

export const useSettingsStore = create<SettingsState>()(
  persist(
    (set) => ({
      baseUrl: '',
      theme: 'dark',
      demoMode: false,
      setBaseUrl: (baseUrl) => set({ baseUrl: baseUrl.trim() }),
      setTheme: (theme) => set({ theme }),
      toggleTheme: () =>
        set((state) => ({ theme: state.theme === 'dark' ? 'light' : 'dark' })),
      setDemoMode: (demoMode) => set({ demoMode }),
    }),
    {
      name: 'canforge-settings',
      partialize: (state) => ({
        baseUrl: state.baseUrl,
        theme: state.theme,
        demoMode: state.demoMode,
      }),
    },
  ),
)
