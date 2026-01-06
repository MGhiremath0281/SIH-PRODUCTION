import React, { useState, useEffect, useCallback } from "react";
import PageSection from "../components/PageSection";
import { post, get } from "../services/apiClient";

// Recharts
import {
  XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer,
  LineChart, Line, Legend,
  PieChart, Pie, Cell,
} from 'recharts';

// --------------------------------------------------------------------------------
// DARK MODE UI STYLES
// --------------------------------------------------------------------------------
const styles = {
  mainBg: "#0F172A",
  cardBg: "#1E293B",
  accentColor: "#06B6D4",
  textColor: "#E2E8F0",

  defaultCardBg: "#1E293B",

  caseHeaderBg: '#1E40AF',
  caseHeaderBorder: '#1D4ED8',
  caseHeaderTextColor: '#FFFFFF',
  caseHeaderSubTextColor: '#BFDBFE',

  inputCardContainer: {
    display: "flex",
    gap: "25px",
    marginTop: "20px",
    flexWrap: "wrap",
    justifyContent: "space-between",
  },

  card: {
    background: "#1E293B",
    padding: "25px",
    borderRadius: "10px",
    boxShadow: "0 6px 16px rgba(0,0,0,0.4)",
    border: "1px solid #334155",
    flex: "1 1 48%",
    minWidth: "350px",
    transition: 'transform 0.2s ease, box-shadow 0.2s ease',
  },

  caseHeaderCard: {
    background: '#1E40AF',
    border: '1px solid #1D4ED8',
    padding: '20px 25px',
    borderRadius: "8px",
    boxShadow: "0 2px 8px rgba(0,0,0,0.15)",
  },

  divider: {
    border: '0',
    borderTop: '1px solid #334155',
    margin: '30px 0',
  },

  sectionTitle: {
    marginBottom: "15px",
    color: "#E2E8F0",
    fontSize: "1.2rem",
    borderBottom: '1px solid #334155',
    paddingBottom: '10px',
    fontWeight: '600',
  },

  dashboardTitle: {
    fontSize: "1.75rem",
    marginBottom: "5px",
    fontWeight: '700',
  },

  row: {
    display: "flex",
    gap: "12px",
    alignItems: "stretch",
  },

  input: {
    padding: "10px 14px",
    fontSize: "15px",
    borderRadius: "6px",
    border: "1px solid #475569",
    flex: 1,
    background: "#0F172A",
    color: "#E2E8F0",
    transition: 'border-color 0.2s',
  },

  buttonPrimary: {
    padding: "10px 20px",
    background: "#007ACC",
    color: "white",
    border: "none",
    fontWeight: "600",
    borderRadius: "6px",
    cursor: "pointer",
  },

  buttonSecondary: {
    padding: "10px 20px",
    background: "#10B981",
    color: "white",
    border: "none",
    fontWeight: "600",
    borderRadius: "6px",
    cursor: "pointer",
  },

  error: {
    marginTop: "15px",
    color: "#FEE2E2",
    background: "#B91C1C",
    padding: "10px",
    borderRadius: "6px",
    border: "1px solid #FCA5A5",
    fontWeight: '500',
  },

  noDataCard: {
    background: "#1E293B",
    padding: "40px",
    borderRadius: "10px",
    marginTop: "30px",
    border: "1px solid #334155",
    textAlign: 'center',
    boxShadow: "0 6px 16px rgba(0,0,0,0.2)",
  },

  noDataText: {
    color: '#CBD5E1',
    fontSize: '1.2rem',
    fontWeight: '500',
  },

  summaryGrid: {
    display: "grid",
    gridTemplateColumns: "repeat(auto-fit, minmax(220px, 1fr))",
    gap: "15px",
    marginTop: "20px",
  },

  darkSummaryCard: {
    background: "#1E293B",
    padding: "18px",
    borderRadius: "8px",
    borderLeft: `4px solid #06B6D4`,
    display: 'flex',
    alignItems: 'center',
    gap: '15px',
    boxShadow: "0 4px 8px rgba(0,0,0,0.3)",
    border: '1px solid #334155',
  },

  darkSummaryIcon: {
    fontSize: '18px',
    padding: '10px',
    borderRadius: '50%',
    background: '#0F172A',
  },

  darkSummaryTitle: {
    color: "#94A3B8",
    fontSize: "12px",
    marginBottom: "4px",
    textTransform: "uppercase",
    fontWeight: '600',
  },

  darkSummaryValue: {
    fontSize: "24px",
    fontWeight: "800",
    color: "#FFFFFF",
  },

  chartContainer: {
    display: "flex",
    gap: "25px",
    marginTop: "30px",
    flexWrap: "wrap",
  },

  chartWrapper: {
    flex: "1 1 45%",
    padding: "25px",
    borderRadius: "10px",
    minWidth: "350px",
    boxShadow: "0 4px 12px rgba(0,0,0,0.2)",
  },

  chartNoData: {
    height: '200px',
    display: 'flex',
    alignItems: 'center',
    justifyContent: 'center',
    color: '#94a3b8',
    fontStyle: 'italic',
  },

  tooltipDarkStyle: {
    backgroundColor: '#ffffff',
    border: '1px solid #e2e8f0',
    borderRadius: '4px',
    padding: '10px',
    color: '#1e293b',
    fontSize: '14px',
    boxShadow: '0 2px 10px rgba(0,0,0,0.1)',
  },

  noteBox: {
    background: "#334155",
    color: "#E2E8F0",
    padding: "15px",
    borderRadius: "8px",
    marginTop: "12px",
    border: "1px solid #475569",
    borderLeft: "5px solid #10B981",
    whiteSpace: 'pre-wrap',
  },

  loadingOverlay: {
    position: 'fixed',
    top: 0, left: 0, right: 0, bottom: 0,
    backgroundColor: 'rgba(15, 23, 42, 0.85)',
    zIndex: 1000,
    display: 'flex',
    flexDirection: 'column',
    alignItems: 'center',
    justifyContent: 'center',
    backdropFilter: 'blur(3px)',
  },

  spinner: {
    border: '4px solid #334155',
    borderTop: '4px solid #06B6D4',
    borderRadius: '50%',
    width: '40px',
    height: '40px',
    animation: 'spin 1s linear infinite',
  },

  loadingText: {
    marginTop: '15px',
    fontSize: '1.2rem',
    color: '#06B6D4',
    fontWeight: '600',
  },
};

// ICONS
const IconChat = ({ size, color }) => <span style={{ fontSize: size, color }}>C</span>;
const IconPhone = ({ size, color }) => <span style={{ fontSize: size, color }}>P</span>;
const IconUsers = ({ size, color }) => <span style={{ fontSize: size, color }}>U</span>;
const IconGlobe = ({ size, color }) => <span style={{ fontSize: size, color }}>G</span>;
const IconMapPin = ({ size, color }) => <span style={{ fontSize: size, color }}>L</span>;
const IconApp = ({ size, color }) => <span style={{ fontSize: size, color }}>A</span>;

// Summary Card Component
function SummaryCard({ title, value, icon: IconComponent }) {
  const displayValue = value ?? "N/A";
  return (
    <div style={styles.darkSummaryCard}>
      <div style={styles.darkSummaryIcon}><IconComponent size={24} color={styles.accentColor} /></div>
      <div>
        <p style={styles.darkSummaryTitle}>{title}</p>
        <p style={styles.darkSummaryValue}>{displayValue}</p>
      </div>
    </div>
  );
}

// --------------------------------------------------------------------------------
// PIE CHART + LINE CHART (unchanged except styling)
// --------------------------------------------------------------------------------

const PIE_COLORS = ['#06B6D4', '#10B981', '#F59E0B', '#EF4444', '#6366F1', '#EC4899', '#34D399'];

const CustomTooltip = ({ active, payload }) => {
  if (active && payload && payload.length)
    return (
      <div style={styles.tooltipDarkStyle}>
        <p style={{ margin: 0 }}>{payload[0].payload.name}</p>
        <p style={{ fontWeight: 'bold' }}>
          {payload[0].value} ({payload[0].payload.percent}%)
        </p>
      </div>
    );
  return null;
};

function EventsPieChart({ data }) {
  if (!data || !Array.isArray(data.labels) || data.labels.length === 0)
    return (
      <div style={styles.chartWrapper}>
        <h3 style={styles.sectionTitle}>Artifact Count Distribution</h3>
        <div style={styles.chartNoData}>No data available.</div>
      </div>
    );

  const total = data.values.reduce((s, v) => s + v, 0);

  const chartData = data.labels.map((label, index) => ({
    name: label.charAt(0).toUpperCase() + label.slice(1),
    value: data.values[index],
    percent: total ? ((data.values[index] / total) * 100).toFixed(1) : 0,
    color: PIE_COLORS[index % PIE_COLORS.length],
  }));

  return (
    <div style={styles.chartWrapper}>
      <h3 style={styles.sectionTitle}>Artifact Count Distribution</h3>
      <div style={{ width: '100%', height: 300 }}>
        <ResponsiveContainer>
          <PieChart>
            <Pie data={chartData} dataKey="value" cx="50%" cy="50%" outerRadius={100}>
              {chartData.map((entry, i) => (
                <Cell key={i} fill={entry.color} />
              ))}
            </Pie>
            <Tooltip content={<CustomTooltip />} />
            <Legend wrapperStyle={{ color: '#cbd5e1' }} />
          </PieChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}

function TimelineLineChart({ data }) {
  if (!data || !Array.isArray(data.labels) || data.labels.length === 0)
    return (
      <div style={styles.chartWrapper}>
        <h3 style={styles.sectionTitle}>Daily Activity Timeline</h3>
        <div style={styles.chartNoData}>No timeline data available.</div>
      </div>
    );

  const chartData = data.labels.map((d, i) => ({ date: d, count: data.values[i] }));

  return (
    <div style={styles.chartWrapper}>
      <h3 style={styles.sectionTitle}>Daily Activity Timeline</h3>
      <div style={{ width: '100%', height: 300 }}>
        <ResponsiveContainer>
          <LineChart data={chartData}>
            <CartesianGrid stroke="#475569" />
            <XAxis dataKey="date" stroke="#cbd5e1" />
            <YAxis stroke="#cbd5e1" />
            <Tooltip contentStyle={styles.tooltipDarkStyle} />
            <Legend wrapperStyle={{ color: '#cbd5e1' }} />
            <Line type="monotone" dataKey="count" stroke="#007ACC" strokeWidth={3} />
          </LineChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}

// --------------------------------------------------------------------------------
// MAIN COMPONENT
// --------------------------------------------------------------------------------

export default function Cases() {
  const [caseName, setCaseName] = useState("");
  const [caseIdInput, setCaseIdInput] = useState("");
  const [activeCaseId, setActiveCaseId] = useState("");

  const [summary, setSummary] = useState(null);
  const [eventsChart, setEventsChart] = useState(null);
  const [timelineData, setTimelineData] = useState(null);
  const [notes, setNotes] = useState([]);

  const [newNote, setNewNote] = useState("");
  const [error, setError] = useState("");
  const [isLoading, setIsLoading] = useState(false);

  const loadDashboard = useCallback(async (id) => {
    if (!id.trim()) return;
    setIsLoading(true);
    setError("");
    setSummary(null);
    setEventsChart(null);
    setTimelineData(null);
    setNotes([]);
    setActiveCaseId(id);

    try {
      const [s, e, t, n] = await Promise.all([
        get(`/cases/dashboard/${id}/summary`),
        get(`/cases/charts/${id}/events-count`),
        get(`/cases/charts/${id}/timeline`),
        get(`/cases/notes/${id}`),
      ]);

      setSummary(s);
      setEventsChart(e);
      setTimelineData(t);
      setNotes(n);
    } catch (err) {
      setError(err.message);
      setActiveCaseId("");
    } finally {
      setIsLoading(false);
    }
  }, []);

  const handleLoadCase = (e) => {
    e.preventDefault();
    loadDashboard(caseIdInput);
  };

  const handleCreate = async (e) => {
    e.preventDefault();
    if (!caseName.trim()) return;
    setIsLoading(true);
    setError("");

    try {
      const res = await post(`/cases/create?case_name=${encodeURIComponent(caseName)}`);

      alert(`Case Created: ${res.case_code}`);
      setCaseIdInput(res.case_id);
      setCaseName("");
      await loadDashboard(res.case_id);
    } catch (err) {
      setError(err.message || "Failed to create case.");
    }
  };

  const addNote = async () => {
    if (!newNote || !activeCaseId) return;
    setIsLoading(true);
    setError("");

    try {
      await post(`/cases/notes/${activeCaseId}?note=${encodeURIComponent(newNote)}`);
      setNewNote("");
      const updated = await get(`/cases/notes/${activeCaseId}`);
      setNotes(updated);
    } catch (err) {
      setError(err.message);
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <PageSection title="Forensic Case Management Dashboard">

      {/* CASE CREATION / LOAD */}
      <div style={styles.inputCardContainer}>
        <div style={styles.card}>
          <h3 style={styles.sectionTitle}>Create New Case</h3>
          <form onSubmit={handleCreate} style={styles.row}>
            <input
              value={caseName}
              onChange={(e) => setCaseName(e.target.value)}
              placeholder="Enter New Case Name"
              style={styles.input}
            />
            <button style={styles.buttonPrimary}>Create</button>
          </form>
        </div>

        <div style={styles.card}>
          <h3 style={styles.sectionTitle}>Load Existing Case</h3>
          <form onSubmit={handleLoadCase} style={styles.row}>
            <input
              value={caseIdInput}
              onChange={(e) => setCaseIdInput(e.target.value)}
              placeholder="Enter Case ID"
              style={styles.input}
            />
            <button style={styles.buttonSecondary}>Load</button>
          </form>

          {error && <p style={styles.error}>{error}</p>}
        </div>
      </div>

      <hr style={styles.divider} />

      {/* MAIN DASHBOARD */}
      {activeCaseId && summary ? (
        <>
          <div style={styles.caseHeaderCard}>
            <h2 style={{ ...styles.dashboardTitle, color: styles.caseHeaderTextColor }}>
              {summary.case_name} <span style={{ color: styles.caseHeaderSubTextColor }}>({summary.case_code})</span>
            </h2>
          </div>

          {/* UPDATED SUMMARY GRID */}
          <div style={styles.summaryGrid}>
            <SummaryCard title="Total Chats" value={summary.total_chats} icon={IconChat} />
            <SummaryCard title="Total Calls" value={summary.total_calls} icon={IconPhone} />
            <SummaryCard title="Total Contacts" value={summary.total_contacts} icon={IconUsers} />
            <SummaryCard title="Browser History" value={summary.total_browser_history} icon={IconGlobe} />
            <SummaryCard title="Installed Apps" value={summary.total_installed_apps} icon={IconApp} />
            <SummaryCard title="Locations" value={summary.total_locations} icon={IconMapPin} />
          </div>

          {/* CHARTS */}
          <div style={styles.chartContainer}>
            {eventsChart && <EventsPieChart data={eventsChart} />}
            {timelineData && <TimelineLineChart data={timelineData} />}
          </div>

          {/* NOTES */}
          <div style={{ ...styles.card, marginTop: "30px", flex: "1 1 100%" }}>
            <h3 style={styles.sectionTitle}>Case Notes ({notes.length})</h3>

            <div style={styles.row}>
              <textarea
                value={newNote}
                onChange={(e) => setNewNote(e.target.value)}
                placeholder="Add investigative note..."
                rows="3"
                style={{ ...styles.input, resize: 'vertical' }}
              />
              <button style={styles.buttonPrimary} onClick={addNote}>Add Note</button>
            </div>

            <div style={{ marginTop: "20px", maxHeight: "400px", overflowY: "auto" }}>
              {notes.length === 0 ? (
                <p style={{ color: "#94A3B8" }}>No notes yet.</p>
              ) : (
                notes.map((n, i) => (
                  <div key={i} style={styles.noteBox}>
                    <p>{n.note}</p>
                    <small style={{ color: "#AAB8C2" }}>
                      Created: {n.created_at}
                    </small>
                  </div>
                ))
              )}
            </div>
          </div>
        </>
      ) : (
        !isLoading && !error && (
          <div style={styles.noDataCard}>
            <p style={styles.noDataText}>
              Welcome. Enter a Case ID or create a new case.
            </p>
          </div>
        )
      )}

      {/* Loading Overlay */}
      {isLoading && (
        <div style={styles.loadingOverlay}>
          <style>{`
            @keyframes spin { 0% { transform: rotate(0deg); } 100% { transform: rotate(360deg); }}
          `}</style>
          <div style={styles.spinner}></div>
          <p style={styles.loadingText}>
            Loading Case {caseIdInput || activeCaseId}...
          </p>
        </div>
      )}
    </PageSection>
  );
}
