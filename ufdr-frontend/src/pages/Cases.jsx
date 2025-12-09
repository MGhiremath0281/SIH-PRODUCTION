import React, { useState, useEffect, useCallback } from "react";
// Assuming PageSection is a wrapper component that sets the main page background
import PageSection from "../components/PageSection";
// Assuming apiClient functions exist for fetching data
import { post, get } from "../services/apiClient"; 

// --- Recharts Components for Charts ---
import {
  XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer,
  LineChart, Line, Legend,
  PieChart, Pie, Cell,
} from 'recharts';

// --------------------------------------------------
// 🎨 STYLES (Comprehensive Dark Mode Theme - Defined first to avoid ReferenceError)
// --------------------------------------------------
const styles = {
  // --- Dark Mode Color Variables ---
  mainBg: "#0F172A",          // Main page background (Slate 900)
  cardBg: "#1E293B",          // Card background (Slate 800)
  accentColor: "#06B6D4",     // Vibrant Cyan accent
  textColor: "#E2E8F0",       // Light text for main content
  
  // Base Card Backgrounds 
  defaultCardBg: "#1E293B", 

  // Header Colors
  caseHeaderBg: '#1E40AF', // Darker Blue for Case Header
  caseHeaderBorder: '#1D4ED8',
  caseHeaderTextColor: '#FFFFFF',
  caseHeaderSubTextColor: '#BFDBFE',

  // General Layout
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
    boxShadow: "0 6px 16px rgba(0,0,0,0.4)", // Strong shadow
    border: "1px solid #334155", // Subtle dark border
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
    borderTop: '1px solid #334155', // Dark divider
    margin: '30px 0',
  },
  sectionTitle: {
    marginBottom: "15px",
    color: "#E2E8F0", // Light title text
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
  // Inputs & Buttons
  row: {
    display: "flex",
    gap: "12px",
    alignItems: "stretch",
  },
  input: {
    padding: "10px 14px",
    fontSize: "15px",
    borderRadius: "6px",
    border: "1px solid #475569", // Darker input border
    flex: 1,
    background: "#0F172A", // Very dark input background
    color: "#E2E8F0", // Light input text
    transition: 'border-color 0.2s',
  },
  buttonPrimary: {
    padding: "10px 20px",
    background: "#007ACC", // Blue primary
    color: "white",
    border: "none",
    fontWeight: "600",
    borderRadius: "6px",
    cursor: "pointer",
    transition: 'background 0.2s',
  },
  buttonSecondary: {
    padding: "10px 20px",
    background: "#10B981", // Teal secondary
    color: "white",
    border: "none",
    fontWeight: "600",
    borderRadius: "6px",
    cursor: "pointer",
    transition: 'background 0.2s',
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
  
  // --- Summary Grid & Cards (DARK MODE SPECIFIC) ---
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
    borderLeft: `4px solid #06B6D4`, // Accent Cyan border strip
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
    background: '#0F172A', // Very dark background for icons
    lineHeight: 1,
    fontWeight: 'bold', 
  },
  darkSummaryTitle: { 
    color: "#94A3B8", // Light gray for title
    fontSize: "12px",
    marginBottom: "4px",
    textTransform: "uppercase",
    fontWeight: '600',
  },
  darkSummaryValue: { 
    fontSize: "24px",
    fontWeight: "800",
    color: "#FFFFFF", // Pure white for value
  },

  // Charts Layout 
  chartContainer: {
    display: "flex",
    gap: "25px",
    marginTop: "30px",
    flexWrap: "wrap",
  },
  chartBackground: {
    backgroundColor: "#1e293b", 
    color: "#ffffff", 
  },
  chartWrapper: {
    flex: "1 1 45%",
    padding: "25px",
    borderRadius: "10px",
    minWidth: "350px",
    boxShadow: "0 4px 12px rgba(0,0,0,0.2)",
  },
  chartCaption: {
    marginTop: '15px',
    fontSize: '13px',
    color: '#94a3b8',
    borderTop: '1px solid #475569',
    paddingTop: '10px',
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

  // Notes
  noteBox: {
    background: "#334155", // Dark background for individual notes
    color: "#E2E8F0", // Light text color
    padding: "15px",
    borderRadius: "8px",
    marginTop: "12px",
    border: "1px solid #475569",
    borderLeft: "5px solid #10B981", // Teal border for notes (contrast)
    whiteSpace: 'pre-wrap',
  },

  // Loading Overlay
  loadingOverlay: {
    position: 'fixed',
    top: 0,
    left: 0,
    right: 0,
    bottom: 0,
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
// --------------------------------------------------

// --------------------------------------------------
// 📚 ICON COMPONENTS (Placeholder for External Libraries)
// --------------------------------------------------
const IconChat = ({ size, color }) => <span style={{ fontSize: size, color, fontWeight: 'bold' }}>C</span>;
const IconPhone = ({ size, color }) => <span style={{ fontSize: size, color, fontWeight: 'bold' }}>P</span>;
const IconCamera = ({ size, color }) => <span style={{ fontSize: size, color, fontWeight: 'bold' }}>M</span>;
const IconUsers = ({ size, color }) => <span style={{ fontSize: size, color, fontWeight: 'bold' }}>U</span>;
const IconGlobe = ({ size, color }) => <span style={{ fontSize: size, color, fontWeight: 'bold' }}>G</span>;
const IconDownload = ({ size, color }) => <span style={{ fontSize: size, color, fontWeight: 'bold' }}>D</span>;
const IconMapPin = ({ size, color }) => <span style={{ fontSize: size, color, fontWeight: 'bold' }}>L</span>;

// --------------------------------------------------
// 📊 CHART/UI ENHANCEMENT COMPONENTS
// --------------------------------------------------

const PIE_COLORS = ['#06B6D4', '#10B981', '#F59E0B', '#EF4444', '#6366F1', '#EC4899', '#34D399'];

/**
 * Reusable Card for key statistics (SummaryCard)
 */
function SummaryCard({ title, value, icon: IconComponent }) {
  const displayValue = value === null || value === undefined ? "N/A" : value;
  return (
    <div style={styles.darkSummaryCard}>
      <div style={styles.darkSummaryIcon}>
        <IconComponent size={24} color={styles.accentColor} />
      </div>
      <div style={styles.summaryContent}>
        <p style={styles.darkSummaryTitle}>{title}</p>
        <p style={styles.darkSummaryValue}>{displayValue}</p>
      </div>
    </div>
  );
}

/**
 * Custom rendering function for Pie Chart Tooltip
 */
const CustomTooltip = ({ active, payload }) => {
  if (active && payload && payload.length) {
    const data = payload[0].payload;
    return (
      <div style={styles.tooltipDarkStyle}>
        <p className="label" style={{ color: data.color }}>{data.name}:</p>
        <p className="intro" style={{ fontWeight: 'bold', margin: 0 }}>{data.value} ({data.percent}%)</p>
      </div>
    );
  }
  return null;
};


/**
 * **Recharts Pie Chart** for Artifact Count Distribution
 */
function EventsPieChart({ data }) {
  // CORRECT: Array.isArray is the standard function
if (!data || !Array.isArray(data.labels) || !Array.isArray(data.values) || data.labels.length === 0) {
    return (
      <div style={{ ...styles.chartWrapper, background: styles.chartBackground.backgroundColor }}>
        <h3 style={{ ...styles.sectionTitle, color: styles.chartBackground.color, borderBottomColor: '#334155' }}>Artifact Count Distribution (Pie Chart)</h3>
        <div style={styles.chartNoData}>No event count data available.</div>
        <p style={{ ...styles.chartCaption, color: '#94a3b8', borderTopColor: '#334155' }}>Visual breakdown of collected artifacts by type.</p>
      </div>
    );
  }

  const total = data.values.reduce((sum, value) => sum + value, 0);

  const chartData = data.labels.map((label, index) => ({
    name: label.charAt(0).toUpperCase() + label.slice(1).replace('_', ' '),
    value: data.values[index],
    percent: total > 0 ? ((data.values[index] / total) * 100).toFixed(1) : 0,
    color: PIE_COLORS[index % PIE_COLORS.length]
  }));

  return (
    <div style={{ ...styles.chartWrapper, background: styles.chartBackground.backgroundColor, border: '1px solid #475569' }}>
      <h3 style={{ ...styles.sectionTitle, color: styles.chartBackground.color, borderBottomColor: '#334155' }}>Artifact Count Distribution (Pie Chart)</h3>
      <div style={{ width: '100%', height: 300 }}>
        <ResponsiveContainer width="100%" height="100%">
          <PieChart>
            <Pie
              data={chartData}
              dataKey="value"
              nameKey="name"
              cx="50%"
              cy="50%"
              outerRadius={100}
              fill="#8884d8"
              labelLine={false}
              label={({ name, percent }) => `${name} (${(percent * 100).toFixed(0)}%)`}
            >
              {chartData.map((entry, index) => (
                <Cell key={`cell-${index}`} fill={entry.color} stroke="#1e293b" strokeWidth={2} />
              ))}
            </Pie>
            <Tooltip content={<CustomTooltip />} />
            <Legend layout="vertical" align="right" verticalAlign="middle" wrapperStyle={{ color: '#cbd5e1' }} />
          </PieChart>
        </ResponsiveContainer>
      </div>
      <p style={{ ...styles.chartCaption, color: '#94a3b8', borderTopColor: '#475569' }}>
        Proportional breakdown of collected artifacts by type.
      </p>
    </div>
  );
}

/**
 * **Recharts Line Chart** for Timeline Data
 */
function TimelineLineChart({ data }) {
  if (!data || !Array.isArray(data.labels) || !Array.isArray(data.values) || data.labels.length === 0) {
    return (
      <div style={{ ...styles.chartWrapper, background: styles.chartBackground.backgroundColor }}>
        <h3 style={{ ...styles.sectionTitle, color: styles.chartBackground.color, borderBottomColor: '#334155' }}>Daily Activity Timeline</h3>
        <div style={styles.chartNoData}>No timeline data available.</div>
        <p style={{ ...styles.chartCaption, color: '#94a3b8', borderTopColor: '#334155' }}>Trend of collected artifacts over time.</p>
      </div>
    );
  }

  const chartData = data.labels.map((label, index) => ({
    date: label === "None" ? "No Date" : label,
    count: data.values[index],
  }));

  return (
    <div style={{ ...styles.chartWrapper, background: styles.chartBackground.backgroundColor, border: '1px solid #475569' }}>
      <h3 style={{ ...styles.sectionTitle, color: styles.chartBackground.color, borderBottomColor: '#334155' }}>Daily Activity Timeline</h3>
      <div style={{ width: '100%', height: 300 }}>
        <ResponsiveContainer width="100%" height="100%">
          <LineChart
            data={chartData}
            margin={{ top: 10, right: 30, left: 0, bottom: 5 }}
          >
            <CartesianGrid strokeDasharray="3 3" stroke="#475569" vertical={false} />
            <XAxis dataKey="date" stroke="#cbd5e1" tickLine={false} axisLine={{ stroke: '#475569' }} />
            <YAxis stroke="#cbd5e1" tickLine={false} axisLine={false} />
            <Tooltip
              labelFormatter={(label) => `Date: ${label}`}
              contentStyle={styles.tooltipDarkStyle} 
            />
            <Legend wrapperStyle={{ color: '#cbd5e1' }} />
            <Line
              type="monotone"
              dataKey="count"
              stroke="#007ACC" 
              strokeWidth={3}
              dot={{ r: 4, fill: '#007ACC', strokeWidth: 2 }}
              activeDot={{ r: 8, stroke: '#007ACC', strokeWidth: 2, fill: '#1e293b' }}
              name="Daily Artifacts"
            />
          </LineChart>
        </ResponsiveContainer>
      </div>
      <p style={{ ...styles.chartCaption, color: '#94a3b8', borderTopColor: '#475569' }}>
        Trend of collected artifacts over time.
      </p>
    </div>
  );
}


// --------------------------------------------------
// Main Component
// --------------------------------------------------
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

  // Load Dashboard Logic
  const loadDashboard = useCallback(async (idToLoad) => {
    if (!idToLoad.trim()) return;

    setIsLoading(true);
    setError("");
    setSummary(null);
    setEventsChart(null);
    setTimelineData(null);
    setNotes([]);
    setActiveCaseId(idToLoad);

    try {
      const [s, e, t, n] = await Promise.all([
        get(`/cases/dashboard/${idToLoad}/summary`),
        get(`/cases/charts/${idToLoad}/events-count`),
        get(`/cases/charts/${idToLoad}/timeline`),
        get(`/cases/notes/${idToLoad}`),
      ]);

      setSummary(s);
      setEventsChart(e);
      setTimelineData(t);
      setNotes(n);
    } catch (err) {
      setError(err.message || `Failed to load dashboard for ID ${idToLoad}. Case ID might be invalid or services are unavailable.`);
      setActiveCaseId("");
    } finally {
      setIsLoading(false);
    }
  }, []);

  const handleLoadCase = (e) => {
    e.preventDefault();
    loadDashboard(caseIdInput);
  };

  // Create New Case
  const handleCreate = async (e) => {
    e.preventDefault();
    if (!caseName.trim()) return;
    setIsLoading(true);
    setError("");
    try {
      const res = await post(`/cases/create?case_name=${encodeURIComponent(caseName)}`);

      alert(`Case Created: ${res.case_code}. ID: ${res.case_id}`);

      setCaseIdInput(res.case_id);
      setCaseName("");
      await loadDashboard(res.case_id);

    } catch (err) {
      setError(err.message || "Failed to create case.");
      setIsLoading(false);
    }
  };

  // Add Note
  const addNote = async () => {
    if (!newNote.trim() || !activeCaseId) return;
    setIsLoading(true);
    setError("");
    try {
      await post(`/cases/notes/${activeCaseId}?note=${encodeURIComponent(newNote)}`);
      setNewNote("");
      const n = await get(`/cases/notes/${activeCaseId}`);
      setNotes(n);
    } catch (err) {
      setError(err.message || "Failed to add note.");
    } finally {
      setIsLoading(false);
    }
  };

  // Render
  return (
    <PageSection title="Forensic Case Management Dashboard"> 

      {/* --- New Case / Load Case Input Cards (Dark Background) --- */}
      <div style={styles.inputCardContainer}>
        {/* NEW CASE */}
        <div style={{...styles.card, background: styles.defaultCardBg}}>
          <h3 style={styles.sectionTitle}>Create New Case</h3>
          <form onSubmit={handleCreate} style={styles.row}>
            <input
              value={caseName}
              onChange={(e) => setCaseName(e.target.value)}
              placeholder="Enter New Case Name (e.g., Project Falcon)"
              required
              style={styles.input}
              disabled={isLoading}
            />
            <button type="submit" style={styles.buttonPrimary} disabled={isLoading || !caseName.trim()}>
              {isLoading && caseName.trim() ? 'Creating...' : 'Create Case'}
            </button>
          </form>
        </div>

        {/* LOAD EXISTING CASE */}
        <div style={{...styles.card, background: styles.defaultCardBg}}>
          <h3 style={styles.sectionTitle}>Load Existing Case Dashboard</h3>
          <form onSubmit={handleLoadCase} style={styles.row}>
            <input
              value={caseIdInput}
              onChange={(e) => setCaseIdInput(e.target.value)}
              placeholder="Enter Case ID to load (e.g., CASE-001)"
              style={styles.input}
              disabled={isLoading}
            />
            <button type="submit" style={styles.buttonSecondary} disabled={isLoading || !caseIdInput.trim()}>
              {isLoading && caseIdInput.trim() ? 'Loading...' : 'Load Dashboard'}
            </button>
          </form>
          {error && <p style={styles.error}>{error}</p>}
        </div>
      </div>

      <hr style={styles.divider} />

      {/* --- Dashboard Content --- */}
      {activeCaseId && summary ? (
        <>
          {/* Case Header (Dark Blue Background) */}
          <div style={styles.caseHeaderCard}>
            <h2 style={{...styles.dashboardTitle, color: styles.caseHeaderTextColor}}>
              {summary.case_name} <span style={{ color: styles.caseHeaderSubTextColor, fontSize: '18px', fontWeight: '400' }}>({summary.case_code})</span>
            </h2>
          </div>

          {/* SUMMARY CARDS (Dark Theme) */}
          <div style={styles.summaryGrid}>
            <SummaryCard title="Total Chats" value={summary.total_chats} icon={IconChat} />
            <SummaryCard title="Total Calls" value={summary.total_calls} icon={IconPhone} />
            {/* <SummaryCard title="Total Media" value={summary.total_media} icon={IconCamera} /> */}
            <SummaryCard title="Total Contacts" value={summary.total_contacts} icon={IconUsers} />
            <SummaryCard title="Browser History" value={summary["total_browser_history"]} icon={IconGlobe} />
            {/* <SummaryCard title="Downloads" value={summary["total_downloads"]} icon={IconDownload} /> */}
            <SummaryCard title="Locations" value={summary["total_locations"]} icon={IconMapPin} />
          </div>

          {/* CHARTS (Dark Theme) */}
          <div style={styles.chartContainer}>
            {eventsChart && (
              <EventsPieChart data={eventsChart} />
            )}
            {timelineData && (
              <TimelineLineChart data={timelineData} />
            )}
          </div>

          {/* NOTES SECTION (Dark Theme) */}
          <div style={{ ...styles.card, background: styles.defaultCardBg, marginTop: '30px', flex: '1 1 100%' }}>
            <h3 style={styles.sectionTitle}>Case Notes ({notes.length})</h3>

            {/* Note Input */}
            <div style={styles.row}>
              <textarea
                value={newNote}
                onChange={(e) => setNewNote(e.target.value)}
                placeholder="Type a new investigative note..."
                rows="3"
                style={{ ...styles.input, flex: 1, resize: 'vertical' }}
                disabled={isLoading}
              />
              <button style={{ ...styles.buttonPrimary, alignSelf: 'flex-start', padding: '10px 20px', minWidth: '120px' }} onClick={addNote} disabled={isLoading || !newNote.trim()}>
                {isLoading && newNote.trim() ? 'Adding...' : 'Add Note'}
              </button>
            </div>

            {/* Note List */}
            <div style={{ marginTop: '20px', maxHeight: '400px', overflowY: 'auto', paddingRight: '10px' }}>
              {notes.length === 0 && (
                <p style={{ marginTop: 10, color: "#94A3B8" }}>
                  No notes added yet for this case.
                </p>
              )}

              {notes.map((n, index) => (
                <div key={n.id || index} style={styles.noteBox}>
                  <p style={{ marginBottom: 4, whiteSpace: 'pre-wrap' }}>{n.note}</p>
                  <small style={{ color: "#AAB8C2", display: 'block', marginTop: '5px', borderTop: '1px dotted #475569', paddingTop: '5px' }}>
                    Created: {n.created_at || 'Unknown Date'}
                  </small>
                </div>
              ))}
            </div>
          </div>
        </>
      ) : (
        /* No Data State */
        !isLoading && !error && (
          <div style={styles.noDataCard}>
            <p style={styles.noDataText}>
              **Welcome.** Create a new case or enter an existing **Case ID** and click "Load Dashboard" above to begin your analysis.
            </p>
          </div>
        )
      )}
      {/* Loading State Overlay */}
      {isLoading && (
        <div style={styles.loadingOverlay}>
          {/* Note: This requires the global keyframe definition to work */}
          <style>
            {`
              @keyframes spin {
                0% { transform: rotate(0deg); }
                100% { transform: rotate(360deg); }
              }
            `}
          </style>
          <div style={styles.spinner}></div>
          <p style={styles.loadingText}>Loading data for Case {caseIdInput || activeCaseId}...</p>
        </div>
      )}
    </PageSection>
  );
}