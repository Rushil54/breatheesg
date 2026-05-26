import React, { useState, useEffect, useCallback } from 'react';
import { api } from '../api/client';
import StatusBadge from '../components/StatusBadge';
import './Review.css';

const TABS = [
  { key: '',          label: 'All'      },
  { key: 'pending',   label: 'Pending'  },
  { key: 'flagged',   label: 'Flagged'  },
  { key: 'approved',  label: 'Approved' },
  { key: 'locked',    label: 'Locked'   },
];

const SCOPE_LABELS = { 1: 'S1', 2: 'S2', 3: 'S3' };
const SCOPE_CLASSES = { 1: 'badge-scope1', 2: 'badge-scope2', 3: 'badge-scope3' };

function fmt(n) {
  if (n == null) return '—';
  return Number(n).toLocaleString(undefined, { maximumFractionDigits: 2 });
}

function formatDate(d) {
  if (!d) return '—';
  return new Date(d).toLocaleDateString(undefined, {
    year: 'numeric', month: 'short', day: 'numeric',
  });
}

function formatDateTime(d) {
  if (!d) return '—';
  return new Date(d).toLocaleString(undefined, {
    month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit',
  });
}

// ── Flag Modal ────────────────────────────────────────────────────
function FlagModal({ record, onClose, onConfirm }) {
  const [reason, setReason] = useState('');
  const [loading, setLoading] = useState(false);

  const handle = async () => {
    if (!reason.trim()) return;
    setLoading(true);
    try { await onConfirm(record.id, reason); onClose(); }
    catch (e) { console.error(e); }
    finally { setLoading(false); }
  };

  return (
    <div className="modal-overlay" onClick={onClose}>
      <div className="modal" onClick={(e) => e.stopPropagation()}>
        <div className="modal-header">
          <span className="modal-title">Flag Record</span>
          <button className="modal-close" onClick={onClose}>✕</button>
        </div>
        <div className="modal-body">
          <p style={{ color: 'var(--text-secondary)', marginBottom: '1rem', fontSize: '0.8125rem' }}>
            Flagging record <strong style={{ color: 'var(--text-primary)' }}>#{record.id}</strong> — {record.category_display || record.category}
          </p>
          <div className="form-group">
            <label className="form-label">Reason for flagging *</label>
            <textarea
              className="form-input"
              placeholder="Describe the issue with this record…"
              value={reason}
              onChange={(e) => setReason(e.target.value)}
              rows={4}
              autoFocus
            />
          </div>
        </div>
        <div className="modal-footer">
          <button className="btn btn-ghost" onClick={onClose}>Cancel</button>
          <button
            className="btn btn-danger"
            onClick={handle}
            disabled={!reason.trim() || loading}
          >
            {loading ? <><div className="spinner" style={{ width: 14, height: 14, borderWidth: 2 }} /> Flagging…</> : 'Flag Record'}
          </button>
        </div>
      </div>
    </div>
  );
}

// ── Detail Modal ──────────────────────────────────────────────────
function DetailModal({ recordId, onClose, onAction }) {
  const [record, setRecord] = useState(null);
  const [loading, setLoading] = useState(true);
  const [actioning, setActioning] = useState('');

  useEffect(() => {
    api.getRecord(recordId)
      .then(setRecord)
      .catch(console.error)
      .finally(() => setLoading(false));
  }, [recordId]);

  const doAction = async (action, ...args) => {
    setActioning(action);
    try {
      const updated = await onAction(action, record.id, ...args);
      setRecord((prev) => ({ ...prev, ...updated }));
    } catch (e) {
      console.error(e);
    } finally {
      setActioning('');
    }
  };

  return (
    <div className="modal-overlay" onClick={onClose}>
      <div className="modal modal-lg" onClick={(e) => e.stopPropagation()}>
        <div className="modal-header">
          <span className="modal-title">
            Record Detail {record && `— #${record.id}`}
          </span>
          <button className="modal-close" onClick={onClose}>✕</button>
        </div>

        {loading ? (
          <div className="loading-container">
            <div className="spinner spinner-lg" />
            <span>Loading record…</span>
          </div>
        ) : !record ? (
          <div className="modal-body">
            <div className="alert alert-error"><span>!</span><span>Failed to load record.</span></div>
          </div>
        ) : (
          <div className="modal-body">
            {/* Header info */}
            <div className="detail-meta">
              <div className="detail-meta-item">
                <span className="detail-meta-label">Status</span>
                <StatusBadge status={record.status} />
              </div>
              <div className="detail-meta-item">
                <span className="detail-meta-label">Scope</span>
                <span className={`badge ${SCOPE_CLASSES[record.scope] || 'badge-created'}`}>
                  Scope {record.scope}
                </span>
              </div>
              <div className="detail-meta-item">
                <span className="detail-meta-label">Category</span>
                <span className="text-primary">{record.category_display || record.category}</span>
              </div>
              <div className="detail-meta-item">
                <span className="detail-meta-label">Date</span>
                <span>{formatDate(record.activity_date)}</span>
              </div>
              <div className="detail-meta-item">
                <span className="detail-meta-label">Source</span>
                <span>{record.source_type}</span>
              </div>
              {record.is_edited && (
                <div className="detail-meta-item">
                  <span className="detail-meta-label">Edited by</span>
                  <span className="badge badge-edited">{record.edited_by}</span>
                </div>
              )}
            </div>

            <div className="divider" />

            {/* Emissions Calculation */}
            <div className="detail-section">
              <div className="detail-section-title">Emissions Calculation</div>
              <div className="detail-calc-grid">
                <div className="detail-calc-item">
                  <span className="detail-calc-label">Activity</span>
                  <span className="detail-calc-value">
                    {fmt(record.activity_value)} {record.activity_unit}
                  </span>
                </div>
                <div className="detail-calc-item">
                  <span className="detail-calc-label">Emission Factor</span>
                  <span className="detail-calc-value">
                    {record.emission_factor != null ? `${record.emission_factor} ${record.emission_factor_unit || ''}` : '—'}
                  </span>
                </div>
                <div className="detail-calc-item">
                  <span className="detail-calc-label">Source</span>
                  <span className="detail-calc-value">{record.emission_factor_source || '—'}</span>
                </div>
                <div className="detail-calc-item">
                  <span className="detail-calc-label">CO₂e (location)</span>
                  <span className="detail-calc-value" style={{ color: 'var(--accent)' }}>
                    {fmt(record.emissions_location_kg_co2e)} kg
                  </span>
                </div>
                <div className="detail-calc-item">
                  <span className="detail-calc-label">CO₂e (market)</span>
                  <span className="detail-calc-value">
                    {fmt(record.emissions_market_kg_co2e)} kg
                  </span>
                </div>
                <div className="detail-calc-item">
                  <span className="detail-calc-label">Total CO₂e</span>
                  <span className="detail-calc-value" style={{ color: 'var(--accent)', fontWeight: 700, fontSize: '1.125rem' }}>
                    {fmt(record.emissions_kg_co2e)} kg
                  </span>
                </div>
              </div>
            </div>

            {/* Flag Reason */}
            {record.flag_reason && (
              <>
                <div className="divider" />
                <div className="detail-section">
                  <div className="detail-section-title">Flag Reason</div>
                  <div className="alert alert-error">
                    <span>!</span>
                    <span>{record.flag_reason}</span>
                  </div>
                </div>
              </>
            )}

            {/* Raw Data */}
            {record.raw_data && (
              <>
                <div className="divider" />
                <div className="detail-section">
                  <div className="detail-section-title">Raw CSV Data</div>
                  <div className="code-block">
                    {typeof record.raw_data === 'object'
                      ? JSON.stringify(record.raw_data, null, 2)
                      : record.raw_data}
                  </div>
                </div>
              </>
            )}

            {/* Audit Events */}
            {record.audit_events?.length > 0 && (
              <>
                <div className="divider" />
                <div className="detail-section">
                  <div className="detail-section-title">Audit History</div>
                  <div className="audit-timeline">
                    {record.audit_events.map((ev) => (
                      <div key={ev.id} className="audit-event">
                        <div className="audit-event-dot" />
                        <div className="audit-event-content">
                          <div className="audit-event-header">
                            <StatusBadge status={ev.action} />
                            <span className="audit-event-actor">{ev.actor}</span>
                            <span className="audit-event-time text-muted">
                              {formatDateTime(ev.timestamp)}
                            </span>
                          </div>
                          {ev.detail && (
                            <div className="audit-event-detail">
                              {typeof ev.detail === 'object' ? JSON.stringify(ev.detail, null, 2) : ev.detail}
                            </div>
                          )}
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              </>
            )}
          </div>
        )}

        {/* Actions */}
        {record && record.status !== 'locked' && (
          <div className="modal-footer">
            {record.status !== 'approved' && (
              <button
                className="btn btn-primary btn-sm"
                disabled={!!actioning}
                onClick={() => doAction('approve')}
              >
                {actioning === 'approve'
                  ? <><div className="spinner" style={{ width: 12, height: 12, borderWidth: 2 }} /> Approving…</>
                  : 'Approve'}
              </button>
            )}
            {record.status !== 'flagged' && (
              <button
                className="btn btn-danger btn-sm"
                disabled={!!actioning}
                onClick={() => doAction('flag', 'Flagged from detail view')}
              >
                Flag
              </button>
            )}
            <button
              className="btn btn-indigo btn-sm"
              disabled={!!actioning}
              onClick={() => doAction('lock')}
            >
              Lock
            </button>
          </div>
        )}
      </div>
    </div>
  );
}

// ── Main Review Page ──────────────────────────────────────────────
export default function Review() {
  const [tab, setTab] = useState('');
  const [records, setRecords] = useState([]);
  const [count, setCount] = useState(0);
  const [loading, setLoading] = useState(true);
  const [page, setPage] = useState(1);
  const PAGE_SIZE = 20;

  const [scopeFilter, setScopeFilter] = useState('');
  const [sourceFilter, setSourceFilter] = useState('');

  const [selected, setSelected] = useState(new Set());
  const [bulkLoading, setBulkLoading] = useState(false);

  const [flagModal, setFlagModal] = useState(null);   // record object
  const [detailId, setDetailId] = useState(null);

  const [tabCounts, setTabCounts] = useState({});

  const load = useCallback(async () => {
    setLoading(true);
    setSelected(new Set());
    try {
      const params = { page, page_size: PAGE_SIZE };
      if (tab) params.status = tab;
      if (scopeFilter) params.scope = scopeFilter;
      if (sourceFilter) params.source_type = sourceFilter;

      const data = await api.getRecords(params);
      setRecords(Array.isArray(data) ? data : (data.results || []));
      setCount(data.count || (Array.isArray(data) ? data.length : 0));
    } catch (e) {
      console.error(e);
      setRecords([]);
    } finally {
      setLoading(false);
    }
  }, [tab, page, scopeFilter, sourceFilter]);

  const loadCounts = useCallback(async () => {
    try {
      const [all, pending, flagged, approved, locked] = await Promise.all([
        api.getRecords({ page_size: 1 }),
        api.getRecords({ status: 'pending', page_size: 1 }),
        api.getRecords({ status: 'flagged', page_size: 1 }),
        api.getRecords({ status: 'approved', page_size: 1 }),
        api.getRecords({ status: 'locked', page_size: 1 }),
      ]);
      setTabCounts({
        '': all.count || 0,
        pending: pending.count || 0,
        flagged: flagged.count || 0,
        approved: approved.count || 0,
        locked: locked.count || 0,
      });
    } catch (e) { console.error(e); }
  }, []);

  useEffect(() => {
    loadCounts();
  }, [loadCounts]);

  useEffect(() => {
    setPage(1);
  }, [tab, scopeFilter, sourceFilter]);

  useEffect(() => { load(); }, [load]);

  const handleAction = async (action, id, ...args) => {
    let result;
    if (action === 'approve') result = await api.approveRecord(id);
    else if (action === 'flag') result = await api.flagRecord(id, args[0]);
    else if (action === 'lock') result = await api.lockRecord(id);
    // Update in-list record
    setRecords((prev) =>
      prev.map((r) => r.id === id ? { ...r, ...result } : r)
    );
    // Refresh tab counts
    loadCounts();
    return result;
  };

  const handleBulkApprove = async () => {
    if (!selected.size) return;
    setBulkLoading(true);
    try {
      await api.bulkApprove([...selected]);
      await load();
      loadCounts();
    } catch (e) { console.error(e); }
    finally { setBulkLoading(false); }
  };

  const toggleSelect = (id) => {
    setSelected((prev) => {
      const next = new Set(prev);
      next.has(id) ? next.delete(id) : next.add(id);
      return next;
    });
  };

  const toggleAll = () => {
    if (selected.size === records.length) {
      setSelected(new Set());
    } else {
      setSelected(new Set(records.map((r) => r.id)));
    }
  };

  const totalPages = Math.ceil(count / PAGE_SIZE);

  return (
    <div className="page-enter">
      {/* Header */}
      <div className="page-header">
        <div>
          <h1 className="page-title">Review Queue</h1>
          <p className="page-subtitle">{count} record{count !== 1 ? 's' : ''} total</p>
        </div>
        <div style={{ display: 'flex', gap: '0.75rem', alignItems: 'center' }}>
          {selected.size > 0 && (
            <button
              className="btn btn-primary btn-sm"
              onClick={handleBulkApprove}
              disabled={bulkLoading}
            >
              {bulkLoading
                ? <><div className="spinner" style={{ width: 12, height: 12, borderWidth: 2 }} /> Approving…</>
                : `Approve ${selected.size} selected`}
            </button>
          )}
          <button className="btn btn-ghost btn-sm" onClick={load} disabled={loading}>
            ↻ Refresh
          </button>
        </div>
      </div>

      {/* Tabs */}
      <div className="tab-bar">
        {TABS.map((t) => (
          <button
            key={t.key}
            className={`tab-btn${tab === t.key ? ' active' : ''}`}
            onClick={() => setTab(t.key)}
          >
            {t.label}
            {tabCounts[t.key] != null && (
              <span className="tab-count">{tabCounts[t.key]}</span>
            )}
          </button>
        ))}
      </div>

      {/* Filters */}
      <div className="review-filters">
        <select
          className="form-input"
          style={{ width: 140 }}
          value={scopeFilter}
          onChange={(e) => setScopeFilter(e.target.value)}
        >
          <option value="">All Scopes</option>
          <option value="1">Scope 1</option>
          <option value="2">Scope 2</option>
          <option value="3">Scope 3</option>
        </select>
        <select
          className="form-input"
          style={{ width: 160 }}
          value={sourceFilter}
          onChange={(e) => setSourceFilter(e.target.value)}
        >
          <option value="">All Sources</option>
          <option value="sap">SAP Export</option>
          <option value="utility">Utility Bills</option>
          <option value="travel">Corporate Travel</option>
        </select>
        {(scopeFilter || sourceFilter) && (
          <button
            className="btn btn-ghost btn-sm"
            onClick={() => { setScopeFilter(''); setSourceFilter(''); }}
          >
            ✕ Clear filters
          </button>
        )}
      </div>

      {/* Table */}
      <div className="table-wrapper">
        <table className="data-table">
          <thead>
            <tr>
              <th style={{ width: 36 }}>
                <input
                  type="checkbox"
                  checked={selected.size === records.length && records.length > 0}
                  onChange={toggleAll}
                />
              </th>
              <th>Scope</th>
              <th>Category</th>
              <th>Date</th>
              <th>Activity</th>
              <th style={{ textAlign: 'right' }}>Emissions (kg CO₂e)</th>
              <th>Source File</th>
              <th>Status</th>
              <th>Actions</th>
            </tr>
          </thead>
          <tbody>
            {loading ? (
              Array.from({ length: 8 }).map((_, i) => (
                <tr key={i}>
                  {Array.from({ length: 9 }).map((_, j) => (
                    <td key={j}>
                      <div className="skeleton" style={{ height: 14, width: j === 8 ? '100%' : '75%', borderRadius: 4 }} />
                    </td>
                  ))}
                </tr>
              ))
            ) : records.length === 0 ? (
              <tr>
                <td colSpan={9}>
                  <div className="empty-state">
                    <div className="empty-state-icon"></div>
                    <div className="empty-state-title">No records found</div>
                    <div className="empty-state-text">
                      {tab
                        ? `No ${tab} records match the current filters.`
                        : 'Upload some data to get started.'}
                    </div>
                  </div>
                </td>
              </tr>
            ) : (
              records.map((rec) => (
                <tr
                  key={rec.id}
                  className={selected.has(rec.id) ? 'selected' : ''}
                >
                  <td onClick={(e) => e.stopPropagation()}>
                    <input
                      type="checkbox"
                      checked={selected.has(rec.id)}
                      onChange={() => toggleSelect(rec.id)}
                    />
                  </td>
                  <td>
                    <span className={`badge ${SCOPE_CLASSES[rec.scope] || 'badge-created'}`}>
                      {SCOPE_LABELS[rec.scope] || `S${rec.scope}`}
                    </span>
                  </td>
                  <td>
                    <div style={{ fontWeight: 500, color: 'var(--text-primary)' }}>
                      {rec.category_display || rec.category}
                    </div>
                  </td>
                  <td className="text-muted">{formatDate(rec.activity_date)}</td>
                  <td>
                    <span style={{ fontWeight: 500 }}>{fmt(rec.activity_value)}</span>
                    <span className="text-muted"> {rec.activity_unit}</span>
                  </td>
                  <td style={{ textAlign: 'right', fontWeight: 700, fontFamily: 'monospace', fontSize: '0.8rem' }}>
                    {fmt(rec.emissions_kg_co2e)}
                  </td>
                  <td>
                    <span className="truncate text-muted" style={{ maxWidth: 140, display: 'block', fontSize: '0.75rem' }}>
                      {rec.source_file || '—'}
                    </span>
                  </td>
                  <td><StatusBadge status={rec.status} /></td>
                  <td>
                    <div className="review-actions">
                      {rec.status !== 'approved' && rec.status !== 'locked' && (
                        <button
                          className="btn btn-primary btn-sm"
                          title="Approve"
                          onClick={(e) => { e.stopPropagation(); handleAction('approve', rec.id); }}
                        >
                          OK
                        </button>
                      )}
                      {rec.status !== 'locked' && (
                        <button
                          className="btn btn-danger btn-sm"
                          title="Flag"
                          onClick={(e) => { e.stopPropagation(); setFlagModal(rec); }}
                        >
                          Flag
                        </button>
                      )}
                      <button
                        className="btn btn-ghost btn-sm"
                        title="View details"
                        onClick={(e) => { e.stopPropagation(); setDetailId(rec.id); }}
                      >
                        →
                      </button>
                    </div>
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      {/* Pagination */}
      {count > PAGE_SIZE && (
        <div className="pagination">
          <span className="pagination-info">
            Showing {((page - 1) * PAGE_SIZE) + 1}–{Math.min(page * PAGE_SIZE, count)} of {count}
          </span>
          <button
            className="btn btn-ghost btn-sm"
            disabled={page === 1 || loading}
            onClick={() => setPage((p) => p - 1)}
          >
            ← Previous
          </button>
          <span style={{ fontSize: '0.8rem', color: 'var(--text-muted)', padding: '0 0.5rem' }}>
            {page} / {totalPages}
          </span>
          <button
            className="btn btn-ghost btn-sm"
            disabled={page >= totalPages || loading}
            onClick={() => setPage((p) => p + 1)}
          >
            Next →
          </button>
        </div>
      )}

      {/* Modals */}
      {flagModal && (
        <FlagModal
          record={flagModal}
          onClose={() => setFlagModal(null)}
          onConfirm={(id, reason) => handleAction('flag', id, reason)}
        />
      )}
      {detailId && (
        <DetailModal
          recordId={detailId}
          onClose={() => setDetailId(null)}
          onAction={handleAction}
        />
      )}
    </div>
  );
}
