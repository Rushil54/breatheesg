import React from 'react';

const STATUS_CONFIG = {
  pending:    { label: 'Pending',    className: 'badge-pending',    dot: '●' },
  flagged:    { label: 'Flagged',    className: 'badge-flagged',    dot: '●' },
  approved:   { label: 'Approved',   className: 'badge-approved',   dot: '●' },
  locked:     { label: 'Locked',     className: 'badge-locked',     dot: '■' },
  processing: { label: 'Processing', className: 'badge-processing', dot: '◌' },
  completed:  { label: 'Completed',  className: 'badge-completed',  dot: '✓' },
  failed:     { label: 'Failed',     className: 'badge-failed',     dot: '✗' },
  created:    { label: 'Created',    className: 'badge-created',    dot: '●' },
  edited:     { label: 'Edited',     className: 'badge-edited',     dot: '✎' },
};

export default function StatusBadge({ status, showDot = true }) {
  const cfg = STATUS_CONFIG[status?.toLowerCase()] || {
    label: status || 'Unknown',
    className: 'badge-created',
    dot: '●',
  };

  return (
    <span className={`badge ${cfg.className}`}>
      {showDot && (
        <span style={{ fontSize: '0.6rem', lineHeight: 1 }}>{cfg.dot}</span>
      )}
      {cfg.label}
    </span>
  );
}
