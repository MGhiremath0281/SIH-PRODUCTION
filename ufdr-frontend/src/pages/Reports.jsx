import { useState, useEffect } from "react";
import PageSection from "../components/PageSection";

export default function Reports() {
  const [caseId, setCaseId] = useState("");
  const [recentReports, setRecentReports] = useState([]);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState(null);
  const [caseIdFocused, setCaseIdFocused] = useState(false);
  const [successMessage, setSuccessMessage] = useState(null);

  // --- Data and Storage Logic ---

  // Load saved recent downloads from localStorage
  useEffect(() => {
    const stored = localStorage.getItem("recentReports");
    if (stored) {
      setRecentReports(JSON.parse(stored));
    }
  }, []);

  // Save recent downloads
  const saveRecent = (reports) => {
    setRecentReports(reports);
    localStorage.setItem("recentReports", JSON.stringify(reports));
  };

  // --- Download Handler ---
  const handleDownload = async () => {
    const trimmedCaseId = caseId.trim();
    if (!trimmedCaseId) {
      setError("Please enter a valid Case ID.");
      setSuccessMessage(null);
      return;
    }

    setIsLoading(true);
    setError(null);
    setSuccessMessage(null);

    try {
      const token = localStorage.getItem("accessToken");
      if (!token) {
        throw new Error("Authentication required. Please log in.");
      }

      const response = await fetch(
        `http://localhost:8000/api/v1/reports/case/${trimmedCaseId}/pdf`,
        {
          method: "GET",
          headers: {
            Authorization: `Bearer ${token}`,
            Accept: "application/pdf",
          },
        }
      );

      if (!response.ok) {
        let errorMessage = `Server responded with status ${response.status}.`;
        try {
          const errorText = await response.text();
          errorMessage = errorText || errorMessage;
        } catch {
          // Ignore if reading text fails
        }
        throw new Error(errorMessage);
      }

      const blob = await response.blob();
      const url = window.URL.createObjectURL(blob);

      // Trigger file download
      const a = document.createElement("a");
      a.href = url;
      a.download = `case_${trimmedCaseId}_report.pdf`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      window.URL.revokeObjectURL(url); // Clean up memory

      setSuccessMessage(`Report for Case ID ${trimmedCaseId} downloaded successfully.`);

      // Save to recent downloads (limit to 5)
      const updated = [
        {
          id: Date.now(),
          caseId: trimmedCaseId,
          date: new Date().toLocaleString(),
        },
        ...recentReports.filter(r => r.caseId !== trimmedCaseId), // Prevent duplicates
      ].slice(0, 5);

      saveRecent(updated);
    } catch (err) {
      setError(err.message);
    } finally {
      setIsLoading(false);
    }
  };

  // --- Rendering ---
  return (
    <div style={s.page}>
      <PageSection title="Case Report Generation">

        {/* Download Section */}
        <div style={s.sectionContainer}>
          <h3 style={s.sectionTitle}>Download Case Report (PDF)</h3>

          <div style={s.downloadForm}>
            <input
              type="text"
              value={caseId}
              onChange={(e) => setCaseId(e.target.value)}
              onFocus={() => setCaseIdFocused(true)}
              onBlur={() => setCaseIdFocused(false)}
              placeholder="Enter Case ID (e.g., CASE-2025-123)"
              style={{ ...s.textInput, ...(caseIdFocused && s.textInputFocused) }}
            />

            <button
              onClick={handleDownload}
              disabled={isLoading || !caseId.trim()}
              style={{ ...s.submitButton, opacity: isLoading || !caseId.trim() ? 0.6 : 1 }}
              onMouseOver={(e) => e.currentTarget.style.backgroundColor = !isLoading && caseId.trim() ? '#0d9488' : e.currentTarget.style.backgroundColor}
              onMouseOut={(e) => e.currentTarget.style.backgroundColor = !isLoading && caseId.trim() ? '#10b981' : e.currentTarget.style.backgroundColor}
            >
              {isLoading ? "Downloading..." : "Generate & Download PDF"}
            </button>
          </div>
          
          {/* Status Message Area */}
          <div style={s.statusArea}>
            {error && <div style={s.errorText}>Error: {error}</div>}
            {successMessage && <div style={s.successText}>{successMessage}</div>}
          </div>
        </div>
        
        <hr style={s.divider} />

        {/* Recent Downloads Section */}
        <div style={s.sectionContainer}>
          <h3 style={s.sectionTitle}>Recent Downloads</h3>

          {recentReports.length === 0 ? (
            <p style={s.infoText}>No recent reports downloaded yet.</p>
          ) : (
            <ul style={s.list}>
              {recentReports.map((r) => (
                <li
                  key={r.id}
                  style={s.listItem}
                  onMouseOver={(e) => e.currentTarget.style.backgroundColor = s.listItemHover.backgroundColor}
                  onMouseOut={(e) => e.currentTarget.style.backgroundColor = s.listItem.backgroundColor}
                >
                  <span style={s.listItemCaseId}>Case ID: {r.caseId}</span>
                  <span style={s.listItemDate}>{r.date}</span>
                  <span style={s.listItemAction}>
                    <button 
                        onClick={() => setCaseId(r.caseId)} 
                        style={s.recentButton}
                        onMouseOver={(e) => e.currentTarget.style.backgroundColor = '#60a5fa'}
                        onMouseOut={(e) => e.currentTarget.style.backgroundColor = '#3b82f6'}
                        title="Load this Case ID into the download field"
                    >
                        Load ID
                    </button>
                  </span>
                </li>
              ))}
            </ul>
          )}
        </div>
      </PageSection>
    </div>
  );
}

// --- Stylesheet (s) ---

// Define the core input styling separately for reuse
const baseInputStyles = {
    padding: "12px 15px",
    borderRadius: "8px",
    border: "1px solid #475569",
    backgroundColor: "#0f172a",
    color: "#e5e7eb",
    fontSize: "16px",
    outline: "none",
    transition: "border 0.2s, box-shadow 0.2s",
};

const s = {
  // Global Page Style (Dark Theme)
  page: {
    background: "#0f172a", 
    minHeight: "100vh",
    padding: "30px",
    color: "#e5e7eb",
    fontFamily: 'Arial, sans-serif',
  },
  
  // Section Centering Container
  sectionContainer: {
    // UPDATED: Increased maxWidth to 900px
    maxWidth: "900px", 
    margin: '0 auto', 
    padding: "25px",
    backgroundColor: "#1e293b",
    borderRadius: "12px",
    boxShadow: "0 4px 10px rgba(0, 0, 0, 0.3)",
    marginBottom: "30px",
  },
  sectionTitle: {
    fontSize: "20px",
    color: "#93c5fd",
    marginBottom: "20px",
    borderBottom: "1px solid #334155",
    paddingBottom: "10px",
    margin: 0,
    fontWeight: '600',
  },

  // Download Form
  downloadForm: {
    display: 'flex',
    gap: '15px',
    alignItems: 'center',
    marginBottom: '20px',
  },
  
  // Text Input
  textInput: {
    ...baseInputStyles,
    flexGrow: 1, 
  },
  textInputFocused: {
    borderColor: "#60a5fa", 
    boxShadow: "0 0 0 2px rgba(96, 165, 250, 0.5)", 
  },
  
  // Submit Button
  submitButton: {
    padding: "12px 20px",
    backgroundColor: "#10b981", 
    color: "#0f172a",
    border: "none",
    borderRadius: "8px",
    fontSize: "16px",
    fontWeight: "bold",
    cursor: "pointer",
    transition: "background-color 0.2s, opacity 0.2s",
    flexShrink: 0, 
  },
  
  // Status Area
  statusArea: {
    minHeight: "20px",
    marginTop: "10px",
  },
  errorText: { 
    color: "#fca5a5", 
    backgroundColor: "#450a0a",
    padding: "10px",
    borderRadius: "6px",
    border: "1px solid #7f1d1d",
    fontSize: "14px",
    fontWeight: "bold",
  },
  successText: {
    color: "#a7f3d0",
    backgroundColor: "#065f46",
    padding: "10px",
    borderRadius: "6px",
    border: "1px solid #10b981",
    fontSize: "14px",
    fontWeight: "bold",
  },
  infoText: {
    color: "#94a3b8", 
    padding: "10px 0",
    fontSize: "14px",
    textAlign: "center",
  },
  divider: {
    borderColor: '#334155',
    margin: '40px auto',
    // UPDATED: Matched divider width to card width
    maxWidth: '900px', 
  },

  // Recent Downloads List
  list: {
    listStyle: "none", 
    padding: 0, 
    margin: 0,
    border: '1px solid #334155',
    borderRadius: '6px',
    overflow: 'hidden',
  },
  listItem: {
    backgroundColor: "#27344a",
    padding: "12px 15px",
    borderBottom: "1px solid #334155",
    display: "flex",
    justifyContent: "space-between",
    alignItems: "center",
    transition: 'background-color 0.2s',
  },
  listItemHover: {
    backgroundColor: "#334155",
  },
  listItemCaseId: {
    color: "#e5e7eb",
    fontWeight: "600",
    fontSize: "15px",
    flexGrow: 1,
  },
  listItemDate: {
    fontSize: "12px", 
    color: "#94a3b8",
    marginRight: "20px",
    flexShrink: 0,
  },
  listItemAction: {
    flexShrink: 0,
  },
  recentButton: {
    padding: "6px 12px",
    fontSize: "12px",
    borderRadius: "4px",
    backgroundColor: "#3b82f6",
    color: "#fff",
    border: "none",
    cursor: "pointer",
    transition: "background-color 0.2s",
  }
};