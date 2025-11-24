// src/pages/QueryPage.jsx
import React, { useState } from "react";
import { aiQuery } from "../api/client.js";

const QueryPage = () => {
  const [query, setQuery] = useState("weapon");
  const [ufdrId, setUfdrId] = useState("");
  const [sender, setSender] = useState("");
  const [results, setResults] = useState([]);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const handleRunQuery = async (e) => {
    e.preventDefault();
    setError("");
    setResults([]);
    setLoading(true);

    try {
      const data = await aiQuery(query, ufdrId || undefined, sender || undefined, 100);
      setResults(data.results || []);
    } catch (err) {
      console.error(err);
      setError("Query failed. Check backend logs or access rights.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="page">
      <div className="page-header">
        <h1 className="page-title">AI Text Query</h1>
        <p className="page-subtitle">
          Ask questions like “crypto payments”, “foreign numbers”, or “gun delivery” and
          let the engine expand to semantically related patterns.
        </p>
      </div>

      <form className="form" onSubmit={handleRunQuery}>
        <div className="form-row">
          <label className="form-label" style={{ flex: 2 }}>
            Query
            <input
              className="form-input"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder='e.g. "weapon", "crypto", "hawala", "foreign number"...'
            />
          </label>

          <label className="form-label" style={{ flex: 1 }}>
            UFDR ID (optional)
            <input
              className="form-input"
              value={ufdrId}
              onChange={(e) => setUfdrId(e.target.value)}
            />
          </label>

          <label className="form-label" style={{ flex: 1 }}>
            Sender (optional)
            <input
              className="form-input"
              value={sender}
              onChange={(e) => setSender(e.target.value)}
              placeholder="+91..."
            />
          </label>
        </div>

        {error && <div className="form-error">{error}</div>}

        <button className="btn btn-primary" type="submit" disabled={loading}>
          {loading ? "Running query..." : "Run Query"}
        </button>
      </form>

      <div>
        <h3 style={{ marginTop: "1rem", fontSize: "1rem" }}>Results</h3>
        {loading ? (
          <p className="card-subtitle">Processing query...</p>
        ) : results.length === 0 ? (
          <p className="card-subtitle">No results yet. Try refining your query.</p>
        ) : (
          <ul className="result-list">
            {results.map((r) => (
              <li key={r.id} className="result-item">
                <div style={{ display: "flex", justifyContent: "space-between" }}>
                  <span>
                    <b>ID:</b> {r.id}
                  </span>
                  {r.risk_tags && r.risk_tags.length > 0 && (
                    <span className="badge badge-danger">
                      {r.risk_tags.join(", ")}
                    </span>
                  )}
                </div>
                <div className="result-meta-line">
                  <b>Timestamp:</b> {r.timestamp || "Unknown"}
                </div>
                <div style={{ marginTop: "0.25rem" }}>
                  <b>Text:</b> {r.text}
                </div>
                {r.entities && (
                  <div className="result-meta-line" style={{ marginTop: "0.25rem" }}>
                    <b>Entities:</b>{" "}
                    {Object.entries(r.entities)
                      .filter(([_, arr]) => Array.isArray(arr) && arr.length > 0)
                      .map(([key, arr]) => `${key}: ${arr.join(" | ")}`)
                      .join("; ") || "None"}
                  </div>
                )}
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  );
};

export default QueryPage;
