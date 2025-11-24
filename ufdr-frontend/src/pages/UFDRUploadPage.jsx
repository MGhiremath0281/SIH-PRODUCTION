// src/pages/UFDRUploadPage.jsx
import React, { useState } from "react";
import { uploadUFDR } from "../api/client.js";

const UFDRUploadPage = () => {
  const [file, setFile] = useState(null);
  const [response, setResponse] = useState(null);
  const [error, setError] = useState("");

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    setResponse(null);

    if (!file) {
      setError("Please select a UFDR JSON file to upload.");
      return;
    }

    try {
      const res = await uploadUFDR(file);
      setResponse(res.data);
    } catch (err) {
      console.error(err);
      setError("Upload failed. Check backend logs or your role permissions.");
    }
  };

  return (
    <div className="page">
      <div className="page-header">
        <h1 className="page-title">Upload UFDR</h1>
        <p className="page-subtitle">
          Phase 1 supports UFDR-style JSON exports. The system will ingest chats, calls,
          and media entries for further analysis.
        </p>
      </div>

      <form className="form" onSubmit={handleSubmit}>
        <label className="form-label">
          UFDR JSON file
          <input
            type="file"
            accept=".json"
            className="form-file"
            onChange={(e) => setFile(e.target.files?.[0] || null)}
          />
        </label>

        {error && <div className="form-error">{error}</div>}
        {response && (
          <div className="form-success">
            <div><b>Message:</b> {response.message}</div>
            <div><b>UFDR ID:</b> {response.ufdr_id}</div>
            <div><b>Filename:</b> {response.filename}</div>
          </div>
        )}

        <button className="btn btn-primary" type="submit">
          Upload
        </button>
      </form>
    </div>
  );
};

export default UFDRUploadPage;
