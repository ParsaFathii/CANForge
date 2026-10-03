// CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
// Copyright © 2026 Parsa Fathi
// SPDX-License-Identifier: Apache-2.0

import type { Direction } from '@/types/canforge'

/** Small TX/RX badge (emerald for tx, teal for rx). */
export function DirectionBadge({ direction }: { direction: Direction }): React.JSX.Element {
  return (
    <span className={`badge ${direction === 'tx' ? 'badge-tx' : 'badge-rx'}`}>
      {direction.toUpperCase()}
    </span>
  )
}

export default DirectionBadge
