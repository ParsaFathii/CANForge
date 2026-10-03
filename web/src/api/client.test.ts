// CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
// Copyright © 2026 Parsa Fathi
// SPDX-License-Identifier: Apache-2.0

import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import {
  ApiError,
  decodeSignal,
  exportLogs,
  getFrames,
  getStatistics,
  injectFrame,
} from '@/api/client'
import type { Frame, Statistics } from '@/types/canforge'

const fetchMock = vi.fn()

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  })
}

beforeEach(() => {
  fetchMock.mockReset()
  vi.stubGlobal('fetch', fetchMock)
})

afterEach(() => {
  vi.unstubAllGlobals()
})

const sampleFrame: Frame = {
  can_id: 256,
  can_id_hex: '0x100',
  extended: false,
  dlc: 8,
  data: [16, 39, 0, 0, 0, 0, 0, 0],
  data_hex: '10 27 00 00 00 00 00 00',
  timestamp: 1767225600.123,
  channel: 0,
  direction: 'tx',
  flags: { rtr: false, error: false },
}

describe('api client', () => {
  it('getFrames builds the query string and maps the response', async () => {
    fetchMock.mockResolvedValueOnce(
      jsonResponse({ frames: [sampleFrame], total: 421, returned: 1 }),
    )
    const result = await getFrames('', {
      limit: 50,
      can_id: 0x100,
      direction: 'tx',
    })
    expect(fetchMock).toHaveBeenCalledTimes(1)
    expect(fetchMock).toHaveBeenCalledWith(
      '/api/v1/frames?limit=50&can_id=256&direction=tx',
      undefined,
    )
    expect(result).toEqual({
      frames: [sampleFrame],
      total: 421,
      returned: 1,
    })
  })

  it('getStatistics maps history and per-id counts', async () => {
    const statistics: Statistics = {
      total_frames: 1234,
      frames_per_second: 98.7,
      bytes_per_second: 987,
      bus_utilization_pct: 0.16,
      error_frames: 0,
      active_ecu_count: 4,
      uptime_s: 12.5,
      per_id_counts: { '0x100': 310 },
      history: [{ t: 1, fps: 99.1, bytes_per_second: 991 }],
    }
    fetchMock.mockResolvedValueOnce(jsonResponse(statistics))
    const result = await getStatistics('')
    expect(fetchMock).toHaveBeenCalledTimes(1)
    expect(fetchMock).toHaveBeenCalledWith('/api/v1/statistics', undefined)
    expect(result.per_id_counts['0x100']).toBe(310)
    expect(result.history[0]).toEqual({ t: 1, fps: 99.1, bytes_per_second: 991 })
    expect(result.bus_utilization_pct).toBeCloseTo(0.16)
  })

  it('injectFrame posts the exact JSON body and maps 202 responses', async () => {
    fetchMock.mockResolvedValueOnce(
      jsonResponse({ accepted: true, frame: sampleFrame }, 202),
    )
    const result = await injectFrame('', {
      bus: 'sim_bus_1',
      can_id: 256,
      dlc: 3,
      data: [1, 2, 3],
      extended: false,
      direction: 'tx',
    })
    const [path, init] = fetchMock.mock.calls[0] as unknown as [string, RequestInit]
    expect(path).toBe('/api/v1/frames')
    expect(init.method).toBe('POST')
    expect(init.headers).toMatchObject({ 'Content-Type': 'application/json' })
    expect(JSON.parse(String(init.body))).toEqual({
      bus: 'sim_bus_1',
      can_id: 256,
      dlc: 3,
      data: [1, 2, 3],
      extended: false,
      direction: 'tx',
    })
    expect(result.accepted).toBe(true)
    expect(result.frame.can_id_hex).toBe('0x100')
  })

  it('injectFrame surfaces 422 validation errors as ApiError', async () => {
    fetchMock.mockResolvedValueOnce(
      jsonResponse(
        {
          detail: [
            { loc: ['body', 'data'], msg: 'data length (3) must equal dlc (8)', type: 'value_error' },
          ],
        },
        422,
      ),
    )
    const err = await injectFrame('', {
      bus: 'sim_bus_1',
      can_id: 256,
      dlc: 8,
      data: [1, 2, 3],
      extended: false,
      direction: 'tx',
    }).catch((error: unknown) => error)
    expect(err).toBeInstanceOf(ApiError)
    const apiError = err as ApiError
    expect(apiError.status).toBe(422)
    expect(
      (apiError.detail as Array<{ msg: string }>)[0].msg,
    ).toContain('must equal dlc')
  })

  it('decodeSignal maps the response and 400 errors', async () => {
    fetchMock.mockResolvedValueOnce(
      jsonResponse({
        message: 'EngineStatus',
        signals: [
          {
            name: 'EngineRPM',
            raw_value: 4000,
            physical_value: 1000,
            unit: 'rpm',
            in_range: true,
          },
        ],
      }),
    )
    const ok = await decodeSignal('', { can_id: 256, data: sampleFrame.data })
    expect(fetchMock).toHaveBeenCalledTimes(1)
    expect(fetchMock).toHaveBeenCalledWith('/api/v1/signals/decode', expect.anything())
    expect(ok.message).toBe('EngineStatus')
    expect(ok.signals[0].physical_value).toBe(1000)
    expect(ok.signals[0].in_range).toBe(true)

    fetchMock.mockResolvedValueOnce(jsonResponse({ detail: 'Unknown CAN ID: 0x7FF' }, 400))
    const err = await decodeSignal('', { can_id: 0x7ff, data: [0] }).catch(
      (error: unknown) => error,
    )
    expect(err).toBeInstanceOf(ApiError)
    expect((err as ApiError).status).toBe(400)
    expect((err as ApiError).detail).toBe('Unknown CAN ID: 0x7FF')
  })

  it('exportLogs builds the format/session query', async () => {
    fetchMock.mockResolvedValueOnce(
      jsonResponse({
        format: 'csv',
        filename: 'canforge_session_abc.csv',
        content: 'timestamp,can_id',
      }),
    )
    const result = await exportLogs('', 'csv', 'current')
    expect(fetchMock).toHaveBeenCalledTimes(1)
    expect(fetchMock).toHaveBeenCalledWith(
      '/api/v1/logs/export?format=csv&session=current',
      undefined,
    )
    expect(result.filename).toBe('canforge_session_abc.csv')
    expect(result.content).toBe('timestamp,can_id')
  })
})
