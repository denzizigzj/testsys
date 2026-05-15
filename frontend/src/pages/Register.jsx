import React, { useState } from "react";
import { useNavigate, Link } from "react-router-dom";
import api from "../api/axios";

const initialForm = {
  username: "",
  email: "",
  password: "",
  password_confirm: "",
  full_name: "",
  role: "student",
};

const Register = () => {
  const [form, setForm] = useState(initialForm);
  const [errors, setErrors] = useState({});
  const [submitting, setSubmitting] = useState(false);
  const navigate = useNavigate();

  const validateClient = () => {
    const newErrors = {};
    if (!form.username.trim()) newErrors.username = "Имя пользователя обязательно.";
    if (!form.email.trim()) {
      newErrors.email = "Email обязателен.";
    } else if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(form.email)) {
      newErrors.email = "Неверный формат email.";
    }
    if (!form.password) {
      newErrors.password = "Пароль обязателен.";
    } else {
      if (form.password.length < 8) newErrors.password = "Пароль должен содержать минимум 8 символов.";
      if (!/\d/.test(form.password)) newErrors.password = "Пароль должен содержать хотя бы одну цифру.";
      if (!/[A-Z]/.test(form.password)) newErrors.password = "Пароль должен содержать хотя бы одну заглавную букву.";
    }
    if (!form.password_confirm) {
      newErrors.password_confirm = "Подтверждение пароля обязательно.";
    } else if (form.password !== form.password_confirm) {
      newErrors.password_confirm = "Пароли не совпадают.";
    }
    if (!form.role) newErrors.role = "Роль обязательна.";

    setErrors(newErrors);
    return Object.keys(newErrors).length === 0;
  };

  const handleChange = (e) => {
    const { name, value } = e.target;
    setForm((prev) => ({ ...prev, [name]: value }));
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!validateClient()) return;

    setSubmitting(true);
    setErrors({});

    try {
      await api.get("/auth/csrf/");
      await api.post("/auth/register/", form);
      navigate("/login", { state: { registered: true } });
    } catch (error) {
      if (error.response && error.response.status === 400 && typeof error.response.data === "object") {
        const serverErrors = {};
        for (const [field, messages] of Object.entries(error.response.data)) {
          serverErrors[field] = Array.isArray(messages) ? messages.join(" ") : String(messages);
        }
        setErrors(serverErrors);
      } else {
        setErrors({ global: "Ошибка регистрации. Попробуйте позже." });
      }
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="auth-page">
      <div className="auth-card">
        <h1>Регистрация</h1>
        {errors.global && <div className="error-text global-error">{errors.global}</div>}
        <form onSubmit={handleSubmit} noValidate>
          <div className="form-group">
            <label htmlFor="username">Имя пользователя</label>
            <input
              id="username"
              name="username"
              type="text"
              value={form.username}
              onChange={handleChange}
            />
            {errors.username && <div className="error-text">{errors.username}</div>}
          </div>

          <div className="form-group">
            <label htmlFor="email">Email</label>
            <input id="email" name="email" type="email" value={form.email} onChange={handleChange} />
            {errors.email && <div className="error-text">{errors.email}</div>}
          </div>

          <div className="form-group">
            <label htmlFor="password">Пароль</label>
            <input
              id="password"
              name="password"
              type="password"
              value={form.password}
              onChange={handleChange}
            />
            {errors.password && <div className="error-text">{errors.password}</div>}
          </div>

          <div className="form-group">
            <label htmlFor="password_confirm">Подтверждение пароля</label>
            <input
              id="password_confirm"
              name="password_confirm"
              type="password"
              value={form.password_confirm}
              onChange={handleChange}
            />
            {errors.password_confirm && <div className="error-text">{errors.password_confirm}</div>}
          </div>

          <div className="form-group">
            <label htmlFor="full_name">ФИО (необязательно)</label>
            <input
              id="full_name"
              name="full_name"
              type="text"
              value={form.full_name}
              onChange={handleChange}
            />
            {errors.full_name && <div className="error-text">{errors.full_name}</div>}
          </div>

          <div className="form-group">
            <label htmlFor="role">Роль</label>
            <select id="role" name="role" value={form.role} onChange={handleChange}>
              <option value="teacher">Учитель</option>
              <option value="student">Студент</option>
            </select>
            {errors.role && <div className="error-text">{errors.role}</div>}
          </div>

          <button type="submit" className="button primary" disabled={submitting}>
            {submitting ? "Отправка..." : "Зарегистрироваться"}
          </button>
        </form>
        <p className="auth-switch">
          Уже есть аккаунт? <Link to="/login">Войти</Link>
        </p>
      </div>
    </div>
  );
};

export default Register;

