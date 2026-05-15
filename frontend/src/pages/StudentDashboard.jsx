import React, { useEffect, useMemo, useRef, useState } from "react";
import { useAuth } from "../context/AuthContext";
import api from "../api/axios";

const StudentDashboard = () => {
  const { user, logout } = useAuth();

  const [activeTab, setActiveTab] = useState("available");

  const [publishedTests, setPublishedTests] = useState([]);
  const [pubLoading, setPubLoading] = useState(false);
  const [pubError, setPubError] = useState("");

  const [results, setResults] = useState([]);
  const [resLoading, setResLoading] = useState(false);
  const [resError, setResError] = useState("");

  const [activeAttempt, setActiveAttempt] = useState(null);
  const [selectedAnswers, setSelectedAnswers] = useState({});
  const [startLoadingId, setStartLoadingId] = useState(null);
  const [submitLoading, setSubmitLoading] = useState(false);
  const [attemptError, setAttemptError] = useState("");
  const [scoreMessage, setScoreMessage] = useState("");
  const [timeLeftSec, setTimeLeftSec] = useState(null);
  const serverOffsetMsRef = useRef(0);
  const deadlineMsRef = useRef(null);
  const autoTimedOutSentRef = useRef(false);
  const selectedAnswersRef = useRef({});
  const activeAttemptRef = useRef(null);

  useEffect(() => {
    selectedAnswersRef.current = selectedAnswers;
  }, [selectedAnswers]);

  useEffect(() => {
    activeAttemptRef.current = activeAttempt;
  }, [activeAttempt]);

  useEffect(() => {
    const stored = window.localStorage.getItem("studentDashboardTab");
    if (stored) {
      setActiveTab(stored);
    }
  }, []);

  useEffect(() => {
    window.localStorage.setItem("studentDashboardTab", activeTab);
  }, [activeTab]);

  const loadPublished = async () => {
    setPubLoading(true);
    setPubError("");
    try {
      const res = await api.get("/testengine/student/available/");
      setPublishedTests(Array.isArray(res.data) ? res.data : []);
    } catch (error) {
      const msg =
        error?.response?.data?.detail || error?.response?.data?.error || "Ошибка загрузки тестов.";
      setPubError(msg);
    } finally {
      setPubLoading(false);
    }
  };

  const loadResults = async () => {
    setResLoading(true);
    setResError("");
    try {
      const res = await api.get("/testengine/student/my-results/");
      setResults(Array.isArray(res.data) ? res.data : []);
    } catch (error) {
      const msg =
        error?.response?.data?.detail || error?.response?.data?.error || "Ошибка загрузки результатов.";
      setResError(msg);
    } finally {
      setResLoading(false);
    }
  };

  useEffect(() => {
    if (activeTab === "available") {
      loadPublished();
      loadResults();
    }
    if (activeTab === "results") {
      loadResults();
    }
  }, [activeTab]);

  const username = user?.username || "";
  const initial = useMemo(() => (username ? username.charAt(0).toUpperCase() : "?"), [username]);

  const completedCount = results.length;
  const avgPercent =
    completedCount > 0
      ? Math.round(results.reduce((s, r) => s + (r.percent || 0), 0) / completedCount)
      : 0;

  const finishAttemptUi = async (message) => {
    setScoreMessage(message);
    setActiveAttempt(null);
    setSelectedAnswers({});
    setTimeLeftSec(null);
    deadlineMsRef.current = null;
    await loadPublished();
    await loadResults();
  };

  const fmtDate = (iso) => {
    if (!iso) return "—";
    try {
      return new Date(iso).toLocaleString("ru-RU", { dateStyle: "short", timeStyle: "short" });
    } catch {
      return "—";
    }
  };

  useEffect(() => {
    if (!activeAttempt?.deadline) {
      setTimeLeftSec(null);
      deadlineMsRef.current = null;
      return;
    }
    const serverTime = activeAttempt.server_time ? Date.parse(activeAttempt.server_time) : Date.now();
    serverOffsetMsRef.current = serverTime - Date.now();
    deadlineMsRef.current = Date.parse(activeAttempt.deadline);
    autoTimedOutSentRef.current = false;

    const tick = () => {
      const end = deadlineMsRef.current;
      if (!end) return;
      const serverNow = Date.now() + serverOffsetMsRef.current;
      const left = Math.max(0, Math.floor((end - serverNow) / 1000));
      setTimeLeftSec(left);
    };
    tick();
    const id = setInterval(tick, 1000);
    return () => clearInterval(id);
  }, [activeAttempt?.attempt_id, activeAttempt?.deadline, activeAttempt?.server_time]);

  useEffect(() => {
    const att = activeAttemptRef.current;
    if (timeLeftSec !== 0 || !att || autoTimedOutSentRef.current || submitLoading) return;
    autoTimedOutSentRef.current = true;
    (async () => {
      setSubmitLoading(true);
      setAttemptError("");
      try {
        const answers = Object.entries(selectedAnswersRef.current).map(([qid, idx]) => ({
          question_id: Number(qid),
          selected_option_index: idx,
        }));
        const res = await api.post(`/testengine/student/attempt/${att.attempt_id}/submit/`, {
          timed_out: true,
          answers,
        });
        await finishAttemptUi(
          `Время истекло. Результат: ${res.data.correct} / ${res.data.total} (${res.data.percent}%)`,
        );
      } catch (error) {
        const msg =
          error?.response?.data?.detail || error?.response?.data?.error || "Ошибка отправки после таймера.";
        setAttemptError(msg);
      } finally {
        setSubmitLoading(false);
      }
    })();
  }, [timeLeftSec, submitLoading]);

  const fmtCountdown = (sec) => {
    if (sec === null || sec === undefined) return "—";
    const m = Math.floor(sec / 60);
    const s = sec % 60;
    return `${m}:${s.toString().padStart(2, "0")}`;
  };

  return (
    <div className="dashboard-page">
      <header className="dashboard-header">
        <div className="dashboard-header-left">TestSys</div>
        <div className="dashboard-header-center">
          <span className="dashboard-greeting">Привет, {username || "пользователь"}!</span>
          <span className="badge badge-role-student">Студент</span>
        </div>
        <div className="dashboard-header-right">
          <button className="button" onClick={logout}>
            Выйти
          </button>
        </div>
      </header>
      <main className="dashboard-main">
        <div className="tabs">
          <button
            type="button"
            className={`tab-button ${activeTab === "available" ? "tab-button-active" : ""}`}
            onClick={() => setActiveTab("available")}
          >
            Доступные тесты
          </button>
          <button
            type="button"
            className={`tab-button ${activeTab === "results" ? "tab-button-active" : ""}`}
            onClick={() => setActiveTab("results")}
          >
            Мои результаты
          </button>
          <button
            type="button"
            className={`tab-button ${activeTab === "profile" ? "tab-button-active" : ""}`}
            onClick={() => setActiveTab("profile")}
          >
            Профиль
          </button>
        </div>

        {activeTab === "available" && (
          <>
            <div className="stats-row">
              <div className="stat-card">
                <div className="stat-label">Доступно тестов</div>
                <div className="stat-value">{publishedTests.length}</div>
              </div>
              <div className="stat-card">
                <div className="stat-label">Пройдено</div>
                <div className="stat-value">{completedCount}</div>
              </div>
              <div className="stat-card">
                <div className="stat-label">Средний балл</div>
                <div className="stat-value">{completedCount ? `${avgPercent}%` : "—"}</div>
              </div>
            </div>

            {pubError && <div className="error-text global-error">{pubError}</div>}
            {scoreMessage && <div className="success-text">{scoreMessage}</div>}

            {activeAttempt && (
              <div className="table-card" style={{ marginBottom: 16 }}>
                <div className="test-card-header" style={{ marginBottom: 12 }}>
                  <div>
                    <div className="test-card-title">Прохождение: {activeAttempt.title}</div>
                    <div className="test-card-meta">
                      Лимит: {activeAttempt.time_limit_minutes ?? "—"} мин • Осталось:{" "}
                      <strong>{fmtCountdown(timeLeftSec)}</strong>
                    </div>
                  </div>
                  <button
                    type="button"
                    className="button button-sm"
                    disabled={submitLoading}
                    onClick={() => {
                      setActiveAttempt(null);
                      setSelectedAnswers({});
                      setAttemptError("");
                      setTimeLeftSec(null);
                      deadlineMsRef.current = null;
                    }}
                  >
                    К списку
                  </button>
                </div>
                {attemptError && <div className="error-text global-error">{attemptError}</div>}

                <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
                  {activeAttempt.questions.map((q) => (
                    <div className="test-card" key={q.id}>
                      <div className="test-card-title">{q.question_text}</div>
                      {q.topic ? <div className="test-card-meta">Тема: {q.topic}</div> : null}
                      <div style={{ display: "flex", flexDirection: "column", gap: 8, marginTop: 8 }}>
                        {q.options.map((opt) => (
                          <label key={opt.index} style={{ display: "flex", gap: 8, alignItems: "flex-start", cursor: "pointer" }}>
                            <input
                              type="radio"
                              name={`q-${q.id}`}
                              disabled={submitLoading || timeLeftSec === 0}
                              checked={selectedAnswers[q.id] === opt.index}
                              onChange={() =>
                                setSelectedAnswers((prev) => ({
                                  ...prev,
                                  [q.id]: opt.index,
                                }))
                              }
                            />
                            <span style={{ fontSize: 14 }}>
                              {opt.index + 1}. {opt.text}
                            </span>
                          </label>
                        ))}
                      </div>
                    </div>
                  ))}
                </div>

                <button
                  type="button"
                  className="button primary button-full"
                  style={{ marginTop: 16 }}
                  disabled={submitLoading || timeLeftSec === 0}
                  onClick={async () => {
                    setAttemptError("");
                    const missing = activeAttempt.questions.filter((q) => selectedAnswers[q.id] === undefined);
                    if (missing.length > 0) {
                      setAttemptError("Ответьте на все вопросы перед отправкой.");
                      return;
                    }
                    setSubmitLoading(true);
                    try {
                      const answers = activeAttempt.questions.map((q) => ({
                        question_id: q.id,
                        selected_option_index: selectedAnswers[q.id],
                      }));
                      const res = await api.post(`/testengine/student/attempt/${activeAttempt.attempt_id}/submit/`, {
                        answers,
                      });
                      await finishAttemptUi(
                        `Результат: ${res.data.correct} / ${res.data.total} (${res.data.percent}%)`,
                      );
                    } catch (error) {
                      const msg =
                        error?.response?.data?.detail ||
                        error?.response?.data?.error ||
                        "Ошибка отправки ответов.";
                      setAttemptError(msg);
                    } finally {
                      setSubmitLoading(false);
                    }
                  }}
                >
                  {submitLoading ? "Отправка..." : "Завершить тест"}
                </button>
              </div>
            )}

            <div className="cards-column">
              {pubLoading ? (
                <div className="empty-text">Загрузка...</div>
              ) : publishedTests.length === 0 ? (
                <div className="empty-text">Нет опубликованных тестов. Попросите преподавателя опубликовать тест.</div>
              ) : (
                publishedTests.map((t) => {
                  const limitMin = t.time_limit_minutes ?? 30;
                  const forTest = results.filter((r) => r.test_id === t.id);
                  const last =
                    forTest.length > 0
                      ? forTest.reduce((a, b) =>
                          new Date(a.finished_at) > new Date(b.finished_at) ? a : b,
                        )
                      : null;
                  const done = !!last;
                  return (
                    <div className="test-card" key={t.id}>
                      <div className="test-card-header">
                        <div className="test-card-title">{t.title}</div>
                        <span className={`badge ${done ? "badge-status-success" : "badge-status-info"}`}>
                          {done ? "Пройден" : "Не начат"}
                        </span>
                      </div>
                      <div className="test-card-meta">
                        {t.questions_count} вопросов • {limitMin} мин • Преподаватель: {t.teacher_username}
                        {t.topic ? ` • ${t.topic}` : ""}
                      </div>
                      {done && (
                        <div className="test-card-score">
                          Последний результат: {last.correct} / {last.total} ({last.percent}%)
                        </div>
                      )}
                      <div className="progress">
                        <div
                          className={`progress-bar ${done ? "progress-bar-success" : "progress-bar-empty"}`}
                          style={{ width: done ? "100%" : "0%" }}
                        />
                      </div>
                      <button
                        type="button"
                        className="button button-primary-outline"
                        disabled={startLoadingId === t.id || !!activeAttempt}
                        onClick={async () => {
                          setStartLoadingId(t.id);
                          setAttemptError("");
                          setScoreMessage("");
                          try {
                            const res = await api.post(`/testengine/student/test/${t.id}/start/`, {});
                            setActiveAttempt({
                              attempt_id: res.data.attempt_id,
                              test_id: res.data.test_id,
                              title: res.data.title,
                              questions: res.data.questions || [],
                              deadline: res.data.deadline,
                              server_time: res.data.server_time,
                              time_limit_minutes: res.data.time_limit_minutes,
                            });
                            setSelectedAnswers({});
                            autoTimedOutSentRef.current = false;
                          } catch (error) {
                            const msg =
                              error?.response?.data?.detail ||
                              error?.response?.data?.error ||
                              "Не удалось начать тест.";
                            setPubError(msg);
                          } finally {
                            setStartLoadingId(null);
                          }
                        }}
                      >
                        {startLoadingId === t.id ? "Загрузка..." : activeAttempt ? "Сначала завершите текущий тест" : "Начать тест"}
                      </button>
                    </div>
                  );
                })
              )}
            </div>
          </>
        )}

        {activeTab === "results" && (
          <div className="table-card">
            {resError && <div className="error-text global-error">{resError}</div>}
            <table className="table">
              <thead>
                <tr>
                  <th>Тест</th>
                  <th>Дата</th>
                  <th>Результат</th>
                  <th>Баллы</th>
                  <th>Статус</th>
                </tr>
              </thead>
              <tbody>
                {resLoading ? (
                  <tr>
                    <td colSpan={5}>Загрузка...</td>
                  </tr>
                ) : results.length === 0 ? (
                  <tr>
                    <td colSpan={5}>Пока нет завершённых попыток.</td>
                  </tr>
                ) : (
                  results.map((r) => (
                    <tr key={r.id}>
                      <td>{r.title}</td>
                      <td>{fmtDate(r.finished_at)}</td>
                      <td>{r.percent}%</td>
                      <td>
                        {r.correct}/{r.total}
                      </td>
                      <td>
                        <span className="badge badge-status-success">Зачтено</span>
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        )}

        {activeTab === "profile" && (
          <div className="profile-layout">
            <div className="profile-card">
              <div className="avatar-circle avatar-student">{initial}</div>
              <div className="profile-main-info">
                <div className="profile-username">{username || "Пользователь"}</div>
                <div className="profile-email">{user?.email}</div>
                <span className="badge badge-role-student">Студент</span>
                <div className="profile-member-since">В системе с: {user?.created_at ? new Date(user.created_at).toLocaleDateString("ru-RU", { year: "numeric", month: "long" }) : "—"}</div>
              </div>
            </div>

            <div className="profile-details">
              <div className="profile-field">
                <label>Полное имя</label>
                <div className="profile-field-value">
                  {user?.full_name && user.full_name.trim() !== "" ? user.full_name : "Не указано"}
                </div>
              </div>
              <div className="profile-field">
                <label>Email</label>
                <div className="profile-field-value">{user?.email}</div>
              </div>
              <div className="profile-field">
                <label>Роль</label>
                <div className="profile-field-value">Студент</div>
              </div>
              <div className="profile-field">
                <label>Группа</label>
                <div className="profile-field-value">—</div>
              </div>
              <div className="profile-field">
                <label>Дата регистрации</label>
                <div className="profile-field-value">{user?.created_at ? new Date(user.created_at).toLocaleDateString("ru-RU", { year: "numeric", month: "long", day: "numeric" }) : "—"}</div>
              </div>

              <button
                type="button"
                className="button"
                onClick={() => alert("Редактирование профиля будет доступно в следующей версии")}
              >
                Редактировать профиль
              </button>
            </div>
          </div>
        )}
      </main>
    </div>
  );
};

export default StudentDashboard;
