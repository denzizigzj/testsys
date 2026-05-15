import React, { useEffect, useMemo, useState } from "react";
import { useAuth } from "../context/AuthContext";
import api from "../api/axios";

const TeacherDashboard = () => {
  const { user, logout } = useAuth();

  const [activeTab, setActiveTab] = useState("tests");

  const [llmSourceText, setLlmSourceText] = useState("");
  const [llmTopic, setLlmTopic] = useState("");
  const [llmDifficulty, setLlmDifficulty] = useState("");
  const [llmNumQuestions, setLlmNumQuestions] = useState(8);
  const [llmPdfFile, setLlmPdfFile] = useState(null);
  const [llmLoading, setLlmLoading] = useState(false);
  const [llmSaveLoading, setLlmSaveLoading] = useState(false);
  const [llmError, setLlmError] = useState("");
  const [llmResult, setLlmResult] = useState(null);
  const [llmTestTitle, setLlmTestTitle] = useState("");
  const [llmSavedDraftId, setLlmSavedDraftId] = useState(null);
  const [llmTimeLimitMinutes, setLlmTimeLimitMinutes] = useState(30);

  const [teacherTests, setTeacherTests] = useState([]);
  const [teacherTestsLoading, setTeacherTestsLoading] = useState(false);
  const [teacherTestsError, setTeacherTestsError] = useState("");
  const [publishLoadingId, setPublishLoadingId] = useState(null);

  const [createTitle, setCreateTitle] = useState("");
  const [createTopic, setCreateTopic] = useState("");
  const [createDifficulty, setCreateDifficulty] = useState("");
  const [createTimeLimit, setCreateTimeLimit] = useState(30);
  const [createDraftId, setCreateDraftId] = useState(null);
  const [createDetail, setCreateDetail] = useState(null);
  const [createLoading, setCreateLoading] = useState(false);
  const [createError, setCreateError] = useState("");
  const [newQText, setNewQText] = useState("");
  const [newQTopic, setNewQTopic] = useState("");
  const [newQOpts, setNewQOpts] = useState(["", "", "", ""]);
  const [newQCorrect, setNewQCorrect] = useState(0);
  const [addQLoading, setAddQLoading] = useState(false);

  const [reportTestId, setReportTestId] = useState(null);
  const [reportData, setReportData] = useState(null);
  const [reportLoading, setReportLoading] = useState(false);
  const [reportError, setReportError] = useState("");

  useEffect(() => {
    const stored = window.localStorage.getItem("teacherDashboardTab");
    if (stored) {
      setActiveTab(stored);
    }
  }, []);

  useEffect(() => {
    window.localStorage.setItem("teacherDashboardTab", activeTab);
  }, [activeTab]);

  const loadTeacherTests = async () => {
    setTeacherTestsLoading(true);
    setTeacherTestsError("");
    try {
      const res = await api.get("/testengine/my-tests/");
      setTeacherTests(Array.isArray(res.data) ? res.data : []);
    } catch (error) {
      const msg =
        error?.response?.data?.detail ||
        error?.response?.data?.error ||
        "Ошибка загрузки тестов.";
      setTeacherTestsError(msg);
    } finally {
      setTeacherTestsLoading(false);
    }
  };

  useEffect(() => {
    if (activeTab !== "tests") return;
    loadTeacherTests();
  }, [activeTab]);

  const loadCreateDetail = async (draftId) => {
    if (!draftId) return;
    const res = await api.get(`/testengine/draft/${draftId}/`);
    setCreateDetail(res.data);
  };

  useEffect(() => {
    if (activeTab !== "create") return;
    if (!createDraftId) {
      setCreateDetail(null);
      return;
    }
    loadCreateDetail(createDraftId).catch(() => {});
  }, [activeTab, createDraftId]);

  const username = user?.username || "";
  const initial = useMemo(() => (username ? username.charAt(0).toUpperCase() : "?"), [username]);

  return (
    <div className="dashboard-page">
      <header className="dashboard-header">
        <div className="dashboard-header-left">TestSys</div>
        <div className="dashboard-header-center">
          <span className="dashboard-greeting">Привет, {username || "пользователь"}!</span>
          <span className="badge badge-role-teacher">Преподаватель</span>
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
            className={`tab-button ${activeTab === "tests" ? "tab-button-active" : ""}`}
            onClick={() => setActiveTab("tests")}
          >
            Мои тесты
          </button>
          <button
            type="button"
            className={`tab-button ${activeTab === "create" ? "tab-button-active" : ""}`}
            onClick={() => setActiveTab("create")}
          >
            Создать тест
          </button>
          <button
            type="button"
            className={`tab-button ${activeTab === "llm" ? "tab-button-active" : ""}`}
            onClick={() => setActiveTab("llm")}
          >
            Автогенерация вопросов
          </button>
          <button
            type="button"
            className={`tab-button ${activeTab === "profile" ? "tab-button-active" : ""}`}
            onClick={() => setActiveTab("profile")}
          >
            Профиль
          </button>
        </div>

        {activeTab === "tests" && (
          <>
            <div className="stats-row">
              <div className="stat-card">
                <div className="stat-label">Всего тестов</div>
                <div className="stat-value">{teacherTests.length}</div>
              </div>
              <div className="stat-card">
                <div className="stat-label">Активных</div>
                <div className="stat-value">{teacherTests.filter((t) => t.status === "published").length}</div>
              </div>
              <div className="stat-card">
                <div className="stat-label">Студентов прошло</div>
                <div className="stat-value">—</div>
              </div>
            </div>

            <div className="table-card">
              {teacherTestsError && <div className="error-text global-error">{teacherTestsError}</div>}
              <table className="table">
                <thead>
                  <tr>
                    <th>Название</th>
                    <th>Вопросов</th>
                    <th>Таймер</th>
                    <th>Статус</th>
                    <th>Действия</th>
                  </tr>
                </thead>
                <tbody>
                  {teacherTestsLoading ? (
                    <tr>
                      <td colSpan={5}>Загрузка...</td>
                    </tr>
                  ) : teacherTests.length === 0 ? (
                    <tr>
                      <td colSpan={5}>Пока нет созданных тестов.</td>
                    </tr>
                  ) : (
                    teacherTests.map((t) => (
                      <tr key={t.id}>
                        <td>{t.title}</td>
                        <td>{t.questions_count}</td>
                        <td>{t.time_limit_minutes ?? 30} мин</td>
                        <td>
                          {t.status === "published" ? (
                            <span className="badge badge-status-published">Опубликован</span>
                          ) : (
                            <span className="badge badge-status-draft">Черновик</span>
                          )}
                        </td>
                        <td className="table-actions">
                          {t.status === "draft" ? (
                            <button
                              type="button"
                              className="button button-sm"
                              disabled={publishLoadingId === t.id}
                              onClick={async () => {
                                setPublishLoadingId(t.id);
                                setTeacherTestsError("");
                                try {
                                  await api.post(`/testengine/draft/${t.id}/publish/`, {});
                                  const res = await api.get("/testengine/my-tests/");
                                  setTeacherTests(Array.isArray(res.data) ? res.data : []);
                                } catch (error) {
                                  const msg =
                                    error?.response?.data?.detail ||
                                    error?.response?.data?.error ||
                                    "Ошибка публикации.";
                                  setTeacherTestsError(msg);
                                } finally {
                                  setPublishLoadingId(null);
                                }
                              }}
                            >
                              {publishLoadingId === t.id ? "Публикация..." : "Опубликовать"}
                            </button>
                          ) : (
                            <button
                              type="button"
                              className="button button-sm"
                              onClick={async () => {
                                setReportTestId(t.id);
                                setReportError("");
                                setReportData(null);
                                setReportLoading(true);
                                try {
                                  const res = await api.get(`/testengine/reports/test/${t.id}/`);
                                  setReportData(res.data);
                                } catch (error) {
                                  const msg =
                                    error?.response?.data?.detail ||
                                    error?.response?.data?.error ||
                                    "Ошибка загрузки отчёта.";
                                  setReportError(msg);
                                } finally {
                                  setReportLoading(false);
                                }
                              }}
                            >
                              Отчёт
                            </button>
                          )}
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>

              <button
                type="button"
                className="button primary button-full"
                onClick={() => setActiveTab("create")}
              >
                + Создать тест
              </button>
            </div>
          </>
        )}

        {activeTab === "create" && (
          <div className="table-card">
            <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
              {createError && <div className="error-text global-error">{createError}</div>}
              <div className="form-group">
                <label>Название теста</label>
                <input value={createTitle} onChange={(e) => setCreateTitle(e.target.value)} />
              </div>
              <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 12 }}>
                <div className="form-group" style={{ marginBottom: 0 }}>
                  <label>Тема (необязательно)</label>
                  <input value={createTopic} onChange={(e) => setCreateTopic(e.target.value)} />
                </div>
                <div className="form-group" style={{ marginBottom: 0 }}>
                  <label>Сложность (необязательно)</label>
                  <input value={createDifficulty} onChange={(e) => setCreateDifficulty(e.target.value)} />
                </div>
              </div>
              <div className="form-group">
                <label>Таймер (минуты)</label>
                <input
                  type="number"
                  min={1}
                  max={240}
                  value={createTimeLimit}
                  onChange={(e) => setCreateTimeLimit(Number(e.target.value))}
                />
              </div>
              <button
                type="button"
                className="button primary button-full"
                disabled={createLoading}
                onClick={async () => {
                  if (!createTitle.trim()) {
                    setCreateError("Укажите название теста.");
                    return;
                  }
                  setCreateLoading(true);
                  setCreateError("");
                  try {
                    const res = await api.post("/testengine/tests/create/", {
                      title: createTitle.trim(),
                      topic: createTopic || "",
                      difficulty: createDifficulty || "",
                      time_limit_minutes: createTimeLimit,
                    });
                    setCreateDraftId(res.data.draft_id);
                    await loadCreateDetail(res.data.draft_id);
                  } catch (error) {
                    const msg =
                      error?.response?.data?.detail ||
                      error?.response?.data?.error ||
                      "Ошибка создания черновика.";
                    setCreateError(msg);
                  } finally {
                    setCreateLoading(false);
                  }
                }}
              >
                {createLoading ? "Создание..." : "Создать черновик"}
              </button>

              {createDraftId && (
                <>
                  <div className="success-text">Черновик №{createDraftId}. Добавьте вопросы (по 4 варианта), затем опубликуйте во вкладке «Мои тесты».</div>
                  <div className="form-group">
                    <label>Текст вопроса</label>
                    <input value={newQText} onChange={(e) => setNewQText(e.target.value)} />
                  </div>
                  <div className="form-group">
                    <label>Подтема вопроса (необязательно)</label>
                    <input value={newQTopic} onChange={(e) => setNewQTopic(e.target.value)} />
                  </div>
                  {[0, 1, 2, 3].map((i) => (
                    <div className="form-group" key={i}>
                      <label>Вариант {i + 1}</label>
                      <input
                        value={newQOpts[i]}
                        onChange={(e) =>
                          setNewQOpts((prev) => {
                            const n = [...prev];
                            n[i] = e.target.value;
                            return n;
                          })
                        }
                      />
                    </div>
                  ))}
                  <div className="form-group">
                    <label>Правильный вариант</label>
                    <select value={newQCorrect} onChange={(e) => setNewQCorrect(Number(e.target.value))}>
                      <option value={0}>1</option>
                      <option value={1}>2</option>
                      <option value={2}>3</option>
                      <option value={3}>4</option>
                    </select>
                  </div>
                  <button
                    type="button"
                    className="button primary button-full"
                    disabled={addQLoading}
                    onClick={async () => {
                      if (!newQText.trim()) {
                        setCreateError("Введите текст вопроса.");
                        return;
                      }
                      if (newQOpts.some((o) => !String(o).trim())) {
                        setCreateError("Заполните все 4 варианта ответа.");
                        return;
                      }
                      setAddQLoading(true);
                      setCreateError("");
                      try {
                        await api.post(`/testengine/draft/${createDraftId}/questions/`, {
                          question_text: newQText.trim(),
                          topic: newQTopic || "",
                          options: newQOpts.map((x) => String(x).trim()),
                          correct_option_index: newQCorrect,
                        });
                        setNewQText("");
                        setNewQTopic("");
                        setNewQOpts(["", "", "", ""]);
                        setNewQCorrect(0);
                        await loadCreateDetail(createDraftId);
                        await loadTeacherTests();
                      } catch (error) {
                        const msg =
                          error?.response?.data?.detail ||
                          error?.response?.data?.error ||
                          "Ошибка добавления вопроса.";
                        setCreateError(msg);
                      } finally {
                        setAddQLoading(false);
                      }
                    }}
                  >
                    {addQLoading ? "Добавление..." : "Добавить вопрос"}
                  </button>

                  {createDetail?.questions?.length > 0 && (
                    <div style={{ marginTop: 8 }}>
                      <div className="test-card-title">Вопросов в черновике: {createDetail.questions.length}</div>
                      <ol style={{ fontSize: 14, color: "#374151" }}>
                        {createDetail.questions.map((q) => (
                          <li key={q.id}>{q.question_text}</li>
                        ))}
                      </ol>
                    </div>
                  )}
                </>
              )}
            </div>
          </div>
        )}

        {activeTab === "llm" && (
          <div className="table-card">
            <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
              {llmError && <div className="error-text global-error">{llmError}</div>}

              <div className="form-group">
                <label>Текст лекции (вставьте сюда) или загрузите PDF</label>
                <textarea
                  value={llmSourceText}
                  onChange={(e) => setLlmSourceText(e.target.value)}
                  style={{
                    minHeight: 220,
                    padding: "8px 10px",
                    borderRadius: 6,
                    border: "1px solid #d1d5db",
                    fontSize: 14,
                    resize: "vertical",
                    outline: "none",
                  }}
                  placeholder="Вставьте материал для генерации вопросов..."
                />
              </div>

              <div className="form-group">
                <label>Или PDF файл</label>
                <input
                  type="file"
                  accept="application/pdf"
                  onChange={(e) => setLlmPdfFile(e.target.files && e.target.files[0] ? e.target.files[0] : null)}
                />
              </div>

              <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 12 }}>
                <div className="form-group" style={{ marginBottom: 0 }}>
                  <label>Тема/предмет (опционально)</label>
                  <input value={llmTopic} onChange={(e) => setLlmTopic(e.target.value)} />
                </div>
                <div className="form-group" style={{ marginBottom: 0 }}>
                  <label>Сложность (опционально)</label>
                  <input value={llmDifficulty} onChange={(e) => setLlmDifficulty(e.target.value)} />
                </div>
              </div>

              <div className="form-group">
                <label>Количество вопросов</label>
                <input
                  type="number"
                  min={1}
                  max={30}
                  value={llmNumQuestions}
                  onChange={(e) => setLlmNumQuestions(Number(e.target.value))}
                />
              </div>

              <div className="form-group">
                <label>Таймер теста для студентов (минуты)</label>
                <input
                  type="number"
                  min={1}
                  max={240}
                  value={llmTimeLimitMinutes}
                  onChange={(e) => setLlmTimeLimitMinutes(Number(e.target.value))}
                />
              </div>

              <div className="form-group">
                <label>Название теста для сохранения (черновик)</label>
                <input value={llmTestTitle} onChange={(e) => setLlmTestTitle(e.target.value)} placeholder="Например: Основы Python" />
              </div>

              <button
                type="button"
                className="button primary button-full"
                disabled={llmLoading}
                onClick={async () => {
                  setLlmLoading(true);
                  setLlmError("");
                  setLlmResult(null);

                  try {
                    const formData = new FormData();
                    formData.append("source_text", llmSourceText || "");
                    formData.append("topic", llmTopic || "");
                    formData.append("difficulty", llmDifficulty || "");
                    formData.append("num_questions", String(llmNumQuestions));
                    if (llmPdfFile) {
                      formData.append("pdf", llmPdfFile);
                    }

                    const res = await api.post("/question-generator/generate/", formData);
                    setLlmResult(res.data.questions || []);
                  } catch (error) {
                    const msg =
                      error?.response?.data?.detail ||
                      error?.response?.data?.error ||
                      "Ошибка генерации. Проверьте настройки LLM и попробуйте снова.";
                    setLlmError(msg);
                  } finally {
                    setLlmLoading(false);
                  }
                }}
              >
                {llmLoading ? "Генерация..." : "Сгенерировать вопросы"}
              </button>

              {!llmLoading && !llmResult && <div className="empty-text">Введите материал и нажмите “Сгенерировать”.</div>}

              {Array.isArray(llmResult) && llmResult.length > 0 && (
                <div style={{ display: "flex", flexDirection: "column", gap: 12, marginTop: 12 }}>
                  {llmResult.map((q, idx) => (
                    <div className="test-card" key={idx}>
                      <div className="test-card-title">
                        Вопрос {idx + 1}: {q.question_text || ""}
                      </div>
                      {!!q.topic && <div className="test-card-meta">Тема: {q.topic}</div>}

                      <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
                        {(q.options || []).map((opt, optIdx) => (
                          <div key={optIdx} style={{ display: "flex", gap: 10 }}>
                            <span style={{ minWidth: 18, fontSize: 13, color: "#6b7280" }}>{optIdx + 1}.</span>
                            <span style={{ fontSize: 14 }}>{opt}</span>
                          </div>
                        ))}
                      </div>

                      {!!Number.isFinite(q.correct_option_index) && (
                        <div className="test-card-score" style={{ marginTop: 10 }}>
                          Правильный вариант: {q.correct_option_index + 1}
                        </div>
                      )}

                      {!!q.explanation && <div className="empty-text">Пояснение: {q.explanation}</div>}
                    </div>
                  ))}

                  <button
                    type="button"
                    className="button primary button-full"
                    disabled={llmSaveLoading}
                    onClick={async () => {
                      if (!llmTestTitle.trim()) {
                        setLlmError("Укажите название теста для сохранения черновика.");
                        return;
                      }

                      setLlmSaveLoading(true);
                      setLlmError("");
                      setLlmSavedDraftId(null);

                      try {
                        const payload = {
                          title: llmTestTitle.trim(),
                          topic: llmTopic || "",
                          difficulty: llmDifficulty || "",
                          time_limit_minutes: llmTimeLimitMinutes,
                          questions: llmResult,
                        };

                        const res = await api.post("/testengine/save-from-llm/", payload);
                        setLlmSavedDraftId(res.data.draft_id);
                      } catch (error) {
                        const msg =
                          error?.response?.data?.detail ||
                          error?.response?.data?.error ||
                          "Ошибка сохранения черновика. Попробуйте снова.";
                        setLlmError(msg);
                      } finally {
                        setLlmSaveLoading(false);
                      }
                    }}
                  >
                    {llmSaveLoading ? "Сохранение..." : "Сохранить черновик теста"}
                  </button>

                  {!!llmSavedDraftId && <div className="success-text">Черновик сохранён. ID: {llmSavedDraftId}</div>}

                  {!!llmSavedDraftId && (
                    <button
                      type="button"
                      className="button button-full"
                      disabled={publishLoadingId === llmSavedDraftId}
                      onClick={async () => {
                        setPublishLoadingId(llmSavedDraftId);
                        setLlmError("");
                        try {
                          await api.post(`/testengine/draft/${llmSavedDraftId}/publish/`, {});
                          setLlmError("");
                          const res = await api.get("/testengine/my-tests/");
                          setTeacherTests(Array.isArray(res.data) ? res.data : []);
                        } catch (error) {
                          const msg =
                            error?.response?.data?.detail ||
                            error?.response?.data?.error ||
                            "Ошибка публикации черновика.";
                          setLlmError(msg);
                        } finally {
                          setPublishLoadingId(null);
                        }
                      }}
                    >
                      {publishLoadingId === llmSavedDraftId ? "Публикация..." : "Опубликовать черновик"}
                    </button>
                  )}
                </div>
              )}
            </div>
          </div>
        )}

        {activeTab === "profile" && (
          <div className="profile-layout">
            <div className="profile-card">
              <div className="avatar-circle avatar-teacher">{initial}</div>
              <div className="profile-main-info">
                <div className="profile-username">{username || "Пользователь"}</div>
                <div className="profile-email">{user?.email}</div>
                <span className="badge badge-role-teacher">Преподаватель</span>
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
                <div className="profile-field-value">Преподаватель</div>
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

      {reportTestId && (
        <div
          role="presentation"
          style={{
            position: "fixed",
            inset: 0,
            background: "rgba(0,0,0,0.45)",
            zIndex: 50,
            display: "flex",
            alignItems: "flex-start",
            justifyContent: "center",
            padding: 24,
            overflow: "auto",
          }}
          onClick={() => {
            setReportTestId(null);
            setReportData(null);
            setReportError("");
          }}
        >
          <div
            role="dialog"
            className="table-card"
            style={{ maxWidth: 920, width: "100%", maxHeight: "90vh", overflow: "auto", marginTop: 24 }}
            onClick={(e) => e.stopPropagation()}
          >
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 12 }}>
              <div className="test-card-title">Отчёт по тесту</div>
              <button
                type="button"
                className="button button-sm"
                onClick={() => {
                  setReportTestId(null);
                  setReportData(null);
                  setReportError("");
                }}
              >
                Закрыть
              </button>
            </div>
            {reportError && <div className="error-text global-error">{reportError}</div>}
            {reportLoading && <div className="empty-text">Загрузка...</div>}
            {!reportLoading && reportData && (
              <>
                <div className="test-card-meta" style={{ marginBottom: 12 }}>
                  {reportData.test?.title} • попыток: {reportData.summary?.attempts_count ?? 0} • средний %:{" "}
                  {reportData.summary?.average_percent ?? 0}
                </div>
                <h3 style={{ fontSize: 15, margin: "12px 0 8px" }}>Результаты студентов</h3>
                <table className="table">
                  <thead>
                    <tr>
                      <th>Студент</th>
                      <th>Дата</th>
                      <th>%</th>
                      <th>Баллы</th>
                      <th>Сек.</th>
                    </tr>
                  </thead>
                  <tbody>
                    {(reportData.attempts || []).length === 0 ? (
                      <tr>
                        <td colSpan={5}>Пока никто не прошёл тест.</td>
                      </tr>
                    ) : (
                      reportData.attempts.map((a) => (
                        <tr key={a.attempt_id}>
                          <td>{a.student_username}</td>
                          <td>
                            {a.finished_at
                              ? new Date(a.finished_at).toLocaleString("ru-RU", {
                                  dateStyle: "short",
                                  timeStyle: "short",
                                })
                              : "—"}
                          </td>
                          <td>{a.percent}%</td>
                          <td>
                            {a.correct}/{a.total}
                          </td>
                          <td>{a.seconds_used ?? "—"}</td>
                        </tr>
                      ))
                    )}
                  </tbody>
                </table>
                <h3 style={{ fontSize: 15, margin: "16px 0 8px" }}>Ошибки по вопросам</h3>
                <table className="table">
                  <thead>
                    <tr>
                      <th>Вопрос</th>
                      <th>Ошибок</th>
                      <th>Ответов</th>
                    </tr>
                  </thead>
                  <tbody>
                    {(reportData.per_question || []).map((row) => (
                      <tr key={row.question_id}>
                        <td>{row.question_text}</td>
                        <td>{row.wrong_count}</td>
                        <td>{row.answered_count}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </>
            )}
          </div>
        </div>
      )}
    </div>
  );
};

export default TeacherDashboard;

