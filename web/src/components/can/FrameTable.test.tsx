// CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
// Copyright © 2026 Parsa Fathi
// SPDX-License-Identifier: Apache-2.0

import { describe, expect, it, vi } from 'vitest'
import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import FrameTable from '@/components/can/FrameTable'
import { buildFrame } from '@/demo/demoEngine'
import type { Frame } from '@/types/canforge'

const frames: Frame[] = [
  buildFrame(0x100, 8, [1, 0, 0, 0, 0, 0, 0, 0], 'tx', 300),
  buildFrame(0x200, 8, [2, 0, 0, 0, 0, 0, 0, 0], 'rx', 200),
  buildFrame(0x100, 8, [3, 0, 0, 0, 0, 0, 0, 0], 'tx', 100),
]

describe('FrameTable', () => {
  it('renders one row per frame with id, direction and payload', () => {
    const { container } = render(<FrameTable frames={frames} />)
    const rows = container.querySelectorAll('tbody tr')
    expect(rows).toHaveLength(3)
    expect(screen.getAllByText('0x100')).toHaveLength(2)
    expect(screen.getByText('0x200')).toBeInTheDocument()
    expect(screen.getAllByText('TX')).toHaveLength(2)
    expect(screen.getByText('RX')).toBeInTheDocument()
    expect(screen.getByText('01 00 00 00 00 00 00 00')).toBeInTheDocument()
  })

  it('applies the CAN id filter', () => {
    const { container } = render(
      <FrameTable frames={frames} filter={{ canId: '0x100' }} />,
    )
    const rows = container.querySelectorAll('tbody tr')
    expect(rows).toHaveLength(2)
    expect(screen.queryByText('0x200')).not.toBeInTheDocument()
  })

  it('applies direction and text-search filters', () => {
    const { container } = render(
      <FrameTable frames={frames} filter={{ direction: 'rx' }} />,
    )
    expect(container.querySelectorAll('tbody tr')).toHaveLength(1)

    const { container: searchContainer } = render(
      <FrameTable frames={frames} filter={{ search: '0x200' }} />,
    )
    expect(searchContainer.querySelectorAll('tbody tr')).toHaveLength(1)
  })

  it('renders an empty state when no frames match', () => {
    render(
      <FrameTable
        frames={frames}
        filter={{ canId: '0x999' }}
        emptyLabel="No frames match this query."
      />,
    )
    expect(screen.getByText('No frames match this query.')).toBeInTheDocument()
  })

  it('emits the selected frame when a row is clicked', async () => {
    const user = userEvent.setup()
    const onSelect = vi.fn()
    const { container } = render(<FrameTable frames={frames} onSelect={onSelect} />)
    const firstRow = container.querySelector('tbody tr')
    expect(firstRow).not.toBeNull()
    await user.click(firstRow as HTMLElement)
    expect(onSelect).toHaveBeenCalledTimes(1)
    expect(onSelect).toHaveBeenCalledWith(frames[0])
  })

  it('sorts by CAN id when the sortable header is clicked', async () => {
    const user = userEvent.setup()
    const { container } = render(<FrameTable frames={frames} sortable />)
    const header = screen.getByRole('button', { name: 'Sort by CAN ID' })
    // First click: descending (default) -> 0x200 first.
    await user.click(header)
    let firstCell = within(container.querySelector('tbody tr') as HTMLElement).getByText(
      '0x200',
    )
    expect(firstCell).toBeInTheDocument()
    // Second click: ascending -> 0x100 first.
    await user.click(header)
    firstCell = within(container.querySelector('tbody tr') as HTMLElement).getAllByText(
      '0x100',
    )[0]
    expect(firstCell).toBeInTheDocument()
  })
})
