// CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
// Copyright © 2026 Parsa Fathi
// SPDX-License-Identifier: Apache-2.0

import { useMemo, useState } from 'react'
import { Eraser, ScanSearch, Stethoscope, TriangleAlert } from 'lucide-react'
import PageHeader from '@/components/ui/PageHeader'
import { Spinner } from '@/components/ui/Feedback'
import { dataSource } from '@/api/dataSource'
import { describeApiError } from '@/api/client'
import {
  DEMO_DIDS,
  DEMO_ECU_DEFINITIONS,
} from '@/demo/demoDatabase'
import { useSourced } from '@/hooks/useAppData'
import type {
  DiagnosticsIdentifyResponse,
  DiagnosticsReadDataResponse,
  DiagnosticsReadDtcResponse,
  DiagnosticsService,
} from '@/types/canforge'

type ReadResult =
  | DiagnosticsIdentifyResponse
  | DiagnosticsReadDataResponse
  | DiagnosticsReadDtcResponse

const SERVICES: ReadonlyArray<{ id: DiagnosticsService; label: string }> = [
  { id: 'identify', label: 'Identify' },
  { id: 'read_data', label: 'Read Data' },
  { id: 'read_dtc', label: 'Read DTCs' },
]

const CUSTOM_DID = '__custom__'

/** UDS-style diagnostics console — clearly labeled as simulation-only. */
export function DiagnosticsPage(): React.JSX.Element {
  const ecusQuery = useSourced(() => dataSource.getEcus(), [])
  const ecuNames = useMemo(
    () =>
      ecusQuery.data?.map((ecu) => ecu.name) ??
      DEMO_ECU_DEFINITIONS.map((definition) => definition.name),
    [ecusQuery.data],
  )

  const [ecu, setEcu] = useState<string>(DEMO_ECU_DEFINITIONS[0]?.name ?? 'EngineECU')
  const [service, setService] = useState<DiagnosticsService>('identify')
  const [didChoice, setDidChoice] = useState<string>('0xF190')
  const [customDid, setCustomDid] = useState('')
  const [result, setResult] = useState<ReadResult | null>(null)
  const [busy, setBusy] = useState(false)
  const [errors, setErrors] = useState<string[]>([])
  const [demo, setDemo] = useState(false)
  const [clearInfo, setClearInfo] = useState<string | null>(null)

  const availableDids = useMemo(
    () => DEMO_DIDS.filter((info) => info.ecu === undefined || info.ecu === ecu),
    [ecu],
  )

  // Keep the DID selection valid for the selected ECU (derived, no effect).
  const activeDidChoice =
    didChoice !== CUSTOM_DID &&
    !availableDids.some((info) => info.did === didChoice)
      ? (availableDids[0]?.did ?? CUSTOM_DID)
      : didChoice

  const execute = async (): Promise<void> => {
    setBusy(true)
    setErrors([])
    setClearInfo(null)
    try {
      const did =
        service === 'read_data'
          ? activeDidChoice === CUSTOM_DID
            ? customDid.trim()
            : activeDidChoice
          : undefined
      if (service === 'read_data' && did === '') {
        throw new Error('A DID is required for the read_data service')
      }
      const response = await dataSource.diagnosticsRead({ ecu, service, did })
      setResult(response.data)
      setDemo(response.demo)
    } catch (err) {
      setResult(null)
      setErrors(describeApiError(err))
    } finally {
      setBusy(false)
    }
  }

  const clearDtcs = async (): Promise<void> => {
    setBusy(true)
    setErrors([])
    try {
      const response = await dataSource.diagnosticsClear(ecu)
      setDemo(response.demo)
      setClearInfo(
        `Cleared ${response.data.cleared} DTC${response.data.cleared === 1 ? '' : 's'} — ${response.data.remaining} remaining.`,
      )
      // Refresh the DTC table.
      const refreshed = await dataSource.diagnosticsRead({
        ecu,
        service: 'read_dtc',
      })
      setResult(refreshed.data)
    } catch (err) {
      setErrors(describeApiError(err))
    } finally {
      setBusy(false)
    }
  }

  const activeDid = activeDidChoice === CUSTOM_DID ? customDid : activeDidChoice

  return (
    <div className="space-y-5">
      <PageHeader
        title="Diagnostics"
        description="UDS-style services against the virtual ECUs — synthetic educational data."
        demo={demo}
      />

      <div
        className="flex items-start gap-3 rounded-xl border border-warn/50 bg-warn/10 px-4 py-3 text-sm text-warn"
        role="note"
      >
        <TriangleAlert className="mt-0.5 size-5 shrink-0" aria-hidden />
        <p>
          <strong>SIMULATION ONLY.</strong> All diagnostic responses are
          synthetic: DTC codes start with <span className="mono">CF</span> and
          VINs with <span className="mono">CFSIM</span>. CANForge is an
          educational simulator and never connects to a real vehicle.
        </p>
      </div>

      <section className="card card-pad space-y-4">
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4 lg:items-end">
          <div>
            <label className="label" htmlFor="diag-ecu">
              ECU
            </label>
            <select
              id="diag-ecu"
              className="input"
              value={ecu}
              onChange={(event) => {
                setEcu(event.target.value)
                setResult(null)
                setClearInfo(null)
              }}
            >
              {ecuNames.map((name) => (
                <option key={name} value={name}>
                  {name}
                </option>
              ))}
            </select>
          </div>
          <div>
            <span className="label">Service</span>
            <div className="flex flex-wrap gap-1.5" role="tablist" aria-label="Diagnostic services">
              {SERVICES.map((entry) => (
                <button
                  key={entry.id}
                  type="button"
                  role="tab"
                  aria-selected={service === entry.id}
                  className={`btn px-2.5 py-1 text-xs ${service === entry.id ? 'btn-solid' : ''}`}
                  onClick={() => {
                    setService(entry.id)
                    setResult(null)
                    setErrors([])
                    setClearInfo(null)
                  }}
                >
                  {entry.label}
                </button>
              ))}
            </div>
          </div>
          {service === 'read_data' && (
            <>
              <div>
                <label className="label" htmlFor="diag-did">
                  DID
                </label>
                <select
                  id="diag-did"
                  className="input mono"
                  value={activeDidChoice}
                  onChange={(event) => {
                    setDidChoice(event.target.value)
                  }}
                >
                  {availableDids.map((info) => (
                    <option key={info.did} value={info.did}>
                      {info.did} — {info.label}
                    </option>
                  ))}
                  <option value={CUSTOM_DID}>Custom…</option>
                </select>
              </div>
              {activeDidChoice === CUSTOM_DID ? (
                <div>
                  <label className="label" htmlFor="diag-did-custom">
                    Custom DID (hex)
                  </label>
                  <input
                    id="diag-did-custom"
                    className="input mono"
                    placeholder="0xF190"
                    value={customDid}
                    onChange={(event) => {
                      setCustomDid(event.target.value)
                    }}
                  />
                </div>
              ) : (
                <div className="hidden lg:block" aria-hidden />
              )}
            </>
          )}
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            className="btn btn-solid"
            onClick={() => {
              void execute()
            }}
            disabled={busy}
          >
            {busy ? <Spinner /> : <ScanSearch className="size-4" aria-hidden />}
            {service === 'identify' ? 'Identify ECU' : service === 'read_data' ? `Read ${activeDid}` : 'Read DTCs'}
          </button>
          {service === 'read_dtc' && (
            <button
              type="button"
              className="btn btn-danger"
              onClick={() => {
                void clearDtcs()
              }}
              disabled={busy}
            >
              <Eraser className="size-4" aria-hidden />
              Clear DTCs
            </button>
          )}
        </div>

        {errors.length > 0 && (
          <div className="rounded-lg border border-danger/40 bg-danger/10 px-3 py-2 text-sm text-danger">
            {errors.map((line) => (
              <p key={line}>✗ {line}</p>
            ))}
          </div>
        )}
        {clearInfo !== null && (
          <p className="rounded-lg border border-ok/40 bg-ok/10 px-3 py-2 text-sm text-ok">
            {clearInfo}
          </p>
        )}
      </section>

      {result !== null && (
        <section className="card">
          <div className="flex items-center gap-2 border-b border-line px-4 py-3">
            <Stethoscope className="size-4 text-accent" aria-hidden />
            <h2 className="text-sm font-semibold">
              Result — {result.ecu} / {result.service}
              {demo && <span className="badge badge-demo ml-2">demo</span>}
            </h2>
          </div>
          {result.service === 'identify' && (
            <dl className="mono grid grid-cols-1 gap-2 p-4 text-sm sm:grid-cols-2">
              <div className="card-inset flex justify-between gap-3 px-3 py-2">
                <dt className="text-muted">ECU name</dt>
                <dd className="font-semibold">{result.result.ecu_name}</dd>
              </div>
              <div className="card-inset flex justify-between gap-3 px-3 py-2">
                <dt className="text-muted">Part number</dt>
                <dd className="font-semibold">{result.result.part_number}</dd>
              </div>
              <div className="card-inset flex justify-between gap-3 px-3 py-2">
                <dt className="text-muted">Serial number</dt>
                <dd className="font-semibold">{result.result.serial_number}</dd>
              </div>
              <div className="card-inset flex justify-between gap-3 px-3 py-2">
                <dt className="text-muted">Synthetic VIN</dt>
                <dd className="font-semibold text-accent">{result.result.synthetic_vin}</dd>
              </div>
            </dl>
          )}
          {result.service === 'read_data' && (
            <dl className="mono grid grid-cols-1 gap-2 p-4 text-sm sm:grid-cols-3">
              <div className="card-inset flex justify-between gap-3 px-3 py-2">
                <dt className="text-muted">DID</dt>
                <dd className="font-semibold">{result.did}</dd>
              </div>
              <div className="card-inset flex justify-between gap-3 px-3 py-2">
                <dt className="text-muted">Value</dt>
                <dd className="font-semibold text-accent">{result.value}</dd>
              </div>
              <div className="card-inset flex justify-between gap-3 px-3 py-2">
                <dt className="text-muted">Unit</dt>
                <dd className="font-semibold">{result.unit === '' ? '—' : result.unit}</dd>
              </div>
            </dl>
          )}
          {result.service === 'read_dtc' && (
            <div className="overflow-x-auto">
              <table className="data-table">
                <thead>
                  <tr>
                    <th scope="col">Code</th>
                    <th scope="col">Status</th>
                    <th scope="col">Description</th>
                  </tr>
                </thead>
                <tbody>
                  {result.dtcs.map((dtc) => (
                    <tr key={dtc.code}>
                      <td className="mono font-semibold">{dtc.code}</td>
                      <td>
                        <span className={`badge ${dtc.status === 'active' ? 'badge-danger' : 'badge-demo'}`}>
                          {dtc.status.toUpperCase()}
                        </span>
                      </td>
                      <td className="text-muted">{dtc.description}</td>
                    </tr>
                  ))}
                  {result.dtcs.length === 0 && (
                    <tr>
                      <td colSpan={3} className="py-6 text-center text-muted">
                        No DTCs stored on this ECU.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          )}
        </section>
      )}
    </div>
  )
}

export default DiagnosticsPage
