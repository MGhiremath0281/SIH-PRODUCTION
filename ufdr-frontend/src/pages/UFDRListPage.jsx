// src/pages/UFDRListPage.jsx
import React, { useEffect, useState } from "react";
import { listUFDRs } from "../api/client.js";

const UFDRListPage = () => {
  const [ufdrs, setUfdrs] = useState([]);
  const [error, setError] = useState("");

  useEffect(() => {
    const fetchUFDRs = async () => {
      try {
        const data = await listUFDRs();
        setUfdrs(data.items || []);
      } catch (err) {
        console.error(err);
        setError("Failed to load UFDR list.");
      }
    };
    fetchUFDRs();
  }, []);

  return (
    <div className="page">
      <div className="page-header">
        <h1 className="page-title">UFDR List</h1>
        <p className="page-subtitle">
          UFDRs visible here depend on your role. IOs see only their uploads; Admin and
          Analyst can see more.
        </p>
      </div>

      {error && <div className="form-error">{error}</div>}

      {ufdrs.length === 0 ? (
        <div className="card-subtitle">No UFDR files available yet.</div>
      ) : (
        <table className="table">
          <thead>
            <tr>
              <th>ID</th>
              <th>Original Name</th>
              <th>Stored Path</th>
              <th>Uploaded At</th>
            </tr>
          </thead>
          <tbody>
            {ufdrs.map((u) => (
              <tr key={u.id}>
                <td>{u.id}</td>
                <td>{u.original_name}</td>
                <td className="mono">{u.filename}</td>
                <td>{u.uploaded_at}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
};

export default UFDRListPage;
