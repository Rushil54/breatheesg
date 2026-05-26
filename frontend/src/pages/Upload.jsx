import React, { useState, useEffect, useCallback, useRef } from 'react';
import { api } from '../api/client';
import StatusBadge from '../components/StatusBadge';
import './Upload.css';

const SOURCE_TYPES = [
  {
    key: 'sap',
    icon: '•',
    label: 'SAP Export',
    desc: 'Fuel & Procurement data',
    scope: 'Scope 1',
    scopeClass: 'badge-scope1',
    accept: '.csv,.txt',
  },
  {
    key: 'utility',
    icon: '•',
    label: 'Utility Bills',
    desc: 'Electricity consumption',
    scope: 'Scope 2',
    scopeClass: 'badge-scope2',
    accept: '.csv,.txt',
  },
  {
    key: 'travel',
    icon: '•',
    label: 'Corporate Travel',
    desc: 'Business travel & flights',
    scope: 'Scope 3',
    scopeClass: 'badge-scope3',
    accept: '.csv,.txt',
  },
];

function formatBytes(bytes) {
  if (!bytes) return '0 B';
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1048576) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / 1048576).toFixed(1)} MB`;
}

function formatDate(dateStr) {
  if (!dateStr) return '—';
  return new Date(dateStr).toLocaleString(undefined, {
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  });
}

export default function Upload() {
  const [selectedType, setSelectedType] = useState(null);
  const [file, setFile] = useState(null);
  const [dragOver, setDragOver] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [uploadResult, setUploadResult] = useState(null); // {success: bool, message, data}
  const [uploads, setUploads] = useState([]);
  const [loadingUploads, setLoadingUploads] = useState(true);
  const fileInputRef = useRef(null);

  const loadUploads = useCallback(async () => {
    setLoadingUploads(true);
    try {
      const data = await api.getUploads();
      const uploadsList = Array.isArray(data) ? data : (data.results || []);
      setUploads(uploadsList.slice(0, 10));
    } catch (e) {
      console.error(e);
    } finally {
      setLoadingUploads(false);
    }
  }, []);

  useEffect(() => { loadUploads(); }, [loadUploads]);

  const handleDragOver = (e) => {
    e.preventDefault();
    setDragOver(true);
  };

  const handleDragLeave = () => setDragOver(false);

  const handleDrop = (e) => {
    e.preventDefault();
    setDragOver(false);
    const dropped = e.dataTransfer.files[0];
    if (dropped) {
      setFile(dropped);
      setUploadResult(null);
    }
  };

  const handleFileChange = (e) => {
    const f = e.target.files[0];
    if (f) {
      setFile(f);
      setUploadResult(null);
    }
  };

  const handleUpload = async () => {
    if (!file || !selectedType) return;
    setUploading(true);
    setUploadResult(null);
    try {
      const result = await api.uploadFile(file, selectedType.key);
      setUploadResult({ success: true, message: `Upload successful! ${result.row_count || 0} rows processed.`, data: result });
      setFile(null);
      loadUploads();
    } catch (e) {
      const msg = e?.data?.detail || e?.data?.error || 'Upload failed. Please check the file format.';
      setUploadResult({ success: false, message: msg });
    } finally {
      setUploading(false);
    }
  };

  const handleRemoveFile = () => {
    setFile(null);
    setUploadResult(null);
    if (fileInputRef.current) fileInputRef.current.value = '';
  };

  return (
    <div className="page-enter">
      <div className="page-header">
        <div>
          <h1 className="page-title">Upload Emissions Data</h1>
          <p className="page-subtitle">Import CSV files from your data sources</p>
        </div>
      </div>

      {/* Source Type Selector */}
      <div className="upload-section-label">1. Select data source type</div>
      <div className="source-type-grid">
        {SOURCE_TYPES.map((st) => (
          <button
            key={st.key}
            className={`source-type-card${selectedType?.key === st.key ? ' source-type-card--active' : ''}`}
            onClick={() => {
              setSelectedType(st);
              setFile(null);
              setUploadResult(null);
            }}
          >
            <div className="source-type-icon">{st.icon}</div>
            <div className="source-type-body">
              <div className="source-type-label">{st.label}</div>
              <div className="source-type-desc">{st.desc}</div>
            </div>
            <span className={`badge ${st.scopeClass}`}>{st.scope}</span>
            {selectedType?.key === st.key && (
              <span className="source-type-check">✓</span>
            )}
          </button>
        ))}
      </div>

      {/* Drop Zone */}
      {selectedType && (
        <>
          <div className="upload-section-label" style={{ marginTop: '1.5rem' }}>
            2. Upload file
          </div>
          <div
            className={`drop-zone${dragOver ? ' drop-zone--active' : ''}${file ? ' drop-zone--has-file' : ''}`}
            onDragOver={handleDragOver}
            onDragLeave={handleDragLeave}
            onDrop={handleDrop}
            onClick={() => !file && fileInputRef.current?.click()}
          >
            <input
              ref={fileInputRef}
              type="file"
              accept=".csv,.txt"
              style={{ display: 'none' }}
              onChange={handleFileChange}
            />

            {file ? (
              <div className="drop-zone-file">
                <span className="drop-zone-file-icon"></span>
                <div className="drop-zone-file-info">
                  <div className="drop-zone-file-name">{file.name}</div>
                  <div className="drop-zone-file-size">{formatBytes(file.size)}</div>
                </div>
                <button
                  className="btn btn-ghost btn-sm"
                  onClick={(e) => { e.stopPropagation(); handleRemoveFile(); }}
                >
                  Remove
                </button>
              </div>
            ) : (
              <div className="drop-zone-prompt">
                <div className="drop-zone-icon">
                  {dragOver ? '↓' : '+'}
                </div>
                <div className="drop-zone-title">
                  {dragOver ? 'Drop file here' : 'Drag & drop your file here'}
                </div>
                <div className="drop-zone-sub">
                  or <span className="text-accent">click to browse</span>
                </div>
                <div className="drop-zone-hint">
                  Accepts .csv and .txt (comma or semicolon delimited)
                </div>
              </div>
            )}
          </div>

          {/* Upload Result */}
          {uploadResult && (
            <div
              className={`alert ${uploadResult.success ? 'alert-success' : 'alert-error'}`}
              style={{ marginTop: '0.875rem' }}
            >
              <span>{uploadResult.success ? '✓' : '⚠'}</span>
              <span>{uploadResult.message}</span>
              {uploadResult.success && uploadResult.data && (
                <div style={{ marginLeft: 'auto', fontSize: '0.75rem', color: 'inherit' }}>
                  {uploadResult.data.success_count} ✓ &nbsp; {uploadResult.data.error_count} ✗
                </div>
              )}
            </div>
          )}

          {/* Upload Button */}
          <div style={{ display: 'flex', gap: '0.75rem', marginTop: '1rem', alignItems: 'center' }}>
            <button
              className="btn btn-primary"
              onClick={handleUpload}
              disabled={!file || uploading}
            >
              {uploading ? (
                <>
                  <div className="spinner" style={{ width: 14, height: 14, borderWidth: 2 }} />
                  Uploading…
                </>
              ) : (
                'Upload File'
              )}
            </button>
            {file && !uploading && (
              <span className="text-muted" style={{ fontSize: '0.8rem' }}>
                Ready to upload: <strong style={{ color: 'var(--text-primary)' }}>{file.name}</strong>
              </span>
            )}
          </div>

          {/* Sample Downloads */}
          <div className="sample-downloads">
            <span className="upload-section-label" style={{ marginBottom: 0 }}>Sample files:</span>
            <a href="/static/frontend/samples/sample_sap.csv" download className="sample-link">
              SAP Export
            </a>
            <a href="/static/frontend/samples/sample_utility.csv" download className="sample-link">
              Utility Bills
            </a>
            <a href="/static/frontend/samples/sample_travel.csv" download className="sample-link">
              Corporate Travel
            </a>
          </div>
        </>
      )}

      {/* Recent Uploads Table */}
      <div style={{ marginTop: '2rem' }}>
        <div className="card-header" style={{ marginBottom: '0.875rem', padding: 0 }}>
          <span className="card-title">Recent Uploads</span>
          <button className="btn btn-ghost btn-sm" onClick={loadUploads} disabled={loadingUploads}>
            ↻ Refresh
          </button>
        </div>

        <div className="table-wrapper">
          <table className="data-table">
            <thead>
              <tr>
                <th>File Name</th>
                <th>Source Type</th>
                <th>Uploaded At</th>
                <th>Status</th>
                <th style={{ textAlign: 'right' }}>Total</th>
                <th style={{ textAlign: 'right' }}>Success</th>
                <th style={{ textAlign: 'right' }}>Errors</th>
                <th style={{ textAlign: 'right' }}>Flagged</th>
              </tr>
            </thead>
            <tbody>
              {loadingUploads ? (
                Array.from({ length: 4 }).map((_, i) => (
                  <tr key={i}>
                    {Array.from({ length: 8 }).map((_, j) => (
                      <td key={j}>
                        <div className="skeleton skeleton-row" style={{ height: 14, width: '70%' }} />
                      </td>
                    ))}
                  </tr>
                ))
              ) : uploads.length === 0 ? (
                <tr>
                  <td colSpan={8}>
                    <div className="empty-state">
                      <div className="empty-state-icon"></div>
                      <div className="empty-state-title">No uploads yet</div>
                      <div className="empty-state-text">
                        Select a source type above and upload your first file.
                      </div>
                    </div>
                  </td>
                </tr>
              ) : (
                uploads.map((u) => (
                  <tr key={u.id}>
                    <td>
                      <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                        <span style={{ fontSize: '0.875rem' }}></span>
                        <span className="truncate" style={{ maxWidth: 200, fontWeight: 500 }}>
                          {u.file_name}
                        </span>
                      </div>
                    </td>
                    <td>
                      <span className="text-secondary">{u.source_type_display || u.source_type}</span>
                    </td>
                    <td className="text-muted">{formatDate(u.uploaded_at)}</td>
                    <td><StatusBadge status={u.status} /></td>
                    <td style={{ textAlign: 'right', fontWeight: 600 }}>{u.row_count ?? '—'}</td>
                    <td style={{ textAlign: 'right', color: 'var(--status-approved)' }}>
                      {u.success_count ?? '—'}
                    </td>
                    <td style={{ textAlign: 'right', color: u.error_count ? 'var(--status-flagged)' : 'var(--text-muted)' }}>
                      {u.error_count ?? '—'}
                    </td>
                    <td style={{ textAlign: 'right', color: u.flag_count ? 'var(--status-pending)' : 'var(--text-muted)' }}>
                      {u.flag_count ?? '—'}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
