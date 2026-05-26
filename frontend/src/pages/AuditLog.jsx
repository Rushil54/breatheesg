import { useState, useEffect } from 'react';
import { api } from '../api/client';
import StatusBadge from '../components/StatusBadge';
import './AuditLog.css';

function AuditLog() {
  const [events, setEvents] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [filterAction, setFilterAction] = useState('all');

  useEffect(() => {
    fetchAuditLog();
  }, []);

  const fetchAuditLog = async () => {
    try {
      setLoading(true);
      const data = await api.getAudit();
      setEvents(Array.isArray(data) ? data : (data.results || []));
      setError(null);
    } catch (err) {
      console.error('Error fetching audit log:', err);
      setError('Failed to load audit history.');
    } finally {
      setLoading(false);
    }
  };

  const filteredEvents = filterAction === 'all' 
    ? events 
    : events.filter(e => e.action === filterAction);

  return (
    <div className="audit-log-page">
      <div className="page-header">
        <div>
          <h2>Audit Trail</h2>
          <p className="subtitle">Immutable record of all analyst actions and automated ingestion events.</p>
        </div>
        <div className="filters">
          <select 
            className="form-input" 
            value={filterAction}
            onChange={(e) => setFilterAction(e.target.value)}
          >
            <option value="all">All Actions</option>
            <option value="created">Created</option>
            <option value="approved">Approved</option>
            <option value="flagged">Flagged</option>
            <option value="locked">Locked</option>
            <option value="edited">Edited</option>
          </select>
        </div>
      </div>

      {error && <div className="error-message">{error}</div>}

      <div className="card">
        {loading ? (
          <div className="loading-state">
            <div className="spinner"></div>
            <p>Loading audit history...</p>
          </div>
        ) : filteredEvents.length === 0 ? (
          <div className="empty-state">
            <div className="empty-icon"></div>
            <h3>No Audit Events Found</h3>
            <p>No actions match the current filter.</p>
          </div>
        ) : (
          <div className="table-responsive">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Timestamp</th>
                  <th>Actor</th>
                  <th>Action</th>
                  <th>Record ID</th>
                  <th>Details</th>
                </tr>
              </thead>
              <tbody>
                {filteredEvents.map((event) => (
                  <tr key={event.id}>
                    <td className="time-col">
                      {new Date(event.timestamp).toLocaleString(undefined, {
                        year: 'numeric', month: 'short', day: 'numeric',
                        hour: '2-digit', minute: '2-digit', second: '2-digit'
                      })}
                    </td>
                    <td>{event.actor || 'System'}</td>
                    <td>
                      <StatusBadge status={event.action} />
                    </td>
                    <td>#{event.emission_record}</td>
                    <td className="detail-col">
                      <pre className="audit-detail">
                        {JSON.stringify(event.detail, null, 2)}
                      </pre>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}

export default AuditLog;
