import { useState } from "react";
import PageSection from "../components/PageSection";
import { get } from "../services/apiClient"; 

// --- Centralized Table Structure Definition ---

/**
 * Defines the headers and corresponding data keys for each type of result array.
 * You can easily modify, add, or remove data types here.
 */
const QUERY_RESULT_MAP = {
    chats: {
        title: "Chats",
        headers: ["Timestamp", "Sender", "Receiver", "Platform", "Message"],
        keys: ["timestamp", "sender", "receiver", "platform", "text"] 
    },
    calls: {
        title: "Calls",
        headers: ["Timestamp", "Direction", "Target Number", "Duration"],
        keys: ["timestamp", "direction", "target", "duration"] 
    },
    media: {
        title: "Media Files",
        headers: ["Date Created", "Filename", "Type", "Size"],
        keys: ["date_created", "filename", "type", "size"] 
    },
    // Add more types here (e.g., contacts, evidence) as needed:
    // contacts: {
    //     title: "Contacts Found",
    //     headers: ["Name", "Phone", "Email"],
    //     keys: ["name", "phone", "email"]
    // }
};

// --- Helper Components for Rendering Tables ---

/**
 * Renders a single table based on the defined map structure.
 */
function ResultTable({ title, data, headers, keys }) {
  if (!data || data.length === 0) return null;

  return (
    <div style={s.tableContainer}>
      <h4 style={s.tableTitle}>{title} ({data.length})</h4>
      <table style={s.table}>
        <thead style={s.tableHead}>
          <tr>
            {headers.map((header) => (
              <th key={header} style={s.tableHeaderCell}>{header}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {data.map((item, index) => (
            <tr key={index} style={s.tableRow}>
              {keys.map((key) => (
                <td key={key} style={s.tableCell}>{item[key]}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

/**
 * Main component to process and render all query results based on QUERY_RESULT_MAP.
 */
function QueryResultsDisplay({ result }) {
    if (!result || !result.data) return null;

    const dataSections = Object.keys(QUERY_RESULT_MAP);
    
    // Check if any section has results
    const hasResults = dataSections.some(key => result.data[key] && result.data[key].length > 0);

    return (
        <div style={s.resultContainer}>
            <h3 style={s.resultTitle}>Query Summary</h3>
            
            <div style={s.summaryBox}>
                <span>Case ID: **{result.case_id}**</span>
                <span>Query: **"{result.query}"**</span>
                <span>Total Findings: **{result.total_results}**</span>
            </div>

            {hasResults ? (
                dataSections.map((key) => {
                    const map = QUERY_RESULT_MAP[key];
                    const data = result.data[key];

                    if (data && data.length > 0) {
                        return <ResultTable key={key} title={map.title} data={data} headers={map.headers} keys={map.keys} />;
                    }
                    return null;
                })
            ) : (
                <p style={s.infoText}>No specific data results found in chats, calls, or media.</p>
            )}
        </div>
    );
}


// --- Main QueryPage Component ---
export default function QueryPage() {
  const [caseId, setCaseId] = useState("");
  const [query, setQuery] = useState("");
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError(null);
    setLoading(true);
    setResult(null);

    if (!caseId || !query) {
      setError("Please provide both a Case ID and a query.");
      setLoading(false);
      return;
    }

    try {
      const data = await get(`/query/search?case_id=${caseId}&q=${encodeURIComponent(query)}`);
      setResult(data);
    } catch (err) {
      setError(`Query failed: ${err.message || "Network error"}`);
    } finally {
      setLoading(false);
    }
  };

  const isFormValid = Boolean(caseId) && Boolean(query);

  return (
    <div style={s.page}>
      <PageSection title="Natural Language Query">
        
        <form onSubmit={handleSubmit} style={s.formGrid}>
          
          <input
            style={s.textInput}
            placeholder="Enter Case ID (Required)"
            value={caseId}
            onChange={(e) => setCaseId(e.target.value)}
            required
          />
          <textarea
            style={s.queryInput}
            placeholder="Enter your natural language query (e.g., 'What were the last five messages sent by the suspect?')"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            required
            rows={4}
          />
          
          <button 
            style={s.submitButton} 
            disabled={loading || !isFormValid}
          >
            {loading ? "Searching..." : "Search Case Data"}
          </button>
        </form>

        {/* Status Area */}
        <div style={s.statusArea}>
          {loading && <p style={s.loadingText}>Executing query against Case ID **{caseId}**...</p>}
          {error && <p style={s.errorText}>Error: {error}</p>}
        </div>

        {/* Result Display Component */}
        {result && <QueryResultsDisplay result={result} />}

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
    transition: "border 0.2s",
};

const s = {
  // Global Page Style (Dark Theme)
  page: {
    background: "#0f172a", 
    minHeight: "100vh",
    padding: "30px",
    color: "#e5e7eb",
  },
  
  // Form Layout - CENTERING
  formGrid: {
    display: "flex",
    flexDirection: "column",
    gap: "20px",
    maxWidth: "900px", 
    margin: '0 auto', 
    padding: "25px",
    backgroundColor: "#1e293b",
    borderRadius: "12px",
    border: "1px solid #334155",
  },
  
  // Text Inputs
  textInput: {
    ...baseInputStyles,
  },
  queryInput: {
    ...baseInputStyles,
    resize: "vertical", 
    minHeight: "100px",
    fontFamily: "inherit",
  },
  
  // Submit Button
  submitButton: {
    padding: "15px 20px",
    backgroundColor: "#3b82f6", 
    color: "#0f172a",
    border: "none",
    borderRadius: "8px",
    fontSize: "18px",
    fontWeight: "bold",
    cursor: "pointer",
    transition: "background-color 0.2s, opacity 0.2s",
  },
  
  // Status Area
  statusArea: {
    minHeight: "40px",
    margin: "20px auto 0 auto",
    maxWidth: "900px",
  },
  loadingText: { 
    color: "#93c5fd", 
    fontSize: "14px", 
    fontWeight: "bold" 
  },
  errorText: { 
    color: "#fca5a5", 
    backgroundColor: "#450a0a",
    padding: "10px",
    borderRadius: "8px",
    border: "1px solid #7f1d1d",
    fontSize: "14px",
    fontWeight: "bold",
  },
  infoText: {
    color: "#94a3b8", 
    padding: "20px",
    fontSize: "16px",
    textAlign: "center",
  },

  // Result Display Container
  resultContainer: {
    marginTop: "20px",
    maxWidth: "900px",
    margin: '20px auto', 
    backgroundColor: "#1e293b",
    borderRadius: "12px",
    border: "1px solid #334155",
    padding: "20px",
  },
  resultTitle: {
    fontSize: "20px",
    color: "#93c5fd",
    marginBottom: "15px",
    borderBottom: "1px solid #334155",
    paddingBottom: "10px",
    margin: 0,
  },
  summaryBox: {
    display: 'flex',
    justifyContent: 'space-between',
    padding: '10px 0',
    marginBottom: '20px',
    color: '#94a3b8',
    fontSize: '14px',
    borderBottom: '1px solid #1e293b',
  },

  // Table Styles
  tableContainer: {
    marginBottom: '30px',
    border: '1px solid #334155',
    borderRadius: '8px',
    overflow: 'hidden',
  },
  tableTitle: {
    fontSize: "16px",
    color: "#e5e7eb",
    backgroundColor: "#0f172a",
    padding: "10px 15px",
    margin: 0,
    fontWeight: 'bold',
  },
  table: {
    width: '100%',
    borderCollapse: 'collapse',
    backgroundColor: '#1e293b',
  },
  tableHead: {
    backgroundColor: '#334155',
  },
  tableHeaderCell: {
    padding: '10px 15px',
    textAlign: 'left',
    color: '#e5e7eb',
    fontSize: '13px',
    borderBottom: '1px solid #334155',
    textTransform: 'uppercase',
  },
  tableRow: {
    borderBottom: '1px solid #334155',
    transition: 'background-color 0.2s',
  },
  tableCell: {
    padding: '10px 15px',
    textAlign: 'left',
    color: '#e5e7eb',
    fontSize: '14px',
    // Limit chat text height
    maxHeight: '40px',
    overflow: 'hidden',
    textOverflow: 'ellipsis',
    whiteSpace: 'nowrap',
  },
};