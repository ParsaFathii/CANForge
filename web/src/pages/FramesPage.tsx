// CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
// Copyright © 2026 Parsa Fathi
// SPDX-License-Identifier: Apache-2.0

import { useCallback, useEffect, useState } from 'react'
import { CheckCircle2, Send } from 'lucide-react'
import FrameDrawer from '@/components/can/FrameDrawer'
import FrameTable from '@/components/can/FrameTable'
import PageHeader from '@/components/ui/PageHeader'
import { ErrorBox, LoadingBlock, Spinner } from '@/components/ui/Feedback'
import { dataSource } from '@/api/dataSource'
import { describeApiError } from '@/api/client'
import type {
  Direction,
  Frame,
  FramesResponse,
  InjectFrameRequest,
} from '@/types/canforge'
import {
  formatDataHex,
  formatTimestamp,
  parseDataHex,
  parseHexId,
} from '@/utils/format'

interface QueryForm {
  canId: string
  direction: 'all' | Direction
  limit: string
}

interface InjectForm {
  bus: string
  canId: string
  extended: boolean
  dlc: string
  data: string
  direction: Direction
}

/** Frame Explorer: query the frame history + inject frames onto the bus. */
export function FramesPage(): React.JSX.Element {
  const [query, setQuery] = useState<QueryForm>({
    canId: '',
    direction: 'all',
    limit: '200',
  })
  const [result, setResult] = useState<FramesResponse | null>(null)
  const [queryLoading, setQueryLoading] = useState(true)
  const [queryError, setQueryError] = useState<string | null>(null)
  const [queryDemo, setQueryDemo] = useState(false)
  const [selected, setSelected] = useState<Frame | null>(null)

  const [inject, setInject] = useState<InjectForm>({
    bus: 'sim_bus_1',
    canId: '0x100',
    extended: false,
    dlc: '8',
    data: '10 27 00 00 00 00 00 00',
    direction: 'tx',
  })
  const [injectBusy, setInjectBusy] = useState(false)
  const [injectAccepted, setInjectAccepted] = useState<Frame | null>(null)
  const [injectErrors, setInjectErrors] = useState<string[]>([])
  const [injectDemo, setInjectDemo] = useState(false)

  const canIdInvalid = query.canId.trim() !== '' && parseHexId(query.canId) === null
  const injectCanIdParsed = parseHexId(inject.canId)
  const injectDataParsed = parseDataHex(inject.data)

  const runQuery = useCallback(async () => {
    setQueryLoading(true)
    setQueryError(null)
    try {
      const parsedCanId = query.canId.trim() === '' ? undefined : parseHexId(query.canId)
      const limitNumber = Math.min(1000, Math.max(1, Number.parseInt(query.limit, 10) || 200))
      const response = await dataSource.getFrames({
        limit: limitNumber,
        can_id: parsedCanId ?? undefined,
        direction: query.direction === 'all' ? undefined : query.direction,
      })
      setResult(response.data)
      setQueryDemo(response.demo)
    } catch (err) {
      setQueryError(describeApiError(err)[0] ?? 'Query failed')
    } finally {
      setQueryLoading(false)
    }
  }, [query])

  useEffect(() => {
    // Fetch on mount / query change. Deferred via a 0 ms timeout so the
    // loading state transition happens outside the effect body.
    const timer = setTimeout(() => {
      void runQuery()
    }, 0)
    return () => {
      clearTimeout(timer)
    }
  }, [runQuery])

  const submitInject = async (): Promise<void> => {
    setInjectBusy(true)
    setInjectErrors([])
    try {
      if (injectCanIdParsed === null) {
        throw new Error('CAN ID must be valid hex (e.g. 0x100)')
      }
      if (injectDataParsed === null) {
        throw new Error('Data must be hex bytes (e.g. "10 27 00" or "1027 00")')
      }
      const request: InjectFrameRequest = {
        bus: inject.bus.trim() || 'sim_bus_1',
        can_id: injectCanIdParsed,
        dlc: Number.parseInt(inject.dlc, 10),
        data: injectDataParsed,
        extended: inject.extended,
        direction: inject.direction,
      }
      const response = await dataSource.injectFrame(request)
      setInjectAccepted(response.data.frame)
      setInjectDemo(response.demo)
    } catch (err) {
      setInjectAccepted(null)
      setInjectErrors(describeApiError(err))
    } finally {
      setInjectBusy(false)
    }
  }

  return (
    <div className="space-y-5">
      <PageHeader
        title="Frame Explorer"
        description="Query recorded frames and inject new ones onto the simulated bus."
        demo={queryDemo}
      />

      <section className="card card-pad">
        <h2 className="mb-3 text-sm font-semibold">Query frames</h2>
        <form
          className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4 lg:items-end"
          onSubmit={(event) => {
            event.preventDefault()
            void runQuery()
          }}
        >
          <div>
            <label className="label" htmlFor="frames-can-id">
              CAN ID (hex, optional)
            </label>
            <input
              id="frames-can-id"
              className="input mono"
              placeholder="e.g. 0x100"
              value={query.canId}
              aria-invalid={canIdInvalid}
              onChange={(event) => {
                setQuery((value) => ({ ...value, canId: event.target.value }))
              }}
            />
          </div>
          <div>
            <label className="label" htmlFor="frames-direction">
              Direction
            </label>
            <select
              id="frames-direction"
              className="input"
              value={query.direction}
              onChange={(event) => {
                setQuery((value) => ({
                  ...value,
                  direction: event.target.value as QueryForm['direction'],
                }))
              }}
            >
              <option value="all">All</option>
              <option value="tx">TX</option>
              <option value="rx">RX</option>
            </select>
          </div>
          <div>
            <label className="label" htmlFor="frames-limit">
              Limit (1–1000)
            </label>
            <input
              id="frames-limit"
              type="number"
              min={1}
              max={1000}
              className="input mono"
              value={query.limit}
              onChange={(event) => {
                setQuery((value) => ({ ...value, limit: event.target.value }))
              }}
            />
          </div>
          <button type="submit" className="btn btn-primary" disabled={queryLoading}>
            {queryLoading ? <Spinner /> : <Send className="size-4" aria-hidden />}
            Run query
          </button>
        </form>
        {canIdInvalid && (
          <p className="mt-2 text-xs text-danger">Invalid hex CAN id.</p>
        )}
      </section>

      {queryError !== null && <ErrorBox message={queryError} onRetry={() => void runQuery()} />}
      {queryLoading && result === null ? (
        <div className="card">
          <LoadingBlock label="Loading frames…" />
        </div>
      ) : (
        result !== null && (
          <section className="card">
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-line px-4 py-3">
              <h2 className="text-sm font-semibold">Results</h2>
              <span className="text-xs text-muted">
                {result.returned} returned · {result.total} total · newest first
              </span>
            </div>
            <FrameTable
              frames={result.frames}
              sortable
              onSelect={setSelected}
              emptyLabel="No frames match this query."
            />
          </section>
        )
      )}

      <section className="card card-pad">
        <h2 className="mb-1 text-sm font-semibold">Inject frame</h2>
        <p className="mb-3 text-xs text-muted">
          SIMULATION ONLY — transmits onto the virtual bus (validation: CAN ID
          range, DLC 0–8, data length = DLC, bytes 0–255).
        </p>
        <form
          className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3"
          onSubmit={(event) => {
            event.preventDefault()
            void submitInject()
          }}
        >
          <div>
            <label className="label" htmlFor="inject-bus">
              Bus
            </label>
            <input
              id="inject-bus"
              className="input mono"
              value={inject.bus}
              onChange={(event) => {
                setInject((value) => ({ ...value, bus: event.target.value }))
              }}
            />
          </div>
          <div>
            <label className="label" htmlFor="inject-can-id">
              CAN ID (hex)
            </label>
            <input
              id="inject-can-id"
              className="input mono"
              value={inject.canId}
              aria-invalid={injectCanIdParsed === null}
              onChange={(event) => {
                setInject((value) => ({ ...value, canId: event.target.value }))
              }}
            />
          </div>
          <div>
            <label className="label" htmlFor="inject-direction">
              Direction
            </label>
            <select
              id="inject-direction"
              className="input"
              value={inject.direction}
              onChange={(event) => {
                setInject((value) => ({
                  ...value,
                  direction: event.target.value as Direction,
                }))
              }}
            >
              <option value="tx">TX</option>
              <option value="rx">RX</option>
            </select>
          </div>
          <div>
            <label className="label" htmlFor="inject-dlc">
              DLC
            </label>
            <select
              id="inject-dlc"
              className="input mono"
              value={inject.dlc}
              onChange={(event) => {
                setInject((value) => ({ ...value, dlc: event.target.value }))
              }}
            >
              {[0, 1, 2, 3, 4, 5, 6, 7, 8].map((dlc) => (
                <option key={dlc} value={dlc}>
                  {dlc}
                </option>
              ))}
            </select>
          </div>
          <div className="sm:col-span-2">
            <label className="label" htmlFor="inject-data">
              Data (hex bytes)
            </label>
            <input
              id="inject-data"
              className="input mono"
              placeholder="10 27 00 00 00 00 00 00"
              value={inject.data}
              aria-invalid={injectDataParsed === null}
              onChange={(event) => {
                const data = event.target.value
                const parsed = parseDataHex(data)
                setInject((value) => ({
                  ...value,
                  data,
                  dlc:
                    parsed !== null && parsed.length >= 1 && parsed.length <= 8
                      ? String(parsed.length)
                      : value.dlc,
                }))
              }}
            />
          </div>
          <label className="flex items-center gap-2 text-sm text-muted">
            <input
              type="checkbox"
              className="size-4 accent-[var(--app-accent)]"
              checked={inject.extended}
              onChange={(event) => {
                setInject((value) => ({ ...value, extended: event.target.checked }))
              }}
            />
            Extended (29-bit) ID
          </label>
          <div className="flex items-end gap-2 lg:col-span-2">
            <button type="submit" className="btn btn-solid" disabled={injectBusy}>
              {injectBusy ? <Spinner /> : <Send className="size-4" aria-hidden />}
              Inject frame
            </button>
            {injectDataParsed !== null && (
              <span className="mono text-xs text-muted">
                {injectDataParsed.length} byte{injectDataParsed.length === 1 ? '' : 's'}:{' '}
                {formatDataHex(injectDataParsed)}
              </span>
            )}
          </div>
        </form>

        {injectErrors.length > 0 && (
          <div className="mt-3 rounded-lg border border-danger/40 bg-danger/10 px-3 py-2 text-sm text-danger">
            {injectErrors.map((line) => (
              <p key={line}>✗ {line}</p>
            ))}
          </div>
        )}
        {injectAccepted !== null && (
          <div className="mt-3 rounded-lg border border-ok/40 bg-ok/10 px-3 py-2 text-sm">
            <p className="flex items-center gap-2 font-medium text-ok">
              <CheckCircle2 className="size-4" aria-hidden />
              Accepted
              {injectDemo && <span className="badge badge-demo ml-1">demo</span>}
            </p>
            <p className="mono mt-1 text-xs text-muted">
              {formatTimestamp(injectAccepted.timestamp)} · {injectAccepted.can_id_hex} ·{' '}
              {injectAccepted.direction.toUpperCase()} · DL{injectAccepted.dlc} ·{' '}
              {injectAccepted.data_hex}
            </p>
          </div>
        )}
      </section>

      <FrameDrawer frame={selected} onClose={() => setSelected(null)} />
    </div>
  )
}

export default FramesPage
