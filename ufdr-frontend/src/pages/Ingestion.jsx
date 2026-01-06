import { useState, useMemo } from "react";
import PageSection from "../components/PageSection";

// --- Helper Functions ---

// Determines status color/style based on content
const getStatusStyle = (status) => {
  if (status.includes("Uploading") || status.includes("Processing")) {
    // Sky Blue for Loading (Kept from previous update)
    return { ...s.statusBase, ...s.statusLoading }; 
  }
  if (status.includes("failed") || status.includes("error") || status.includes("logged in")) {
    return { ...s.statusBase, ...s.statusError };
  }
  // This handles the success message, like "6 files uploaded, 0 failed"
  return { ...s.statusBase, ...s.statusSuccess };
};

// Formats bytes into a human-readable string (KB, MB, GB)
const formatFileSize = (bytes) => {
  if (bytes === 0) return '0 Bytes';
  const k = 1024;
  const sizes = ['Bytes', 'KB', 'MB', 'GB', 'TB'];
  const i = Math.floor(Math.log(bytes) / Math.log(k));
  return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
};

// --- Main Component ---
export default function Ingestion() {
  const [files, setFiles] = useState([]);
  const [caseId, setCaseId] = useState("");
  const [caseName, setCaseName] = useState("");
  const [status, setStatus] = useState("");
  
  // Logic for validation and button state
  const isExistingCase = Boolean(caseId);
  const isNewCase = !caseId && caseName;
  const isFormValid = files.length > 0 && (isExistingCase || isNewCase);


  // Calculate total file size only when the files array changes
  const totalFileSize = useMemo(() => {
    return files.reduce((acc, file) => acc + file.size, 0);
  }, [files]);
  
  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!isFormValid) {
      setStatus("Please select files and provide either a Case ID or a new Case Name.");
      return;
    }
    
    setStatus("Uploading...");

    const token = localStorage.getItem("accessToken");
    if (!token) {
      setStatus("Upload failed: You are not logged in.");
      return;
    }

    const formData = new FormData();
    files.forEach((f) => formData.append("files", f));

    const params = new URLSearchParams();
    if (caseId) params.append("case_id", caseId);
    if (isNewCase) params.append("case_name", caseName);

    try {
      const res = await fetch(
        `http://localhost:8000/api/v1/ingestion/upload?${params}`,
        {
          method: "POST",
          headers: {
            Authorization: `Bearer ${token}`, // Added Authorization header
          },
          body: formData,
        }
      );

      if (!res.ok) {
        // Attempt to parse JSON error first, fall back to text
        let errorMessage = `Server responded with status ${res.status}.`;
        try {
            const errorData = await res.json();
            errorMessage = errorData.detail || errorData.message || errorMessage;
        } catch {
            const errorText = await res.text();
            errorMessage = errorText || errorMessage;
        }
        throw new Error(errorMessage);
      }

      const data = await res.json();
      setStatus(data.message || "Upload completed successfully.");
      
      // Clear inputs on success
      setFiles([]);
      setCaseId("");
      setCaseName("");
    } catch (err) {
      setStatus(`Upload failed: ${err.message || 'Network error'}`);
    }
  };


  return (
    <div style={s.page}>
      <PageSection title="UFDR Multi-JSON Upload">
        
        <form onSubmit={handleSubmit} style={s.formGrid}>
          
          {/* File Input and Drop Area */}
          <label htmlFor="file-upload" style={s.fileLabel}>
            <input
              id="file-upload"
              type="file"
              multiple
              onChange={(e) => setFiles(Array.from(e.target.files))}
              required
              style={s.fileInput} // Hidden file input
            />
            <div style={s.fileDropArea}>
              <span style={s.fileDropText}>Click or Drag</span>
              Select or drag UFDR JSON files here.
            </div>
          </label>

          {/* Case ID / Case Name Inputs */}
          <div style={s.inputGroup}>
            <input
            placeholder="Existing Case ID (numeric)"
            value={caseId}
            onChange={(e) => {
            const value = e.target.value;
            if (/^\d*$/.test(value)) setCaseId(value); // only allow digits
            }}
            style={s.textInput}
            disabled={Boolean(caseName)}
          />

            <div style={s.inputSeparator}>OR</div>
            <input
              placeholder="New Case Name"
              value={caseName}
              onChange={(e) => setCaseName(e.target.value)}
              style={s.textInput}
              disabled={Boolean(caseId)} 
            />
          </div>

          {/* Submit Button */}
          <button 
            type="submit" 
            style={{ ...s.submitButton, opacity: isFormValid ? 1 : 0.6 }} 
            disabled={!isFormValid || status.includes("Uploading") || status.includes("Processing")}
          >
            {status.includes("Uploading") || status.includes("Processing") ? "Processing..." : "Upload & Start Ingestion"}
          </button>
        </form>

        {/* File List and Summary */}
        {files.length > 0 && (
          <div style={s.fileListContainer}>
            <h3 style={s.fileListTitle}>Files Ready for Upload ({files.length})</h3>
            <div style={s.fileListSummary}>
              <span style={s.fileListSummaryItem}>Case Action: {isExistingCase ? `Append to Case ${caseId}` : (isNewCase ? `Create New Case: ${caseName}` : 'Select Case Info')}</span>
              <span style={s.fileListSummaryItem}>Total Size: {formatFileSize(totalFileSize)}</span>
            </div>
            <div style={s.fileList}>
              {files.map((f, index) => (
                <div key={index} style={s.fileListItem}>
                  <span style={s.fileName}>{f.name}</span>
                  <span style={s.fileSize}>{formatFileSize(f.size)}</span>
                </div>
              ))}
            </div>
            <button 
              onClick={() => setFiles([])} 
              style={s.clearButton}
            >
              Clear All Files
            </button>
          </div>
        )}

        {/* Status Message */}
        {status && <p style={getStatusStyle(status)}>{status}</p>}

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
  
  // Form Layout - CENTERING
  formGrid: {
    display: "flex",
    flexDirection: "column",
    gap: "20px",
    maxWidth: "800px", 
    margin: '0 auto', // Centers the form block
    padding: "20px",
    backgroundColor: "#1e293b",
    borderRadius: "12px",
    border: "1px solid #334155",
  },
  
  // File Drop Area
  fileLabel: {
    cursor: "pointer",
  },
  fileInput: {
    display: "none",
  },
  fileDropArea: {
    border: "2px dashed #475569",
    borderRadius: "8px",
    padding: "30px",
    textAlign: "center",
    backgroundColor: "#0f172a",
    color: "#94a3b8",
    transition: "border-color 0.2s",
    fontSize: "16px",
    fontWeight: "500",
  },
  // Replaced fileDropIcon with fileDropText
  fileDropText: {
    display: "block",
    fontSize: "20px", // Slightly smaller than an icon might be
    marginBottom: "10px",
    color: "#93c5fd",
    fontWeight: "bold",
  },
  
  // Text Inputs
  inputGroup: {
    display: "flex",
    gap: "10px",
    alignItems: "center",
  },
  textInput: {
    flex: 1,
    padding: "12px 15px",
    borderRadius: "8px",
    border: "1px solid #475569",
    backgroundColor: "#0f172a",
    color: "#e5e7eb",
    fontSize: "16px",
    outline: "none",
    transition: "border 0.2s",
  },
  inputSeparator: {
    color: "#64748b",
    fontSize: "14px",
    fontWeight: "bold",
  },
  
  // Submit Button
  submitButton: {
    padding: "15px 20px",
    backgroundColor: "#10b981", 
    color: "#0f172a",
    border: "none",
    borderRadius: "8px",
    fontSize: "18px",
    fontWeight: "bold",
    cursor: "pointer",
    transition: "background-color 0.2s, opacity 0.2s",
  },
  
  // File List
  fileListContainer: {
    marginTop: "20px",
    padding: "20px",
    backgroundColor: "#1e293b",
    borderRadius: "12px",
    maxWidth: "800px",
    margin: '0 auto', 
    border: "1px solid #334155",
  },
  fileListTitle: {
    fontSize: "18px",
    color: "#93c5fd",
    marginBottom: "10px",
    borderBottom: "1px solid #334155",
    paddingBottom: "10px",
  },
  fileListSummary: {
    display: "flex",
    justifyContent: "space-between",
    marginBottom: "15px",
    fontSize: "14px",
    color: "#64748b",
  },
  fileListSummaryItem: {
    color: "#e5e7eb",
  },
  fileList: {
    maxHeight: "200px",
    overflowY: "auto",
    marginBottom: "15px",
  },
  fileListItem: {
    display: "flex",
    justifyContent: "space-between",
    padding: "8px 0",
    borderBottom: "1px dashed #334155",
    fontSize: "14px",
  },
  fileName: {
    color: "#e5e7eb",
    overflow: "hidden",
    textOverflow: "ellipsis",
    whiteSpace: "nowrap",
    maxWidth: "80%",
  },
  fileSize: {
    color: "#64748b",
  },
  clearButton: {
    padding: "8px 15px",
    backgroundColor: "transparent",
    color: "#ef4444", 
    border: "1px solidrgb(23, 149, 207)",
    borderRadius: "6px",
    cursor: "pointer",
    fontSize: "14px",
  },
  
  // Status Styling
  statusBase: {
    marginTop: "20px",
    padding: "15px",
    borderRadius: "8px",
    fontWeight: "bold",
    maxWidth: "800px",
    margin: '0 auto', 
  },
  statusLoading: {
    backgroundColor: "#075985", // Darker Sky Blue background (for Uploading/Processing)
    color: "#e0f7ff", // Light Sky Blue/White text
  },
  statusError: {
    backgroundColor: "#7f1d1d",
    color: "#fecaca",
  },
  // UPDATED: Changed from green (statusSuccess) to a primary blue color for success/completion
  statusSuccess: {
    backgroundColor: "#1e40af", // Primary Blue background
    color: "#bfdbfe", // Light Blue text
  }
};  