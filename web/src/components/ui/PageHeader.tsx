// CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
// Copyright © 2026 Parsa Fathi
// SPDX-License-Identifier: Apache-2.0

import type { ReactNode } from 'react'
import DemoBadge from '@/components/ui/DemoBadge'

export interface PageHeaderProps {
  title: string
  description?: string
  /** Show the amber demo badge (demo-sourced data on this surface). */
  demo?: boolean
  actions?: ReactNode
}

/** Consistent page header with optional demo badge and action slot. */
export function PageHeader({
  title,
  description,
  demo = false,
  actions,
}: PageHeaderProps): React.JSX.Element {
  return (
    <div className="mb-5 flex flex-wrap items-start justify-between gap-3">
      <div className="min-w-0">
        <div className="flex flex-wrap items-center gap-2.5">
          <h1 className="text-xl font-semibold tracking-tight sm:text-2xl">{title}</h1>
          {demo && <DemoBadge />}
        </div>
        {description !== undefined && (
          <p className="mt-1 max-w-2xl text-sm text-muted">{description}</p>
        )}
      </div>
      {actions !== undefined && (
        <div className="flex shrink-0 flex-wrap items-center gap-2">{actions}</div>
      )}
    </div>
  )
}

export default PageHeader
