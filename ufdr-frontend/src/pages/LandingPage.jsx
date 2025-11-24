// src/pages/LandingPage.jsx
import React from "react";
import { useNavigate } from "react-router-dom";

const LandingPage = () => {
  const navigate = useNavigate();

  return (
    <div className="landing">
      <div className="landing-inner">
        <div>
          <div className="landing-badge">
            <span>🔐 Forensic-grade AI</span>
            <span>Designed for NIA workflows</span>
          </div>

          <h1 className="landing-title">
            Make sense of{" "}
            <span className="landing-highlight">UFDR chaos</span> in minutes, not
            weeks.
          </h1>

          <p className="landing-subtitle">
            VISLESHA is an AI-assisted UFDR analysis tool that helps Investigating
            Officers and forensic analysts search chats, calls, and media using
            natural language – with automatic risk highlighting and case-ready
            reports.
          </p>

          <div className="landing-cta-row">
            <button
              className="btn btn-primary"
              onClick={() => navigate("/login")}
            >
              Login to Console
            </button>
            <button
              className="btn btn-secondary"
              onClick={() =>
                document
                  .getElementById("landing-features")
                  ?.scrollIntoView({ behavior: "smooth" })
              }
            >
              Explore Features
            </button>
          </div>

          <p className="landing-secondary-text">
            Built for: illegal arms trafficking, mafia communication mapping, terror
            financing & crypto trails – Phase 1 focuses on UFDR text intelligence and
            reporting.
          </p>
        </div>

        <div className="landing-panel">
          <div className="landing-panel-title">
            Live case snapshot (Phase 1 capabilities)
          </div>
          <div className="landing-panel-subtitle">
            Once UFDR is uploaded, the system can quickly surface:
          </div>

          <ul style={{ paddingLeft: "1.1rem", margin: "0.2rem 0 0.6rem" }}>
            <li>Chats mentioning weapons, payments, or foreign numbers</li>
            <li>Crypto-like wallet patterns and suspicious URLs</li>
            <li>High-risk conversations grouped for report-ready output</li>
          </ul>

          <div className="landing-chip-row" id="landing-features">
            <span className="landing-chip">UFDR JSON ingestion</span>
            <span className="landing-chip">AI text query</span>
            <span className="landing-chip">Risk tagging</span>
            <span className="landing-chip">Officer-friendly PDF reports</span>
            <span className="landing-chip">Role-based access (Admin / IO / Analyst)</span>
          </div>
        </div>
      </div>
    </div>
  );
};

export default LandingPage;
