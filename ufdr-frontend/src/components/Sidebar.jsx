import React from "react";
import {
  LayoutDashboard,
  FolderOpen,
  Database,
  ClipboardList,
  MessageCircle,
  Map,
  FileText,
  Share2,
} from "lucide-react";
import { NavLink } from "react-router-dom";

const Sidebar = () => {
  const mainLinks = [
    { to: "/officer-dashboard", label: "Officer Dashboard", icon: LayoutDashboard },
    { to: "/cases", label: "Cases", icon: FolderOpen },
    { to: "/ingestion", label: "Ingestion", icon: Database },
    { to: "/ai-query", label: "AI Query Engine", icon: MessageCircle },
    { to: "/reports", label: "Reports", icon: ClipboardList },
  ];

  const bottomLinks = [
    { to: "/evidence", label: "Evidence", icon: FileText },
    { to: "/heatmap", label: "Heatmap", icon: Map },
    { to: "/crosscase", label: "Crosscase Network", icon: Share2 },
  ];

  const renderLink = ({ to, label, icon: Icon }) => (
    <NavLink
      key={to}
      to={to}
      className={({ isActive }) =>
        `sidebar-link ${isActive ? "active" : ""}`
      }
    >
      <Icon size={18} />
      <span>{label}</span>
    </NavLink>
  );

  return (
    <>
      <div className="sidebar">
        {/* TOP */}
        <div>
          <div className="sidebar-header">
            <h2>CASE INTEL</h2>
            <p>Digital Forensics Console</p>
          </div>

          <nav className="sidebar-nav">
            <div className="section-label">Main</div>
            {mainLinks.map(renderLink)}
          </nav>
        </div>

        {/* BOTTOM */}
        <div className="sidebar-footer">
          <div className="section-label">Analysis &amp; Tools</div>
          {bottomLinks.map(renderLink)}
        </div>
      </div>

      {/* ---------- INLINE CSS (LIGHT THEME) ---------- */}
      <style>{`
        .sidebar {
          width: 240px;
          min-height: 100vh;
          background: #f9fafb;
          border-right: 1px solid #e5e7eb;
          padding: 14px 0;
          color: #111827;
          display: flex;
          flex-direction: column;
          justify-content: space-between;
          font-family: system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
        }

        .sidebar-header {
          padding: 1rem 1.4rem 0.8rem;
        }
        .sidebar-header h2 {
          margin: 0;
          font-size: 1.05rem;
          font-weight: 800;
          letter-spacing: 0.08em;
          text-transform: uppercase;
          color: #111827;
        }
        .sidebar-header p {
          margin: 0.15rem 0 0;
          font-size: 0.8rem;
          color: #6b7280;
        }

        .section-label {
          padding: 0.5rem 1.4rem 0.25rem;
          font-size: 0.7rem;
          text-transform: uppercase;
          letter-spacing: 0.12em;
          color: #9ca3af;
        }

        .sidebar-link {
          display: flex;
          align-items: center;
          gap: 10px;
          padding: 9px 1.4rem;
          text-decoration: none;
          color: #374151;
          font-size: 0.9rem;
          border-left: 3px solid transparent;
          transition: background 0.15s ease, color 0.15s ease, border-color 0.15s ease;
        }

        .sidebar-link svg {
          color: #6b7280;
          transition: color 0.15s ease;
        }

        .sidebar-link:hover {
          background: #e5f0ff;
          color: #111827;
        }
        .sidebar-link:hover svg {
          color: #1d4ed8;
        }

        .sidebar-link.active {
          background: #dbeafe;
          border-left-color: #2563eb;
          color: #1f2937;
          font-weight: 600;
        }
        .sidebar-link.active svg {
          color: #1d4ed8;
        }

        .sidebar-footer {
          padding-bottom: 1rem;
        }

        /* Responsive */
        @media (max-width: 900px) {
          .sidebar {
            width: 200px;
          }
          .sidebar-link {
            font-size: 0.8rem;
            padding: 8px 1.1rem;
          }
        }
      `}</style>
    </>
  );
};

export default Sidebar;
