// CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
// Copyright © 2026 Parsa Fathi
// SPDX-License-Identifier: Apache-2.0

import { useEffect } from 'react'
import { ArrowDownToLine, ArrowUpFromLine, Cpu, RefreshCw } from 'lucide-react'
import PageHeader from '@/components/ui/PageHeader'
import { ErrorBox, LoadingBlock } from '@/components/ui/Feedback'
import { dataSource } from '@/api/dataSource'
import { useSourced } from '@/hooks/useAppData'
import { useEcuStore } from '@/store/useEcuStore'
import { formatCount, formatHexId } from '@/utils/format'

/** ECU Monitor: cards with status, tx/rx counters and periodic messages. */
export function ECUsPage(): React.JSX.Element {
  const ecus = useEcuStore((state) => state.ecus)
  const setEcus = useEcuStore((state) => state.setEcus)
  const query = useSourced(() => dataSource.getEcus(), [])

  useEffect(() => {
    if (query.data !== null) {
      setEcus(query.data)
    }
  }, [query.data, setEcus])

  return (
    <div className="space-y-5">
      <PageHeader
        title="ECU Monitor"
        description="Virtual ECUs on the simulated bus — counters update live via the ecu_status channel (≈1 s)."
        demo={query.demo}
        actions={
          <button type="button" className="btn" onClick={query.reload} disabled={query.loading}>
            <RefreshCw className={`size-4 ${query.loading ? 'animate-spin' : ''}`} aria-hidden />
            Refresh
          </button>
        }
      />

      {query.error !== null && <ErrorBox message={query.error} onRetry={query.reload} />}
      {query.loading && ecus.length === 0 && <LoadingBlock label="Loading ECUs…" />}

      <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-4">
        {ecus.map((ecu) => {
          const online = ecu.status === 'online'
          return (
            <article key={ecu.name} className="card card-pad flex flex-col gap-3">
              <div className="flex items-start justify-between gap-2">
                <div className="flex items-center gap-2.5">
                  <span
                    className={`flex size-9 items-center justify-center rounded-lg ${
                      online ? 'bg-accent/12 text-accent' : 'bg-panel2 text-muted'
                    }`}
                    aria-hidden
                  >
                    <Cpu className="size-4.5" />
                  </span>
                  <div>
                    <h2 className="truncate text-sm font-semibold">{ecu.name}</h2>
                    <p className="mono text-xs text-muted">
                      {ecu.bus} · {ecu.base_can_id}
                    </p>
                  </div>
                </div>
                <span className={`badge ${online ? 'badge-live' : 'badge-neutral'}`}>
                  <span
                    className={`size-1.5 rounded-full ${online ? 'animate-pulse bg-current' : 'bg-current'}`}
                    aria-hidden
                  />
                  {ecu.status.toUpperCase()}
                </span>
              </div>

              <dl className="mono grid grid-cols-2 gap-2 text-center">
                <div className="card-inset py-2">
                  <dt className="flex items-center justify-center gap-1 text-[11px] text-muted">
                    <ArrowUpFromLine className="size-3" aria-hidden /> TX
                  </dt>
                  <dd className="text-lg font-semibold tabular-nums">
                    {formatCount(ecu.tx_count)}
                  </dd>
                </div>
                <div className="card-inset py-2">
                  <dt className="flex items-center justify-center gap-1 text-[11px] text-muted">
                    <ArrowDownToLine className="size-3" aria-hidden /> RX
                  </dt>
                  <dd className="text-lg font-semibold tabular-nums">
                    {formatCount(ecu.rx_count)}
                  </dd>
                </div>
              </dl>

              <div>
                <p className="label">Periodic messages</p>
                <ul className="space-y-1.5">
                  {ecu.periodic_messages.map((message) => (
                    <li
                      key={`${ecu.name}-${message.can_id}`}
                      className="mono flex items-center justify-between gap-2 rounded-md bg-panel2 px-2.5 py-1.5 text-xs"
                    >
                      <span className="font-semibold text-accent">
                        {formatHexId(message.can_id)}
                      </span>
                      <span className="text-muted">
                        {message.dlc} B · {message.period_ms} ms · {message.pattern}
                      </span>
                    </li>
                  ))}
                  {ecu.periodic_messages.length === 0 && (
                    <li className="text-xs text-muted">No periodic messages.</li>
                  )}
                </ul>
              </div>
            </article>
          )
        })}
      </div>

      {!query.loading && ecus.length === 0 && query.error === null && (
        <p className="card card-pad text-sm text-muted">
          No ECUs registered. Start the simulation to activate the demo vehicle preset.
        </p>
      )}
    </div>
  )
}

export default ECUsPage
