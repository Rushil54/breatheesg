import React, { useEffect, useState, useCallback } from 'react';
import {
  PieChart, Pie, Cell, Tooltip, Legend, ResponsiveContainer,
  BarChart, Bar, XAxis, YAxis, CartesianGrid,
} from 'recharts';
import { api } from '../api/client';
import { useAuth } from '../App';
import './Dashboard.css';

const SCOPE_COLORS = {
  'Scope 1': '#f97316',
  'Scope 2': '#3b82f6',
  'Scope 3': '#a855f7',
};

const SOURCE_COLORS = {
  'SAP Export': '#10b981',
  'Utility Bills': '#3b82f6',
  'Corporate Travel': '#a855f7',
  'sap': '#10b981',
  'utility': '#3b82f6',
  'travel': '#a855f7',
};

function fmt(n) {
  if (n == null) return '—';
  return Number(n).toLocaleString(undefined, { maximumFractionDigits: 1 });
}

// Custom Pie Tooltip
function PieTooltip({ active, payload }) {
  if (!active || !payload?.length) return null;
  return (
    <div className="chart-tooltip">
      <div className="chart-tooltip-label">{payload[0].name}</div>
      <div className="chart-tooltip-value">
        {fmt(payload[0].value)} <span className="chart-tooltip-unit">kg CO₂e</span>
      </div>
    </div>
  );
}

// Custom Bar Tooltip
function BarTooltip({ active, payload, label }) {
  if (!active || !payload?.length) return null;
  return (
    <div className="chart-tooltip">
      <div className="chart-tooltip-label">{label}</div>
      {payload.map((p) => (
        <div key={p.dataKey} className="chart-tooltip-row">
          <span className="chart-tooltip-dot" style={{ background: p.fill }} />
          <span>{p.name}</span>
          <span className="chart-tooltip-value" style={{ color: p.fill }}>
            {fmt(p.value)} kg
          </span>
        </div>
      ))}
    </div>
  );
}

// Skeleton card
function SkeletonCard() {
  return <div className="skeleton skeleton-card" />;
}

// Stat Card
function StatCard({ label, value, color, icon, subtitle }) {
  return (
    <div className="card stat-card">
      <div className="stat-card-header">
        <span className="stat-card-icon">{icon}</span>
        <span className="stat-card-label card-title">{label}</span>
      </div>
      <div className="stat-value" style={{ color }}>
        {value}
      </div>
      {subtitle && <div className="stat-label">{subtitle}</div>}
    </div>
  );
}

export default function Dashboard() {
  const { user } = useAuth();
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const d = await api.getDashboard();
      setData(d);
    } catch (e) {
      setError('Failed to load dashboard data.');
      console.error(e);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { load(); }, [load]);

  // Build chart data
  const scopePieData = data?.by_scope
    ? data.by_scope.map((item) => ({ name: `Scope ${item.scope}`, value: item.emissions_kg }))
    : [];

  // Monthly stacked bar data — expects by_month: [{month, scope_1, scope_2, scope_3}]
  const monthlyData = data?.by_month || [];

  // Source bar data
  const sourceData = data?.by_source
    ? data.by_source.map((item) => ({ name: item.label, value: item.emissions_kg }))
    : [];

  const statusCounts = data?.status_counts || {};
  const approvedLocked = (statusCounts.approved || 0) + (statusCounts.locked || 0);

  if (error) {
    return (
      <div className="page-enter">
        <div className="page-header">
          <h1 className="page-title">Emissions Overview</h1>
        </div>
        <div className="alert alert-error">
          <span>!</span>
          <span>{error}</span>
          <button className="btn btn-ghost btn-sm" onClick={load} style={{ marginLeft: 'auto' }}>
            Retry
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="page-enter">
      {/* Header */}
      <div className="page-header">
        <div>
          <h1 className="page-title">Emissions Overview</h1>
          <p className="page-subtitle">
            {user?.organization || 'Your Organization'} · Real-time ESG data
          </p>
        </div>
        <button className="btn btn-ghost btn-sm" onClick={load} disabled={loading}>
          {loading ? <div className="spinner" style={{ width: 14, height: 14, borderWidth: 2 }} /> : '↻'}
          {loading ? 'Loading…' : 'Refresh'}
        </button>
      </div>

      {/* Stat Cards */}
      <div className="dashboard-stats">
        {loading ? (
          <>
            <SkeletonCard />
            <SkeletonCard />
            <SkeletonCard />
            <SkeletonCard />
          </>
        ) : (
          <>
            <StatCard
              label="Total CO₂e"
              icon=""
              value={fmt(data?.total_emissions_t)}
              color="var(--accent)"
              subtitle="Metric tonnes"
            />
            <StatCard
              label="Pending Review"
              icon=""
              value={fmt(statusCounts.pending || 0)}
              color="var(--status-pending)"
              subtitle="Records awaiting review"
            />
            <StatCard
              label="Flagged"
              icon=""
              value={fmt(statusCounts.flagged || 0)}
              color="var(--status-flagged)"
              subtitle="Require attention"
            />
            <StatCard
              label="Approved / Locked"
              icon=""
              value={fmt(approvedLocked)}
              color="var(--status-approved)"
              subtitle="Verified records"
            />
          </>
        )}
      </div>

      {/* Charts Row */}
      <div className="dashboard-charts">
        {/* Scope Pie */}
        <div className="card chart-card">
          <div className="card-header">
            <span className="card-title">Emissions by Scope</span>
            {data?.total_emissions_t && (
              <span className="badge badge-approved">
                {fmt(data.total_emissions_t)} t total
              </span>
            )}
          </div>
          {loading ? (
            <div className="skeleton" style={{ height: 260 }} />
          ) : scopePieData.length === 0 ? (
            <div className="empty-state" style={{ padding: '3rem 0' }}>
              <div className="empty-state-icon"></div>
              <div className="empty-state-title">No data yet</div>
            </div>
          ) : (
            <ResponsiveContainer width="100%" height={260}>
              <PieChart>
                <Pie
                  data={scopePieData}
                  cx="50%"
                  cy="50%"
                  innerRadius={60}
                  outerRadius={100}
                  paddingAngle={3}
                  dataKey="value"
                  stroke="none"
                >
                  {scopePieData.map((entry, i) => (
                    <Cell
                      key={entry.name}
                      fill={SCOPE_COLORS[entry.name] || '#6366f1'}
                    />
                  ))}
                </Pie>
                <Tooltip content={<PieTooltip />} />
                <Legend
                  formatter={(value) => (
                    <span style={{ color: 'var(--text-secondary)', fontSize: '0.75rem' }}>
                      {value}
                    </span>
                  )}
                />
              </PieChart>
            </ResponsiveContainer>
          )}
        </div>

        {/* Monthly Stacked Bar */}
        <div className="card chart-card chart-card-wide">
          <div className="card-header">
            <span className="card-title">Monthly Emissions (kg CO₂e)</span>
          </div>
          {loading ? (
            <div className="skeleton" style={{ height: 260 }} />
          ) : monthlyData.length === 0 ? (
            <div className="empty-state" style={{ padding: '3rem 0' }}>
              <div className="empty-state-icon"></div>
              <div className="empty-state-title">No monthly data</div>
            </div>
          ) : (
            <ResponsiveContainer width="100%" height={260}>
              <BarChart data={monthlyData} margin={{ top: 4, right: 8, left: 0, bottom: 4 }}
                barCategoryGap="25%">
                <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" vertical={false} />
                <XAxis
                  dataKey="month"
                  tick={{ fill: 'var(--text-muted)', fontSize: 11 }}
                  axisLine={{ stroke: 'var(--border)' }}
                  tickLine={false}
                />
                <YAxis
                  tick={{ fill: 'var(--text-muted)', fontSize: 11 }}
                  axisLine={false}
                  tickLine={false}
                  width={60}
                  tickFormatter={(v) => v >= 1000 ? `${(v / 1000).toFixed(0)}k` : v}
                />
                <Tooltip content={<BarTooltip />} cursor={{ fill: 'rgba(255,255,255,0.04)' }} />
                <Bar dataKey="scope1" name="Scope 1" stackId="a" fill="#f97316" radius={[0, 0, 0, 0]} />
                <Bar dataKey="scope2" name="Scope 2" stackId="a" fill="#3b82f6" radius={[0, 0, 0, 0]} />
                <Bar dataKey="scope3" name="Scope 3" stackId="a" fill="#a855f7" radius={[2, 2, 0, 0]} />
                <Legend
                  formatter={(value) => (
                    <span style={{ color: 'var(--text-secondary)', fontSize: '0.75rem' }}>
                      {value}
                    </span>
                  )}
                />
              </BarChart>
            </ResponsiveContainer>
          )}
        </div>
      </div>

      {/* Source Bar */}
      <div className="card" style={{ marginTop: '1.25rem' }}>
        <div className="card-header">
          <span className="card-title">Emissions by Data Source</span>
          <span className="text-muted" style={{ fontSize: '0.75rem' }}>kg CO₂e</span>
        </div>
        {loading ? (
          <div className="skeleton" style={{ height: 220 }} />
        ) : sourceData.length === 0 ? (
          <div className="empty-state" style={{ padding: '3rem 0' }}>
            <div className="empty-state-icon"></div>
            <div className="empty-state-title">No source data</div>
          </div>
        ) : (
          <ResponsiveContainer width="100%" height={220}>
            <BarChart
              data={sourceData}
              layout="vertical"
              margin={{ top: 4, right: 24, left: 16, bottom: 4 }}
            >
              <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" horizontal={false} />
              <XAxis
                type="number"
                tick={{ fill: 'var(--text-muted)', fontSize: 11 }}
                axisLine={false}
                tickLine={false}
                tickFormatter={(v) => v >= 1000 ? `${(v / 1000).toFixed(0)}k` : v}
              />
              <YAxis
                type="category"
                dataKey="name"
                tick={{ fill: 'var(--text-secondary)', fontSize: 12 }}
                axisLine={false}
                tickLine={false}
                width={120}
              />
              <Tooltip
                content={<BarTooltip />}
                cursor={{ fill: 'rgba(255,255,255,0.04)' }}
              />
              <Bar dataKey="value" name="Emissions" radius={[0, 4, 4, 0]}>
                {sourceData.map((entry, i) => (
                  <Cell
                    key={entry.name}
                    fill={
                      SOURCE_COLORS[entry.name] ||
                      ['#10b981', '#3b82f6', '#a855f7', '#f97316'][i % 4]
                    }
                  />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        )}
      </div>

      {/* Quick Stats Row */}
      {!loading && data && (
        <div className="dashboard-quick-stats">
          <div className="card quick-stat">
            <div className="quick-stat-value">{fmt(data.upload_count || 0)}</div>
            <div className="quick-stat-label">Total Uploads</div>
          </div>
          <div className="card quick-stat">
            <div className="quick-stat-value">{fmt(data.record_count || 0)}</div>
            <div className="quick-stat-label">Total Records</div>
          </div>
          <div className="card quick-stat">
            <div className="quick-stat-value" style={{ color: 'var(--status-approved)' }}>
              {data.record_count
                ? Math.round((approvedLocked / data.record_count) * 100)
                : 0}%
            </div>
            <div className="quick-stat-label">Approval Rate</div>
          </div>
          <div className="card quick-stat">
            <div className="quick-stat-value" style={{ color: 'var(--status-flagged)' }}>
              {fmt(statusCounts.flagged || 0)}
            </div>
            <div className="quick-stat-label">Flagged Records</div>
          </div>
        </div>
      )}
    </div>
  );
}
