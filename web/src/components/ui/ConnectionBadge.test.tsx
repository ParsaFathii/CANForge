// CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
// Copyright © 2026 Parsa Fathi
// SPDX-License-Identifier: Apache-2.0

import { beforeEach, describe, expect, it } from 'vitest'
import { render, screen } from '@testing-library/react'
import ConnectionBadge from '@/components/ui/ConnectionBadge'
import { useConnectionStore } from '@/store/useConnectionStore'

describe('ConnectionBadge', () => {
  beforeEach(() => {
    useConnectionStore.getState().setStatus('connecting', 'test')
  })

  it('shows the amber demo state with the required label', () => {
    useConnectionStore.getState().setStatus('demo', 'Demo mode')
    render(<ConnectionBadge />)
    expect(screen.getByText('DEMO DATA — synthetic')).toBeInTheDocument()
    const badge = screen.getByText('DEMO DATA — synthetic').closest('span')
    expect(badge).not.toBeNull()
    expect(badge?.dataset.status).toBe('demo')
  })

  it('shows LIVE with a pulsing indicator when connected', () => {
    useConnectionStore.getState().setStatus('live', '')
    render(<ConnectionBadge />)
    expect(screen.getByText('LIVE')).toBeInTheDocument()
  })

  it('shows STALE when the feed stopped delivering messages', () => {
    useConnectionStore.getState().setStatus('stale', 'no data')
    render(<ConnectionBadge />)
    expect(screen.getByText('STALE')).toBeInTheDocument()
  })

  it('shows CONNECTING while establishing the connection', () => {
    useConnectionStore.getState().setStatus('connecting', '')
    render(<ConnectionBadge />)
    expect(screen.getByText('CONNECTING')).toBeInTheDocument()
  })
})
