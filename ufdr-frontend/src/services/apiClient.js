// src/services/apiClient.js
import axios from "axios";

const api = axios.create({
  baseURL: "http://localhost:8000/api/v1",
  headers: {
    "Content-Type": "application/json",
    Accept: "application/json",
  },
});

// Attach token automatically
api.interceptors.request.use(
  (config) => {
    const token = localStorage.getItem("accessToken"); // ✅ FIXED KEY
    if (token) {
      config.headers.Authorization = `Bearer ${token}`;
    }
    return config;
  },
  (error) => Promise.reject(error)
);

// Helper methods
export const get = (url) => api.get(url).then((res) => res.data);
export const post = (url, data) => api.post(url, data).then((res) => res.data);
export const put = (url, data) => api.put(url, data).then((res) => res.data);
export const del = (url) => api.delete(url).then((res) => res.data);

export default api;
