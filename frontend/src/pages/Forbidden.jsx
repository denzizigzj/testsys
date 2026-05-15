import React from "react";
import { Link } from "react-router-dom";

const Forbidden = () => {
  return (
    <div className="auth-page">
      <div className="auth-card">
        <h1>403 Доступ запрещен</h1>
        <p>У вас нет прав для просмотра этой страницы.</p>
        <Link to="/login" className="button">
          На страницу входа
        </Link>
      </div>
    </div>
  );
};

export default Forbidden;

