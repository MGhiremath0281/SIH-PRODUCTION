// src/components/Layout.jsx
import React from "react";
import { NavLink, useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext.jsx";

const Layout = ({ children }) => {
  const { username, logout } = useAuth();
  const navigate = useNavigate();

  const handleLogout = () => {
    logout();
    navigate("/login");
  };

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="sidebar-logo">
          <div className="sidebar-title">VISLESHA UFDR</div>
          <div className="sidebar-subtitle">
            AI-based UFDR Analysis Tool (Phase 1)
          </div>
        </div>

        <nav className="sidebar-nav">
          <AppNavLink to="/app/dashboard" label="Dashboard" />
          <AppNavLink to="/app/ufdr/upload" label="Upload UFDR" />
          <AppNavLink to="/app/ufdr/list" label="UFDR List" />
          <AppNavLink to="/app/ai/query" label="AI Query" />
          <AppNavLink to="/app/report" label="Reports" />
        </nav>

        <div className="sidebar-footer">
          <div>Signed in as</div>
          <div className="sidebar-user">{username || "Unknown"}</div>
          <button className="btn-logout" onClick={handleLogout}>
            Logout
          </button>
        </div>
      </aside>

      <main className="app-main">
        <div className="main-inner">{children}</div>
      </main>
    </div>
  );
};

const AppNavLink = ({ to, label }) => (
  <NavLink
    to={to}
    className={({ isActive }) =>
      isActive ? "sidebar-link active" : "sidebar-link"
    }
  >
    {label}
  </NavLink>
);

export default Layout;
