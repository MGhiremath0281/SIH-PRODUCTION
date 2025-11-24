// src/context/AuthContext.jsx
import React, { createContext, useContext, useEffect, useState } from "react";
import { loginRequest, setAuthToken } from "../api/client.js";

const AuthContext = createContext(null);

export const AuthProvider = ({ children }) => {
  const [token, setToken] = useState(() => localStorage.getItem("token") || null);
  const [username, setUsername] = useState(() => localStorage.getItem("username") || null);
  const [role, setRole] = useState(() => localStorage.getItem("role") || null); // optional, can fetch later

  useEffect(() => {
    if (token) {
      setAuthToken(token);
    } else {
      setAuthToken(null);
    }
  }, [token]);

  const login = async (usernameInput, password) => {
    const res = await loginRequest(usernameInput, password);
    const accessToken = res.data.access_token;

    setToken(accessToken);
    setUsername(usernameInput);
    // we don't yet have a /me endpoint, so role is manual for now
    // you can later call /auth/me to get actual role from backend
    localStorage.setItem("token", accessToken);
    localStorage.setItem("username", usernameInput);
    setAuthToken(accessToken);
  };

  const logout = () => {
    setToken(null);
    setUsername(null);
    setRole(null);
    localStorage.removeItem("token");
    localStorage.removeItem("username");
    localStorage.removeItem("role");
    setAuthToken(null);
  };

  const value = {
    token,
    username,
    role,
    login,
    logout,
  };

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
};

export const useAuth = () => useContext(AuthContext);
