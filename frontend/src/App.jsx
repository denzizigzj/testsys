import React from "react";
import { Routes, Route } from "react-router-dom";
import Register from "./pages/Register";
import Login from "./pages/Login";
import TeacherDashboard from "./pages/TeacherDashboard";
import StudentDashboard from "./pages/StudentDashboard";
import Forbidden from "./pages/Forbidden";
import ProtectedRoute from "./components/ProtectedRoute";
import RoleRoute from "./components/RoleRoute";

const App = () => {
  return (
    <div className="app-container">
      <Routes>
        <Route path="/register" element={<Register />} />
        <Route path="/login" element={<Login />} />
        <Route
          path="/dashboard/teacher"
          element={
            <ProtectedRoute>
              <RoleRoute allowedRole="teacher">
                <TeacherDashboard />
              </RoleRoute>
            </ProtectedRoute>
          }
        />
        <Route
          path="/dashboard/student"
          element={
            <ProtectedRoute>
              <RoleRoute allowedRole="student">
                <StudentDashboard />
              </RoleRoute>
            </ProtectedRoute>
          }
        />
        <Route path="/403" element={<Forbidden />} />
        <Route path="*" element={<Login />} />
      </Routes>
    </div>
  );
};

export default App;

