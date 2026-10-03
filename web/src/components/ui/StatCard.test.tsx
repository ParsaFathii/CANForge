// CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
// Copyright © 2026 Parsa Fathi
// SPDX-License-Identifier: Apache-2.0

import { describe, expect, it } from 'vitest'
import { render, screen } from '@testing-library/react'
import { Activity } from 'lucide-react'
import StatCard from '@/components/ui/StatCard'

describe('StatCard', () => {
  it('renders label, value and unit', () => {
    render(
      <StatCard
        label="Live frame rate"
        value="98.7"
        unit="frames/s"
        icon={Activity}
        hint="Sliding 1 s window"
      />,
    )
    expect(screen.getByText('Live frame rate')).toBeInTheDocument()
    expect(screen.getByText('98.7')).toBeInTheDocument()
    expect(screen.getByText('frames/s')).toBeInTheDocument()
    expect(screen.getByText('Sliding 1 s window')).toBeInTheDocument()
  })

  it('renders an accessible loading skeleton instead of a value', () => {
    render(<StatCard label="Total frames" value="1234" loading />)
    expect(screen.queryByText('1234')).not.toBeInTheDocument()
    expect(screen.getByLabelText('loading')).toBeInTheDocument()
  })
})
