import React, { useEffect, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";

const Login = () => {
  const { login, authError, user } = useAuth();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [rememberMe, setRememberMe] = useState(false);
  const [submitting, setSubmitting] = useState(false);

  const location = useLocation();
  const navigate = useNavigate();

  const queryParams = new URLSearchParams(location.search);
  const nextParam = queryParams.get("next");

  useEffect(() => {
    if (user) {
      if (user.role === "teacher") {
        navigate("/dashboard/teacher", { replace: true });
      } else {
        navigate("/dashboard/student", { replace: true });
      }
    }
  }, [user, navigate]);

  const state = location.state || {};

  const handleSubmit = async (e) => {
    e.preventDefault();
    setSubmitting(true);
    try {
      const loggedUser = await login(email, password, rememberMe);
      if (nextParam) {
        navigate(nextParam, { replace: true });
      } else if (loggedUser.role === "teacher") {
        navigate("/dashboard/teacher", { replace: true });
      } else {
        navigate("/dashboard/student", { replace: true });
      }
    } catch {
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="auth-page">
      <div className="auth-card">
        <h1>Вход</h1>
        {state.registered && (
          <div className="success-text">Регистрация прошла успешно. Введите данные для входа.</div>
        )}
        {authError && <div className="error-text global-error">{authError}</div>}
        <form onSubmit={handleSubmit}>
          <div className="form-group">
            <label htmlFor="email">Email</label>
            <input
              id="email"
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              required
            />
          </div>
          <div className="form-group">
            <label htmlFor="password">Пароль</label>
            <input
              id="password"
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
            />
          </div>
          <div className="form-group checkbox-group">
            <label>
              <input
                type="checkbox"
                checked={rememberMe}
                onChange={(e) => setRememberMe(e.target.checked)}
              />
              Запомнить меня
            </label>
          </div>
          <button type="submit" className="button primary" disabled={submitting}>
            {submitting ? "Вход..." : "Войти"}
          </button>
        </form>
        <p className="auth-switch">
          Нет аккаунта? <Link to="/register">Зарегистрироваться</Link>
        </p>
      </div>
    </div>
  );
};

export default Login;

