// src/App.jsx
import React from "react";
import { Routes, Route, Navigate } from "react-router-dom";
import { useAuth } from "./context/AuthContext.jsx";

import LandingPage from "./pages/LandingPage.jsx";
import LoginPage from "./pages/LoginPage.jsx";
import Dashboard from "./pages/Dashboard.jsx";
import UFDRUploadPage from "./pages/UFDRUploadPage.jsx";
import UFDRListPage from "./pages/UFDRListPage.jsx";
import QueryPage from "./pages/QueryPage.jsx";
import ReportPage from "./pages/ReportPage.jsx";

import Layout from "./components/Layout.jsx";
import ProtectedRoute from "./components/ProtectedRoute.jsx";

const App = () => {
  const { token } = useAuth();

  return (
    <Routes>
      {/* Public landing page */}
      <Route
        path="/"
        element={
          token ? <Navigate to="/app/dashboard" replace /> : <LandingPage />
        }
      />

      {/* Login */}
      <Route
        path="/login"
        element={token ? <Navigate to="/app/dashboard" replace /> : <LoginPage />}
      />

      {/* Protected app routes */}
      <Route
        path="/app/dashboard"
        element={
          <ProtectedRoute>
            <Layout>
              <Dashboard />
            </Layout>
          </ProtectedRoute>
        }
      />

      <Route
        path="/app/ufdr/upload"
        element={
          <ProtectedRoute>
            <Layout>
              <UFDRUploadPage />
            </Layout>
          </ProtectedRoute>
        }
      />

      <Route
        path="/app/ufdr/list"
        element={
          <ProtectedRoute>
            <Layout>
              <UFDRListPage />
            </Layout>
          </ProtectedRoute>
        }
      />

      <Route
        path="/app/ai/query"
        element={
          <ProtectedRoute>
            <Layout>
              <QueryPage />
            </Layout>
          </ProtectedRoute>
        }
      />

      <Route
        path="/app/report"
        element={
          <ProtectedRoute>
            <Layout>
              <ReportPage />
            </Layout>
          </ProtectedRoute>
        }
      />

      {/* Fallback */}
      <Route
        path="*"
        element={<Navigate to={token ? "/app/dashboard" : "/"} replace />}
      />
    </Routes>
  );
};

export default App;
