import React, { useEffect, useState } from "react";
import axios from "axios";
import { FileText, Save, FilePlus2 } from "lucide-react";

const API_BASE = "http://127.0.0.1:8000/api/v1";

export default function Evidence() {
  const [caseIdInput, setCaseIdInput] = useState("");
  const [caseId, setCaseId] = useState(null);
  const [evidenceList, setEvidenceList] = useState([]);
  const [active, setActive] = useState(null);
  const [status, setStatus] = useState("");
  const [notes, setNotes] = useState("");

  // Selected rows for new evidence creation
  const [selectedRows, setSelectedRows] = useState([]);

  const loadEvidence = async (cid) => {
    if (!cid) return;
    try {
      const res = await axios.get(`${API_BASE}/evidence/list/${Number(cid)}`);
      setEvidenceList(res.data.evidence || []);
      setActive(null);
      setSelectedRows([]);
      setNotes("");
    } catch (err) {
      console.error(err);
      setStatus("Failed to load evidence.");
    }
  };

  useEffect(() => {
    if (caseId !== null) {
      loadEvidence(caseId);
    }
  }, [caseId]);

  const handleLoad = () => {
    const n = Number(caseIdInput);
    if (!n || Number.isNaN(n)) {
      setStatus("Enter a valid numeric Case ID.");
      return;
    }
    setCaseId(n);
    setStatus("");
  };

  // ------------------------------------------
  // SELECT / UNSELECT A ROW
  // ------------------------------------------
  const toggleRow = (row) => {
    const rowStr = JSON.stringify(row);
    const exists = selectedRows.some((r) => JSON.stringify(r) === rowStr);

    if (exists) {
      setSelectedRows(selectedRows.filter((r) => JSON.stringify(r) !== rowStr));
    } else {
      setSelectedRows([...selectedRows, row]);
    }
  };

  // ------------------------------------------
  // Save selected rows + notes as NEW evidence
  // ------------------------------------------
  const handleSaveNoteSelection = async () => {
    if (!active) {
      setStatus("Select an evidence item to annotate.");
      return;
    }

    if (selectedRows.length === 0) {
      setStatus("Select at least one row to add to report.");
      return;
    }

    try {
      const payload = {
        case_id: Number(active.case_id),
        ufdr_id: active.ufdr_id ? Number(active.ufdr_id) : null,
        query_text: active.query_text || "Manual Annotation",
        sql_raw: "",
        sql_final: "",
        result_rows: [], // we no longer store full table
        selected_rows: selectedRows,
        notes: notes || "",
      };

      const res = await axios.post(`${API_BASE}/evidence/save-analysis`, payload);

      if (res.data && res.data.analysis_id) {
        setStatus(`Saved evidence (ID: ${res.data.analysis_id})`);
        loadEvidence(caseId);
        setSelectedRows([]);
        setNotes("");
      } else {
        setStatus("Save failed.");
      }
    } catch (err) {
      console.error(err);
      setStatus("Error saving evidence.");
    }
  };

  return (
    <div style={{ display: "flex", height: "calc(100vh - 60px)", color: "#fff" }}>
      {/* ---------------- LEFT SIDEBAR ---------------- */}
      <div style={{ width: 320, background: "#111", padding: 16, overflowY: "auto" }}>
        <h3 style={{ display: "flex", alignItems: "center", gap: 8 }}>
          <FileText /> Case Evidence
        </h3>

        <div style={{ marginBottom: 12 }}>
          <input
            placeholder="Case ID (numeric)"
            value={caseIdInput}
            onChange={(e) => setCaseIdInput(e.target.value)}
            style={{
              width: "100%",
              padding: 8,
              borderRadius: 6,
              border: "1px solid #333",
              background: "#0b0b0b",
              color: "#fff",
            }}
          />
          <button
            onClick={handleLoad}
            style={{
              marginTop: 8,
              width: "100%",
              padding: 10,
              borderRadius: 6,
              background: "#007bff",
              color: "#fff",
            }}
          >
            Load Case Evidence
          </button>
        </div>

        <div>
          {evidenceList.length === 0 ? (
            <div style={{ color: "#aaa" }}>No evidence for this case.</div>
          ) : (
            evidenceList.map((it) => (
              <div
                key={it.id}
                onClick={() => {
                  setActive(it);
                  setSelectedRows([]);
                  setNotes("");
                }}
                style={{
                  padding: 10,
                  marginBottom: 8,
                  background: active?.id === it.id ? "rgba(0,123,255,0.15)" : "#0f0f0f",
                  borderRadius: 6,
                  cursor: "pointer",
                }}
              >
                <div style={{ fontWeight: 700 }}>Evidence #{it.id}</div>
                <div style={{ fontSize: 12, color: "#ccc" }}>{it.query_text}</div>
                <div style={{ fontSize: 11, color: "#888" }}>{it.created_at}</div>
              </div>
            ))
          )}
        </div>
      </div>

      {/* ---------------- RIGHT PANEL ---------------- */}
      <div style={{ flex: 1, padding: 20, overflowY: "auto" }}>
        {active ? (
          <>
            <h2>Evidence #{active.id}</h2>
            <p>
              <b>Case:</b> {active.case_id} &nbsp; <b>UFDR:</b>{" "}
              {active.ufdr_id ?? "—"}
            </p>
            <p>
              <b>Query:</b> {active.query_text}
            </p>

            {/* ---------------- DATA TABLE ---------------- */}
            <h4>Click rows to select them for report</h4>
            <div
              style={{
                overflowX: "auto",
                background: "#0d0d0d",
                padding: 12,
                borderRadius: 6,
              }}
            >
              <table
                style={{
                  width: "100%",
                  borderCollapse: "collapse",
                  color: "#fff",
                }}
              >
                <thead>
                  <tr>
                    {Object.keys(active.result_rows[0] || {}).map((c) => (
                      <th
                        key={c}
                        style={{
                          textAlign: "left",
                          padding: 8,
                          borderBottom: "1px solid #333",
                        }}
                      >
                        {c}
                      </th>
                    ))}
                  </tr>
                </thead>

                <tbody>
                  {active.result_rows.map((r, idx) => {
                    const isSelected = selectedRows.some(
                      (sr) => JSON.stringify(sr) === JSON.stringify(r)
                    );

                    return (
                      <tr
                        key={idx}
                        onClick={() => toggleRow(r)}
                        style={{
                          background: isSelected
                            ? "rgba(0,123,255,0.35)"
                            : "transparent",
                          cursor: "pointer",
                        }}
                      >
                        {Object.values(r).map((v, i) => (
                          <td
                            key={i}
                            style={{
                              padding: 8,
                              borderBottom: "1px solid #222",
                            }}
                          >
                            {String(v)}
                          </td>
                        ))}
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>

            {/* ---------------- NOTES ---------------- */}
            <h4 style={{ marginTop: 18 }}>Remarks (will appear in report)</h4>
            <textarea
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              rows={5}
              style={{
                width: "100%",
                padding: 10,
                background: "#0b0b0b",
                color: "#fff",
                borderRadius: 6,
              }}
            />

            {/* ---------------- SAVE BUTTON ---------------- */}
            <div style={{ marginTop: 12 }}>
              <button
                onClick={handleSaveNoteSelection}
                style={{
                  padding: "10px 14px",
                  borderRadius: 6,
                  background: "#00cc44",
                  color: "#fff",
                  display: "inline-flex",
                  gap: 8,
                  alignItems: "center",
                }}
              >
                <FilePlus2 /> Add Selected Evidence to Report
              </button>

              <span style={{ marginLeft: 12, color: "#ccc" }}>
                {status}
              </span>
            </div>
          </>
        ) : (
          <div style={{ color: "#aaa", marginTop: 60 }}>
            Select an evidence entry from the left to inspect and add to the report.
          </div>
        )}
      </div>
    </div>
  );
}
