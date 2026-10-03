// CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
// Copyright © 2026 Parsa Fathi
// SPDX-License-Identifier: Apache-2.0

import Drawer from '@/components/ui/Drawer'
import DirectionBadge from '@/components/ui/DirectionBadge'
import { DEMO_MESSAGES } from '@/demo/demoDatabase'
import type { Frame } from '@/types/canforge'
import { decodeFrame } from '@/utils/decode'
import { formatNumberValue, formatTimestamp } from '@/utils/format'

export interface FrameDrawerProps {
  frame: Frame | null
  onClose: () => void
}

function Row({ label, children }: { label: string; children: React.ReactNode }): React.JSX.Element {
  return (
    <tr>
      <td className="text-muted">{label}</td>
      <td className="mono text-right font-medium">{children}</td>
    </tr>
  )
}

/**
 * Frame detail drawer: raw contract fields plus locally decoded signals
 * (bundled CANForgeDemoVehicle database).
 */
export function FrameDrawer({ frame, onClose }: FrameDrawerProps): React.JSX.Element | null {
  if (frame === null) {
    return null
  }
  const decoded = decodeFrame(frame, DEMO_MESSAGES)
  return (
    <Drawer
      open
      onClose={onClose}
      title={
        <span className="flex items-center gap-2">
          Frame {frame.can_id_hex}
          <DirectionBadge direction={frame.direction} />
        </span>
      }
    >
      <section className="space-y-5">
        <div>
          <h2 className="label">Raw frame</h2>
          <div className="card-inset overflow-x-auto p-3">
            <table className="w-full text-[13px]">
              <tbody>
                <Row label="CAN ID (dec)">{frame.can_id}</Row>
                <Row label="CAN ID (hex)">{frame.can_id_hex}</Row>
                <Row label="Extended">{String(frame.extended)}</Row>
                <Row label="DLC">{frame.dlc}</Row>
                <Row label="Data (dec)">{frame.data.join(', ')}</Row>
                <Row label="Data (hex)">{frame.data_hex}</Row>
                <Row label="Timestamp">{frame.timestamp.toFixed(3)}</Row>
                <Row label="Local time">{formatTimestamp(frame.timestamp)}</Row>
                <Row label="Channel">{frame.channel}</Row>
                <Row label="Direction">{frame.direction.toUpperCase()}</Row>
                <Row label="Flags">
                  rtr={String(frame.flags.rtr)} error={String(frame.flags.error)}
                </Row>
              </tbody>
            </table>
          </div>
        </div>

        <div>
          <h2 className="label">Decoded signals</h2>
          {decoded.message === null ? (
            <p className="card-inset p-3 text-sm text-muted">
              No signal definition for {frame.can_id_hex} in the bundled{' '}
              <span className="mono">CANForgeDemoVehicle</span> database.
            </p>
          ) : (
            <>
              <p className="mb-2 text-sm">
                Message <span className="mono font-semibold text-accent">{decoded.message.name}</span>
              </p>
              <div className="card-inset overflow-x-auto p-3">
                <table className="w-full text-[13px]">
                  <thead>
                    <tr>
                      <th className="text-left text-[11px] tracking-wider text-muted uppercase">Signal</th>
                      <th className="text-right text-[11px] tracking-wider text-muted uppercase">Raw</th>
                      <th className="text-right text-[11px] tracking-wider text-muted uppercase">Value</th>
                      <th className="text-right text-[11px] tracking-wider text-muted uppercase">In range</th>
                    </tr>
                  </thead>
                  <tbody>
                    {decoded.signals.map((signal) => (
                      <tr key={signal.name}>
                        <td className="py-1 pr-3 font-medium">{signal.name}</td>
                        <td className="mono py-1 pr-3 text-right text-muted tabular-nums">
                          {signal.raw_value}
                        </td>
                        <td className="mono py-1 pr-3 text-right tabular-nums">
                          {formatNumberValue(signal.physical_value, 2)}
                          {signal.unit !== '' && (
                            <span className="ml-1 text-muted">{signal.unit}</span>
                          )}
                        </td>
                        <td className="py-1 text-right">
                          <span className={`badge ${signal.in_range ? 'badge-live' : 'badge-demo'}`}>
                            {signal.in_range ? 'OK' : 'OUT'}
                          </span>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </>
          )}
        </div>
      </section>
    </Drawer>
  )
}

export default FrameDrawer
