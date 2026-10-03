// CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
// Copyright © 2026 Parsa Fathi
// SPDX-License-Identifier: Apache-2.0

/**
 * REST / WebSocket contract types.
 * These mirror the shared contract in the project worklog EXACTLY —
 * a FastAPI backend is built against the same shapes.
 */

export type Direction = 'tx' | 'rx'

export interface FrameFlags {
  rtr: boolean
  error: boolean
}

/** CAN frame as returned by every frames-bearing surface. */
export interface Frame {
  can_id: number
  can_id_hex: string
  extended: boolean
  dlc: number
  data: number[]
  data_hex: string
  /** Unix epoch, float seconds with millisecond precision. */
  timestamp: number
  channel: number
  direction: Direction
  flags: FrameFlags
}

export type ByteOrder = 'intel' | 'motorola'

export interface SignalDefinition {
  name: string
  start_bit: number
  bit_length: number
  is_signed: boolean
  byte_order: ByteOrder
  scale: number
  offset: number
  minimum: number | null
  maximum: number | null
  unit: string
}

export interface MessageDefinition {
  can_id: number
  name: string
  length: number
  signals: SignalDefinition[]
}

export interface SignalDatabase {
  namespace: string
  messages: MessageDefinition[]
}

export interface SignalDatabaseResponse {
  database: SignalDatabase
}

export interface DecodedSignal {
  name: string
  raw_value: number
  physical_value: number
  unit: string
  in_range: boolean
}

export interface DecodeResponse {
  message: string
  signals: DecodedSignal[]
}

export interface HistorySample {
  t: number
  fps: number
  bytes_per_second: number
}

export interface Statistics {
  total_frames: number
  frames_per_second: number
  bytes_per_second: number
  bus_utilization_pct: number
  error_frames: number
  active_ecu_count: number
  uptime_s: number
  per_id_counts: Record<string, number>
  history: HistorySample[]
}

export type BusStatus = 'running' | 'idle'

export interface Bus {
  name: string
  bitrate: number
  ecu_count: number
  frame_count: number
  status: BusStatus
}

/** GET /api/v1/buses response envelope. */
export interface BusesResponse {
  buses: Bus[]
}

export interface PeriodicMessage {
  can_id: number
  dlc: number
  period_ms: number
  pattern: string
}

export interface Ecu {
  name: string
  bus: string
  base_can_id: string
  tx_count: number
  rx_count: number
  status: string
  periodic_messages: PeriodicMessage[]
}

export interface EcuStatus {
  name: string
  bus: string
  status: string
  tx_count: number
  rx_count: number
}

/** GET /api/v1/ecus response envelope. */
export interface EcusResponse {
  ecus: Ecu[]
}

export interface FramesQuery {
  limit?: number
  can_id?: number
  direction?: Direction
}

export interface FramesResponse {
  frames: Frame[]
  total: number
  returned: number
}

export interface InjectFrameRequest {
  bus: string
  can_id: number
  dlc: number
  data: number[]
  extended: boolean
  direction: Direction
}

export interface InjectFrameResponse {
  accepted: boolean
  frame: Frame
}

export interface HealthResponse {
  status: string
  version: string
  engine: {
    /** Backend engines report 'native' | 'fallback'; the demo feed reports 'demo'. */
    mode: 'native' | 'fallback' | 'demo'
  }
  uptime_s: number
}

export interface LogSession {
  session_id: string
  started_at: number
  duration_s: number
  total_frames: number
}

export interface LogsResponse {
  current_buffer_frames: number
  sessions: LogSession[]
}

export type ExportFormat = 'json' | 'csv' | 'txt'

export interface LogsExportResponse {
  format: ExportFormat
  filename: string
  content: string
}

export interface StartSimulationResponse {
  started: boolean
  session_id: string
  preset: string
  engine_mode: string
}

export interface StopSimulationResponse {
  stopped: boolean
  summary: {
    duration_s: number
    total_frames: number
    avg_frames_per_second: number
  }
}

export type ReplaySource = 'sample' | 'session'

export interface ReplayStartRequest {
  source: ReplaySource
  speed: number
}

export interface ReplayStartResponse {
  started: boolean
  replay_id: string
  frame_count: number
  speed: number
}

export type ReplayAction = 'pause' | 'resume' | 'stop'

export interface ReplayControlRequest {
  action: ReplayAction
  speed?: number
}

export type ReplayState = 'paused' | 'running' | 'stopped'

export interface ReplayControlResponse {
  ok: boolean
  state: ReplayState
}

export type DiagnosticsService = 'identify' | 'read_data' | 'read_dtc'

export interface DiagnosticsReadRequest {
  ecu: string
  service: DiagnosticsService
  did?: string
}

export interface DiagnosticsIdentifyResult {
  ecu_name: string
  part_number: string
  serial_number: string
  synthetic_vin: string
}

export interface DiagnosticsIdentifyResponse {
  ecu: string
  service: 'identify'
  result: DiagnosticsIdentifyResult
}

export interface DiagnosticsReadDataResponse {
  ecu: string
  service: 'read_data'
  did: string
  value: string
  unit: string
}

export interface Dtc {
  code: string
  status: string
  description: string
}

export interface DiagnosticsReadDtcResponse {
  ecu: string
  service: 'read_dtc'
  dtcs: Dtc[]
}

export type DiagnosticsReadResponse =
  | DiagnosticsIdentifyResponse
  | DiagnosticsReadDataResponse
  | DiagnosticsReadDtcResponse

export interface DiagnosticsClearResponse {
  ecu: string
  cleared: number
  remaining: number
}

export interface ConfigResponse {
  version: string
  engine: {
    mode_setting: string
  }
  defaults: {
    preset: string
  }
  limits: {
    frame_buffer: number
    ws_batch_ms: number
  }
}

export interface DecodeRequest {
  can_id: number
  data: number[]
}
