// CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
// Copyright © 2026 Parsa Fathi
// SPDX-License-Identifier: Apache-2.0

/**
 * Deterministic demo engine used ONLY when the live backend is unavailable
 * or demo mode is enabled. It reproduces the demo vehicle schedule from the
 * shared contract (4 ECUs on sim_bus_1 @ 500 kbit/s) with seeded, fully
 * deterministic output: the same seed always produces the same frames.
 */

import { ApiError } from '@/api/client'
import {
  DEMO_BUS,
  DEMO_DIDS,
  DEMO_ECU_DEFINITIONS,
  DEMO_MESSAGES,
  DEMO_NAMESPACE,
  demoIdentifyInfo,
  demoInitialDtcs,
  type DemoPattern,
} from '@/demo/demoDatabase'
import { patternBytes } from '@/demo/patterns'
import type {
  Direction,
  Dtc,
  Ecu,
  EcuStatus,
  ExportFormat,
  Frame,
  HistorySample,
  InjectFrameRequest,
  InjectFrameResponse,
  LogSession,
  LogsExportResponse,
  LogsResponse,
  Statistics,
} from '@/types/canforge'
import { formatDataHex, formatHexId, formatTimestamp } from '@/utils/format'
import { decodeSignal } from '@/utils/decode'

/** Fixed epoch for demo frames: 2026-01-01T00:00:00Z. */
export const DEMO_EPOCH = 1767225600.0
/** Fixed PRNG seed ("CANF" in ASCII). */
export const DEMO_SEED = 0x43414e46

const WINDOW_MS = 1000
const HISTORY_CAP = 600
const SESSION_LOG_CAP = 10000
/** Standard-frame CAN wire bits: overhead + 8 * DLC (bit stuffing ignored). */
const CAN_WIRE_BITS_OVERHEAD = 47
const MAX_BATCH = 100

/** mulberry32 — small deterministic PRNG (no Math.random anywhere in demo). */
export function mulberry32(seed: number): () => number {
  let state = seed >>> 0
  return () => {
    state = (state + 0x6d2b79f5) >>> 0
    let t = state
    t = Math.imul(t ^ (t >>> 15), t | 1)
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61)
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296
  }
}

interface PeriodicRuntime {
  defIndex: number
  ecu: string
  canId: number
  dlc: number
  periodMs: number
  pattern: DemoPattern
  seq: number
  nextAtMs: number
}

interface ReplayEntry {
  frame: Frame
  atMs: number
}

interface ReplayRuntime {
  id: string
  source: 'sample' | 'session'
  speed: number
  state: 'running' | 'paused' | 'stopped'
  entries: ReplayEntry[]
  index: number
  clockMs: number
}

interface WindowEntry {
  atMs: number
  bytes: number
  bits: number
}

export interface InjectValidationIssue {
  field: string
  message: string
}

/** Build a contract-shaped CAN frame. */
export function buildFrame(
  canId: number,
  dlc: number,
  data: readonly number[],
  direction: Direction,
  atMs: number,
  extended = false,
): Frame {
  const bytes = [...data]
  return {
    can_id: canId,
    can_id_hex: formatHexId(canId),
    extended,
    dlc,
    data: bytes,
    data_hex: formatDataHex(bytes),
    timestamp: DEMO_EPOCH + atMs / 1000,
    channel: 0,
    direction,
    flags: { rtr: false, error: false },
  }
}

/** Validate an inject request against the contract rules. */
export function validateInjectRequest(
  req: InjectFrameRequest,
): InjectValidationIssue[] {
  const issues: InjectValidationIssue[] = []
  if (!Number.isInteger(req.can_id) || req.can_id < 0 || req.can_id > 0x1fffffff) {
    issues.push({ field: 'can_id', message: 'can_id must be an integer in 0..0x1FFFFFFF' })
  } else if (!req.extended && req.can_id > 0x7ff) {
    issues.push({ field: 'can_id', message: 'standard frames require can_id <= 0x7FF (set extended)' })
  }
  if (!Number.isInteger(req.dlc) || req.dlc < 0 || req.dlc > 8) {
    issues.push({ field: 'dlc', message: 'dlc must be an integer in 0..8' })
  }
  if (!Array.isArray(req.data)) {
    issues.push({ field: 'data', message: 'data must be an array of bytes' })
  } else {
    if (req.data.length !== req.dlc) {
      issues.push({ field: 'data', message: `data length (${req.data.length}) must equal dlc (${req.dlc})` })
    }
    if (req.data.some((byte) => !Number.isInteger(byte) || byte < 0 || byte > 255)) {
      issues.push({ field: 'data', message: 'data bytes must be integers in 0..255' })
    }
  }
  if (req.direction !== 'tx' && req.direction !== 'rx') {
    issues.push({ field: 'direction', message: "direction must be 'tx' or 'rx'" })
  }
  return issues
}

export class DemoEngine {
  private readonly random: () => number
  private simMs = 0
  private running = false
  private sessionId: string | null = null
  private sessionCounter = 0
  private sessionStartAt = DEMO_EPOCH
  private sessionLog: Frame[] = []
  private completedSessions: LogSession[] = []
  private runtimes: PeriodicRuntime[] = []
  private pending: Frame[] = []
  private totalFrames = 0
  private perIdCounts = new Map<number, number>()
  private history: HistorySample[] = []
  private window: WindowEntry[] = []
  private nextHistorySampleMs = WINDOW_MS
  private txCounts = new Map<string, number>()
  private lastFrameByCanId = new Map<number, Frame>()
  private replay: ReplayRuntime | null = null
  private readonly dtcs = new Map<string, Dtc[]>()

  constructor(seed: number = DEMO_SEED) {
    this.random = mulberry32(seed)
    for (const definition of DEMO_ECU_DEFINITIONS) {
      this.dtcs.set(definition.name, demoInitialDtcs(definition.name))
    }
  }

  isRunning(): boolean {
    return this.running
  }

  /** Read-only view of the current/last session frame buffer. */
  sessionFrames(): readonly Frame[] {
    return this.sessionLog
  }

  currentSessionId(): string | null {
    return this.sessionId
  }

  /* ------------------------------------------------------- lifecycle ----- */

  startSession(): void {
    this.running = true
    this.sessionCounter += 1
    this.sessionId = `demo-session-${String(this.sessionCounter).padStart(3, '0')}`
    this.sessionStartAt = DEMO_EPOCH
    this.simMs = 0
    this.sessionLog = []
    this.totalFrames = 0
    this.perIdCounts.clear()
    this.history = []
    this.window = []
    this.nextHistorySampleMs = WINDOW_MS
    this.txCounts.clear()
    this.runtimes = DEMO_ECU_DEFINITIONS.flatMap((definition, defIndex) =>
      definition.periodic.map((message) => ({
        defIndex,
        ecu: definition.name,
        canId: message.can_id,
        dlc: message.dlc,
        periodMs: message.period_ms,
        pattern: message.pattern as DemoPattern,
        seq: 0,
        nextAtMs: 0,
      })),
    )
  }

  stopSession(): void {
    if (this.sessionId !== null) {
      this.completedSessions.push({
        session_id: this.sessionId,
        started_at: this.sessionStartAt,
        duration_s: this.simMs / 1000,
        total_frames: this.totalFrames,
      })
    }
    this.running = false
    this.sessionId = null
  }

  /** Advance the simulation clock; emits all frames due in (simMs, simMs+dt]. */
  step(dtMs: number): void {
    if (dtMs <= 0) {
      return
    }
    const replayActive = this.replay !== null && this.replay.state === 'running'
    if (!this.running && !replayActive) {
      return
    }
    this.simMs += dtMs
    if (this.running) {
      this.emitDuePeriodics()
      this.sampleHistory()
    }
    if (replayActive) {
      this.advanceReplay(dtMs)
    }
  }

  /** Deterministic helper for tests: advance the clock to an absolute time. */
  advanceTo(targetMs: number): void {
    this.step(targetMs - this.simMs)
  }

  private emitDuePeriodics(): void {
    const due: Array<{ runtime: PeriodicRuntime; atMs: number }> = []
    for (const runtime of this.runtimes) {
      while (runtime.nextAtMs <= this.simMs) {
        due.push({ runtime, atMs: runtime.nextAtMs })
        runtime.nextAtMs += runtime.periodMs
      }
    }
    due.sort((a, b) => a.atMs - b.atMs || a.runtime.defIndex - b.runtime.defIndex)
    for (const item of due) {
      const { runtime, atMs } = item
      const data = patternBytes(runtime.pattern, atMs / 1000, runtime.seq)
      const frame = buildFrame(runtime.canId, runtime.dlc, data, 'tx', atMs)
      this.registerFrame(frame, { ecu: runtime.ecu, atMs })
      runtime.seq += 1
    }
  }

  private registerFrame(
    frame: Frame,
    options: { ecu?: string; atMs?: number } = {},
  ): void {
    const atMs = options.atMs ?? this.simMs
    this.pending.push(frame)
    this.sessionLog.push(frame)
    if (this.sessionLog.length > SESSION_LOG_CAP) {
      this.sessionLog.shift()
    }
    this.totalFrames += 1
    this.perIdCounts.set(frame.can_id, (this.perIdCounts.get(frame.can_id) ?? 0) + 1)
    this.window.push({
      atMs,
      bytes: frame.dlc,
      bits: CAN_WIRE_BITS_OVERHEAD + frame.dlc * 8,
    })
    this.lastFrameByCanId.set(frame.can_id, frame)
    if (options.ecu !== undefined) {
      this.txCounts.set(options.ecu, (this.txCounts.get(options.ecu) ?? 0) + 1)
    }
  }

  private sampleHistory(): void {
    while (this.nextHistorySampleMs <= this.simMs) {
      const sampleAt = this.nextHistorySampleMs
      const entries = this.window.filter(
        (entry) => entry.atMs > sampleAt - WINDOW_MS && entry.atMs <= sampleAt,
      )
      this.history.push({
        t: sampleAt / 1000,
        fps: entries.length,
        bytes_per_second: entries.reduce((sum, entry) => sum + entry.bytes, 0),
      })
      this.nextHistorySampleMs += WINDOW_MS
    }
    if (this.history.length > HISTORY_CAP) {
      this.history = this.history.slice(-HISTORY_CAP)
    }
    const cutoff = this.simMs - WINDOW_MS
    this.window = this.window.filter((entry) => entry.atMs > cutoff)
  }

  /** Frames queued since the last drain (max 100, oldest dropped if slow). */
  drainPending(): Frame[] {
    const drained = this.pending
    this.pending = []
    return drained.length > MAX_BATCH ? drained.slice(-MAX_BATCH) : drained
  }

  /* ------------------------------------------------------- snapshots ----- */

  snapshotStats(): Statistics {
    const idle = !this.running && !(this.replay?.state === 'running')
    const cutoff = this.simMs - WINDOW_MS
    const entries = this.window.filter((entry) => entry.atMs > cutoff)
    const fps = idle ? 0 : entries.length
    const bytesPerSecond = idle
      ? 0
      : entries.reduce((sum, entry) => sum + entry.bytes, 0)
    const wireBits = idle
      ? 0
      : entries.reduce((sum, entry) => sum + entry.bits, 0)
    const perIdCounts: Record<string, number> = {}
    for (const [canId, count] of this.perIdCounts) {
      perIdCounts[formatHexId(canId)] = count
    }
    return {
      total_frames: this.totalFrames,
      frames_per_second: fps,
      bytes_per_second: bytesPerSecond,
      bus_utilization_pct: idle ? 0 : (wireBits / DEMO_BUS.bitrate) * 100,
      error_frames: 0,
      active_ecu_count: this.running ? DEMO_ECU_DEFINITIONS.length : 0,
      uptime_s: this.simMs / 1000,
      per_id_counts: perIdCounts,
      history: [...this.history],
    }
  }

  ecuStatuses(): EcuStatus[] {
    return DEMO_ECU_DEFINITIONS.map((definition) => ({
      name: definition.name,
      bus: definition.bus,
      status: this.running ? 'online' : 'idle',
      tx_count: this.txCounts.get(definition.name) ?? 0,
      rx_count: 0,
    }))
  }

  getEcus(): Ecu[] {
    return DEMO_ECU_DEFINITIONS.map((definition) => ({
      name: definition.name,
      bus: definition.bus,
      base_can_id: formatHexId(definition.baseCanId),
      tx_count: this.txCounts.get(definition.name) ?? 0,
      rx_count: 0,
      status: this.running ? 'online' : 'idle',
      periodic_messages: definition.periodic.map((message) => ({ ...message })),
    }))
  }

  getBuses() {
    return [
      {
        ...DEMO_BUS,
        frame_count: this.totalFrames,
        status: (this.running ? 'running' : 'idle') as 'running' | 'idle',
      },
    ]
  }

  getLogs(): LogsResponse {
    const sessions: LogSession[] = [...this.completedSessions]
    if (this.sessionId !== null) {
      sessions.push({
        session_id: this.sessionId,
        started_at: this.sessionStartAt,
        duration_s: this.simMs / 1000,
        total_frames: this.totalFrames,
      })
    }
    return { current_buffer_frames: this.sessionLog.length, sessions }
  }

  getSignalDatabase() {
    return {
      namespace: DEMO_NAMESPACE,
      messages: DEMO_MESSAGES.map((message) => ({
        ...message,
        signals: message.signals.map((signal) => ({ ...signal })),
      })),
    }
  }

  getServerStatus() {
    return {
      connected: true,
      engine_mode: 'demo',
      simulation_running: this.running,
    }
  }

  getReplayState(): 'running' | 'paused' | 'stopped' {
    return this.replay?.state ?? 'stopped'
  }

  /* ---------------------------------------------------------- actions ---- */

  injectFrame(req: InjectFrameRequest): InjectFrameResponse {
    if (req.bus !== DEMO_BUS.name) {
      throw new ApiError(400, `Unknown bus: ${req.bus}`)
    }
    const issues = validateInjectRequest(req)
    if (issues.length > 0) {
      throw new ApiError(
        422,
        issues.map((issue) => ({
          loc: ['body', issue.field],
          msg: issue.message,
          type: 'value_error',
        })),
      )
    }
    const frame = buildFrame(
      req.can_id,
      req.dlc,
      req.data,
      req.direction,
      this.simMs,
      req.extended,
    )
    this.registerFrame(frame)
    return { accepted: true, frame }
  }

  decodeRequest(canId: number, data: number[]) {
    const message = DEMO_MESSAGES.find((candidate) => candidate.can_id === canId)
    if (!message) {
      throw new ApiError(400, `Unknown CAN ID: ${formatHexId(canId)}`)
    }
    return {
      message: message.name,
      signals: message.signals.map((signal) => decodeSignal(data, signal)),
    }
  }

  private requireKnownEcu(ecu: string): void {
    if (!DEMO_ECU_DEFINITIONS.some((definition) => definition.name === ecu)) {
      throw new ApiError(400, `Unknown ECU: ${ecu}`)
    }
  }

  diagnosticsRead(req: { ecu: string; service: string; did?: string }) {
    this.requireKnownEcu(req.ecu)
    if (req.service === 'identify') {
      const info = demoIdentifyInfo(req.ecu)
      return {
        ecu: req.ecu,
        service: 'identify' as const,
        result: { ecu_name: req.ecu, ...info },
      }
    }
    if (req.service === 'read_data') {
      const did = (req.did ?? '').trim().toUpperCase()
      if (did === '') {
        throw new ApiError(400, 'DID required for read_data service')
      }
      const info = demoIdentifyInfo(req.ecu)
      if (did === '0XF190') {
        return { ecu: req.ecu, service: 'read_data' as const, did, value: info.synthetic_vin, unit: '' }
      }
      if (did === '0XF195') {
        return { ecu: req.ecu, service: 'read_data' as const, did, value: info.part_number, unit: '' }
      }
      if (did === '0XF197') {
        return { ecu: req.ecu, service: 'read_data' as const, did, value: info.serial_number, unit: '' }
      }
      if (did === '0X2101') {
        if (req.ecu !== 'EngineECU') {
          throw new ApiError(400, `DID ${did} is not supported by ${req.ecu}`)
        }
        const last = this.lastFrameByCanId.get(0x100)
        const message = DEMO_MESSAGES.find((candidate) => candidate.can_id === 0x100)
        const signal = message?.signals.find((s) => s.name === 'EngineRPM')
        const value =
          last && signal
            ? decodeSignal(last.data, signal).physical_value.toFixed(1)
            : 'N/A'
        return { ecu: req.ecu, service: 'read_data' as const, did, value, unit: 'rpm' }
      }
      if (did === '0X2102') {
        if (req.ecu !== 'InstrumentClusterECU') {
          throw new ApiError(400, `DID ${did} is not supported by ${req.ecu}`)
        }
        const last = this.lastFrameByCanId.get(0x400)
        const message = DEMO_MESSAGES.find((candidate) => candidate.can_id === 0x400)
        const signal = message?.signals.find((s) => s.name === 'VehicleSpeed')
        const value =
          last && signal
            ? decodeSignal(last.data, signal).physical_value.toFixed(1)
            : 'N/A'
        return { ecu: req.ecu, service: 'read_data' as const, did, value, unit: 'km/h' }
      }
      throw new ApiError(400, `Unsupported DID: ${did}`)
    }
    if (req.service === 'read_dtc') {
      const dtcs = this.dtcs.get(req.ecu) ?? []
      return {
        ecu: req.ecu,
        service: 'read_dtc' as const,
        dtcs: dtcs.map((dtc) => ({ ...dtc })),
      }
    }
    throw new ApiError(400, `Unknown service: ${req.service}`)
  }

  diagnosticsClear(ecu: string) {
    this.requireKnownEcu(ecu)
    const current = this.dtcs.get(ecu) ?? []
    this.dtcs.set(ecu, [])
    return { ecu, cleared: current.length, remaining: 0 }
  }

  /* ----------------------------------------------------------- replay ---- */

  private buildSampleEntries(): ReplayEntry[] {
    const emissions: Array<{
      defIndex: number
      ecu: string
      canId: number
      dlc: number
      pattern: DemoPattern
      atMs: number
      seq: number
    }> = []
    DEMO_ECU_DEFINITIONS.forEach((definition, defIndex) => {
      for (const message of definition.periodic) {
        for (let atMs = 0; atMs < 3000; atMs += message.period_ms) {
          emissions.push({
            defIndex,
            ecu: definition.name,
            canId: message.can_id,
            dlc: message.dlc,
            pattern: message.pattern as DemoPattern,
            atMs,
            seq: atMs / message.period_ms,
          })
        }
      }
    })
    emissions.sort((a, b) => a.atMs - b.atMs || a.defIndex - b.defIndex)
    return emissions.map((emission) => ({
      frame: buildFrame(
        emission.canId,
        emission.dlc,
        patternBytes(emission.pattern, emission.atMs / 1000, emission.seq),
        'tx',
        emission.atMs,
      ),
      atMs: emission.atMs,
    }))
  }

  startReplay(source: 'sample' | 'session', speed: number) {
    if (!Number.isFinite(speed) || speed < 0.1 || speed > 10) {
      throw new ApiError(422, [
        { loc: ['body', 'speed'], msg: 'speed must be between 0.1 and 10', type: 'value_error' },
      ])
    }
    let entries: ReplayEntry[]
    if (source === 'session' && this.sessionLog.length > 0) {
      const base = this.sessionLog[0].timestamp
      entries = this.sessionLog.map((frame) => ({
        frame,
        atMs: (frame.timestamp - base) * 1000,
      }))
    } else {
      entries = this.buildSampleEntries()
    }
    // Deterministic replay id derived from the seeded PRNG.
    const id = `demo-replay-${Math.floor(this.random() * 0xffffffff).toString(16)}`
    this.replay = {
      id,
      source,
      speed,
      state: 'running',
      entries,
      index: 0,
      clockMs: 0,
    }
    return { started: true, replay_id: id, frame_count: entries.length, speed }
  }

  controlReplay(action: 'pause' | 'resume' | 'stop') {
    if (!this.replay) {
      throw new ApiError(400, 'No replay is active')
    }
    if (action === 'stop') {
      this.replay.state = 'stopped'
      return { ok: true, state: 'stopped' as const }
    }
    if (action === 'pause' && this.replay.state === 'running') {
      this.replay.state = 'paused'
    }
    if (action === 'resume' && this.replay.state === 'paused') {
      this.replay.state = 'running'
    }
    return { ok: true, state: this.replay.state }
  }

  private advanceReplay(dtMs: number): void {
    const replay = this.replay
    if (!replay || replay.state !== 'running') {
      return
    }
    replay.clockMs += dtMs
    while (
      replay.index < replay.entries.length &&
      replay.entries[replay.index].atMs / replay.speed <= replay.clockMs
    ) {
      const entry = replay.entries[replay.index]
      const frame: Frame = {
        ...entry.frame,
        timestamp: DEMO_EPOCH + this.simMs / 1000,
      }
      this.registerFrame(frame)
      replay.index += 1
    }
    if (replay.index >= replay.entries.length) {
      replay.state = 'stopped'
    }
  }

  /* ----------------------------------------------------------- export ---- */

  exportLogs(format: ExportFormat): LogsExportResponse {
    const id = this.sessionId ?? this.completedSessions.at(-1)?.session_id ?? 'buffer'
    const extension = format
    const filename = `canforge_demo_session_${id}.${extension}`
    let content: string
    if (format === 'json') {
      content = JSON.stringify(
        {
          format: 'canforge-demo-log',
          session_id: id,
          frame_count: this.sessionLog.length,
          frames: this.sessionLog,
        },
        null,
        2,
      )
    } else if (format === 'csv') {
      const header = 'timestamp,can_id,can_id_hex,extended,dlc,data_hex,direction'
      const rows = this.sessionLog.map(
        (frame) =>
          `${frame.timestamp},${frame.can_id},${frame.can_id_hex},${frame.extended},${frame.dlc},"${frame.data_hex}",${frame.direction}`,
      )
      content = [header, ...rows].join('\n')
    } else {
      content = this.sessionLog
        .map(
          (frame) =>
            `[${formatTimestamp(frame.timestamp)}] ${frame.can_id_hex} ${frame.direction.toUpperCase()} DL${frame.dlc} ${frame.data_hex}`,
        )
        .join('\n')
    }
    return { format, filename, content }
  }
}

/** Known DIDs for the diagnostics UI (static + dynamic). */
export const DEMO_DID_LIST = DEMO_DIDS
