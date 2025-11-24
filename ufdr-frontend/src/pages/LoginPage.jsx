// src/pages/LoginPage.jsx
import React, { useState } from "react";
import { useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext.jsx";

const LoginPage = () => {
  const { login } = useAuth();
  const navigate = useNavigate();

  const [username, setUsername] = useState("admin");
  const [password, setPassword] = useState("password");
  const [error, setError] = useState("");

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    try {
      await login(username, password);
      navigate("/app/dashboard");
    } catch (err) {
      console.error(err);
      setError("Login failed. Check username/password.");
    }
  };

  return (
    <div className="login-page">
      <div className="login-card">
        <h1 className="login-title">VISLESHA UFDR Console</h1>
        <p className="login-subtitle">
          Sign in with your assigned credentials to access UFDR analysis.
        </p>

        <form className="form" onSubmit={handleSubmit}>
          <label className="form-label">
            Username
            <input
              className="form-input"
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              placeholder="admin / io_officer / analyst_user"
            />
          </label>

          <label className="form-label">
            Password
            <input
              className="form-input"
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
            />
          </label>

          {error && <div className="form-error">{error}</div>}

          <button className="btn btn-primary" type="submit">
            Login
          </button>
        </form>

        <div className="login-help">
          <div>Test roles (Phase 1):</div>
          <ul>
            <li>Admin: <code>admin / password</code></li>
            <li>IO: <code>io_officer / password</code></li>
            <li>Analyst: <code>analyst_user / password</code></li>
          </ul>
        </div>
      </div>
    </div>
  );
};

export default LoginPage;
