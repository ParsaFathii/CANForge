// CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
// Copyright © 2026 Parsa Fathi
// SPDX-License-Identifier: Apache-2.0

import { useState } from 'react'
import { Download, FileJson, FileSpreadsheet, FileText } from 'lucide-react'
import PageHeader from '@/components/ui/PageHeader'
import { ErrorBox, LoadingBlock, Spinner } from '@/components/ui/Feedback'
import { dataSource } from '@/api/dataSource'
import { describeApiError } from '@/api/client'
import { useFrames, useSourced } from '@/hooks/useAppData'
import type { ExportFormat } from '@/types/canforge'
import { EXPORT_MIME, downloadTextFile } from '@/utils/download'
import { formatCount, formatDuration, formatTimestamp } from '@/utils/format'

const FORMATS: ReadonlyArray<{
  id: ExportFormat
  label: string
  icon: typeof FileJson
}> = [
  { id: 'json', label: 'JSON', icon: FileJson },
  { id: 'csv', label: 'CSV', icon: FileSpreadsheet },
  { id: 'txt', label: 'TXT', icon: FileText },
]

/** Logs: session list, buffer size, exports (blob download), live preview. */
export function LogsPage(): React.JSX.Element {
  const logs = useSourced(() => dataSource.getLogs(), [])
  const frames = useFrames()
  const [exporting, setExporting] = useState<ExportFormat | null>(null)
  const [notice, setNotice] = useState<string | null>(null)
  const [errors, setErrors] = useState<string[]>([])

  const download = async (format: ExportFormat): Promise<void> => {
    setExporting(format)
    setErrors([])
    setNotice(null)
    try {
      const response = await dataSource.exportLogs(format, 'current')
      downloadTextFile(
        response.data.filename,
        response.data.content,
        EXPORT_MIME[format] ?? 'text/plain',
      )
      setNotice(
        response.demo
          ? `Downloaded ${response.data.filename} (demo-generated content)`
          : `Downloaded ${response.data.filename}`,
      )
    } catch (err) {
      setErrors(describeApiError(err))
    } finally {
      setExporting(null)
    }
  }

  const preview = frames.slice(0, 15)

  return (
    <div className="space-y-5">
      <PageHeader
        title="Logs"
        description="Session logbook on the backend — export as JSON, CSV or text."
        demo={logs.demo}
      />

      {logs.error !== null && <ErrorBox message={logs.error} onRetry={logs.reload} />}
      {logs.loading && <LoadingBlock label="Loading logs…" />}

      {logs.data !== null && (
        <div className="grid grid-cols-1 gap-4 xl:grid-cols-3">
          <section className="card card-pad xl:col-span-1">
            <p className="label">Current buffer</p>
            <p className="mono text-3xl font-semibold tabular-nums">
              {formatCount(logs.data.current_buffer_frames)}
            </p>
            <p className="mt-1 text-xs text-muted">
              frames held in the backend log buffer
            </p>
            <div className="mt-4 border-t border-line pt-4">
              <p className="label">Export current session</p>
              <div className="flex flex-wrap gap-2">
                {FORMATS.map((format) => {
                  const Icon = format.icon
                  return (
                    <button
                      key={format.id}
                      type="button"
                      className="btn btn-primary"
                      onClick={() => {
                        void download(format.id)
                      }}
                      disabled={exporting !== null}
                    >
                      {exporting === format.id ? (
                        <Spinner />
                      ) : (
                        <Icon className="size-4" aria-hidden />
                      )}
                      {format.label}
                    </button>
                  )
                })}
              </div>
              <p className="mt-2 flex items-center gap-1.5 text-xs text-muted">
                <Download className="size-3" aria-hidden />
                Downloads via browser blob{' '}
                {logs.demo && <span className="badge badge-demo ml-1">demo content</span>}
              </p>
              {notice !== null && (
                <p className="mt-2 rounded-md border border-ok/40 bg-ok/10 px-2.5 py-1.5 text-xs text-ok">
                  {notice}
                </p>
              )}
              {errors.length > 0 && (
                <div className="mt-2 rounded-md border border-danger/40 bg-danger/10 px-2.5 py-1.5 text-xs text-danger">
                  {errors.map((line) => (
                    <p key={line}>✗ {line}</p>
                  ))}
                </div>
              )}
            </div>
          </section>

          <section className="card xl:col-span-2">
            <div className="border-b border-line px-4 py-3">
              <h2 className="text-sm font-semibold">Sessions</h2>
            </div>
            <div className="overflow-x-auto">
              <table className="data-table">
                <thead>
                  <tr>
                    <th scope="col">Session</th>
                    <th scope="col">Started at</th>
                    <th scope="col">Duration</th>
                    <th scope="col">Frames</th>
                  </tr>
                </thead>
                <tbody>
                  {logs.data.sessions
                    .slice()
                    .reverse()
                    .map((session) => (
                      <tr key={session.session_id}>
                        <td className="mono font-semibold text-accent">
                          {session.session_id}
                        </td>
                        <td className="mono text-muted">
                          {formatTimestamp(session.started_at)}
                        </td>
                        <td className="mono tabular-nums">
                          {formatDuration(session.duration_s)}
                        </td>
                        <td className="mono tabular-nums">
                          {formatCount(session.total_frames)}
                        </td>
                      </tr>
                    ))}
                  {logs.data.sessions.length === 0 && (
                    <tr>
                      <td colSpan={4} className="py-6 text-center text-muted">
                        No sessions recorded yet.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </section>
        </div>
      )}

      <section className="card">
        <div className="flex items-center justify-between gap-2 border-b border-line px-4 py-3">
          <h2 className="text-sm font-semibold">Recent activity preview</h2>
          <span className="text-xs text-muted">
            derived from the live frame stream (latest {preview.length})
          </span>
        </div>
        <div className="mono max-h-72 overflow-auto bg-panel2/40 p-4 text-xs leading-5">
          {preview.length === 0 ? (
            <p className="py-6 text-center text-muted">
              No traffic yet — start the simulation.
            </p>
          ) : (
            preview.map((frame, index) => (
              <p key={`${frame.timestamp}-${index}`}>
                <span className="text-muted">
                  [{formatTimestamp(frame.timestamp)}]
                </span>{' '}
                <span className="font-semibold text-accent">{frame.can_id_hex}</span>{' '}
                <span className="text-muted">{frame.direction.toUpperCase()}</span>{' '}
                DL{frame.dlc} {frame.data_hex}
              </p>
            ))
          )}
        </div>
      </section>
    </div>
  )
}

export default LogsPage
