// Crosscase.jsx
import React, {
  useState,
  useEffect,
  useRef,
  forwardRef,
  useImperativeHandle,
} from "react";
import { Network } from "vis-network/standalone"; // npm install vis-network

/* ============== CONFIG ============== */
// Set base path that points to your API mount (no trailing slash)
const API_PREFIX = "/api/v1/crosscase"; // change only if your API base differs

const ANALYSIS_ACTIONS = [
  {
    id: "similarity",
    label: "AI Report",
    path: "/ai-report",
    method: "POST",
    resultKey: "ai_report_data",
    btn: "danger",
  },
  {
    id: "chat-similarity",
    label: "Chat Similarity",
    path: "/chat-similarity", // we'll special-case this in handleAnalysis
    method: "POST",
    resultKey: "chat_similarity_analysis",
    btn: "primary",
  },
  {
    id: "contact-overlap",
    label: "Contact Overlap",
    path: "/contacts/overlap",
    method: "POST",
    resultKey: "contact_overlap",
    btn: "warning",
  },
  {
    id: "network-graph",
    label: "Network Graph",
    path: "/network-graph",
    method: "POST",
    resultKey: "network_graph",
    btn: "info",
  },
];

const NODE_STYLE_MAP = {
  ufdr: {
    color: { background: "#2b6cff", border: "#0e3a8a" },
    shape: "dot",
    size: 12,
  },
  phone: {
    color: { background: "#ffb86b", border: "#b36b00" },
    shape: "box",
    size: 16,
  },
  email: {
    color: { background: "#ff6b6b", border: "#8a1f1f" },
    shape: "square",
    size: 16,
  },
  name: {
    color: { background: "#3ddc97", border: "#0f7a53" },
    shape: "star",
    size: 20,
  },
  domain: {
    color: { background: "#a78bfa", border: "#50307a" },
    shape: "triangle",
    size: 12,
  },
  default: {
    color: { background: "#6c757d", border: "#343a40" },
    shape: "dot",
    size: 10,
  },
};

/* ============== STYLE CONSTANTS ============== */
// small button used in graph toolbar
const miniBtn = {
  background: "rgba(255,255,255,0.02)",
  color: "#cfe8ff",
  padding: "8px 10px",
  borderRadius: 8,
  border: "1px solid rgba(255,255,255,0.02)",
  cursor: "pointer",
  fontWeight: 700,
};

/* ============== UTIL ============== */

// Build absolute URL for an API path while preventing duplicate prefixes like /api/v1/crosscase/api/v1/crosscase/...
function buildApiUrl(pathOrFull) {
  if (!pathOrFull) return pathOrFull;
  // if absolute, return as-is
  if (/^https?:\/\//i.test(pathOrFull)) return pathOrFull;
  const path = pathOrFull.startsWith("/") ? pathOrFull : "/" + pathOrFull;
  if (path.startsWith(API_PREFIX)) return path;
  return `${API_PREFIX}${path}`;
}

// Robust JSON/text parser
async function parseResponse(response) {
  const ct = response.headers ? response.headers.get("content-type") || "" : "";
  if (ct.includes("application/json")) {
    return await response.json();
  } else {
    const txt = await response.text();
    return { raw_text: txt, status: response.ok ? "success" : "error" };
  }
}

/* ============== Error Boundary ============== */
class ErrorBoundary extends React.Component {
  constructor(props) {
    super(props);
    this.state = { hasError: false, msg: null };
  }
  static getDerivedStateFromError() {
    return { hasError: true };
  }
  componentDidCatch(error) {
    console.error("ErrorBoundary:", error);
    this.setState({ msg: String(error) });
  }
  render() {
    if (this.state.hasError) {
      return (
        <div
          style={{
            padding: 16,
            borderRadius: 8,
            background: "rgba(255,50,50,0.06)",
            color: "#ffdede",
          }}
        >
          <h3>Visualization error</h3>
          <div>{this.state.msg || "Unknown error"}</div>
        </div>
      );
    }
    return this.props.children;
  }
}

/* ============== Vis Network Component (original logic) ============== */
const VisNetworkGraph = forwardRef(({ graphData }, ref) => {
  const containerRef = useRef(null);
  const instanceRef = useRef(null);
  const [physics, setPhysics] = useState(true);

  // Expose imperative controls
  useImperativeHandle(
    ref,
    () => ({
      fit: () => {
        try {
          instanceRef.current && instanceRef.current.fit();
        } catch (e) {}
      },
      stabilize: () => {
        try {
          instanceRef.current &&
            instanceRef.current.stabilize &&
            instanceRef.current.stabilize();
        } catch (e) {}
      },
      togglePhysics: () => {
        try {
          const next = !physics;
          setPhysics(next);
          if (instanceRef.current)
            instanceRef.current.setOptions({ physics: { enabled: next } });
        } catch (e) {}
      },
      redraw: () => {
        try {
          instanceRef.current &&
            instanceRef.current.redraw &&
            instanceRef.current.redraw();
        } catch (e) {}
      },
    }),
    [physics]
  );

  useEffect(() => {
    if (
      !graphData ||
      !Array.isArray(graphData.nodes) ||
      !Array.isArray(graphData.edges)
    )
      return;

    const nodes = graphData.nodes.map((n) => {
      const style = NODE_STYLE_MAP[n.type] || NODE_STYLE_MAP.default;
      return {
        id: n.id,
        label: n.label ?? String(n.id),
        title: `Type: ${n.type}${n.case_id ? " | Case: " + n.case_id : ""}`,
        shape: style.shape,
        color: style.color,
        size: style.size,
        font: { color: "#e6eef8", face: "Inter, system-ui" },
      };
    });

    const edges = graphData.edges.map((e, i) => ({
      id: e.id ?? `${e.source}_${e.target}_${i}`,
      from: e.source,
      to: e.target,
      title: e.relationship ?? "",
      color: { color: "#8b98a6", highlight: "#60a5fa", hover: "#60a5fa" },
      arrows: e.directed
        ? { to: { enabled: true, scaleFactor: 0.6 } }
        : undefined,
      length: e.length ?? 140,
      width: e.weight ? Math.min(6, 1 + e.weight / 2) : 1.6,
      smooth: { enabled: true, type: "dynamic" },
    }));

    const uniqueById = (arr) => {
      const seen = new Set();
      return arr.filter(
        (it) =>
          it &&
          it.id != null &&
          !seen.has(it.id) &&
          (seen.add(it.id), true)
      );
    };

    const uniqNodes = uniqueById(nodes);
    const uniqEdges = uniqueById(edges);

    const data = { nodes: uniqNodes, edges: uniqEdges };

    const options = {
      autoResize: true,
      height: "100%",
      nodes: {
        borderWidth: 2,
        shadow: { enabled: true, color: "rgba(0,0,0,0.6)" },
      },
      edges: {
        color: { inherit: false },
        hoverWidth: 2,
        selectionWidth: 3,
        smooth: { type: "dynamic" },
      },
      physics: {
        enabled: physics,
        stabilization: {
          enabled: true,
          iterations: 600,
          updateInterval: 25,
          fit: true,
        },
        barnesHut: {
          gravitationalConstant: -1600,
          springLength: 110,
          springConstant: 0.05,
          damping: 0.12,
          avoidOverlap: 0.8,
        },
      },
      interaction: {
        hover: true,
        tooltipDelay: 120,
        navigationButtons: true,
        keyboard: true,
        multiselect: true,
        zoomView: true,
      },
      layout: { improvedLayout: true },
    };

    // Destroy previous instance to avoid duplicate additions
    if (instanceRef.current) {
      try {
        instanceRef.current.destroy();
      } catch (e) {}
      instanceRef.current = null;
    }

    try {
      instanceRef.current = new Network(containerRef.current, data, options);
      instanceRef.current.once("stabilizationIterationsDone", () => {
        try {
          instanceRef.current.fit({
            animation: { duration: 450, easingFunction: "easeOutQuad" },
          });
        } catch (e) {}
      });
      instanceRef.current.on("click", (params) => {
        if (params.nodes && params.nodes.length)
          console.debug("vis node click:", params);
      });
    } catch (e) {
      console.error("vis init error:", e);
      throw e;
    }

    return () => {
      if (instanceRef.current) {
        try {
          instanceRef.current.destroy();
        } catch (e) {}
        instanceRef.current = null;
      }
    };
  }, [graphData, physics]);

  return (
    <div
      style={{
        borderRadius: 10,
        overflow: "hidden",
        border: "1px solid rgba(255,255,255,0.04)",
        minHeight: 420,
        background: "linear-gradient(180deg,#061018,#07121a)",
      }}
    >
      <div
        style={{
          display: "flex",
          gap: 12,
          padding: 10,
          borderBottom: "1px solid rgba(255,255,255,0.02)",
          alignItems: "center",
        }}
      >
        <div
          style={{
            display: "flex",
            gap: 12,
            alignItems: "center",
            flexWrap: "wrap",
          }}
        >
          {Object.keys(NODE_STYLE_MAP)
            .filter((k) => k !== "default")
            .map((k) => {
              const s = NODE_STYLE_MAP[k];
              return (
                <div
                  key={k}
                  style={{
                    display: "flex",
                    gap: 8,
                    alignItems: "center",
                    color: "#cfe8ff",
                    fontWeight: 700,
                  }}
                >
                  <div
                    style={{
                      width: 12,
                      height: 12,
                      background: s.color.background,
                      border: `2px solid ${s.color.border}`,
                      borderRadius: 3,
                    }}
                  />
                  <div style={{ fontSize: 13 }}>{k.toUpperCase()}</div>
                </div>
              );
            })}
        </div>
        <div style={{ marginLeft: "auto", display: "flex", gap: 8 }}>
          <button
            onClick={() => tryCall((instance) => instance && instance.fit())}
            style={miniBtn}
          >
            Fit
          </button>
          <button
            onClick={() =>
              tryCall(
                (instance) =>
                  instance && instance.stabilize && instance.stabilize()
              )
            }
            style={miniBtn}
          >
            Stabilize
          </button>
        </div>
      </div>
      <div ref={containerRef} style={{ minHeight: 400, height: 520 }} />
    </div>
  );

  function tryCall(fn) {
    try {
      fn(instanceRef.current);
    } catch (e) {
      console.warn(e);
    }
  }
});

/* ============== Main Component ============== */
export default function Crosscase() {
  // inputs
  const [caseId1, setCaseId1] = useState("");
  const [caseId2, setCaseId2] = useState("");

  // states
  const [isLoading, setIsLoading] = useState(false);
  const [currentStep, setCurrentStep] = useState(1);
  const [error, setError] = useState(null);
  const [connectionHint, setConnectionHint] = useState(null);

  // data
  const [ingestStatus, setIngestStatus] = useState(null);
  const [summaryData, setSummaryData] = useState(null);
  const [loadData, setLoadData] = useState(null);
  const [analysisResults, setAnalysisResults] = useState({});

  // ingestion behavior
  const [ingestMode, setIngestMode] = useState("replace"); // replace | append
  const [ingestedCaseIds, setIngestedCaseIds] = useState([]);

  // refs
  const graphRef = useRef(null);

  // Utility: get numeric IDs
  function getNumericCaseIds() {
    const a = caseId1.trim();
    const b = caseId2.trim();
    const out = [];
    if (a && !isNaN(Number(a))) out.push(Number(a));
    if (b && !isNaN(Number(b))) out.push(Number(b));
    return out;
  }

  // Centralized fetch wrapper
  async function callApi(pathOrFull, body = {}) {
    // pathOrFull is already the final path we want (either /api/... or full http URL)
    const url = pathOrFull;
    console.debug("API CALL ->", url, body);
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 30000); // 30s timeout
    try {
      const resp = await fetch(url, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Accept: "application/json",
        },
        body: JSON.stringify(body),
        signal: controller.signal,
      });
      clearTimeout(timeout);
      const parsed = await parseResponse(resp);
      if (!resp.ok) {
        const errMsg =
          parsed && parsed.error ? parsed.error : `HTTP ${resp.status}`;
        const err = new Error(errMsg);
        err.response = parsed;
        throw err;
      }
      return parsed;
    } catch (err) {
      clearTimeout(timeout);
      console.error("API error:", err);
      throw err;
    }
  }

  // ---------- Ingest (supports replace / append) ----------
  async function handleIngest() {
    setError(null);
    setConnectionHint(null);
    const caseIds = getNumericCaseIds();
    if (caseIds.length !== 2) {
      setError("Enter exactly two numeric case IDs.");
      return;
    }

    const already = new Set(ingestedCaseIds);
    const toIngest =
      ingestMode === "append"
        ? caseIds.filter((id) => !already.has(id))
        : caseIds;

    if (ingestMode === "append" && toIngest.length === 0) {
      await handleLoad(caseIds);
      return;
    }

    setIsLoading(true);
    try {
      const payload = { case_ids: toIngest };
      if (ingestMode === "replace") payload.reset = true;
      const path = buildApiUrl("/ingest/");
      const result = await callApi(path, payload);
      setIngestStatus(result);
      setIngestedCaseIds((prev) => {
        const s = new Set(prev);
        toIngest.forEach((id) => s.add(Number(id)));
        return Array.from(s).sort((a, b) => a - b);
      });
      await handleLoad(caseIds);
      setCurrentStep(3);
    } catch (err) {
      if (err.name === "AbortError")
        setError("Request timed out. Backend may be slow.");
      else setError("Ingest failed: " + (err.message || "unknown"));
      if (
        err.message &&
        (err.message.includes("Failed to fetch") ||
          err.message.includes("NetworkError") ||
          err.message.includes("connection refused"))
      ) {
        setConnectionHint(
          "Backend unreachable — check server, port and CORS/proxy. Try curl to verify."
        );
      }
    } finally {
      setIsLoading(false);
    }
  }

  // ---------- Load (sample + summary) ----------
  async function handleLoad(caseIdsParam) {
    const caseIds = Array.isArray(caseIdsParam)
      ? caseIdsParam
      : getNumericCaseIds();
    if (caseIds.length !== 2) {
      setError("Enter two numeric case IDs first.");
      return;
    }
    setIsLoading(true);
    setError(null);
    try {
      const load = await callApi(buildApiUrl("/load"), { case_ids: caseIds });
      setLoadData(load);
      const summary = await callApi(buildApiUrl("/summary"), {
        case_ids: caseIds,
      });
      setSummaryData(summary);
      setCurrentStep(3);
    } catch (err) {
      setError("Load/Summary failed: " + (err.message || "unknown"));
      setLoadData(null);
      setSummaryData(null);
      setCurrentStep(1);
    } finally {
      setIsLoading(false);
    }
  }

  // ---------- Summary Only (no ingest) ----------
  async function handleSummaryOnly() {
    setError(null);
    await handleLoad(getNumericCaseIds());
  }

  // ---------- Analysis action ----------
  async function handleAnalysis(action) {
    if (!action) return;
    setError(null);
    setIsLoading(true);
    try {
      const caseIds = getNumericCaseIds();
      if (caseIds.length !== 2)
        throw new Error("Please enter two numeric Case IDs.");

      let path;
      if (action.id === "chat-similarity") {
        // Special-case: backend expects /api/v1/crosscase/api/v1/crosscase/chat-similarity
        path = `${API_PREFIX}${API_PREFIX}/chat-similarity`;
      } else {
        path = buildApiUrl(action.path);
      }

      const result = await callApi(path, { case_ids: caseIds });
      setAnalysisResults((prev) => ({ ...prev, [action.resultKey]: result }));
      if (action.id === "network-graph") {
        setTimeout(() => {
          try {
            graphRef.current && graphRef.current.fit();
          } catch (e) {}
        }, 400);
      }
    } catch (err) {
      setError(`${action.label} failed: ${err.message || "unknown"}`);
    } finally {
      setIsLoading(false);
    }
  }

  // ---------- Download PDF ----------
  function handleDownloadPdf(reportId) {
    try {
      const url = buildApiUrl(`/ai-report/pdf/${reportId}`);
      window.open(url, "_blank");
    } catch (e) {
      console.warn(e);
    }
  }

  // Render helpers
  function renderChatSim(data) {
    if (!data) return <div className="muted">Run Chat Similarity to see pairs.</div>;
    const pairs = Array.isArray(data.pairs) ? data.pairs : data.pairs ?? [];
    if (!pairs || pairs.length === 0)
      return <div className="muted">No similar chat pairs found.</div>;
    return pairs.slice(0, 8).map((p, i) => (
      <div key={i} className="chat-pair">
        <div className="score">{(p.similarity * 100).toFixed(2)}%</div>
        <div className="texts">
          <div className="t1">
            <strong>Text 1:</strong> {truncate(p.text1, 220)}
          </div>
          <div className="t2">
            <strong>Text 2:</strong> {truncate(p.text2, 220)}
          </div>
        </div>
      </div>
    ));
  }

  function renderContactOverlap(data) {
    if (!data || !Array.isArray(data.overlaps) || data.overlaps.length === 0)
      return <div className="muted">No overlaps found.</div>;
    const top = data.overlaps.slice(0, 6);
    const max = Math.max(...top.map((x) => x.count_ufdrs), 1);
    return top.map((o) => (
      <div key={o.phone} className="overlap-item">
        <div
          style={{
            display: "flex",
            justifyContent: "space-between",
            alignItems: "center",
          }}
        >
          <div style={{ fontWeight: 800 }}>{o.phone}</div>
          <div style={{ color: "#94a3b8" }}>{o.count_ufdrs} UFDRs</div>
        </div>
        <div className="bar-bg">
          <div
            className="bar-fill"
            style={{ width: `${(o.count_ufdrs / max) * 100}%` }}
          />
        </div>
        <div className="cases muted">
          Cases: {o.case_ids.join(", ")}
        </div>
      </div>
    ));
  }

  return (
    <div className="app">
      <header className="header">
        <div className="brand">
          <div className="logo">🧭</div>
          <div>
            <div className="title">Crosscase Intelligence</div>
            <div className="subtitle">
              Stable UI — prevent double-ingest • graph fixes
            </div>
          </div>
        </div>
        <div className="header-ops">
          <div className="chip">Step {currentStep}</div>
          <div className="chip">
            Ingested: {ingestedCaseIds.join(", ") || "—"}
          </div>
        </div>
      </header>

      <main className="main">
        <aside className="left">
          <section className="card">
            <h4>1. Input &amp; Ingest</h4>
            <div className="row">
              <input
                placeholder="Case ID 1"
                value={caseId1}
                onChange={(e) => setCaseId1(e.target.value)}
                disabled={isLoading}
              />
              <input
                placeholder="Case ID 2"
                value={caseId2}
                onChange={(e) => setCaseId2(e.target.value)}
                disabled={isLoading}
              />
            </div>

            <div className="row actions">
              <button
                className="btn primary"
                onClick={handleIngest}
                disabled={isLoading}
              >
                {isLoading ? "Working..." : "Start Ingest"}
              </button>
              <button
                className="btn ghost"
                onClick={() => {
                  setCaseId1("");
                  setCaseId2("");
                  setError(null);
                }}
              >
                Reset
              </button>
              <select
                value={ingestMode}
                onChange={(e) => setIngestMode(e.target.value)}
                className="select"
              >
                <option value="replace">Replace (reset)</option>
                <option value="append">Append (only new)</option>
              </select>
            </div>

            <div className="row">
              <button
                className="btn secondary"
                onClick={handleSummaryOnly}
                disabled={isLoading}
              >
                Get Summary Only
              </button>
              <div className="muted">
                Does not ingest — safe to preview.
              </div>
            </div>

            {error && (
              <div className="alert error">
                {error}
                {connectionHint && (
                  <div className="muted">{connectionHint}</div>
                )}
              </div>
            )}
            {ingestStatus && (
              <div className="ingest-ok">
                Ingest OK • processed:{" "}
                {ingestStatus.ufdr_processed ?? "—"}
              </div>
            )}
          </section>

          <section className="card">
            <h4>2. Summary</h4>
            {summaryData ? (
              <div className="summary-grid">
                <div className="stat">
                  <div className="stat-label">Artifacts</div>
                  <div className="stat-value">
                    {summaryData.total_text_artifacts ?? "—"}
                  </div>
                </div>
                <div className="stat">
                  <div className="stat-label">Phones</div>
                  <div className="stat-value">
                    {summaryData.unique_phones ?? 0}
                  </div>
                </div>
                <div className="stat">
                  <div className="stat-label">Emails</div>
                  <div className="stat-value">
                    {summaryData.unique_emails ?? 0}
                  </div>
                </div>
                <div className="stat">
                  <div className="stat-label">Names</div>
                  <div className="stat-value">
                    {summaryData.unique_names ?? 0}
                  </div>
                </div>
              </div>
            ) : (
              <div className="muted">No summary yet.</div>
            )}

            <div>
              <h5>Sample artifacts</h5>
              <div className="samples">
                {loadData?.sample?.slice(0, 5)?.map((it) => (
                  <div key={it.id} className="sample">
                    <div className={`badge ${it.type}`}>{it.type}</div>
                    <div>
                      <div className="muted">ID {it.id}</div>
                      <div className="sample-text">
                        {it.text?.substring(0, 160)}
                      </div>
                    </div>
                  </div>
                )) || <div className="muted">No sample loaded</div>}
              </div>
            </div>
          </section>
        </aside>

        <section className="right">
          <div className="card">
            <h4>3. Analysis</h4>
            <div className="analysis-actions">
              {ANALYSIS_ACTIONS.map((a) => (
                <button
                  key={a.id}
                  className={`btn ${a.btn}`}
                  onClick={() => handleAnalysis(a)}
                  disabled={isLoading || currentStep < 3}
                >
                  {isLoading && a.id === "network-graph"
                    ? "Running..."
                    : a.label}
                </button>
              ))}
            </div>

            <div className="results">
              {/* AI report */}
              {analysisResults.ai_report_data && (
                <div className="result card-small">
                  <div className="result-head">
                    <div className="result-title">AI Report</div>
                    <div className="muted">Summary &amp; scores</div>
                  </div>
                  <div className="scores-row">
                    <div className="score-box">
                      <div className="lbl">Chat</div>
                      <div className="val">
                        {percentSafe(
                          analysisResults.ai_report_data.chat_similarity
                        )}
                      </div>
                    </div>
                    <div className="score-box">
                      <div className="lbl">Entity</div>
                      <div className="val">
                        {percentSafe(
                          analysisResults.ai_report_data.case_similarity
                            ?.entity_similarity
                        )}
                      </div>
                    </div>
                    <div className="score-box">
                      <div className="lbl">Final</div>
                      <div className="val">
                        {percentSafe(
                          analysisResults.ai_report_data.case_similarity
                            ?.final_similarity_score
                        )}
                      </div>
                    </div>
                  </div>
                  <div className="summary-text">
                    {truncate(
                      analysisResults.ai_report_data.summary,
                      380
                    )}
                  </div>
                  <div style={{ marginTop: 8 }}>
                    <button
                      className="btn primary"
                      onClick={() =>
                        handleDownloadPdf(
                          analysisResults.ai_report_data.report_id
                        )
                      }
                    >
                      Download PDF
                    </button>
                  </div>
                </div>
              )}

              {/* Chat similarity */}
              {analysisResults.chat_similarity_analysis && (
                <div className="result card-small">
                  <div className="result-head">
                    <div className="result-title">Chat Similarity</div>
                    <div className="muted">
                      {(analysisResults.chat_similarity_analysis.pairs ??
                        []).length}{" "}
                      pairs
                    </div>
                  </div>
                  <div>
                    {renderChatSim(
                      analysisResults.chat_similarity_analysis
                    )}
                  </div>
                </div>
              )}

              {/* Contact overlap */}
              {analysisResults.contact_overlap && (
                <div className="result card-small">
                  <div className="result-head">
                    <div className="result-title">Contact Overlap</div>
                    <div className="muted">
                      {(analysisResults.contact_overlap.overlaps ?? [])
                        .length}{" "}
                      overlaps
                    </div>
                  </div>
                  <div>
                    {renderContactOverlap(
                      analysisResults.contact_overlap
                    )}
                  </div>
                </div>
              )}
            </div>
          </div>

          {/* Graph (full width) */}
          {analysisResults.network_graph && (
            <div className="card">
              <div
                style={{
                  display: "flex",
                  justifyContent: "space-between",
                  alignItems: "center",
                  marginBottom: 8,
                }}
              >
                <div>
                  <div className="result-title">Network Graph</div>
                  <div className="muted">
                    Interactive — drag, zoom, click nodes
                  </div>
                </div>
                <div style={{ display: "flex", gap: 8 }}>
                  <button
                    className="btn ghost"
                    onClick={() =>
                      graphRef.current && graphRef.current.fit()
                    }
                  >
                    Fit
                  </button>
                  <button
                    className="btn ghost"
                    onClick={() =>
                      graphRef.current &&
                      graphRef.current.stabilize &&
                      graphRef.current.stabilize()
                    }
                  >
                    Stabilize
                  </button>
                  <button
                    className="btn ghost"
                    onClick={() =>
                      graphRef.current &&
                      graphRef.current.togglePhysics &&
                      graphRef.current.togglePhysics()
                    }
                  >
                    Toggle Physics
                  </button>
                </div>
              </div>

              <ErrorBoundary>
                <VisNetworkGraph
                  ref={graphRef}
                  graphData={analysisResults.network_graph}
                />
              </ErrorBoundary>
            </div>
          )}
        </section>
      </main>

      <footer className="footer muted">
        Tip: Use "Get Summary Only" to check stats without ingest. If
        endpoints 404, inspect console — the component logs exact request
        URLs.
      </footer>

      {/* ========== Styles ========== */}
      <style>{`
        :root { --bg: #07121a; --panel: rgba(255,255,255,0.02); --muted: #94a3b8; --primary: #60a5fa; --accent: #ffb86b; }
        .app { min-height: 100vh; background: linear-gradient(180deg,#03060a,var(--bg)); color: #e6eef8; font-family: Inter, system-ui, -apple-system; padding: 20px; }
        .header { display:flex; justify-content:space-between; align-items:center; margin-bottom:18px; }
        .brand { display:flex; gap:12px; align-items:center; }
        .logo { width:46px; height:46px; border-radius:10px; display:flex; align-items:center; justify-content:center; background:linear-gradient(180deg,#0ea5e9,#2563eb); font-size:18px; }
        .title { font-size:1.1rem; font-weight:800; color:#cfe8ff; }
        .subtitle { color: var(--muted); font-size:0.9rem; }
        .chip { padding:6px 10px; border-radius:999px; background: rgba(255,255,255,0.02); color: #9fb7e9; font-weight:700; }
        main.main { display:grid; grid-template-columns: 360px 1fr; gap: 18px; align-items:start; }
        aside.left { display:flex; flex-direction:column; gap:12px; }
        section.right { display:flex; flex-direction:column; gap:12px; }
        .card { background: linear-gradient(180deg, rgba(255,255,255,0.01), rgba(255,255,255,0.005)); border-radius:12px; padding:14px; border:1px solid var(--panel); box-shadow: 0 12px 28px rgba(2,6,23,0.6); }
        .card-small { padding:10px; border-radius:10px; background: rgba(255,255,255,0.01); border:1px solid rgba(255,255,255,0.02); margin-bottom: 10px; }
        h4 { margin:0 0 8px 0; color:#cfe8ff; }
        .row { display:flex; gap:8px; margin-bottom:8px; align-items:center; }
        input { flex:1; padding:10px 12px; border-radius:8px; background: rgba(255,255,255,0.015); border:1px solid rgba(255,255,255,0.03); color: #e6eef8; }
        .actions { align-items:center; }
        .btn { padding:8px 12px; border-radius:8px; font-weight:800; cursor:pointer; border:none; }
        .btn.primary { background: linear-gradient(180deg,var(--primary),#2563eb); color:#041022; }
        .btn.secondary { background: rgba(255,255,255,0.02); color:#cfe8ff; border:1px solid rgba(255,255,255,0.03); }
        .btn.ghost { background: transparent; color:#cfe8ff; border:1px solid rgba(255,255,255,0.03); }
        .btn.primary:disabled, .btn.ghost:disabled { opacity:0.6; cursor:not-allowed; }
        .btn.info { background:#0ea5e9; color:#041022; }
        .btn.warning { background:#f97316; color:#041022; }
        .btn.danger { background:#ef4444; color:#041022; }
        .select { padding:8px 10px; border-radius:8px; background: rgba(255,255,255,0.02); color:#e6eef8; border:1px solid rgba(255,255,255,0.03); }
        .muted { color: var(--muted); }
        .alert.error { padding:10px; border-radius:8px; background: rgba(255,100,100,0.05); color:#ffdede; margin-top:8px; }
        .ingest-ok { margin-top:8px; color:#cfe8ff; font-weight:700; }

        .summary-grid { display:grid; grid-template-columns: repeat(2,1fr); gap:8px; margin-bottom:8px; }
        .stat { padding:10px; border-radius:8px; background: rgba(255,255,255,0.01); border:1px solid rgba(255,255,255,0.02); }
        .stat-label { color: var(--muted); font-size:0.9rem; }
        .stat-value { font-weight:800; font-size:1.3rem; color:#cfe8ff; }

        .samples { display:flex; flex-direction:column; gap:8px; margin-top:8px; max-height:220px; overflow:auto; }
        .sample { display:flex; gap:8px; align-items:flex-start; }
        .badge { padding:6px 8px; border-radius:8px; font-weight:800; color:#041022; }
        .badge.ufdr { background:#2b6cff; } .badge.phone { background:#ffb86b; } .badge.email { background:#ff6b6b; } .badge.name { background:#3ddc97; } .badge.domain { background:#a78bfa; }
        .sample-text { color:#cfe8ff; }

        .analysis-actions { display:flex; gap:8px; flex-wrap:wrap; margin-bottom:12px; }
        .results { display:grid; grid-template-columns: minmax(0, 1fr); gap:12px; }
        @media (min-width: 1180px) { .results { grid-template-columns: repeat(2, minmax(0, 1fr)); } }

        .result { padding:10px; border-radius:10px; background: rgba(255,255,255,0.01); border:1px solid rgba(255,255,255,0.02); }
        .result-head { display:flex; justify-content:space-between; align-items:center; margin-bottom:8px; }
        .result-title { font-weight:800; color:#cfe8ff; }
        .scores-row { display:flex; gap:8px; margin-top:8px; }
        .score-box { padding:8px; border-radius:8px; background: rgba(255,255,255,0.01); text-align:center; min-width:80px; }
        .lbl { color: var(--muted); font-weight:800; }
        .val { font-weight:900; color:#cfe8ff; font-size:1.05rem; }

        .chat-pair { padding:10px; border-radius:8px; border:1px solid rgba(255,255,255,0.02); margin-bottom:8px; display:flex; gap:12px; }
        .chat-pair .score { font-weight:900; color:#cfe8ff; min-width:72px; }
        .chat-pair .texts { color: var(--muted); }

        .overlap-item { padding:10px; border-radius:8px; margin-bottom:8px; border:1px solid rgba(255,255,255,0.02); }
        .bar-bg { height:12px; background: rgba(255,255,255,0.02); border-radius:8px; overflow:hidden; margin-top:6px; }
        .bar-fill { height:100%; background: linear-gradient(90deg,#ffb86b,#ff7b00); }

        footer.footer { margin-top:18px; color: var(--muted); }

        .card-small { margin-bottom:6px; }

        @media (max-width: 980px) {
          main.main { grid-template-columns: 1fr; }
        }
      `}</style>
    </div>
  );
}

/* ============== Helpers ============== */
function truncate(s, n = 120) {
  if (!s) return "";
  return s.length > n ? s.slice(0, n) + "..." : s;
}
function percentSafe(v) {
  if (v == null || isNaN(Number(v))) return "—";
  return `${(Number(v) * 100).toFixed(2)}%`;
}
