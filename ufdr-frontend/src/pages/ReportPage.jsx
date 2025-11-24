// src/pages/ReportPage.jsx
import React, { useState } from "react";
import { generateReport } from "../api/client.js";

const ReportPage = () => {
  const [ufdrId, setUfdrId] = useState("");
  const [query, setQuery] = useState("");
  const [result, setResult] = useState(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const handleGenerate = async (e) => {
    e.preventDefault();
    setError("");
    setResult(null);

    if (!ufdrId) {
      setError("UFDR ID is mandatory to generate a report.");
      return;
    }

    setLoading(true);
    try {
      const data = await generateReport(parseInt(ufdrId, 10), query || "");
      setResult(data);
    } catch (err) {
      console.error(err);
      setError("Failed to generate report. Check backend logs / permissions.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="page">
      <div className="page-header">
        <h1 className="page-title">Generate Report</h1>
        <p className="page-subtitle">
          Generate TXT + PDF reports for a specific UFDR, with risk-tagged sections and
          entity summaries. Optionally filter by keyword.
        </p>
      </div>

      <form className="form" onSubmit={handleGenerate}>
        <div className="form-row">
          <label className="form-label" style={{ flex: 1 }}>
            UFDR ID
            <input
              className="form-input"
              value={ufdrId}
              onChange={(e) => setUfdrId(e.target.value)}
            />
          </label>

          <label className="form-label" style={{ flex: 2 }}>
            Filter query (optional)
            <input
              className="form-input"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder='e.g. "crypto", "weapon" – leave empty to include all chats'
            />
          </label>
        </div>

        {error && <div className="form-error">{error}</div>}

        <button className="btn btn-primary" type="submit" disabled={loading}>
          {loading ? "Generating..." : "Generate Report"}
        </button>
      </form>

      {result && (
        <div className="card" style={{ marginTop: "1rem" }}>
          <div className="card-title">Report generated</div>
          <div className="card-subtitle">
            These files are stored on the backend server. For SIH demo, open them
            directly in the reports directory.
          </div>
          <div style={{ marginTop: "0.5rem" }}>
            <b>Status:</b> {result.status}
          </div>
          <div className="mono" style={{ marginTop: "0.25rem" }}>
            TXT: {result.report_txt}
          </div>
          <div className="mono" style={{ marginTop: "0.25rem" }}>
            PDF: {result.report_pdf}
          </div>
        </div>
      )}
    </div>
  );
};

export default ReportPage;
