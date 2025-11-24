// src/pages/Dashboard.jsx
import React from "react";
import { Link } from "react-router-dom";

const Dashboard = () => {
  return (
    <div className="page">
      <div className="page-header">
        <h1 className="page-title">Dashboard</h1>
        <p className="page-subtitle">
          Start from ingestion, move to AI text intelligence, and end with
          officer-ready reports.
        </p>
      </div>

      <div className="card-grid">
        <DashboardCard
          title="1. Ingest UFDR"
          subtitle="Upload UFDR JSON and automatically extract chats, calls, and media metadata."
          to="/app/ufdr/upload"
        />
        <DashboardCard
          title="2. Browse UFDRs"
          subtitle="See which UFDRs you have access to based on your role (Admin / IO / Analyst)."
          to="/app/ufdr/list"
        />
        <DashboardCard
          title="3. Run AI Queries"
          subtitle="Search messages mentioning weapons, crypto, foreign numbers, or patterns."
          to="/app/ai/query"
        />
        <DashboardCard
          title="4. Generate Reports"
          subtitle="Produce TXT / PDF reports with highlighted risk and entity summaries."
          to="/app/report"
        />
      </div>
    </div>
  );
};

const DashboardCard = ({ title, subtitle, to }) => (
  <Link to={to}>
    <div className="card">
      <div className="card-title">{title}</div>
      <div className="card-subtitle">{subtitle}</div>
    </div>
  </Link>
);

export default Dashboard;
