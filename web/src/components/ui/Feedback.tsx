// CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
// Copyright © 2026 Parsa Fathi
// SPDX-License-Identifier: Apache-2.0

import { Loader2 } from 'lucide-react'

export function Spinner({ className = 'size-4' }: { className?: string }): React.JSX.Element {
  return <Loader2 className={`animate-spin text-accent ${className}`} aria-hidden />
}

export function LoadingBlock({ label = 'Loading…' }: { label?: string }): React.JSX.Element {
  return (
    <div className="flex items-center justify-center gap-2 py-10 text-sm text-muted">
      <Spinner />
      {label}
    </div>
  )
}

export function ErrorBox({
  message,
  onRetry,
}: {
  message: string
  onRetry?: () => void
}): React.JSX.Element {
  return (
    <div className="rounded-lg border border-danger/40 bg-danger/10 px-4 py-3 text-sm text-danger">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <span>{message}</span>
        {onRetry !== undefined && (
          <button type="button" className="btn btn-danger px-2.5 py-1 text-xs" onClick={onRetry}>
            Retry
          </button>
        )}
      </div>
    </div>
  )
}

export function EmptyState({
  title,
  hint,
}: {
  title: string
  hint?: string
}): React.JSX.Element {
  return (
    <div className="flex flex-col items-center justify-center gap-1 py-10 text-center">
      <p className="text-sm font-medium text-fg">{title}</p>
      {hint !== undefined && <p className="text-xs text-muted">{hint}</p>}
    </div>
  )
}
