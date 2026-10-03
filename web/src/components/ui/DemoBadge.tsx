// CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
// Copyright © 2026 Parsa Fathi
// SPDX-License-Identifier: Apache-2.0

import { FlaskConical } from 'lucide-react'

/**
 * Amber badge marking demo-mode surfaces. Required text: "DEMO DATA — synthetic".
 */
export function DemoBadge(): React.JSX.Element {
  return (
    <span className="badge badge-demo" data-testid="demo-badge">
      <FlaskConical className="size-3" aria-hidden />
      DEMO DATA — synthetic
    </span>
  )
}

export default DemoBadge
