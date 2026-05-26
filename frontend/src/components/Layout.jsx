import React from 'react';
import { NavLink, Outlet, useNavigate } from 'react-router-dom';
import { useAuth } from '../App';
import './Layout.css';

const NAV_ITEMS = [
  { to: '/',              icon: '•', label: 'Dashboard',     end: true  },
  { to: '/upload',        icon: '•', label: 'Upload Data'              },
  { to: '/review',        icon: '•', label: 'Review Queue'             },
  { to: '/ingestion-log', icon: '•', label: 'Ingestion Log'            },
  { to: '/audit',         icon: '•', label: 'Audit Log'                },
];

export default function Layout() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  const handleLogout = async () => {
    await logout();
    navigate('/login');
  };

  return (
    <div className="layout">
      {/* ── Sidebar ───────────────────────────────────────────── */}
      <aside className="sidebar">
        <div className="sidebar-logo">
          <span className="sidebar-logo-icon">B</span>
          <div>
            <div className="sidebar-logo-text">Breathe ESG</div>
            <div className="sidebar-org">{user?.organization || 'ESG Platform'}</div>
          </div>
        </div>

        <nav className="sidebar-nav">
          <div className="nav-section-label">Navigation</div>
          {NAV_ITEMS.map(({ to, icon, label, end }) => (
            <NavLink
              key={to}
              to={to}
              end={end}
              className={({ isActive }) =>
                `nav-item${isActive ? ' nav-item--active' : ''}`
              }
            >
              <span className="nav-icon">{icon}</span>
              <span className="nav-label">{label}</span>
            </NavLink>
          ))}
        </nav>

        <div className="sidebar-footer">
          <div className="sidebar-version">v1.0.0</div>
        </div>
      </aside>

      {/* ── Main ──────────────────────────────────────────────── */}
      <div className="main-wrapper">
        {/* Top Bar */}
        <header className="topbar">
          <div className="topbar-spacer" />
          <div className="topbar-right">
            <div className="user-info">
              <div className="user-avatar">
                {user?.first_name?.[0] || user?.username?.[0] || 'U'}
              </div>
              <div className="user-details">
                <div className="user-name">
                  {user?.first_name
                    ? `${user.first_name}`
                    : user?.username}
                </div>
                <div className="user-email">{user?.email}</div>
              </div>
            </div>
            <button className="btn btn-ghost btn-sm" onClick={handleLogout}>
              Sign out
            </button>
          </div>
        </header>

        {/* Page Content */}
        <main className="main-content page-enter">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
