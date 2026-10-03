// CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
// Copyright © 2026 Parsa Fathi
// SPDX-License-Identifier: Apache-2.0

/** Original CANForge brand mark: a CAN bus line with two nodes. */
export function BrandMark({ className = 'size-8' }: { className?: string }): React.JSX.Element {
  return (
    <svg viewBox="0 0 64 64" className={className} aria-hidden>
      <rect width="64" height="64" rx="14" fill="currentColor" opacity="0.12" />
      <path d="M12 22v20" stroke="currentColor" strokeWidth="4" strokeLinecap="round" opacity="0.55" />
      <path d="M52 22v20" stroke="currentColor" strokeWidth="4" strokeLinecap="round" opacity="0.55" />
      <path d="M16 32h32" stroke="currentColor" strokeWidth="4" strokeLinecap="round" />
      <circle cx="25" cy="32" r="7" fill="var(--app-bg)" stroke="currentColor" strokeWidth="3.5" />
      <circle cx="39" cy="32" r="7" fill="var(--app-bg)" stroke="currentColor" strokeWidth="3.5" />
      <circle cx="25" cy="32" r="2.6" fill="currentColor" />
      <circle cx="39" cy="32" r="2.6" fill="currentColor" />
    </svg>
  )
}

export default BrandMark
