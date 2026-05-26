import React, { useState, useEffect, useCallback } from 'react';
import { api } from '../api/client';
import StatusBadge from '../components/StatusBadge';
import './IngestionLog.css';

function formatDate(d) {
  if (!d) return '—';
  return new Date(d).toLocaleString(undefined, {
    month: 'short', day: 'numeric', year: 'numeric',
    hour: '2-digit', minute: '2-digit',
  });
}

function ProgressBar({ value, max, color }) {
  const pct = max > 0 ? Math.round((value / max) * 100) : 0;
  return (
    <div className="progress-bar-wrap">
      <div className="progress-bar" style={{ width: `${pct}%`, background: color }} />
    </div>
  );
}

function StatusIcon({ status }) {
  if (status === 'processing') {
    return <div className="spinner" style={{ width: 14, height: 14, borderWidth: 2 }} />;
  }
  if (status === 'completed') return <span style={{ color: 'var(--status-approved)' }}>OK</span>;
  if (status === 'failed') return <span style={{ color: 'var(--status-flagged)' }}>ERR</span>;
  return null;
}

export default function IngestionLog() {
  const [uploads, setUploads] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [expanded, setExpanded] = useState(new Set());

  const load = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const data = await api.getUploads();
      setUploads(Array.isArray(data) ? data : (data.results || []));
    } catch (e) {
      setError('Failed to load ingestion log.');
      console.error(e);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { load(); }, [load]);

  const toggleExpand = (id) => {
    setExpanded((prev) => {
      const next = new Set(prev);
      next.has(id) ? next.delete(id) : next.add(id);
      return next;
    });
  };

  return (
    <div className="page-enter">
      <div className="page-header">
        <div>
          <h1 className="page-title">Ingestion Log</h1>
          <p className="page-subtitle">All file uploads and processing results</p>
        </div>
        <button className="btn btn-ghost btn-sm" onClick={load} disabled={loading}>
          {loading ? <div className="spinner" style={{ width: 14, height: 14, borderWidth: 2 }} /> : '↻'}
          {loading ? 'Loading…' : 'Refresh'}
        </button>
      </div>

      {error && (
        <div className="alert alert-error" style={{ marginBottom: '1rem' }}>
          <span>!</span><span>{error}</span>
          <button className="btn btn-ghost btn-sm" onClick={load} style={{ marginLeft: 'auto' }}>Retry</button>
        </div>
      )}

      {/* Summary Row */}
      {!loading && uploads.length > 0 && (
        <div className="ingestion-summary">
          <div className="ingestion-summary-card">
            <div className="ingestion-summary-value">{uploads.length}</div>
            <div className="ingestion-summary-label">Total Uploads</div>
          </div>
          <div className="ingestion-summary-card">
            <div className="ingestion-summary-value" style={{ color: 'var(--status-approved)' }}>
              {uploads.filter((u) => u.status === 'completed').length}
            </div>
            <div className="ingestion-summary-label">Completed</div>
          </div>
          <div className="ingestion-summary-card">
            <div className="ingestion-summary-value" style={{ color: 'var(--status-flagged)' }}>
              {uploads.filter((u) => u.status === 'failed').length}
            </div>
            <div className="ingestion-summary-label">Failed</div>
          </div>
          <div className="ingestion-summary-card">
            <div className="ingestion-summary-value" style={{ color: 'var(--status-processing)' }}>
              {uploads.filter((u) => u.status === 'processing').length}
            </div>
            <div className="ingestion-summary-label">Processing</div>
          </div>
          <div className="ingestion-summary-card">
            <div className="ingestion-summary-value">
              {uploads.reduce((a, u) => a + (u.row_count || 0), 0).toLocaleString()}
            </div>
            <div className="ingestion-summary-label">Total Rows</div>
          </div>
        </div>
      )}

      <div className="table-wrapper">
        <table className="data-table">
          <thead>
            <tr>
              <th style={{ width: 32 }}></th>
              <th>File Name</th>
              <th>Source Type</th>
              <th>Uploaded At</th>
              <th>Uploaded By</th>
              <th>Status</th>
              <th style={{ textAlign: 'right' }}>Total</th>
              <th style={{ textAlign: 'right' }}>Success</th>
              <th style={{ textAlign: 'right' }}>Errors</th>
              <th style={{ textAlign: 'right' }}>Flagged</th>
            </tr>
          </thead>
          <tbody>
            {loading ? (
              Array.from({ length: 6 }).map((_, i) => (
                <tr key={i}>
                  {Array.from({ length: 10 }).map((_, j) => (
                    <td key={j}>
                      <div className="skeleton" style={{ height: 13, width: '65%', borderRadius: 4 }} />
                    </td>
                  ))}
                </tr>
              ))
            ) : uploads.length === 0 ? (
              <tr>
                <td colSpan={10}>
                  <div className="empty-state">
                    <div className="empty-state-icon"></div>
                    <div className="empty-state-title">No uploads yet</div>
                    <div className="empty-state-text">
                      Upload a CSV file from the Upload Data page to see it here.
                    </div>
                  </div>
                </td>
              </tr>
            ) : (
              uploads.map((u) => {
                const isExpanded = expanded.has(u.id);
                const hasErrors = u.error_count > 0;
                const successRate = u.row_count
                  ? Math.round((u.success_count / u.row_count) * 100)
                  : 0;
                return (
                  <React.Fragment key={u.id}>
                    <tr
                      className={isExpanded ? 'selected' : ''}
                      style={{ cursor: 'pointer' }}
                      onClick={() => toggleExpand(u.id)}
                    >
                      <td>
                        <span
                          className="expand-chevron"
                          style={{ transform: isExpanded ? 'rotate(90deg)' : 'none' }}
                        >
                          ›
                        </span>
                      </td>
                      <td>
                        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                          <StatusIcon status={u.status} />
                          <span style={{ fontWeight: 500 }}>{u.file_name}</span>
                        </div>
                      </td>
                      <td>
                        <span className="text-secondary">{u.source_type_display || u.source_type}</span>
                      </td>
                      <td className="text-muted">{formatDate(u.uploaded_at)}</td>
                      <td className="text-secondary">{u.uploaded_by || '—'}</td>
                      <td><StatusBadge status={u.status} /></td>
                      <td style={{ textAlign: 'right', fontWeight: 600 }}>{u.row_count ?? '—'}</td>
                      <td style={{ textAlign: 'right', color: 'var(--status-approved)' }}>
                        {u.success_count ?? '—'}
                      </td>
                      <td style={{
                        textAlign: 'right',
                        color: hasErrors ? 'var(--status-flagged)' : 'var(--text-muted)',
                        fontWeight: hasErrors ? 700 : 400,
                      }}>
                        {u.error_count ?? '—'}
                      </td>
                      <td style={{
                        textAlign: 'right',
                        color: u.flag_count ? 'var(--status-pending)' : 'var(--text-muted)',
                      }}>
                        {u.flag_count ?? '—'}
                      </td>
                    </tr>

                    {/* Expanded detail row */}
                    {isExpanded && (
                      <tr>
                        <td colSpan={10} style={{ padding: 0, background: 'var(--surface-alt)' }}>
                          <div className="ingestion-detail">
                            <div className="ingestion-detail-section">
                              <div className="ingestion-detail-label">Processing Results</div>
                              <div className="ingestion-progress-row">
                                <span className="text-muted" style={{ fontSize: '0.75rem', width: 60 }}>
                                  Success
                                </span>
                                <ProgressBar
                                  value={u.success_count || 0}
                                  max={u.row_count || 1}
                                  color="var(--status-approved)"
                                />
                                <span style={{ fontSize: '0.75rem', color: 'var(--status-approved)', width: 36, textAlign: 'right' }}>
                                  {successRate}%
                                </span>
                              </div>
                              {hasErrors && (
                                <div className="ingestion-progress-row">
                                  <span className="text-muted" style={{ fontSize: '0.75rem', width: 60 }}>
                                    Errors
                                  </span>
                                  <ProgressBar
                                    value={u.error_count || 0}
                                    max={u.row_count || 1}
                                    color="var(--status-flagged)"
                                  />
                                  <span style={{ fontSize: '0.75rem', color: 'var(--status-flagged)', width: 36, textAlign: 'right' }}>
                                    {100 - successRate}%
                                  </span>
                                </div>
                              )}
                            </div>

                            <div className="ingestion-detail-section">
                              <div className="ingestion-detail-label">File Details</div>
                              <div className="ingestion-kv-grid">
                                <span className="ingestion-kv-key">File ID</span>
                                <span className="ingestion-kv-val">{u.id}</span>
                                <span className="ingestion-kv-key">Source Type</span>
                                <span className="ingestion-kv-val">{u.source_type_display || u.source_type}</span>
                                <span className="ingestion-kv-key">Uploaded At</span>
                                <span className="ingestion-kv-val">{formatDate(u.uploaded_at)}</span>
                                <span className="ingestion-kv-key">Uploaded By</span>
                                <span className="ingestion-kv-val">{u.uploaded_by || '—'}</span>
                              </div>
                            </div>
                          </div>
                        </td>
                      </tr>
                    )}
                  </React.Fragment>
                );
              })
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
