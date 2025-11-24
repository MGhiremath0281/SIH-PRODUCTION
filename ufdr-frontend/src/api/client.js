// src/api/client.js
import axios from "axios";

const API_BASE_URL = "http://127.0.0.1:8000";

export const api = axios.create({
  baseURL: API_BASE_URL,
});

// set / clear token
export const setAuthToken = (token) => {
  if (token) {
    api.defaults.headers.common["Authorization"] = `Bearer ${token}`;
  } else {
    delete api.defaults.headers.common["Authorization"];
  }
};

// ---- Auth ----

export const loginRequest = async (username, password) => {
  const form = new URLSearchParams();
  form.append("username", username);
  form.append("password", password);
  // grant_type etc can be empty; FastAPI OAuth2PasswordRequestForm handles
  return api.post("/api/v1/auth/login", form, {
    headers: { "Content-Type": "application/x-www-form-urlencoded" },
  });
};

// ---- UFDR ingestion ----

export const uploadUFDR = async (file) => {
  const formData = new FormData();
  formData.append("file", file);

  return api.post("/api/v1/ingestion/upload", formData, {
    headers: { "Content-Type": "multipart/form-data" },
  });
};

export const listUFDRs = async () => {
  const res = await api.get("/api/v1/ingestion/list");
  return res.data;
};

// ---- AI query ----

export const aiQuery = async (query, ufdrId, sender, limit = 50) => {
  const params = {};
  if (ufdrId) params.ufdr_id = ufdrId;
  if (sender) params.sender = sender;
  params.limit = limit;

  const res = await api.post(
    "/api/v1/ai-text/query",
    { query },
    { params }
  );
  return res.data;
};

// ---- Reporting ----

export const generateReport = async (ufdrId, query) => {
  const res = await api.post("/api/v1/reporting/generate", {
    ufdr_id: ufdrId,
    query,
  });
  return res.data;
};
