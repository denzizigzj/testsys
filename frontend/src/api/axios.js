import axios from "axios";

const api = axios.create({
  baseURL: process.env.REACT_APP_API_URL || "http://localhost:8000/api",
  withCredentials: true,
});

const getCsrfTokenFromCookies = () => {
  if (typeof document === "undefined") return null;
  const match = document.cookie.match(/(^|;\s*)csrftoken=([^;]*)/);
  return match ? decodeURIComponent(match[2]) : null;
};

let accessToken = null;
let onAccessTokenChange = null;
let onLogout = null;

export const setAccessToken = (token) => {
  accessToken = token;
  if (onAccessTokenChange) {
    onAccessTokenChange(token);
  }
};

export const setAuthHandlers = ({ handleTokenChange, handleLogout }) => {
  onAccessTokenChange = handleTokenChange;
  onLogout = handleLogout;
};

api.interceptors.request.use(
  (config) => {
    const method = (config.method || "get").toLowerCase();
    const csrfMethods = ["post", "put", "patch", "delete"];

    if (csrfMethods.includes(method)) {
      const csrfToken = getCsrfTokenFromCookies();
      if (csrfToken) {
        config.headers["X-CSRFToken"] = csrfToken;
      }
    }

    if (accessToken) {
      config.headers.Authorization = `Bearer ${accessToken}`;
    }
    return config;
  },
  (error) => Promise.reject(error),
);

api.interceptors.response.use(
  (response) => response,
  async (error) => {
    const originalRequest = error.config;

    if (
      error.response &&
      error.response.status === 401 &&
      !originalRequest._retry &&
      !originalRequest.url.includes("/auth/token/refresh/")
    ) {
      originalRequest._retry = true;
      try {
        const refreshResponse = await api.post("/auth/token/refresh/");
        const newAccess = refreshResponse.data.access;
        setAccessToken(newAccess);
        originalRequest.headers.Authorization = `Bearer ${newAccess}`;
        return api(originalRequest);
      } catch (refreshError) {
        if (onLogout) {
          onLogout();
        }
      }
    }

    return Promise.reject(error);
  },
);

export default api;

