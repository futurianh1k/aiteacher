import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import * as api from "../../api/api";

export default function InstructorHome() {
  const [projects, setProjects] = useState(null);
  const [showForm, setShowForm] = useState(false);
  const [form, setForm] = useState({ course_name: "", lesson_name: "", ncs_code: "" });
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const load = () => api.listProjects().then((res) => setProjects(res.data));

  useEffect(() => {
    load();
  }, []);

  const handleCreate = async (e) => {
    e.preventDefault();
    setError("");
    if (!form.course_name.trim() || !form.lesson_name.trim()) {
      setError("과정명과 차시명은 필수입니다.");
      return;
    }
    setSubmitting(true);
    try {
      await api.createProject(form);
      setForm({ course_name: "", lesson_name: "", ncs_code: "" });
      setShowForm(false);
      load();
    } catch (err) {
      setError(err.response?.data?.detail || "생성 중 오류가 발생했습니다.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div>
      <div className="row" style={{ justifyContent: "space-between", marginBottom: 18 }}>
        <h2>프로젝트 (과정 · 차시 · NCS)</h2>
        <button className="btn" onClick={() => setShowForm((v) => !v)}>
          + 새 프로젝트
        </button>
      </div>

      {showForm && (
        <div className="card">
          <h3>새 프로젝트 생성</h3>
          <form onSubmit={handleCreate}>
            <div className="grid-2">
              <div className="field">
                <label>과정명 (course_name)</label>
                <input value={form.course_name} onChange={(e) => setForm({ ...form, course_name: e.target.value })} placeholder="예: Python 프로그래밍 기초" />
              </div>
              <div className="field">
                <label>차시명 (lesson_name)</label>
                <input value={form.lesson_name} onChange={(e) => setForm({ ...form, lesson_name: e.target.value })} placeholder="예: 3차시 - 반복문과 함수" />
              </div>
            </div>
            <div className="field">
              <label>NCS 코드 (선택)</label>
              <input value={form.ncs_code} onChange={(e) => setForm({ ...form, ncs_code: e.target.value })} placeholder="예: NCS-1013020105" />
            </div>
            {error && <div className="error-text">{error}</div>}
            <button className="btn" type="submit" disabled={submitting}>
              {submitting ? "생성 중..." : "생성"}
            </button>
          </form>
        </div>
      )}

      {projects === null && <div className="skeleton" style={{ height: 80 }} />}
      {projects && projects.length === 0 && (
        <div className="empty-state">아직 프로젝트가 없습니다. 새 프로젝트를 생성해 교재 업로드부터 시작하세요.</div>
      )}
      {projects &&
        projects.map((p) => (
          <Link key={p.id} to={`/instructor/projects/${p.id}`} style={{ display: "block" }}>
            <div className="card" style={{ cursor: "pointer" }}>
              <div className="row" style={{ justifyContent: "space-between" }}>
                <div>
                  <h3 style={{ margin: 0 }}>
                    {p.course_name} · {p.lesson_name}
                  </h3>
                  <div className="muted">NCS: {p.ncs_code || "-"}</div>
                </div>
                <span className="badge success">{p.status}</span>
              </div>
            </div>
          </Link>
        ))}
    </div>
  );
}
