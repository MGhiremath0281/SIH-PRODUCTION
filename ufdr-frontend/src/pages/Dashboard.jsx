import { useState } from "react";
import PageSection from "../components/PageSection";
import { post, get } from "../services/apiClient";

// --------------------------------------------------
// Reusable Summary Card
// --------------------------------------------------
function SummaryCard({ title, value }) {
  return (
    <div style={styles.summaryCard}>
      <h4 style={styles.summaryTitle}>{title}</h4>
      <p style={styles.summaryValue}>{value}</p>
    </div>
  );
}

// --------------------------------------------------
// 🎯 CHART PLACEHOLDER COMPONENTS (Displays JSON Data) 🎯
// --------------------------------------------------

function EventsChart({ data }) {
  // Replace this return block with actual chart rendering code (e.g., using Recharts)
  return (
    <div style={styles.chartBox}>
      <p style={{ fontWeight: 600, color: '#2563eb' }}>Events Count Data Structure:</p>
      {/* Display the raw JSON data for visibility */}
      <pre style={styles.codeDisplay}>{JSON.stringify(data, null, 2)}</pre>
      <p style={styles.chartHint}>
        This is the raw data loaded from the API. Install a chart library (e.g., Recharts) to render this data visually as a **Bar Chart**.
      </p>
    </div>
  );
}

function TimelineChart({ data }) {
  // Replace this return block with actual chart rendering code (e.g., using Recharts)
  return (
    <div style={styles.chartBox}>
      <p style={{ fontWeight: 600, color: '#2563eb' }}>Timeline Data Structure:</p>
      {/* Display the raw JSON data for visibility */}
      <pre style={styles.codeDisplay}>{JSON.stringify(data, null, 2)}</pre>
      <p style={styles.chartHint}>
        This is the raw data loaded from the API. Install a chart library (e.g., Recharts) to render this data visually as a **Line Chart**.
      </p>
    </div>
  );
}

// --------------------------------------------------
// Main Component: Cases
// --------------------------------------------------
export default function Cases() {
  const [caseName, setCaseName] = useState("");
  const [caseId, setCaseId] = useState("");

  const [summary, setSummary] = useState(null);
  const [eventsChart, setEventsChart] = useState(null);
  const [timelineData, setTimelineData] = useState(null);
  const [notes, setNotes] = useState([]);

  const [newNote, setNewNote] = useState("");
  const [error, setError] = useState("");

  // --------------------------------------------------
  // Create Case
  // --------------------------------------------------
  const handleCreate = async (e) => {
    e.preventDefault();
    try {
      const res = await post(`/cases/create?case_name=${encodeURIComponent(caseName)}`);
      alert(`Case Created: ${res.case_code}`);
      setCaseName("");
    } catch (err) {
      setError(err.message);
    }
  };

  // --------------------------------------------------
  // Load Dashboard
  // --------------------------------------------------
  const loadDashboard = async () => {
    if (!caseId.trim()) return;

    try {
      // Fetching all dashboard data concurrently
      const [s, e, t, n] = await Promise.all([
        get(`/cases/dashboard/${caseId}/summary`),
        get(`/cases/charts/${caseId}/events-count`),
        get(`/cases/charts/${caseId}/timeline`),
        get(`/cases/notes/${caseId}`),
      ]);

      setSummary(s);
      setEventsChart(e);
      setTimelineData(t);
      setNotes(n);
      setError("");
    } catch (err) {
      setError(err.message);
      setSummary(null);
      setEventsChart(null);
      setTimelineData(null);
      setNotes([]);
    }
  };

  // --------------------------------------------------
  // Add Note
  // --------------------------------------------------
  const addNote = async () => {
    if (!newNote.trim()) return;
    try {
      await post(`/cases/notes/${caseId}?note=${encodeURIComponent(newNote)}`);
      setNewNote("");
      const n = await get(`/cases/notes/${caseId}`);
      setNotes(n);
    } catch (err) {
      setError(err.message);
    }
  };

  // --------------------------------------------------
  // Render
  // --------------------------------------------------
  return (
    <PageSection title="Case Dashboard">
      {/* CREATE CASE */}
      <div style={styles.card}>
        <h3 style={styles.sectionTitle}>Create New Case</h3>
        <form onSubmit={handleCreate} style={styles.row}>
          <input
            value={caseName}
            onChange={(e) => setCaseName(e.target.value)}
            placeholder="Enter case name"
            required
            style={styles.input}
          />
          <button style={styles.buttonPrimary}>Create</button>
        </form>
      </div>

      {/* LOAD CASE */}
      <div style={styles.card}>
        <h3 style={styles.sectionTitle}>Load Case Dashboard</h3>

        <div style={styles.row}>
          <input
            value={caseId}
            onChange={(e) => setCaseId(e.target.value)}
            placeholder="Enter case ID"
            style={styles.input}
          />
          <button style={styles.buttonPrimary} onClick={loadDashboard}>
            Load
          </button>
        </div>

        {error && <p style={styles.error}>{error}</p>}
      </div>

      {/* SUMMARY */}
      {summary && (
        <div style={styles.card}>
          <h3 style={styles.sectionTitle}>Case Summary: {summary.case_name}</h3>
          <div style={styles.summaryGrid}>
            <SummaryCard title="Case ID" value={summary.case_id} />
            <SummaryCard title="Name" value={summary.case_name} />
            <SummaryCard title="Code" value={summary.case_code} />
            <SummaryCard title="Chats" value={summary.total_chats} />
            <SummaryCard title="Calls" value={summary.total_calls} />
            <SummaryCard title="Media" value={summary.total_media} />
            <SummaryCard title="Contacts" value={summary.total_contacts} />
          </div>
        </div>
      )}

      {/* CHARTS CONTAINER (New Flex/Grid structure for charts) */}
      {(eventsChart || timelineData) && (
        <div style={styles.chartContainer}>
            {/* EVENTS CHART */}
            {eventsChart && (
                <div style={styles.chartWrapper}>
                    <h3 style={styles.sectionTitle}>Events Count</h3>
                    {/* RENDER CHART COMPONENT */}
                    <EventsChart data={eventsChart} />
                </div>
            )}

            {/* TIMELINE */}
            {timelineData && (
                <div style={styles.chartWrapper}>
                    <h3 style={styles.sectionTitle}>Timeline Activity</h3>
                    {/* RENDER CHART COMPONENT */}
                    <TimelineChart data={timelineData} />
                </div>
            )}
        </div>
      )}


      {/* NOTES */}
      <div style={styles.card}>
        <h3 style={styles.sectionTitle}>Case Notes</h3>

        <div style={styles.row}>
          <input
            value={newNote}
            onChange={(e) => setNewNote(e.target.value)}
            placeholder="Add a note..."
            style={{ ...styles.input, flex: 1 }}
          />
          <button style={styles.buttonPrimary} onClick={addNote}>
            Add
          </button>
        </div>

        {notes.length === 0 && <p style={{ marginTop: '10px', color: '#64748b' }}>No notes added.</p>}

        {notes.map((n) => (
          <div key={n.id} style={styles.noteBox}>
            <p style={{ marginBottom: "4px" }}>{n.note}</p>
            <small style={{ color: "#64748b" }}>{n.created_at}</small>
          </div>
        ))}
      </div>
    </PageSection>
  );
}

// --------------------------------------------------
// Modern Styles (Updated to support chart layout)
// --------------------------------------------------
const styles = {
  card: {
    background: "#ffffff",
    padding: "25px",
    borderRadius: "14px",
    boxShadow: "0 4px 12px rgba(0,0,0,0.05)",
    marginTop: "30px",
    border: "1px solid #e5e7eb",
  },
  sectionTitle: {
    marginBottom: "15px",
    color: "#1e293b",
  },
  row: {
    display: "flex",
    gap: "12px",
    alignItems: 'center',
  },
  input: {
    padding: "12px 14px",
    fontSize: "15px",
    borderRadius: "8px",
    border: "1px solid #cbd5e1",
    flex: 1,
    background: "#f8fafc",
  },
  buttonPrimary: {
    padding: "12px 20px",
    background: "#2563eb",
    color: "white",
    border: "none",
    fontWeight: "600",
    borderRadius: "8px",
    cursor: "pointer",
    transition: "0.2s",
  },
  error: {
    marginTop: "15px",
    color: "#ef4444",
    background: '#fef2f2',
    padding: '10px',
    borderRadius: '6px',
    border: '1px solid #fecaca',
  },
  summaryGrid: {
    display: "grid",
    gridTemplateColumns: "repeat(auto-fill, minmax(160px, 1fr))",
    gap: "16px",
    marginTop: "10px",
  },
  summaryCard: {
    background: "#f1f5f9",
    padding: "18px",
    borderRadius: "12px",
    textAlign: "center",
    border: "1px solid #e2e8f0",
  },
  summaryTitle: {
    color: "#64748b",
    fontSize: "14px",
    marginBottom: "6px",
    textTransform: 'uppercase',
  },
  summaryValue: {
    fontSize: "24px",
    fontWeight: "700",
    color: "#1e293b",
  },
  // NEW STYLES for Chart Layout
  chartContainer: {
    display: 'flex',
    gap: '30px',
    marginTop: '30px',
    flexWrap: 'wrap',
  },
  chartWrapper: {
    flex: '1 1 45%',
    background: "#ffffff",
    padding: "25px",
    borderRadius: "14px",
    boxShadow: "0 4px 12px rgba(0,0,0,0.05)",
    border: "1px solid #e5e7eb",
    minWidth: '300px'
  },
  chartBox: {
    background: "#ffffff",
    padding: "20px",
    borderRadius: "12px",
    textAlign: "center",
    border: "1px solid #e2e8f0",
    color: "#475569",
    marginTop: "10px",
    minHeight: '250px',
    overflow: 'auto',
  },
  codeDisplay: {
      textAlign: 'left',
      whiteSpace: 'pre-wrap',
      wordBreak: 'break-all',
      fontSize: '12px',
      color: '#333',
      background: '#f1f5f9', // Light gray background for code block
      padding: '15px',
      borderRadius: '6px',
      border: '1px solid #e2e8f0',
      marginTop: '10px',
      maxHeight: '150px',
  },
  chartHint: {
      fontSize: '13px',
      color: '#94a3b8',
      marginTop: '15px',
      borderTop: '1px solid #eee',
      paddingTop: '10px',
  },
  noteBox: {
    background: "#f1f5f9",
    padding: "14px",
    borderRadius: "10px",
    marginTop: "10px",
    border: "1px solid #e2e8f0",
    borderLeft: '4px solid #3b82f6',
  },
};