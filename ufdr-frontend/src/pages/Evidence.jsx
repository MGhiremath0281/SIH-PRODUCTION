import React, { useEffect, useState } from "react";
import axios from "axios";
import { FileText, Save } from "lucide-react";

const API_BASE = "http://127.0.0.1:8000/api/v1";

export default function Evidence() {
  const [caseIdInput, setCaseIdInput] = useState("");
  const [caseId, setCaseId] = useState(null);
  const [evidenceList, setEvidenceList] = useState([]);
  const [active, setActive] = useState(null);
  const [status, setStatus] = useState("");
  const [notes, setNotes] = useState("");

  // =============================
  // Load Saved Evidence for Case
  // =============================
  const loadEvidence = async (cid) => {
    try {
      const res = await axios.get(`${API_BASE}/evidence/list/${cid}`);
      setEvidenceList(res.data.evidence || []);
      setActive(null);
      setStatus("");
    } catch (err) {
      console.error(err);
      setStatus("Failed to load evidence.");
    }
  };

  useEffect(() => {
    if (caseId) loadEvidence(caseId);
  }, [caseId]);

  const handleLoad = () => {
    const id = Number(caseIdInput);
    if (!id) return setStatus("Enter a valid Case ID");
    setCaseId(id);
  };

  // =============================
  // Save annotation as new evidence
  // =============================
  const handleSaveNoteSelection = async () => {
    if (!active) {
      setStatus("Select an evidence entry first.");
      return;
    }

    try {
      const payload = {
        case_id: Number(active.case_id),
        ufdr_id: active.ufdr_id || null,
        query_text: active.query_text || "Manual annotation",
        sql_raw: active.sql_raw,
        sql_final: active.sql_final,
        result_rows: active.result_rows,
        selected_rows: active.selected_rows || [],
        notes,
      };

      const res = await axios.post(`${API_BASE}/evidence/save-analysis`, payload);

      setStatus("Saved successfully. Refreshing...");
      setNotes("");
      loadEvidence(caseId);
    } catch (err) {
      console.error(err);
      setStatus("Failed to save annotation.");
    }
  };

  return (
    <div style={{ display: "flex", height: "calc(100vh - 60px)", color: "#fff" }}>
      {/* LEFT PANE */}
      <div style={{ width: 320, background: "#111", padding: 16, overflowY: "auto" }}>
        <h3 style={{ display: "flex", alignItems: "center", gap: 8 }}>
          <FileText /> Saved Evidence
        </h3>

        <div style={{ marginBottom: 12 }}>
          <input
            placeholder="Case ID"
            value={caseIdInput}
            onChange={(e) => setCaseIdInput(e.target.value)}
            style={{
              width: "100%",
              padding: 8,
              borderRadius: 6,
              background: "#0b0b0b",
              border: "1px solid #333",
              color: "#fff",
            }}
          />
          <button
            onClick={handleLoad}
            style={{
              marginTop: 8,
              width: "100%",
              padding: 10,
              background: "#007bff",
              borderRadius: 6,
              color: "#fff",
            }}
          >
            Load Evidence
          </button>
        </div>

        {/* Evidence List */}
        {evidenceList.length === 0 ? (
          <div style={{ color: "#aaa" }}>No evidence for this case.</div>
        ) : (
          evidenceList.map((item) => (
            <div
              key={item.id}
              onClick={() => setActive(item)}
              style={{
                padding: 10,
                marginBottom: 8,
                borderRadius: 6,
                background: active?.id === item.id ? "rgba(0,123,255,0.2)" : "#0f0f0f",
                cursor: "pointer",
              }}
            >
              <div style={{ fontWeight: 700 }}>Evidence #{item.id}</div>
              <div style={{ fontSize: 12, color: "#ccc" }}>{item.query_text}</div>
              <div style={{ fontSize: 11, color: "#888" }}>{item.created_at}</div>
            </div>
          ))
        )}
      </div>

      {/* RIGHT PANE */}
      <div style={{ flex: 1, padding: 20, overflowY: "auto" }}>
        {active ? (
          <>
            <h2>Evidence #{active.id}</h2>

            <p>
              <b>Case:</b> {active.case_id} &nbsp;&nbsp;
              <b>UFDR:</b> {active.ufdr_id ?? "—"}
            </p>
            <p>
              <b>Query:</b> {active.query_text}
            </p>

            {/* Table */}
            <h4>Result Rows</h4>
            <div style={{ overflowX: "auto", background: "#0d0d0d", padding: 12, borderRadius: 6 }}>
              <table style={{ width: "100%", borderCollapse: "collapse" }}>
                <thead>
                  <tr>
                    {Object.keys(active.result_rows?.[0] || {}).map((col) => (
                      <th
                        key={col}
                        style={{ padding: 8, textAlign: "left", borderBottom: "1px solid #333" }}
                      >
                        {col}
                      </th>
                    ))}
                  </tr>
                </thead>

                <tbody>
                  {active.result_rows?.map((row, i) => (
                    <tr key={i}>
                      {Object.values(row).map((v, x) => (
                        <td key={x} style={{ padding: 8, borderBottom: "1px solid #222" }}>
                          {String(v)}
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            {/* Notes */}
            <h4 style={{ marginTop: 18 }}>Add Notes</h4>
            <textarea
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              rows={5}
              style={{
                width: "100%",
                background: "#0b0b0b",
                padding: 10,
                borderRadius: 6,
                color: "#fff",
              }}
            />

            <div style={{ marginTop: 12 }}>
              <button
                onClick={handleSaveNoteSelection}
                style={{
                  padding: "10px 14px",
                  background: "#00aaff",
                  borderRadius: 6,
                  color: "#fff",
                  display: "flex",
                  alignItems: "center",
                  gap: 6,
                }}
              >
                <Save /> Save Annotation
              </button>
              <span style={{ marginLeft: 12, color: "#bbb" }}>{status}</span>
            </div>
          </>
        ) : (
          <div style={{ color: "#aaa", marginTop: 60 }}>Select a saved evidence entry.</div>
        )}
      </div>
    </div>
  );
}
