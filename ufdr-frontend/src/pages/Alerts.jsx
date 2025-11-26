import { useState } from "react";
// Assuming these imports are available in your project structure
import PageSection from "../components/PageSection";
import { useApi } from "../hooks/useApi";

// --- Helper Components & Functions ---

// Maps alert types to colors/icons for better visual hierarchy
const getAlertStyle = (type) => {
  switch (type?.toUpperCase()) {
    case 'CRITICAL':
      return { icon: '🚨', background: s.critical.bg, color: s.critical.color, borderColor: s.critical.border };
    case 'SECURITY':
      return { icon: '🔒', background: s.security.bg, color: s.security.color, borderColor: s.security.border };
    case 'INFO':
      return { icon: '🔔', background: s.info.bg, color: s.info.color, borderColor: s.info.border };
    default:
      return { icon: '💬', background: s.default.bg, color: s.default.color, borderColor: s.default.border };
  }
};

function AlertCard({ alert }) {
  const styles = getAlertStyle(alert.type);

  return (
    <article style={{ ...s.alertCard, borderLeftColor: styles.borderColor }}>
      <div style={s.alertCardHeader}>
        <span style={s.alertCardIcon}>{styles.icon}</span>
        <h3 style={{ ...s.alertType, color: styles.color }}>{alert.type}</h3>
      </div>
      
      <div style={s.alertCardContent}>
        <p style={s.alertMessage}>{alert.message}</p>
        <div style={s.alertTime}>{new Date(alert.time).toLocaleString()}</div>
      </div>
      
      <button style={s.alertActionButton}>Details →</button>
    </article>
  );
}

// --- Main Component ---
export default function Alerts() {
  const [caseId, setCaseId] = useState("");
  const { data, loading, error } = useApi(
    caseId ? `/alerts/${caseId}` : null,
    { enabled: Boolean(caseId) }
  );

  const alerts = data || [];
  const hasData = alerts.length > 0;

  return (
    <div style={s.page}>
      <PageSection title="Live Alerts">
        <div style={s.alertControls}>
          <input
            placeholder="Enter Case ID (e.g., 1001)"
            value={caseId}
            onChange={(e) => setCaseId(e.target.value)}
            style={s.alertInput}
          />
        </div>

        {/* State Feedback Area */}
        <div style={s.feedbackArea}>
          {!caseId && <p style={s.infoText}> Provide a Case ID to fetch real-time alerts.</p>}
          {loading && <p style={s.loadingText}> Fetching alerts...</p>}
          {error && <p style={s.errorText}> Unable to load alerts. Check Case ID or API status.</p>}
          {caseId && !loading && !error && !hasData && <p style={s.infoText}> No active alerts found for this Case ID.</p>}
        </div>

        {/* Alert Grid */}
        <div style={s.alertGrid}>
          {alerts.map((alert) => (
            <AlertCard key={alert.id} alert={alert} />
          ))}
        </div>
      </PageSection>
    </div>
  );
}

// --- Stylesheet (s) ---
const s = {
  // Global Page Style (Dark Theme)
  page: {
    background: "#0f172a", 
    minHeight: "100vh",
    padding: "30px",
    color: "#e5e7eb",
  },
  
  // Controls & Input
  alertControls: {
    marginBottom: "20px",
  },
  alertInput: {
    width: "300px",
    padding: "12px 15px",
    borderRadius: "8px",
    border: "1px solid #334155",
    backgroundColor: "#1e293b",
    color: "#e5e7eb",
    fontSize: "16px",
    outline: "none",
    transition: "border 0.2s",
  },
  
  // Feedback States
  feedbackArea: {
    minHeight: "40px",
    marginBottom: "20px",
  },
  infoText: { color: "#94a3b8", fontSize: "14px" },
  loadingText: { color: "#38bdf8", fontSize: "14px", fontWeight: "bold" },
  errorText: { 
    color: "#fca5a5", 
    backgroundColor: "#450a0a",
    padding: "10px",
    borderRadius: "8px",
    border: "1px solid #7f1d1d",
    fontSize: "14px"
  },

  // Alert Grid Layout
  alertGrid: {
    display: "grid",
    gridTemplateColumns: "repeat(auto-fill, minmax(320px, 1fr))",
    gap: "20px",
  },
  
  // Alert Card Styling
  alertCard: {
    backgroundColor: "#1e293b",
    padding: "20px",
    borderRadius: "10px",
    borderLeft: "5px solid", // Used for color coding
    display: "flex",
    flexDirection: "column",
    gap: "15px",
    boxShadow: "0 4px 12px rgba(0, 0, 0, 0.2)",
    transition: "transform 0.2s, box-shadow 0.2s",
  },
  alertCardHeader: {
    display: "flex",
    alignItems: "center",
    gap: "10px",
    borderBottom: "1px solid #334155",
    paddingBottom: "10px",
  },
  alertCardIcon: {
    fontSize: "20px",
    lineHeight: "1",
  },
  alertType: {
    fontSize: "14px",
    fontWeight: "700",
    letterSpacing: "0.5px",
    margin: 0,
    textTransform: "uppercase",
  },
  alertCardContent: {
    flexGrow: 1,
  },
  alertMessage: {
    fontSize: "16px",
    fontWeight: "500",
    margin: "0 0 10px 0",
    color: "#e5e7eb",
  },
  alertTime: {
    fontSize: "12px",
    color: "#64748b",
  },
  alertActionButton: {
    alignSelf: "flex-end",
    padding: "8px 12px",
    backgroundColor: "#020617",
    color: "#93c5fd",
    border: "none",
    borderRadius: "6px",
    cursor: "pointer",
    fontSize: "13px",
    fontWeight: "600",
    transition: "background-color 0.2s",
  },

  // Type-specific colors
  critical: { bg: "#450a0a", color: "#fca5a5", border: "#ef4444" }, // Red
  security: { bg: "#065f46", color: "#6ee7b7", border: "#10b981" }, // Green
  info:     { bg: "#1e3a8a", color: "#93c5fd", border: "#3b82f6" }, // Blue
  default:  { bg: "#1e293b", color: "#e5e7eb", border: "#94a3b8" },
};