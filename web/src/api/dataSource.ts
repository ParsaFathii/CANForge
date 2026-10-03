// CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
// Copyright © 2026 Parsa Fathi
// SPDX-License-Identifier: Apache-2.0

/**
 * Data source facade used by all pages: calls the live REST client and
 * transparently falls back to the deterministic demo engine when the
 * backend is unreachable or demo mode is enabled. Every result carries a
 * `demo` flag so surfaces can show the amber demo badge.
 */

import * as api from '@/api/client'
import { ApiError } from '@/api/client'
import { getDemoEngine } from '@/demo/engineInstance'
import { useSettingsStore } from '@/store/useSettingsStore'
import { feedManager } from '@/ws/feedManager'
import type {
  Bus,
  ConfigResponse,
  DecodeRequest,
  DecodeResponse,
  DiagnosticsClearResponse,
  DiagnosticsReadRequest,
  DiagnosticsReadResponse,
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

export interface Sourced<T> {
  data: T
  demo: boolean
}

function isNetworkFailure(err: unknown): boolean {
  return err instanceof ApiError && err.isNetworkError
}

async function withFallback<T>(
  live: () => Promise<T>,
  demo: () => T,
): Promise<Sourced<T>> {
  if (useSettingsStore.getState().demoMode) {
    return { data: demo(), demo: true }
  }
  try {
    return { data: await live(), demo: false }
  } catch (err) {
    if (isNetworkFailure(err)) {
      feedManager.reportBackendDown()
      return { data: demo(), demo: true }
    }
    throw err
  }
}

function base(): string {
  return useSettingsStore.getState().baseUrl
}

function engine() {
  return getDemoEngine()
}

export const dataSource = {
  getHealth(): Promise<Sourced<HealthResponse>> {
    return withFallback(
      () => api.getHealth(base()),
      () => ({
        status: 'ok',
        version: '1.0.0',
        engine: { mode: 'demo' },
        uptime_s: engine().snapshotStats().uptime_s,
      }),
    )
  },

  getConfig(): Promise<Sourced<ConfigResponse>> {
    return withFallback(
      () => api.getConfig(base()),
      () => ({
        version: '1.0.0',
        engine: { mode_setting: 'demo' },
        defaults: { preset: 'demo_vehicle' },
        limits: { frame_buffer: 10000, ws_batch_ms: 100 },
      }),
    )
  },

  getBuses(): Promise<Sourced<Bus[]>> {
    return withFallback(
      () => api.getBuses(base()),
      () => engine().getBuses(),
    )
  },

  getEcus(): Promise<Sourced<Ecu[]>> {
    return withFallback(
      () => api.getEcus(base()),
      () => engine().getEcus(),
    )
  },

  getFrames(query: FramesQuery = {}): Promise<Sourced<FramesResponse>> {
    return withFallback(
      () => api.getFrames(base(), query),
      () => {
        const all = [...engine().sessionFrames()].reverse() // newest first
        const filtered = all.filter(
          (frame) =>
            (query.can_id === undefined || frame.can_id === query.can_id) &&
            (query.direction === undefined ||
              frame.direction === query.direction),
        )
        const limit = query.limit ?? 200
        return {
          frames: filtered.slice(0, limit),
          total: filtered.length,
          returned: Math.min(filtered.length, limit),
        }
      },
    )
  },

  getSignals(): Promise<Sourced<SignalDatabaseResponse>> {
    return withFallback(
      () => api.getSignals(base()),
      () => ({ database: engine().getSignalDatabase() }),
    )
  },

  getStatistics(): Promise<Sourced<Statistics>> {
    return withFallback(
      () => api.getStatistics(base()),
      () => engine().snapshotStats(),
    )
  },

  getLogs(): Promise<Sourced<LogsResponse>> {
    return withFallback(
      () => api.getLogs(base()),
      () => engine().getLogs(),
    )
  },

  exportLogs(
    format: ExportFormat,
    session: 'current' | string = 'current',
  ): Promise<Sourced<LogsExportResponse>> {
    return withFallback(
      () => api.exportLogs(base(), format, session),
      () => engine().exportLogs(format),
    )
  },

  injectFrame(body: InjectFrameRequest): Promise<Sourced<InjectFrameResponse>> {
    return withFallback(
      () => api.injectFrame(base(), body),
      () => engine().injectFrame(body),
    )
  },

  decodeSignal(body: DecodeRequest): Promise<Sourced<DecodeResponse>> {
    return withFallback(
      () => api.decodeSignal(base(), body),
      () => engine().decodeRequest(body.can_id, body.data),
    )
  },

  startSimulation(preset?: string): Promise<Sourced<StartSimulationResponse>> {
    return withFallback(
      () => api.startSimulation(base(), preset),
      () => {
        engine().startSession()
        return {
          started: true,
          session_id: engine().currentSessionId() ?? 'demo-session',
          preset: preset ?? 'demo_vehicle',
          engine_mode: 'demo',
        }
      },
    )
  },

  stopSimulation(): Promise<Sourced<StopSimulationResponse>> {
    return withFallback(
      () => api.stopSimulation(base()),
      () => {
        const stats = engine().snapshotStats()
        const duration = stats.uptime_s
        engine().stopSession()
        return {
          stopped: true,
          summary: {
            duration_s: duration,
            total_frames: stats.total_frames,
            avg_frames_per_second:
              duration > 0 ? stats.total_frames / duration : 0,
          },
        }
      },
    )
  },

  startReplay(body: ReplayStartRequest): Promise<Sourced<ReplayStartResponse>> {
    return withFallback(
      () => api.startReplay(base(), body),
      () => engine().startReplay(body.source, body.speed),
    )
  },

  controlReplay(
    body: ReplayControlRequest,
  ): Promise<Sourced<ReplayControlResponse>> {
    return withFallback(
      () => api.controlReplay(base(), body),
      () => engine().controlReplay(body.action),
    )
  },

  diagnosticsRead(
    body: DiagnosticsReadRequest,
  ): Promise<Sourced<DiagnosticsReadResponse>> {
    return withFallback(
      () => api.diagnosticsRead(base(), body),
      () => engine().diagnosticsRead(body),
    )
  },

  diagnosticsClear(ecu: string): Promise<Sourced<DiagnosticsClearResponse>> {
    return withFallback(
      () => api.diagnosticsClear(base(), ecu),
      () => engine().diagnosticsClear(ecu),
    )
  },
}
