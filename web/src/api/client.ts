// CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
// Copyright © 2026 Parsa Fathi
// SPDX-License-Identifier: Apache-2.0

/**
 * Typed REST client for the CANForge backend (FastAPI on http://localhost:8000).
 * Shapes mirror the shared contract exactly. `baseUrl` defaults to '' which
 * targets the same origin (the Vite dev server proxies /api to the backend).
 */

import type {
  Bus,
  BusesResponse,
  ConfigResponse,
  DecodeRequest,
  DecodeResponse,
  DiagnosticsClearResponse,
  DiagnosticsReadRequest,
  DiagnosticsReadResponse,
  EcusResponse,
  Ecu,
  ExportFormat,
  FramesQuery,
  FramesResponse,
  HealthResponse,
  InjectFrameRequest,
  InjectFrameResponse,
  LogsExportResponse,
  LogsResponse,
  ReplayControlRequest,
  ReplayControlResponse,
  ReplayStartRequest,
  ReplayStartResponse,
  SignalDatabaseResponse,
  StartSimulationResponse,
  Statistics,
  StopSimulationResponse,
} from '@/types/canforge'

/** Error thrown for non-2xx responses and network failures (status 0). */
export class ApiError extends Error {
  readonly status: number
  readonly detail: unknown

  constructor(status: number, detail: unknown, message?: string) {
    super(message ?? `CANForge API error (HTTP ${status})`)
    this.name = 'ApiError'
    this.status = status
    this.detail = detail
  }

  get isNetworkError(): boolean {
    return this.status === 0
  }
}

type QueryValue = string | number | boolean | undefined

function withQuery(path: string, query?: Record<string, QueryValue>): string {
  if (!query) {
    return path
  }
  const search = new URLSearchParams()
  for (const [key, value] of Object.entries(query)) {
    if (value !== undefined && value !== '') {
      search.append(key, String(value))
    }
  }
  const encoded = search.toString()
  return encoded === '' ? path : `${path}?${encoded}`
}

async function parseErrorBody(response: Response): Promise<unknown> {
  try {
    const body: unknown = await response.json()
    if (typeof body === 'object' && body !== null && 'detail' in body) {
      return (body as { detail: unknown }).detail
    }
    return body
  } catch {
    return null
  }
}

async function request<T>(baseUrl: string, path: string, init?: RequestInit): Promise<T> {
  let response: Response
  try {
    response = await fetch(`${baseUrl}${path}`, init)
  } catch (err) {
    throw new ApiError(
      0,
      null,
      err instanceof Error ? err.message : 'Network request failed',
    )
  }
  if (!response.ok) {
    const detail = await parseErrorBody(response)
    throw new ApiError(response.status, detail, `HTTP ${response.status} ${response.statusText}`.trim())
  }
  return (await response.json()) as T
}

function postJson<T>(baseUrl: string, path: string, body: unknown): Promise<T> {
  return request<T>(baseUrl, path, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
}

/* --------------------------------------------------------------- GET ----- */

export function getHealth(baseUrl: string): Promise<HealthResponse> {
  return request<HealthResponse>(baseUrl, '/api/v1/health')
}

export function getConfig(baseUrl: string): Promise<ConfigResponse> {
  return request<ConfigResponse>(baseUrl, '/api/v1/config')
}

export function getBuses(baseUrl: string): Promise<Bus[]> {
  return request<BusesResponse>(baseUrl, '/api/v1/buses').then(
    (payload) => payload.buses,
  )
}

export function getEcus(baseUrl: string): Promise<Ecu[]> {
  return request<EcusResponse>(baseUrl, '/api/v1/ecus').then(
    (payload) => payload.ecus,
  )
}

export function getFrames(
  baseUrl: string,
  query: FramesQuery = {},
): Promise<FramesResponse> {
  return request<FramesResponse>(
    baseUrl,
    withQuery('/api/v1/frames', {
      limit: query.limit,
      can_id: query.can_id,
      direction: query.direction,
    }),
  )
}

export function getSignals(baseUrl: string): Promise<SignalDatabaseResponse> {
  return request<SignalDatabaseResponse>(baseUrl, '/api/v1/signals')
}

export function getStatistics(baseUrl: string): Promise<Statistics> {
  return request<Statistics>(baseUrl, '/api/v1/statistics')
}

export function getLogs(baseUrl: string): Promise<LogsResponse> {
  return request<LogsResponse>(baseUrl, '/api/v1/logs')
}

export function exportLogs(
  baseUrl: string,
  format: ExportFormat,
  session: 'current' | string = 'current',
): Promise<LogsExportResponse> {
  return request<LogsExportResponse>(
    baseUrl,
    withQuery('/api/v1/logs/export', { format, session }),
  )
}

/* -------------------------------------------------------------- POST ----- */

export function injectFrame(
  baseUrl: string,
  body: InjectFrameRequest,
): Promise<InjectFrameResponse> {
  return request<InjectFrameResponse>(baseUrl, '/api/v1/frames', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
}

export function decodeSignal(
  baseUrl: string,
  body: DecodeRequest,
): Promise<DecodeResponse> {
  return postJson<DecodeResponse>(baseUrl, '/api/v1/signals/decode', body)
}

export function startSimulation(
  baseUrl: string,
  preset?: string,
): Promise<StartSimulationResponse> {
  return postJson<StartSimulationResponse>(
    baseUrl,
    '/api/v1/simulation/start',
    preset ? { preset } : {},
  )
}

export function stopSimulation(baseUrl: string): Promise<StopSimulationResponse> {
  return postJson<StopSimulationResponse>(baseUrl, '/api/v1/simulation/stop', {})
}

export function startReplay(
  baseUrl: string,
  body: ReplayStartRequest,
): Promise<ReplayStartResponse> {
  return postJson<ReplayStartResponse>(baseUrl, '/api/v1/simulation/replay', body)
}

export function controlReplay(
  baseUrl: string,
  body: ReplayControlRequest,
): Promise<ReplayControlResponse> {
  return postJson<ReplayControlResponse>(
    baseUrl,
    '/api/v1/simulation/replay/control',
    body,
  )
}

export function diagnosticsRead(
  baseUrl: string,
  body: DiagnosticsReadRequest,
): Promise<DiagnosticsReadResponse> {
  return postJson<DiagnosticsReadResponse>(baseUrl, '/api/v1/diagnostics/read', body)
}

export function diagnosticsClear(
  baseUrl: string,
  ecu: string,
): Promise<DiagnosticsClearResponse> {
  return postJson<DiagnosticsClearResponse>(baseUrl, '/api/v1/diagnostics/clear', {
    ecu,
  })
}

/* ------------------------------------------------------------ helpers ---- */

/** Render a FastAPI-style `detail` (string or validation array) into lines. */
export function formatApiErrorDetail(detail: unknown): string[] {
  if (detail === null || detail === undefined) {
    return []
  }
  if (typeof detail === 'string') {
    return [detail]
  }
  if (Array.isArray(detail)) {
    return detail
      .map((item) => {
        if (typeof item === 'string') {
          return item
        }
        if (typeof item === 'object' && item !== null && 'msg' in item) {
          const record = item as { msg?: unknown; loc?: unknown }
          const msg =
            typeof record.msg === 'string' ? record.msg : 'Invalid request'
          const loc = Array.isArray(record.loc)
            ? record.loc.filter((part) => part !== 'body').join('.')
            : ''
          return loc === '' ? msg : `${loc}: ${msg}`
        }
        return JSON.stringify(item)
      })
      .filter((line) => line !== '')
  }
  return [JSON.stringify(detail)]
}

/** Human-readable summary of an error thrown by this client. */
export function describeApiError(err: unknown): string[] {
  if (err instanceof ApiError) {
    const lines = formatApiErrorDetail(err.detail)
    if (lines.length > 0) {
      return lines
    }
    if (err.isNetworkError) {
      return ['Backend unreachable — check that the server is running.']
    }
    return [err.message]
  }
  return [err instanceof Error ? err.message : String(err)]
}
