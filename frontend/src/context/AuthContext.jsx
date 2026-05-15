import React, { createContext, useContext, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import api, { setAccessToken, setAuthHandlers } from "../api/axios";

const AuthContext = createContext(null);

export const AuthProvider = ({ children }) => {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);
  const [authError, setAuthError] = useState(null);
  const navigate = useNavigate();

  useEffect(() => {
    setAuthHandlers({
      handleTokenChange: () => {},
      handleLogout: () => {
        setUser(null);
        setAccessToken(null);
      },
    });

    const initAuth = async () => {
      try {
        await api.get("/auth/csrf/");
        const refreshResponse = await api.post("/auth/token/refresh/");
        const newAccess = refreshResponse.data.access;
        setAccessToken(newAccess);
        const meResponse = await api.get("/auth/me/");
        setUser(meResponse.data);
      } catch {
        setUser(null);
        setAccessToken(null);
      } finally {
        setLoading(false);
      }
    };

    initAuth();
  }, []);

  const login = async (email, password, rememberMe = false) => {
    setAuthError(null);
    try {
      await api.get("/auth/csrf/");
      const response = await api.post("/auth/login/", { email, password, remember_me: rememberMe });
      const { access, user: userData } = response.data;
      setAccessToken(access);
      setUser(userData);
      return userData;
    } catch (error) {
      if (error.response && error.response.status === 401) {
        setAuthError("Неверный email или пароль.");
      } else if (error.response && error.response.status === 429) {
        setAuthError("Слишком много попыток входа. Попробуйте позже.");
      } else {
        setAuthError("Ошибка входа. Попробуйте позже.");
      }
      throw error;
    }
  };

  const logout = async () => {
    try {
      await api.get("/auth/csrf/");
      await api.post("/auth/logout/");
    } catch {
    } finally {
      setUser(null);
      setAccessToken(null);
      navigate("/login");
    }
  };

  const value = {
    user,
    loading,
    authError,
    login,
    logout,
  };

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
};

export const useAuth = () => useContext(AuthContext);

