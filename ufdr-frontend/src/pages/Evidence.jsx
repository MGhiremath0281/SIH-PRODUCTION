import { useParams, useNavigate } from "react-router-dom";
import { useEffect, useState } from "react";
import PageSection from "../components/PageSection";
import { get } from "../services/apiClient";

export default function Evidence() {
  const { caseId } = useParams();
  const navigate = useNavigate();

  const [manualCaseId, setManualCaseId] = useState("");
  const [evidence, setEvidence] = useState([]);
  const [loading, setLoading] = useState(false);

  const finalCaseId = caseId || manualCaseId;

  useEffect(() => {
    if (!caseId) return;
    loadEvidence(caseId);
  }, [caseId]);

  const loadEvidence = async (id) => {
    if (!id) return;

    setLoading(true);
    try {
      const data = await get(`/evidence/case/${id}`);
      setEvidence(data || []);
    } catch {
      setEvidence([]);
    } finally {
      setLoading(false);
    }
  };

  const handleSearch = () => {
    if (!manualCaseId.trim()) return;
    navigate(`/evidence/${manualCaseId}`);
  };

  // ✅ ONLY SEVERITY COLOR LOGIC
  const getCardStyle = (severity) => {
    const sev = (severity || "").toUpperCase();

    if (sev === "HIGH") {
      return {
        background: "#3b0d0d",
        border: "#ef4444",
      };
    }

    return {
      background: "#020617",
      border: "#1f2937",
    };
  };

  return (
    <PageSection title="Case Evidence">

      {/* ✅ FULL WIDTH CARD FOR CASE SEARCH */}
      {!caseId && (
        <div
          style={{
            width: "100%",
            background: "#020617",
            padding: "24px",
            borderRadius: "14px",
            borderLeft: "6px solid #2563eb",
            marginBottom: "25px",
            boxShadow: "0 6px 20px rgba(0,0,0,0.4)",
          }}
        >
          <h3 style={{ marginBottom: "16px", color: "#e5e7eb" }}>
            Enter Case ID
          </h3>

          <div style={{ display: "flex", gap: "12px" }}>
            <input
              placeholder="Enter Case ID"
              value={manualCaseId}
              onChange={(e) => setManualCaseId(e.target.value)}
              style={{
                flex: 1,
                padding: "14px",
                borderRadius: "8px",
                border: "1px solid #1e293b",
                background: "#020617",
                color: "#e5e7eb",
                fontSize: "15px",
              }}
            />

            <button
              onClick={handleSearch}
              style={{
                padding: "14px 24px",
                borderRadius: "8px",
                border: "none",
                background: "#2563eb",
                color: "white",
                fontWeight: "700",
                cursor: "pointer",
              }}
            >
              Load Evidence
            </button>
          </div>
        </div>
      )}

      {caseId && (
        <p style={{ marginBottom: 14, color: "#94a3b8" }}>
          Showing Evidence for Case ID: <b>{caseId}</b>
        </p>
      )}

      {loading && <p>Loading evidence…</p>}

      {!loading && evidence.length === 0 && finalCaseId && (
        <p>No evidence found.</p>
      )}

      {/* ✅ EVIDENCE CARDS */}
      <div style={{ display: "grid", gap: "16px" }}>
        {evidence.map((item) => {
          const sev = (item.severity || "UNKNOWN").toUpperCase();
          const isHigh = sev === "HIGH";
          const colors = getCardStyle(sev);

          return (
            <div
              key={item.id}
              style={{
                background: colors.background,
                color: "#e5e7eb",
                padding: "20px",
                borderRadius: "14px",
                borderLeft: `6px solid ${colors.border}`,
                boxShadow: "0 6px 16px rgba(0,0,0,0.5)",
              }}
            >
              <div style={{ display: "flex", justifyContent: "space-between" }}>
                <h3 style={{ margin: 0 }}>{sev}</h3>

                {/* ✅ ONLY SHOW BADGE IF HIGH */}
                {isHigh && (
                  <span
                    style={{
                      background: "#ef4444",
                      color: "#fff",
                      padding: "5px 12px",
                      borderRadius: "20px",
                      fontSize: "12px",
                      fontWeight: "bold",
                    }}
                  >
                    HIGH
                  </span>
                )}
              </div>

              <p style={{ marginTop: "12px" }}>
                <strong>Keyword:</strong> {item.keyword || "N/A"}
              </p>

              <p>{item.content}</p>

              <small style={{ opacity: 0.8 }}>
                {item.time
                  ? new Date(item.time).toLocaleString()
                  : "Unknown time"}
              </small>
            </div>
          );
        })}
      </div>
    </PageSection>
  );
}
