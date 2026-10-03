// CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
// Copyright © 2026 Parsa Fathi
// SPDX-License-Identifier: Apache-2.0

import {
  BarChart3,
  Cpu,
  Database,
  FileText,
  History,
  LayoutDashboard,
  Radio,
  Settings,
  Stethoscope,
  Waves,
} from 'lucide-react'
import type { LucideIcon } from 'lucide-react'

export interface NavItem {
  to: string
  label: string
  icon: LucideIcon
  end?: boolean
}

export const NAV_ITEMS: readonly NavItem[] = [
  { to: '/', label: 'Dashboard', icon: LayoutDashboard, end: true },
  { to: '/monitor', label: 'CAN Monitor', icon: Radio },
  { to: '/frames', label: 'Frame Explorer', icon: Database },
  { to: '/signals', label: 'Signal Explorer', icon: Waves },
  { to: '/ecus', label: 'ECU Monitor', icon: Cpu },
  { to: '/replay', label: 'Replay', icon: History },
  { to: '/diagnostics', label: 'Diagnostics', icon: Stethoscope },
  { to: '/statistics', label: 'Statistics', icon: BarChart3 },
  { to: '/logs', label: 'Logs', icon: FileText },
  { to: '/settings', label: 'Settings', icon: Settings },
]

export function titleForPath(pathname: string): string {
  const exact = NAV_ITEMS.find(
    (item) => item.to === pathname || (item.to !== '/' && pathname.startsWith(`${item.to}/`)),
  )
  if (exact) {
    return exact.label
  }
  return 'CANForge'
}
