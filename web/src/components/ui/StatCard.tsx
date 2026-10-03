// CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
// Copyright © 2026 Parsa Fathi
// SPDX-License-Identifier: Apache-2.0

import type { LucideIcon } from 'lucide-react'

export type StatTone = 'accent' | 'teal' | 'warn' | 'danger' | 'neutral'

const TONE_CLASSES: Record<StatTone, string> = {
  accent: 'bg-accent/12 text-accent',
  teal: 'bg-accent-2/12 text-accent-2',
  warn: 'bg-warn/12 text-warn',
  danger: 'bg-danger/12 text-danger',
  neutral: 'bg-panel2 text-muted',
}

export interface StatCardProps {
  label: string
  value: string
  unit?: string
  hint?: string
  icon?: LucideIcon
  tone?: StatTone
  loading?: boolean
}

/** KPI card used on the dashboard and statistics pages. */
export function StatCard({
  label,
  value,
  unit,
  hint,
  icon: Icon,
  tone = 'accent',
  loading = false,
}: StatCardProps): React.JSX.Element {
  return (
    <div className="card card-pad flex items-start gap-3 transition-colors duration-150">
      {Icon !== undefined && (
        <span
          className={`mt-0.5 flex size-9 shrink-0 items-center justify-center rounded-lg ${TONE_CLASSES[tone]}`}
          aria-hidden
        >
          <Icon className="size-4.5" />
        </span>
      )}
      <div className="min-w-0 flex-1">
        <p className="truncate text-[11px] font-semibold tracking-wider text-muted uppercase">
          {label}
        </p>
        {loading ? (
          <div className="mt-1.5 h-7 w-20 animate-pulse rounded-md bg-panel2" aria-label="loading" />
        ) : (
          <p className="mono mt-0.5 truncate text-2xl leading-7 font-semibold tabular-nums">
            {value}
            {unit !== undefined && unit !== '' && (
              <span className="ml-1 text-xs font-medium text-muted">{unit}</span>
            )}
          </p>
        )}
        {hint !== undefined && hint !== '' && (
          <p className="mt-1 truncate text-xs text-muted">{hint}</p>
        )}
      </div>
    </div>
  )
}

export default StatCard
