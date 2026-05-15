import React from "react";
import { Navigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";

const RoleRoute = ({ allowedRole, children }) => {
  const { user, loading } = useAuth();

  if (loading) {
    return <div className="centered">Загрузка...</div>;
  }

  if (!user) {
    return null;
  }

  if (user.role !== allowedRole) {
    return <Navigate to="/403" replace />;
  }

  return children;
};

export default RoleRoute;

