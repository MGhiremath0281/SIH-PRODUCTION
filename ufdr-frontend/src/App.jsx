import React from "react";
import { Routes, Route, Navigate, useLocation } from "react-router-dom";

import Sidebar from "./components/Sidebar";
import TopBar from "./components/TopBar";

import Login from "./pages/Login";
import Dashboard from "./pages/Dashboard";
import Cases from "./pages/Cases";
import CaseDetail from "./pages/CaseDetail";
import Alerts from "./pages/Alerts";
import Ingestion from "./pages/Ingestion";
import QueryPage from "./pages/Query";
import Reports from "./pages/Reports";
import Notifications from "./pages/Notifications";
import OfficerHeatmap from "./pages/OfficerHeatmap";
import Evidence from "./pages/Evidence";
import OfficerDashboard from "./pages/OfficerDashboard";

/* =========================
   Auth Guard
========================= */
function PrivateRoute({ children }) {
  const token = localStorage.getItem("accessToken");
  return token ? children : <Navigate to="/login" replace />;
}

/* =========================
   Main App
========================= */
export default function App() {
  const token = localStorage.getItem("accessToken");
  const location = useLocation();
  const isLoginPage = location.pathname === "/login";

  const showAuthenticatedLayout = token && !isLoginPage;

  return (
    <div className={showAuthenticatedLayout ? "app-shell" : "full-page-wrapper"}>
      {/* Sidebar */}
      {showAuthenticatedLayout && <Sidebar />}

      <main className={showAuthenticatedLayout ? "content-area" : "full-width-content"}>
        {/* Topbar */}
        {showAuthenticatedLayout && (
          <TopBar
            title="Case Intelligence Portal"
            subtitle="Live view powered by FastAPI backend routes"
          />
        )}

        <Routes>
          {/* ===== Public ===== */}
          <Route path="/login" element={<Login />} />

          {/* ===== Root Redirect ===== */}
          <Route
            path="/"
            element={
              token ? <Navigate to="/dashboard" replace /> : <Navigate to="/login" replace />
            }
          />

          {/* ===== Core Protected Routes ===== */}
          <Route path="/dashboard" element={<PrivateRoute><Dashboard /></PrivateRoute>} />
          <Route path="/cases" element={<PrivateRoute><Cases /></PrivateRoute>} />
          <Route path="/cases/:caseId" element={<PrivateRoute><CaseDetail /></PrivateRoute>} />

          {/* ✅ Evidence Routes (FIXED) */}
          <Route path="/evidence" element={<PrivateRoute><Evidence /></PrivateRoute>} />
          <Route path="/evidence/:caseId" element={<PrivateRoute><Evidence /></PrivateRoute>} />
          <Route path="/cases/:caseId/evidence" element={<PrivateRoute><Evidence /></PrivateRoute>} />

          {/* ===== Other Modules ===== */}
          <Route path="/alerts" element={<PrivateRoute><Alerts /></PrivateRoute>} />
          <Route path="/ingestion" element={<PrivateRoute><Ingestion /></PrivateRoute>} />
          <Route path="/query" element={<PrivateRoute><QueryPage /></PrivateRoute>} />
          <Route path="/nl-query" element={<PrivateRoute><QueryPage /></PrivateRoute>} />
          <Route path="/reports" element={<PrivateRoute><Reports /></PrivateRoute>} />
          <Route path="/notifications" element={<PrivateRoute><Notifications /></PrivateRoute>} />
          <Route path="/heatmap" element={<PrivateRoute><OfficerHeatmap /></PrivateRoute>} />

          {/* ===== Officer Dashboard ===== */}
          <Route path="/officer-dashboard" element={<PrivateRoute><OfficerDashboard /></PrivateRoute>} />
          <Route path="/officer-dashboard/:caseId" element={<PrivateRoute><OfficerDashboard /></PrivateRoute>} />

          {/* ===== Fallback ===== */}
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </main>
    </div>
  );
}
