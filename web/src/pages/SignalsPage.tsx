// CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
// Copyright © 2026 Parsa Fathi
// SPDX-License-Identifier: Apache-2.0

import { useState } from 'react'
import { Binary, CheckCircle2, Wand2 } from 'lucide-react'
import PageHeader from '@/components/ui/PageHeader'
import { ErrorBox, LoadingBlock, Spinner } from '@/components/ui/Feedback'
import { dataSource } from '@/api/dataSource'
import { describeApiError } from '@/api/client'
import { DEMO_MESSAGES } from '@/demo/demoDatabase'
import { useLatestFrameForId, useSourced } from '@/hooks/useAppData'
import type { DecodeResponse, MessageDefinition } from '@/types/canforge'
import { decodeFrame } from '@/utils/decode'
import { formatNumberValue, parseDataHex } from '@/utils/format'

function SignalDefinitionTable({ message }: { message: MessageDefinition }): React.JSX.Element {
  return (
    <div className="overflow-x-auto">
      <table className="data-table">
        <thead>
          <tr>
            <th scope="col">Signal</th>
            <th scope="col">Start bit</th>
            <th scope="col">Length</th>
            <th scope="col">Order</th>
            <th scope="col">Signed</th>
            <th scope="col">Scale</th>
            <th scope="col">Offset</th>
            <th scope="col">Min</th>
            <th scope="col">Max</th>
            <th scope="col">Unit</th>
          </tr>
        </thead>
        <tbody>
          {message.signals.map((signal) => (
            <tr key={signal.name}>
              <td className="font-semibold">{signal.name}</td>
              <td className="mono tabular-nums">{signal.start_bit}</td>
              <td className="mono tabular-nums">{signal.bit_length}</td>
              <td className="mono">{signal.byte_order}</td>
              <td>{signal.is_signed ? 'yes' : 'no'}</td>
              <td className="mono tabular-nums">{signal.scale}</td>
              <td className="mono tabular-nums">{signal.offset}</td>
              <td className="mono tabular-nums">{signal.minimum ?? '—'}</td>
              <td className="mono tabular-nums">{signal.maximum ?? '—'}</td>
              <td className="mono">{signal.unit === '' ? '—' : signal.unit}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

function LiveValuesPanel({ message }: { message: MessageDefinition }): React.JSX.Element {
  const latest = useLatestFrameForId(message.can_id)
  const decoded = latest !== null ? decodeFrame(latest, DEMO_MESSAGES) : null
  return (
    <div className="card card-pad">
      <div className="mb-2 flex items-center justify-between gap-2">
        <h3 className="text-sm font-semibold">Live decoded values</h3>
        <span className="mono text-xs text-accent">0x{message.can_id.toString(16).toUpperCase()}</span>
      </div>
      {decoded === null || decoded.signals.length === 0 ? (
        <p className="text-xs text-muted">
          Waiting for a frame with this CAN ID on the live stream…
        </p>
      ) : (
        <dl className="mono space-y-1.5 text-sm">
          {decoded.signals.map((signal) => (
            <div key={signal.name} className="flex items-baseline justify-between gap-3">
              <dt className="truncate text-muted">{signal.name}</dt>
              <dd className="flex shrink-0 items-center gap-2 tabular-nums">
                <span>{formatNumberValue(signal.physical_value, 2)}</span>
                {signal.unit !== '' && <span className="text-muted">{signal.unit}</span>}
                <span className={`badge ${signal.in_range ? 'badge-live' : 'badge-demo'}`}>
                  {signal.in_range ? 'OK' : 'OUT'}
                </span>
              </dd>
            </div>
          ))}
        </dl>
      )}
    </div>
  )
}

function ManualDecodeTool(): React.JSX.Element {
  const [canId, setCanId] = useState<string>(String(DEMO_MESSAGES[0]?.can_id ?? 0x100))
  const [data, setData] = useState('10 27 00 00 00 00 00 00')
  const [busy, setBusy] = useState(false)
  const [result, setResult] = useState<DecodeResponse | null>(null)
  const [demo, setDemo] = useState(false)
  const [errors, setErrors] = useState<string[]>([])

  const submit = async (): Promise<void> => {
    setBusy(true)
    setErrors([])
    setResult(null)
    try {
      const bytes = parseDataHex(data)
      if (bytes === null) {
        throw new Error('Data must be hex bytes (e.g. "10 27 00" or "1027 00")')
      }
      const response = await dataSource.decodeSignal({
        can_id: Number.parseInt(canId, 10),
        data: bytes,
      })
      setResult(response.data)
      setDemo(response.demo)
    } catch (err) {
      setErrors(describeApiError(err))
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="card card-pad">
      <h3 className="mb-3 flex items-center gap-2 text-sm font-semibold">
        <Wand2 className="size-4 text-accent" aria-hidden />
        Manual decode
      </h3>
      <form
        className="grid grid-cols-1 gap-3 sm:grid-cols-3"
        onSubmit={(event) => {
          event.preventDefault()
          void submit()
        }}
      >
        <div>
          <label className="label" htmlFor="decode-can-id">
            Message
          </label>
          <select
            id="decode-can-id"
            className="input"
            value={canId}
            onChange={(event) => {
              setCanId(event.target.value)
            }}
          >
            {DEMO_MESSAGES.map((message) => (
              <option key={message.can_id} value={message.can_id}>
                {message.name} (0x{message.can_id.toString(16).toUpperCase()})
              </option>
            ))}
          </select>
        </div>
        <div>
          <label className="label" htmlFor="decode-data">
            Payload (hex bytes)
          </label>
          <input
            id="decode-data"
            className="input mono"
            value={data}
            onChange={(event) => {
              setData(event.target.value)
            }}
          />
        </div>
        <div className="flex items-end">
          <button type="submit" className="btn btn-solid w-full sm:w-auto" disabled={busy}>
            {busy ? <Spinner /> : <Binary className="size-4" aria-hidden />}
            Decode
          </button>
        </div>
      </form>

      {errors.length > 0 && (
        <div className="mt-3 rounded-lg border border-danger/40 bg-danger/10 px-3 py-2 text-sm text-danger">
          {errors.map((line) => (
            <p key={line}>✗ {line}</p>
          ))}
        </div>
      )}
      {result !== null && (
        <div className="mt-3">
          <p className="mb-2 flex items-center gap-2 text-xs text-muted">
            <CheckCircle2 className="size-3.5 text-ok" aria-hidden />
            Message <span className="mono font-semibold text-accent">{result.message}</span>
            {demo && <span className="badge badge-demo">demo</span>}
          </p>
          <div className="overflow-x-auto">
            <table className="data-table">
              <thead>
                <tr>
                  <th scope="col">Signal</th>
                  <th scope="col">Raw</th>
                  <th scope="col">Physical</th>
                  <th scope="col">Unit</th>
                  <th scope="col">In range</th>
                </tr>
              </thead>
              <tbody>
                {result.signals.map((signal) => (
                  <tr key={signal.name}>
                    <td className="font-semibold">{signal.name}</td>
                    <td className="mono tabular-nums">{signal.raw_value}</td>
                    <td className="mono tabular-nums">
                      {formatNumberValue(signal.physical_value, 2)}
                    </td>
                    <td className="mono">{signal.unit === '' ? '—' : signal.unit}</td>
                    <td>
                      <span className={`badge ${signal.in_range ? 'badge-live' : 'badge-demo'}`}>
                        {signal.in_range ? 'OK' : 'OUT'}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  )
}

/** Signal Explorer: DBC-like browser + live values + manual decode tool. */
export function SignalsPage(): React.JSX.Element {
  const database = useSourced(() => dataSource.getSignals(), [])
  const messages = database.data?.database.messages ?? []
  const [selectedCanId, setSelectedCanId] = useState<number | null>(null)
  const selected =
    messages.find((message) => message.can_id === selectedCanId) ??
    messages[0] ??
    null

  return (
    <div className="space-y-5">
      <PageHeader
        title="Signal Explorer"
        description={`Signal database browser — namespace ${
          database.data?.database.namespace ?? '…'
        }. Monitor live decoded values or decode payloads manually.`}
        demo={database.demo}
      />

      {database.error !== null && <ErrorBox message={database.error} onRetry={database.reload} />}
      {database.loading && <LoadingBlock label="Loading signal database…" />}

      {!database.loading && messages.length === 0 && (
        <p className="card card-pad text-sm text-muted">The signal database is empty.</p>
      )}

      {selected !== null && (
        <>
          <div className="flex flex-wrap gap-2" role="tablist" aria-label="Messages">
            {messages.map((message) => {
              const active = message.can_id === selected.can_id
              return (
                <button
                  key={message.can_id}
                  type="button"
                  role="tab"
                  aria-selected={active}
                  className={`btn ${active ? 'btn-solid' : ''}`}
                  onClick={() => {
                    setSelectedCanId(message.can_id)
                  }}
                >
                  <span className="mono text-xs">0x{message.can_id.toString(16).toUpperCase()}</span>
                  {message.name}
                </button>
              )
            })}
          </div>

          <div className="grid grid-cols-1 gap-4 xl:grid-cols-2">
            <section className="card">
              <div className="border-b border-line px-4 py-3">
                <h2 className="text-sm font-semibold">
                  {selected.name}{' '}
                  <span className="mono text-xs text-muted">
                    · 0x{selected.can_id.toString(16).toUpperCase()} · length {selected.length} B
                  </span>
                </h2>
              </div>
              <SignalDefinitionTable message={selected} />
            </section>
            <div className="space-y-4">
              <LiveValuesPanel message={selected} />
              <ManualDecodeTool />
            </div>
          </div>
        </>
      )}
    </div>
  )
}

export default SignalsPage
