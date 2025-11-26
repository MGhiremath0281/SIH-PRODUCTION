import { useParams, useNavigate } from "react-router-dom";
import { useState } from "react";
import PageSection from "../components/PageSection";
import { useApi } from "../hooks/useApi";
import { post } from "../services/apiClient";
import { FiFileText } from "react-icons/fi";

export default function CaseDetail() {
  const { caseId } = useParams();
  const navigate = useNavigate();
  const [note, setNote] = useState("");
  const [message, setMessage] = useState("");

  const { data, loading, error } = useApi(
    caseId ? `/cases/notes/${caseId}` : null
  );

  const handleNote = async (e) => {
    e.preventDefault();
    try {
      await post(`/cases/notes/${caseId}?note=${encodeURIComponent(note)}`);
      setMessage("Note added.");
      setNote("");
    } catch (err) {
      setMessage(err.message);
    }
  };

  return (
    <div style={{ display: "grid", gap: 24 }}>
      <div style={{ display: "flex", justifyContent: "space-between" }}>
        <h2>Case {caseId} Notes</h2>
        <button onClick={() => navigate(`/evidence/${caseId}`)}>
          <FiFileText /> View Evidence
        </button>
      </div>

      <PageSection>
        {loading && <p>Loading...</p>}
        {error && <p>Unable to load notes.</p>}
        <ul>
          {data?.map((n) => (
            <li key={n.id}>{n.note}</li>
          ))}
        </ul>
      </PageSection>

      <PageSection title="Add Note">
        <form onSubmit={handleNote}>
          <textarea
            value={note}
            onChange={(e) => setNote(e.target.value)}
            required
          />
          <button type="submit">Save Note</button>
        </form>
        {message && <p>{message}</p>}
      </PageSection>
    </div>
  );
}
