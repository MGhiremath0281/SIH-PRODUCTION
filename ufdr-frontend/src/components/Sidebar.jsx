import {
  LayoutDashboard,
  FolderOpen,
  Bell,
  Database,
  FileText,
  ClipboardList,
  MessageCircle,
  Folder,
  Map
} from "lucide-react";
// FIX: Import NavLink for active link styling
import { NavLink } from "react-router-dom"; 

const Sidebar = () => {
  return (
    <div className="sidebar">
      {/* --- TOP SECTION --- */}
      <div>
        <div className="sidebar-header">
          <h2>CASE INTEL</h2>
        </div>

        <nav className="sidebar-nav">
          {/* FIX: Replaced <a> with NavLink */}
          <NavLink to="/officer-dashboard" className="sidebar-link">
            <LayoutDashboard size={18} />
            Officer Dashboard
          </NavLink>

          <NavLink to="/cases" className="sidebar-link">
            <FolderOpen size={18} />
            Cases
          </NavLink>

          <NavLink to="/alerts" className="sidebar-link">
            <Bell size={18} />
            Live Alerts
          </NavLink>

          <NavLink to="/ingestion" className="sidebar-link">
            <Database size={18} />
            Ingestion
          </NavLink>

          <NavLink to="/nl-query" className="sidebar-link">
            <FileText size={18} />
            NL Query
          </NavLink>

          <NavLink to="/reports" className="sidebar-link">
            <ClipboardList size={18} />
            Reports
          </NavLink>
        </nav>
      </div>

      {/* --- BOTTOM SECTION --- */}
      <div className="sidebar-footer">
        <NavLink to="/evidence" className="sidebar-link">
          <Folder size={18} />
          Evidence
        </NavLink>

        <NavLink to="/heatmap" className="sidebar-link">
          <Map size={18} />
          Heatmap
        </NavLink>
      </div>
    </div>
  );
};

export default Sidebar;