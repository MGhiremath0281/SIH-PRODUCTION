import { useState } from "react";
// Assuming PageSection, post, and get are correctly defined elsewhere
import PageSection from "../components/PageSection";
import { post, get } from "../services/apiClient";

// 1. 📊 CHARTING LIBRARY IMPORTS (Adding Pie Chart components) 📈
import { 
    BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, 
    LineChart, Line, PieChart, Pie, Cell, Legend 
} from 'recharts';

// -------------------------
// Helper Components
// -------------------------

// Renders a styled card for summary statistics
function SummaryCard({ title, value }) {
  return (
    <div className="summary-card">
      <h4 className="summary-card-title">{title}</h4>
      <p className="summary-card-value">{value}</p>
    </div>
  );
}

// 2. 🥧 EVENTS COUNT CHART (PIE CHART) 
const PIE_COLORS = ['#f43f5e', '#3b82f6', '#10b981'];

function EventsPieChart({ data }) {
  const chartData = data.labels.map((label, index) => ({
    name: label,
    value: data.values[index],
  }));

  const filteredData = chartData.filter(item => item.value > 0);

  return (
    <div className="chart-visualization-box">
      <ResponsiveContainer width="100%" height={300}>
        <PieChart margin={{ top: 0, right: 0, left: 0, bottom: 0 }}>
            <Legend 
                verticalAlign="bottom" 
                height={36} 
                iconType="circle"
                wrapperStyle={{ color: 'white' }}
            />
            <Tooltip 
                formatter={(value, name) => [value, name]}
                contentStyle={{ backgroundColor: '#2563eb', border: 'none', color: 'white' }} 
            />
            <Pie
                data={filteredData}
                dataKey="value"
                nameKey="name"
                cx="50%"
                cy="50%"
                outerRadius={100}
                labelLine={false}
                label={({ name, percent }) => `${name}: ${(percent * 100).toFixed(0)}%`}
            >
                {filteredData.map((entry, index) => (
                    <Cell key={`cell-${index}`} fill={PIE_COLORS[index % PIE_COLORS.length]} />
                ))}
            </Pie>
        </PieChart>
      </ResponsiveContainer>
    </div>
  );
}

// 3. 📈 EVENT TIMELINE CHART (LINE CHART)
function TimelineLineChart({ data }) {
  const chartData = data.labels.map((label, index) => ({
    date: label,
    count: data.values[index],
  }));

  const filteredData = chartData.filter(item => item.date !== 'None');

  return (
    <div className="chart-visualization-box">
      <ResponsiveContainer width="100%" height={300}>
        <LineChart
          data={filteredData}
          margin={{ top: 5, right: 30, left: 20, bottom: 5 }}
        >
          <CartesianGrid strokeDasharray="3 3" stroke="#4b5563" /> 
          <XAxis dataKey="date" stroke="white" tick={{ fill: 'white' }} />
          <YAxis stroke="white" tick={{ fill: 'white' }} />

          <Tooltip 
            cursor={{ stroke: '#f43f5e', strokeWidth: 2 }}
            labelFormatter={(label) => `Date: ${label}`}
            formatter={(value) => [value, 'Events Count']}
            contentStyle={{ backgroundColor: '#1f2937', border: '1px solid #4b5563', color: 'white' }}
          />

          <Line 
            type="monotone" 
            dataKey="count" 
            stroke="#f43f5e" 
            activeDot={{ r: 8 }} 
            strokeWidth={3}
          />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}

export default function Cases() {
  const [caseName, setCaseName] = useState("");
  const [caseId, setCaseId] = useState("");

  const [summary, setSummary] = useState(null);
  const [eventsChart, setEventsChart] = useState(null);
  const [timelineData, setTimelineData] = useState(null);
  const [notes, setNotes] = useState([]);

  const [newNote, setNewNote] = useState("");
  const [error, setError] = useState("");

  // -------------------------
  // FIX APPLIED HERE ✔️
  // -------------------------
  const safeTrim = (v) => {
    if (v === undefined || v === null) return "";
    return String(v).trim();
  };

  const handleCreate = async (e) => {
    e.preventDefault();
    try {
      const res = await post(`/cases/create?case_name=${encodeURIComponent(caseName)}`);
      alert(`Case Created. ID: ${res.case_id}, Code: ${res.case_code}`);
      setCaseName("");
      setCaseId(res.case_id);
      await loadDashboard(res.case_id);
    } catch (err) {
      setError(err.message);
    }
  };

  const loadDashboard = async (idToLoadParam = caseId) => {
    const idToLoad = safeTrim(idToLoadParam);
    if (!idToLoad) return;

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
      setError("");
    } catch (err) {
      setError(err.message);
      setSummary(null);
      setEventsChart(null);
      setTimelineData(null);
      setNotes([]);
    }
  };

  const addNote = async () => {
    const cid = safeTrim(caseId);
    if (!cid || !newNote.trim()) return;

    try {
      await post(`/cases/notes/${cid}?note=${encodeURIComponent(newNote)}`);
      setNewNote("");
      const n = await get(`/cases/notes/${cid}`);
      setNotes(n);
    } catch (err) {
      setError(err.message);
    }
  };

  const handleCaseIdChange = (e) => setCaseId(e.target.value);

  return (
    <>
      <PageSection title="Case Dashboard 📋">
        {error && <p className="error-message">{error}</p>}

        <div className="dashboard-controls-section">
          <form className="control-group" onSubmit={handleCreate}>
            <h3 className="control-title">Create New Case</h3>
            <input
              className="input-field"
              value={caseName}
              onChange={(e) => setCaseName(e.target.value)}
              placeholder="Enter case name"
              required
            />
            <button className="btn-primary">Create</button>
          </form>

          <div className="control-group">
            <h3 className="control-title">Load Existing Case</h3>
            <input
              className="input-field"
              value={caseId}
              onChange={handleCaseIdChange}
              placeholder="Enter case ID"
            />
            <button className="btn-secondary" onClick={() => loadDashboard(caseId)}>
              Load Dashboard
            </button>
          </div>
        </div>

        <hr className="divider" />

        {summary && (
          <div className="dashboard-container">
            <div className="dashboard-section-full">
              <h2 className="section-title">Case Summary: **{summary.case_name}**</h2>
              <div className="summary-cards-grid">
                <SummaryCard title="Case ID" value={summary.case_id} />
                <SummaryCard title="Code" value={summary.case_code} />
                <SummaryCard title="Chats" value={summary.total_chats} />
                <SummaryCard title="Calls" value={summary.total_calls} />
                <SummaryCard title="Media" value={summary.total_media} />
                <SummaryCard title="Contacts" value={summary.total_contacts} />
              </div>
            </div>

            <hr className="divider" />

            <div className="charts-notes-flex">
              {eventsChart && (
                <div className="dashboard-section-half">
                  <h3 className="section-title">Events Count by Type </h3>
                  <EventsPieChart data={eventsChart} />
                </div>
              )}

              {timelineData && (
                <div className="dashboard-section-half">
                  <h3 className="section-title">Event Timeline </h3>
                  <TimelineLineChart data={timelineData} />
                </div>
              )}
            </div>

            <div className="dashboard-section-full notes-section">
              <h2 className="section-title">Case Notes</h2>

              <div className="note-add-form">
                <input
                  className="input-field"
                  value={newNote}
                  onChange={(e) => setNewNote(e.target.value)}
                  placeholder="Add a new note..."
                />
                <button className="btn-primary" onClick={addNote}>Add Note</button>
              </div>

              <div className="notes-list">
                {notes.length === 0 && <p className="empty-state">No notes yet. Add one above!</p>}

                {notes.map((n) => (
                  <div key={n.id} className="note-item">
                    <p className="note-content">{n.note}</p>
                    <small className="note-timestamp">{n.created_at}</small>
                  </div>
                ))}
              </div>
            </div>
          </div>
        )}
      </PageSection>

      {/* --------------------------------- */}
      {/* STYLES */}
      {/* --------------------------------- */}
      <style>{`
        .page-section-content {
          background-color: #1f2937;
          color: white;
          padding: 30px;
        }
        .dashboard-container { padding: 20px; }
        .divider {
          border: 0;
          border-top: 1px solid #4b5563;
          margin: 30px 0;
        }
        .input-field {
          padding: 10px 12px;
          border: 1px solid #4b5563;
          background-color: #374151;
          color: white;
          border-radius: 6px;
          flex-grow: 1;
          font-size: 16px;
        }
        .input-field:focus {
          border-color: #3b82f6;
          outline: none;
          box-shadow: 0 0 0 1px #3b82f6;
        }
        .btn-primary {
          padding: 10px 18px;
          background-color: #f43f5e;
          color: white;
          border: none;
          border-radius: 6px;
          cursor: pointer;
          font-weight: 600;
          transition: background-color 0.2s;
        }
        .btn-primary:hover {
          background-color: #e11d48;
        }
        .btn-secondary {
          padding: 10px 18px;
          background-color: #3b82f6;
          color: white;
          border: none;
          border-radius: 6px;
          cursor: pointer;
          font-weight: 600;
          transition: background-color 0.2s;
        }
        .btn-secondary:hover {
          background-color: #2563eb;
        }
        .error-message {
          color: #fee2e2;
          background: #991b1b;
          border: 1px solid #dc2626;
          padding: 12px;
          border-radius: 6px;
          margin-bottom: 20px;
          font-weight: 500;
        }
        .empty-state {
          color: #9ca3af;
          font-style: italic;
          text-align: center;
          padding: 20px;
          border: 1px dashed #4b5563;
          border-radius: 8px;
        }
        .dashboard-controls-section {
          display: flex;
          gap: 40px;
          margin-bottom: 30px;
        }
        .control-group {
          flex: 1;
          display: flex;
          align-items: center;
          gap: 10px;
        }
        .control-title {
          font-size: 18px;
          font-weight: 700;
          color: white;
          margin: 0 10px 0 0;
        }
        .section-title {
          margin-top: 0;
          margin-bottom: 25px;
          font-size: 24px;
          color: white;
          border-bottom: 2px solid #4b5563;
          padding-bottom: 10px;
        }
        .summary-cards-grid {
          display: flex;
          flex-wrap: wrap;
          gap: 15px;
        }
        .summary-card {
          padding: 20px;
          border-radius: 12px;
          background: #374151;
          border: 1px solid #4b5563;
          box-shadow: 0 2px 4px rgba(0,0,0,0.1);
          flex-grow: 1;
          min-width: 150px;
          max-width: 200px;
          text-align: center;
        }
        .summary-card-title {
          margin: 0;
          font-size: 14px;
          color: #9ca3af;
          text-transform: uppercase;
          letter-spacing: 0.5px;
        }
        .summary-card-value {
          margin-top: 8px;
          font-size: 28px;
          font-weight: 800;
          color: #10b981;
        }
        .charts-notes-flex {
          display: flex;
          gap: 20px;
          margin-bottom: 40px;
        }
        .dashboard-section-half {
          flex: 1 1 0;
          min-width: 300px;
          background: #1f2937;
          padding: 20px;
          border-radius: 10px;
          border: 1px solid #4b5563;
        }
        .chart-visualization-box {
          width: 100%;
          height: 300px;
          margin-top: 10px;
        }
        .note-add-form {
          display: flex;
          gap: 10px;
          margin-bottom: 25px;
        }
        .notes-section .input-field {
          border-color: #4b5563;
        }
        .notes-list {
          display: flex;
          flex-direction: column;
          gap: 10px;
        }
        .note-item {
          padding: 15px;
          background: #374151;
          border-radius: 8px;
          border-left: 5px solid #3b82f6;
          box-shadow: 0 1px 3px rgba(0,0,0,0.1);
          color: white;
        }
        .note-content {
          margin-top: 0;
          margin-bottom: 5px;
          font-size: 16px;
          line-height: 1.5;
        }
        .note-timestamp {
          color: #9ca3af;
          font-size: 12px;
        }
        @media (max-width: 768px) {
          .dashboard-controls-section {
              flex-direction: column;
              gap: 20px;
          }
          .charts-notes-flex {
              flex-direction: column;
          }
        }
      `}</style>
    </>
  );
}
