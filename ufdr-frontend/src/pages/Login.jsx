import { useState } from "react";
import { useNavigate } from "react-router-dom";

export default function Login() {
  const navigate = useNavigate();

  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const handleLogin = async (e) => {
    e.preventDefault();

    setError("");
    setLoading(true);

    try {
      const formData = new URLSearchParams();
      formData.append("username", username.trim());
      formData.append("password", password);

      const response = await fetch("http://localhost:8000/api/v1/auth/login", {
        method: "POST",
        headers: {
          "Content-Type": "application/x-www-form-urlencoded",
        },
        body: formData.toString(),
      });

      const raw = await response.text();
      console.log("LOGIN RESPONSE:", raw);

      if (!response.ok) {
        const err = JSON.parse(raw);
        throw new Error(err.detail || "Login failed");
      }

      const data = JSON.parse(raw);

      // ✅ Correct storage key (matches App.jsx + Dashboard)
      localStorage.setItem("accessToken", data.access_token);

      // ✅ SPA navigation (NO full reload)
      navigate("/dashboard");
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div style={containerStyle}>
      <form onSubmit={handleLogin} style={formStyle}>
        <h2 style={titleStyle}>UFDR Login</h2>

        <input
          type="text"
          placeholder="Username"
          value={username}
          onChange={(e) => setUsername(e.target.value)}
          required
          style={inputStyle}
        />

        <input
          type="password"
          placeholder="Password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          required
          style={inputStyle}
        />

        <button type="submit" disabled={loading} style={btnStyle}>
          {loading ? "Logging in..." : "Login"}
        </button>

        {error && <p style={errorStyle}>{error}</p>}
      </form>
    </div>
  );
}

/* ------------ Styles ------------ */
const containerStyle = {
  minHeight: "100vh",
  background: "#0D1B2A",
  display: "flex",
  justifyContent: "center",
  alignItems: "center",
};

const formStyle = {
  background: "#1B263B",
  padding: "2rem",
  borderRadius: "12px",
  width: "320px",
  display: "grid",
  gap: "14px",
  color: "#E0E1DD",
};

const titleStyle = {
  textAlign: "center",
  marginBottom: "10px",
};

const inputStyle = {
  padding: "10px",
  borderRadius: "6px",
  border: "none",
  outline: "none",
};

const btnStyle = {
  background: "#415A77",
  border: "none",
  padding: "12px",
  color: "#E0E1DD",
  borderRadius: "6px",
  cursor: "pointer",
  fontWeight: 600,
};

const errorStyle = {
  color: "#ff5252",
  fontSize: "0.9rem",
  textAlign: "center",
};
