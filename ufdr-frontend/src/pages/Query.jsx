import React, { useState, useCallback, useMemo } from "react";
import axios from "axios";
import {
    AreaChart, Area, BarChart, Bar,
    CartesianGrid, XAxis, YAxis, Tooltip, Legend,
    ResponsiveContainer,
} from "recharts";

// --- Custom Hook for Status Messages ---
const useStatus = () => {
    const [message, setMessage] = useState(null);

    const showStatus = useCallback((text, type = 'info') => {
        setMessage({ text, type });
        setTimeout(() => setMessage(null), 5000);
    }, []);

    return { message, showStatus };
};

// Component for a single section/card
const QuerySection = ({ title, children, isTall = false }) => (
    <div className="card" style={isTall ? { flexGrow: 1, height: '100%', display: 'flex', flexDirection: 'column' } : {}}>
        <h2 className="card-title">{title}</h2>
        {children}
    </div>
);

// Define aesthetic colors for charts (Light Green/Teal Palette)
const CHART_COLORS = [
    '#8BC34A', // Light Green (Primary action/success color)
    '#00BCD4', // Teal Cyan (Primary data/code color)
    '#FFEB3B', // Yellow (Fallback, if needed)
];

// --- Business Logic Helper (UNMODIFIED) ---
const processGraphData = (rows) => {
    if (!rows || rows.length === 0) return [];

    // Find keys for charting
    const numericKey = Object.keys(rows[0] || {}).find(
        (k) => !isNaN(Number(rows[0][k])) && rows[0][k] !== null
    );

    const categoricalKey = Object.keys(rows[0] || {}).find(
        (k) => isNaN(Number(rows[0][k])) && rows[0][k] !== null
    );

    if (!numericKey) return [];

    let gd = rows.map((row, i) => ({
        index: categoricalKey ? row[categoricalKey] : i + 1,
        value: Number(row[numericKey]),
        name: numericKey.toUpperCase().replace(/_/g, ' ')
    }));

    // Aggregation for Bar Charts
    if (categoricalKey) {
        const aggregatedData = gd.reduce((acc, item) => {
            acc[item.index] = (acc[item.index] || 0) + item.value;
            return acc;
        }, {});

        gd = Object.keys(aggregatedData).map(key => ({
            index: key,
            value: aggregatedData[key],
            name: numericKey.toUpperCase().replace(/_/g, ' ')
        })).sort((a, b) => b.value - a.value)
        .slice(0, 20); // Limit categories
    }

    return gd;
};


export default function AdvancedForensicQuery() {
    // Backend endpoint
    const API = "http://localhost:8000/api/v1/query";

    // --- STATES ---
    const [caseId, setCaseId] = useState("");
    const [caseValid, setCaseValid] = useState(false);
    const [caseDetails, setCaseDetails] = useState(null);
    const [ufdrId, setUfdrId] = useState("");
    const [ufdrFiles, setUfdrFiles] = useState([]);
    const [question, setQuestion] = useState("");
    const [sqlFinal, setSqlFinal] = useState("");
    const [rows, setRows] = useState([]);
    const [columns, setColumns] = useState([]);
    const [loading, setLoading] = useState(false);
    // --- For Evidence Saving ---
    const [selectedRows, setSelectedRows] = useState([]);
    const [notes, setNotes] = useState("");


    const { message, showStatus } = useStatus();

    // --- Memoized graph data to prevent infinite re-renders ---
    const graphData = useMemo(() => processGraphData(rows), [rows]);

    // --------------------------------------------------
    // 1. LOAD CASE DETAILS + UFDR FILES
    // --------------------------------------------------
    const loadCase = useCallback(async () => {
        if (!caseId.trim()) {
            showStatus("Please enter a Case ID.", 'error');
            return;
        }

        setLoading(true);
        setCaseValid(false);
        setCaseDetails(null);
        setUfdrFiles([]);
        setRows([]); // Clear previous results when loading a new case

        try {
            const list = await axios.get(`${API}/cases`);
            const ids = list.data.cases.map(c => String(c?.id));

            if (!ids.includes(caseId)) {
                showStatus(`Case ID ${caseId} Not Found.`, 'error');
                setLoading(false);
                return;
            }

            const detail = await axios.get(
                `http://localhost:8000/api/v1/query/cases/${caseId}/details`
            );
            setCaseDetails(detail.data);

            const ufdr = await axios.get(`${API}/cases/${caseId}/ufdr-files`);
            // Ensure ufdr_files is an array, defaulting to an empty array if not present
            setUfdrFiles(ufdr.data.ufdr_files || []);

            setCaseValid(true);
            showStatus(`Case ${caseId} Loaded Successfully.`, 'success');

        } catch (err) {
            console.error("Case loading error:", err);
            showStatus("Error loading case. Check backend connectivity.", 'error');
        } finally {
            setLoading(false);
        }
    }, [caseId, showStatus]);

    // --------------------------------------------------
    // 2. RUN AI QUERY
    // --------------------------------------------------
    const runQuery = useCallback(async () => {
        if (!caseValid) return showStatus("Validate the case ID first.", 'error');
        if (!question.trim()) return showStatus("Enter a question for the AI.", 'error');

        setLoading(true);
        setSqlFinal("");
        setRows([]);
        setColumns([]);

        try {
            const payload = {
                case_id: caseId,
                ufdr_id: ufdrId || null,
                question,
            };

            const res = await axios.post(`${API}/ai-query`, payload);

            const { sql_final, result } = res.data;
            const { rows: resultRows, columns: resultColumns } = result;

            setSqlFinal(sql_final);
            setRows(resultRows);
            setColumns(resultColumns);

            if (resultRows.length > 0) {
                // --- Graph Data Generation (Using the dedicated function) ---
                const gd = processGraphData(resultRows);

                // Find the numeric key for status message (safely accessed)
                const numericKey = Object.keys(resultRows[0] || {}).find(
                    (k) => !isNaN(Number(resultRows[0][k])) && resultRows[0][k] !== null
                );

                if (gd.length > 0) {
                    showStatus(`Query successful. ${resultRows.length} rows returned. Data charted based on '${numericKey}'.`, 'success');
                } else {
                    showStatus(`Query successful. ${resultRows.length} rows returned. No suitable numeric data found for charting.`, 'info');
                }
            } else {
                showStatus("Query executed successfully, but returned no results.", 'info');
            }
        } catch (e) {
            console.error("Query failed:", e);
            showStatus("AI Query failed. Check the server or your question.", 'error');
        }

        setLoading(false);
    }, [caseValid, caseId, ufdrId, question, showStatus]);

    // --------------------------------------------------
    // 3. Checkbox Handler
    // --------------------------------------------------
    const handleRowSelect = useCallback((i) => {
        setSelectedRows(prev => {
            if (prev.includes(i)) {
                return prev.filter(x => x !== i);
            } else {
                return [...prev, i];
            }
        });
    }, []);

    // --------------------------------------------------
    // 4. SAVE ANALYSIS (UNMODIFIED LOGIC)
    // --------------------------------------------------
    const saveAnalysis = useCallback(async () => {
        if (selectedRows.length === 0) {
            showStatus("Select at least 1 row to save as evidence.", "error");
            return;
        }

        const selectedData = selectedRows.map(i => rows[i]);

        const payload = {
            case_id: caseId,
            ufdr_id: ufdrId || null,
            query_text: question,
            sql_raw: sqlFinal,
            sql_final: sqlFinal,
            result_rows: rows,
            selected_rows: selectedData,
            notes: notes
        };

        try {
            await axios.post(
                "http://localhost:8000/api/v1/evidence/save-analysis",
                payload
            );

            showStatus("Evidence saved successfully.", "success");

            setNotes("");
            setSelectedRows([]);

        } catch (error) {
            console.error("Save analysis failed:", error);
            showStatus("Failed to save evidence.", "error");
        }
    }, [selectedRows, rows, caseId, ufdrId, question, sqlFinal, notes, showStatus]);

    // --------------------------------------------------
    // UI STYLES & RENDER
    // --------------------------------------------------
    const accentColorPrimary = '#00BCD4';
    const accentColorSecondary = '#8BC34A';
    const darkBg = '#1F2428';
    const cardBg = '#2C313A';
    const textColor = '#E0E6F0';

    const hasCategoricalKey = graphData.length > 0 && Object.keys(rows[0] || {}).find(
        (k) => isNaN(Number(rows[0][k])) && rows[0][k] !== null
    );

    return (
        <div className="container">
            <style>{`
                body {
                    background-color: ${darkBg};
                    color: ${textColor};
                    font-family: 'Inter', 'Segoe UI', Arial, sans-serif;
                    margin: 0;
                    padding: 0;
                    line-height: 1.6;
                }
                .container {
                    max-width: 1600px;
                    margin: auto;
                    padding: 30px;
                }
                h1 {
                    font-size: 40px; 
                    font-weight: 700; 
                    color: ${accentColorPrimary};
                    border-bottom: 3px solid ${accentColorPrimary}; 
                    padding-bottom: 15px;
                    margin-bottom: 30px;
                }
                .label {
                    display: block;
                    margin-bottom: 5px;
                    margin-top: 15px;
                    font-weight: 600;
                    color: ${accentColorSecondary};
                }
                .status-bar {
                    padding: 15px 20px;
                    border-radius: 6px;
                    margin-bottom: 20px;
                    font-weight: bold;
                    font-size: 16px;
                    box-shadow: 0 4px 8px rgba(0, 0, 0, 0.4);
                }
                .status-info { background: #323741; border: 1px solid ${accentColorPrimary}; color: ${accentColorPrimary}; }
                .status-success { background: #32402F; border: 1px solid ${accentColorSecondary}; color: ${accentColorSecondary}; }
                .status-error { background: #5E3232; border: 1px solid #E57373; color: #E57373; }
                .dashboard-grid {
                    display: grid;
                    grid-template-columns: 1fr 2fr;
                    gap: 30px;
                    align-items: stretch;
                    height: fit-content;
                }
                .full-width-section {
                    grid-column: 1 / span 2; 
                }
                .input-group-col {
                    display: flex;
                    flex-direction: column;
                    gap: 30px;
                }
                .card {
                    background: ${cardBg};
                    padding: 25px;
                    border-radius: 8px; 
                    box-shadow: 0 6px 15px rgba(0, 0, 0, 0.5); 
                    border: 1px solid #4A515E; 
                }
                .card-title {
                    font-size: 24px; 
                    font-weight: 700;
                    margin-bottom: 15px;
                    color: ${accentColorPrimary};
                    border-bottom: 1px solid #4A515E; 
                    padding-bottom: 10px;
                    display: flex;
                    align-items: center;
                    gap: 10px;
                }
                .btn { 
                    padding: 12px 20px;
                    background: ${accentColorPrimary}; 
                    color: ${darkBg};
                    border: none;
                    border-radius: 6px;
                    cursor: pointer;
                    font-weight: 700;
                    font-size: 15px;
                    transition: all 0.2s;
                    width: 100%; 
                    letter-spacing: 0.5px;
                }
                .btn:hover { background: #4DD0E1; transform: translateY(-1px); box-shadow: 0 4px 10px rgba(0, 188, 212, 0.3); }
                .btn-secondary { background: ${accentColorSecondary}; color: ${darkBg}; margin-top: 20px; }
                .btn-secondary:hover { background: #C5E1A5; transform: translateY(-1px); box-shadow: 0 4px 10px rgba(139, 195, 74, 0.3); }
                .btn:disabled { 
                    background: #4A515E;
                    color: #8C94A3;
                    cursor: not-allowed;
                    transform: none;
                    box-shadow: none;
                }
                .btn-group {
                    display: flex;
                    gap: 10px;
                    width: 100%;
                    align-items: center;
                }
                input, select, textarea {
                    width: 100%;
                    padding: 12px; 
                    border-radius: 6px;
                    border: 1px solid #545B6C;
                    background: #393E47; 
                    color: ${textColor};
                    font-size: 15px;
                    box-sizing: border-box; 
                    transition: border-color 0.2s, box-shadow 0.2s;
                }
                input:focus, select:focus, textarea:focus {
                    border-color: ${accentColorSecondary};
                    outline: none;
                    box-shadow: 0 0 0 2px rgba(139, 195, 74, 0.5); 
                }
                pre {
                    background: #0D1117; 
                    padding: 15px;
                    border-radius: 6px;
                    border: 1px solid #4A515E; 
                    color: #4DD0E1;
                    overflow-x: auto;
                    font-family: 'Consolas', monospace;
                    white-space: pre-wrap;
                    word-wrap: break-word;
                    font-size: 14px;
                    flex-grow: 1;
                    min-height: 100px;
                }
                .table-container {
                    max-height: 450px; 
                    overflow-y: auto; 
                    border: 1px solid #3A404D; 
                    border-radius: 6px;
                }
                table {
                    width: 100%;
                    border-collapse: collapse;
                }
                th {
                    background: #3A404D; 
                    color: ${accentColorSecondary}; 
                    padding: 12px;
                    font-weight: 600;
                    text-align: left;
                    position: sticky;
                    top: 0;
                    z-index: 10;
                }
                td {
                    padding: 12px;
                    border-bottom: 1px solid #3A404D;
                    font-size: 14px;
                }
                tr:nth-child(even) td { background: #323741; }
                tr:hover td { background: #424752; }
                .recharts-cartesian-axis-line, .recharts-cartesian-grid line {
                    stroke: #4A515E !important; 
                }
                .recharts-text, .recharts-legend-item-text {
                    fill: ${textColor} !important;
                }
            `}</style>

            <h1>Advanced AI Forensic Query Dashboard</h1>

            {message && (
                <div className={`status-bar status-${message.type}`}>
                    {message.text}
                </div>
            )}

            <div className="dashboard-grid">
                <div className="input-group-col">
                    <QuerySection title="Case File Loader">
                        <label className="label" htmlFor="case-id">Enter Case ID</label>
                        <div className="btn-group">
                            <input
                                id="case-id"
                                placeholder="Type Case ID (e.g., 61)"
                                value={caseId}
                                onChange={(e) => setCaseId(e.target.value)}
                                style={{ flexGrow: 1 }}
                            />
                            <button
                                className="btn"
                                onClick={loadCase}
                                disabled={loading}
                                style={{ marginTop: 0, width: '150px' }}
                            >
                                {loading && !caseValid ? "Loading..." : caseValid ? "Case Loaded" : "Load Case"}
                            </button>
                        </div>
                    </QuerySection>

                    {caseValid && caseDetails && (
                        <QuerySection title="Case Overview" isTall={true}>
                            <div className="table-container" style={{ flexGrow: 1 }}>
                                <table>
                                    <tbody>
                                        {Object.entries(caseDetails).map(([k, v]) => (
                                            <tr key={k}>
                                                <th style={{ width: "150px", textAlign: "left", background: cardBg, color: accentColorSecondary, borderBottom: '1px solid #3A404D', fontWeight: 'bold' }}>{k.toUpperCase().replace(/_/g, ' ')}</th>
                                                <td style={{ borderBottom: '1px solid #3A404D' }}>{String(v)}</td>
                                            </tr>
                                        ))}
                                    </tbody>
                                </table>
                            </div>
                        </QuerySection>
                    )}
                </div>

                <div className="input-group-col">
                    {caseValid && (
                        <QuerySection title="Natural Language Query Input" isTall={true}>
                            <label className="label" htmlFor="ufdr-select">Select UFDR File (Optional Scope)</label>
                            <select
                                id="ufdr-select"
                                value={ufdrId}
                                onChange={(e) => setUfdrId(e.target.value)}
                            >
                                <option value="">All UFDR Files (Comprehensive Search)</option>
                                {ufdrFiles.filter(f => f && f.id).map((f) => (
                                    <option key={f.id} value={f.id}>
                                        {f.id} — {f.filename || 'No Filename'}
                                    </option>
                                ))}
                            </select>

                            <label className="label" htmlFor="question-input">Ask Your Question (Natural Language)</label>
                            <textarea
                                id="question-input"
                                rows={5}
                                placeholder="e.g., show all chats about 'bitcoin' that occurred after January 1st and group them by contact name."
                                value={question}
                                onChange={(e) => setQuestion(e.target.value)}
                                style={{ flexShrink: 0 }}
                            />
                            <button className="btn btn-secondary" onClick={runQuery} disabled={loading} style={{ flexShrink: 0 }}>
                                {loading ? "Processing AI Request..." : "Run Forensic Query"}
                            </button>

                            {sqlFinal && (
                                <div style={{ marginTop: '20px', flexGrow: 1, display: 'flex', flexDirection: 'column' }}>
                                    <h2 className="card-title" style={{ marginTop: '0', fontSize: '18px', color: accentColorSecondary, borderBottom: '1px dotted #4A515E' }}>
                                        Generated SQL Query
                                    </h2>
                                    <pre style={{ flexGrow: 1 }}>{sqlFinal}</pre>
                                </div>
                            )}
                        </QuerySection>
                    )}
                </div>
            </div>

            {graphData.length > 0 && (
                <div className="full-width-section" style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '30px', marginTop: '30px' }}>
                    <QuerySection title="Sequential Trend Analysis">
                        <p style={{ color: textColor, marginBottom: '15px', fontWeight: '400', fontSize: '14px' }}>
                            Visualizing the flow of numeric values over the record index (time or sequence).
                        </p>
                        <ResponsiveContainer width="100%" height={300}>
                            <AreaChart data={graphData} margin={{ top: 10, right: 30, left: 20, bottom: 5 }}>
                                <defs>
                                    <linearGradient id="colorTrend" x1="0" y1="0" x2="0" y2="1">
                                        <stop offset="5%" stopColor={accentColorPrimary} stopOpacity={0.8}/>
                                        <stop offset="95%" stopColor={accentColorPrimary} stopOpacity={0}/>
                                    </linearGradient>
                                </defs>
                                <CartesianGrid strokeDasharray="3 3" stroke="#4A515E" />
                                <XAxis dataKey="index" stroke={textColor} tick={{ fontSize: 10 }} />
                                <YAxis stroke={textColor} />
                                <Tooltip
                                    contentStyle={{ background: '#323741', border: `1px solid ${accentColorPrimary}`, color: textColor, padding: '8px' }}
                                    labelStyle={{ color: accentColorPrimary, fontWeight: 'bold' }}
                                />
                                <Legend wrapperStyle={{ color: textColor, paddingTop: '10px' }} />
                                <Area
                                    type="monotone"
                                    dataKey="value"
                                    stroke={accentColorPrimary}
                                    fillOpacity={0.8}
                                    fill="url(#colorTrend)"
                                    strokeWidth={2}
                                    name={graphData[0]?.name || "Numeric Value"}
                                    isAnimationActive={false}
                                />
                            </AreaChart>
                        </ResponsiveContainer>
                    </QuerySection>

                    <QuerySection title="Categorical Magnitude Comparison">
                        <p style={{ color: textColor, marginBottom: '15px', fontWeight: '400', fontSize: '14px' }}>
                            Comparison of aggregated values across discrete categories (e.g., counts per user/file type).
                        </p>
                        <ResponsiveContainer width="100%" height={300}>
                            <BarChart data={graphData} margin={{ top: 10, right: 30, left: 20, bottom: 5 }}>
                                <CartesianGrid strokeDasharray="3 3" stroke="#4A515E" />
                                <XAxis
                                    dataKey="index"
                                    stroke={textColor}
                                    tick={{ fontSize: 10, angle: hasCategoricalKey ? -30 : 0, textAnchor: hasCategoricalKey ? 'end' : 'middle' }}
                                    height={hasCategoricalKey ? 60 : 30}
                                />
                                <YAxis stroke={textColor} />
                                <Tooltip
                                    contentStyle={{ background: '#323741', border: `1px solid ${accentColorSecondary}`, color: textColor, padding: '8px' }}
                                    labelStyle={{ color: accentColorSecondary, fontWeight: 'bold' }}
                                />
                                <Legend wrapperStyle={{ color: textColor, paddingTop: '10px' }} />
                                <Bar
                                    dataKey="value"
                                    fill={accentColorSecondary}
                                    name={graphData[0]?.name || "Value"}
                                    radius={[4, 4, 0, 0]}
                                    isAnimationActive={false}
                                />
                            </BarChart>
                        </ResponsiveContainer>
                    </QuerySection>
                </div>
            )}

            {rows.length > 0 && (
                <div className="full-width-section" style={{ marginTop: '30px' }}>
                    <QuerySection title={`Results Table (${rows.length} records)`}>
                        <div className="table-container">
                            <table>
                                <thead>
                                    <tr>
                                        <th>SELECT</th>
                                        {columns.map((c) => (
                                            <th key={c}>{c.toUpperCase().replace(/_/g, ' ')}</th>
                                        ))}
                                    </tr>
                                </thead>
                                <tbody>
                                    {rows.map((row, i) => (
                                        <tr key={i}>
                                            <td>
                                                <input
                                                    type="checkbox"
                                                    checked={selectedRows.includes(i)}
                                                    onChange={() => handleRowSelect(i)}
                                                />
                                            </td>
                                            {columns.map((c) => (
                                                <td key={c}>{row[c]}</td>
                                            ))}
                                        </tr>
                                    ))}
                                </tbody>
                            </table>
                        </div>
                    </QuerySection>
                </div>
            )}

            {rows.length > 0 && (
                <div className="full-width-section" style={{ marginTop: '30px' }}>
                    <QuerySection title="Add Notes & Save to Evidence">
                        <label className="label">Write Notes (Remarks / Observations)</label>
                        <textarea
                            rows={6}
                            placeholder="Write your forensic analysis notes here..."
                            value={notes}
                            onChange={(e) => setNotes(e.target.value)}
                        />
                        <button
                            className="btn btn-secondary"
                            onClick={saveAnalysis}
                            style={{ marginTop: "15px" }}
                        >
                            Add to Evidence
                        </button>
                    </QuerySection>
                </div>
            )}
        </div>
    );
}