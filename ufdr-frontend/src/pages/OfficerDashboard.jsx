import React, { useEffect, useState, useCallback, useMemo } from "react";
// Import Recharts components
import { PieChart, Pie, Cell, ResponsiveContainer, Tooltip, Legend } from 'recharts';

// --- Constants ---
const API_BASE = "http://localhost:8000";

// --- Custom Hook for Data Fetching ---
const useDashboardData = () => {
  const [data, setData] = useState({ summary: null, recentCases: [] });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const token = useMemo(() => localStorage.getItem("accessToken"), []);

  const loadDashboard = useCallback(async () => {
    if (!token) {
      setError("Authentication token not found.");
      setLoading(false);
      return;
    }

    setLoading(true);
    setError(null);

    const headers = {
      "Content-Type": "application/json",
      Authorization: `Bearer ${token}`,
    };

    try {
      // Fetch both summary and recent cases
      const [summaryRes, casesRes] = await Promise.all([
        fetch(`${API_BASE}/api/v1/dashboard/summary`, { headers }),
        fetch(`${API_BASE}/api/v1/dashboard/recent-cases?limit=5`, { headers }),
      ]);

      // Check for non-200 responses
      if (!summaryRes.ok) throw new Error(`Summary API failed with status ${summaryRes.status}`);
      if (!casesRes.ok) throw new Error(`Recent Cases API failed with status ${casesRes.status}`);

      const summaryData = await summaryRes.json();
      const casesData = await casesRes.json();
      
      // Set both data pieces
      setData({ summary: summaryData, recentCases: casesData });
    } catch (err) {
      console.error("Dashboard load error:", err);
      setError("Failed to load dashboard data. Please try again.");
    } finally {
      setLoading(false);
    }
  }, [token]);

  useEffect(() => {
    loadDashboard();
  }, [loadDashboard]);

  return { data, loading, error, reload: loadDashboard };
};

// --- Helper Function: Format data for Charting ---
const formatChartData = (labels, values, labelKey = 'name', valueKey = 'value') => {
  if (!labels || !values) return [];
  return labels.map((label, index) => ({
    [labelKey]: label,
    [valueKey]: values[index],
  }));
};


// --- Main Component ---
export default function OfficerDashboard() {
  const { data, loading, error, reload } = useDashboardData();

  if (loading) return <div style={s.loading}>Loading dashboard data...</div>;
  if (error) return (
    <div style={s.error}>
      <p>{error}</p>
      <button onClick={reload} style={s.retryButton}>Retry Load</button>
    </div>
  );

  const { summary, recentCases } = data;
  // Note: 'timeline' is no longer expected in the destructure
  const { stats, event_counts, recent_notes, top_media_types } = summary; 

  // --- Prepare Chart Data ---
  const eventChartData = formatChartData(event_counts?.labels, event_counts?.values, 'eventType', 'count');

  return (
    <div style={s.page}>

      <h2 style={s.title}>Officer Dashboard</h2>
      <p style={s.subtitle}>Operational Intelligence Summary</p>

      {/* Stats Grid */}
      <div style={s.statsGrid}>
        <Stat title="Total Cases" value={stats.total_cases} colorKey="green" />
        <Stat title="Notes Written" value={stats.notes_written} colorKey="blue" />
        <Stat title="Unread Alerts" value={stats.unread_alerts} colorKey="orange" />
        <Stat title="UFDR Files" value={stats.total_ufdr_files} colorKey="purple" />
        <Stat title="Avg Notes / Case" value={stats.average_notes_per_case.toFixed(2)} colorKey="green" />
      </div>

      {/* Charts Grid (Single Column) */}
      <div style={s.chartsGridSingleCol}> 
        <Panel title="Event Distribution">
          {eventChartData.length > 0 ? (
            <DashboardChart data={eventChartData} type="pie" dataKey="count" nameKey="eventType" />
          ) : (
            <div style={s.noData}>No event distribution data available.</div>
          )}
        </Panel>
      </div>

      {/* Media + Notes (Two Columns) */}
      <div style={s.chartsGridTwoCol}>
        <Panel title="Top Media Types">
          {top_media_types.map((m) => (
            <div key={m.type} style={s.row}>
              <span>{m.type}</span>
              <span style={s.purple}>{m.count}</span>
            </div>
          ))}
        </Panel>

        <Panel title="Recent Notes by Case">
          {recent_notes.map((n) => (
            <div key={n.case_id} style={s.row}>
              <span>Case #{n.case_id}</span>
              <span style={s.orange}>{n.notes_count}</span>
            </div>
          ))}
        </Panel>
      </div>

      {/* Recent Cases (Restored and cleaned of asterisks) */}
      <div style={s.casesBox}>
        <h3 style={s.panelTitle}>Recent Cases</h3>
        {recentCases.map((c) => (
          <div key={c.case_code} style={s.caseCard}>
            <div style={s.caseName}>{c.case_name}</div>
            <div style={s.caseMeta}>
              Code: {c.case_code} | UFDR: {c.ufdr_file_count} | Notes: {c.notes_count}
            </div>
          </div>
        ))}
      </div>

    </div>
  );
}

// --- Helper Components ---
function DashboardChart({ data, type, dataKey, nameKey }) {
  const COLORS = ['#0891b2', '#22c55e', '#a78bfa', '#fb923c', '#eab308', '#ef4444', '#f472b6'];

  if (type === "pie") {
    if (!data || data.length === 0) {
      return (
        <div style={s.noData}>No data to display for this chart.</div>
      );
    }
    return (
      <ResponsiveContainer width="100%" height={250}>
        <PieChart>
          <Pie
            data={data}
            cx="50%"
            cy="50%"
            labelLine={false}
            outerRadius={80}
            fill="#8884d8"
            dataKey={dataKey}
            nameKey={nameKey}
            label={({ percent }) => `${(percent * 100).toFixed(0)}%`}
          >
            {data.map((entry, index) => (
              <Cell key={`cell-${index}`} fill={COLORS[index % COLORS.length]} />
            ))}
          </Pie>
          <Tooltip 
            contentStyle={{ backgroundColor: s.panel.background, border: `1px solid ${s.panel.border}` }} 
            itemStyle={{ color: s.page.color }}
          />
          <Legend wrapperStyle={{ color: s.page.color, fontSize: '12px' }} />
        </PieChart>
      </ResponsiveContainer>
    );
  }
  // No other chart types are implemented, so we don't need the placeholder
  return null;
}

function Stat({ title, value, colorKey }) {
  const colorStyle = s[colorKey] || s.green; 
  return (
    <div style={s.statCard}>
      <div style={s.statTitle}>{title}</div>
      <div style={{ ...s.statValue, ...colorStyle }}>{value}</div> 
    </div>
  );
}

function Panel({ title, children }) {
  return (
    <div style={s.panel}>
      <div style={s.panelTitle}>{title}</div>
      {children}
    </div>
  );
}

// --- Styles (Updated chartsGrid and added a dedicated TwoCol style) ---
const s = {
  page: {
    background: "#0f172a",
    minHeight: "100vh",
    padding: "30px",
    color: "#e5e7eb",
  },
  title: { fontSize: "24px", marginBottom: "5px" },
  subtitle: { color: "#64748b", marginBottom: "20px" },

  statsGrid: {
    display: "grid",
    gridTemplateColumns: "repeat(auto-fit, minmax(180px, 1fr))",
    gap: "16px",
    marginBottom: "30px",
  },
  statCard: {
    background: "#020617",
    padding: "20px",
    borderRadius: "12px",
    border: "1px solid #1e293b",
    textAlign: "center",
  },
  statTitle: { fontSize: "12px", color: "#64748b", marginBottom: "6px" },
  statValue: { fontSize: "26px", fontWeight: "bold" }, 

  // New style for the single chart panel (Event Distribution)
  chartsGridSingleCol: {
    display: "grid",
    gridTemplateColumns: "1fr",
    gap: "20px",
    marginBottom: "30px",
  },
  // Style for Media + Notes panels
  chartsGridTwoCol: {
    display: "grid",
    gridTemplateColumns: "1fr 1fr",
    gap: "20px",
    marginBottom: "30px",
  },
  panel: {
    background: "#020617",
    border: "1px solid #1e293b",
    borderRadius: "12px",
    padding: "20px",
  },
  panelTitle: {
    marginBottom: "12px",
    fontSize: "14px",
    color: "#93c5fd",
  },
  row: {
    display: "flex",
    justifyContent: "space-between",
    padding: "6px 0",
    borderBottom: "1px solid #1e293b",
    fontSize: "14px",
  },

  casesBox: {
    background: "#020617",
    border: "1px solid #1e293b",
    borderRadius: "12px",
    padding: "20px",
  },
  caseCard: {
    background: "#1e293b",
    padding: "14px",
    borderRadius: "10px",
    marginBottom: "10px",
  },
  caseName: { fontWeight: "bold", fontSize: "15px" },
  caseMeta: { fontSize: "12px", color: "#94a3b8" }, // No more asterisks here

  green: { color: "#22c55e" }, 
  blue: { color: "#38bdf8" },
  purple: { color: "#a78bfa" },
  orange: { color: "#fb923c" },

  loading: { color: "#fff", padding: "50px" },
  error: { 
      background: "#7f1d1d", 
      color: "#fecaca", 
      padding: "20px",
      borderRadius: "12px",
      display: "flex",
      flexDirection: "column",
      gap: "10px",
      margin: "20px"
  },
  retryButton: {
    padding: "8px 15px",
    backgroundColor: "#ef4444",
    color: "white",
    border: "none",
    borderRadius: "6px",
    cursor: "pointer"
  },
  noData: { 
    color: "#64748b",
    textAlign: "center",
    padding: "50px 0",
    fontSize: "14px",
  }
};