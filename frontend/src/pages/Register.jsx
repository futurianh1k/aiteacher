import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";

export default function Register() {
  const [form, setForm] = useState({ email: "", password: "", display_name: "", role: "student" });
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const { doRegister } = useAuth();
  const navigate = useNavigate();

  const update = (field) => (e) => setForm({ ...form, [field]: e.target.value });

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      const user = await doRegister(form);
      navigate(`/${user.role}`);
    } catch (err) {
      setError(err.response?.data?.detail || "회원가입에 실패했습니다.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="auth-shell">
      <div className="auth-card">
        <h1>회원가입</h1>
        <form onSubmit={handleSubmit}>
          <div className="field">
            <label>이름</label>
            <input value={form.display_name} onChange={update("display_name")} required />
          </div>
          <div className="field">
            <label>이메일</label>
            <input type="email" value={form.email} onChange={update("email")} required />
          </div>
          <div className="field">
            <label>비밀번호 (6자 이상)</label>
            <input type="password" minLength={6} value={form.password} onChange={update("password")} required />
          </div>
          <div className="field">
            <label>역할</label>
            <select value={form.role} onChange={update("role")}>
              <option value="student">학생</option>
              <option value="instructor">강사</option>
              <option value="admin">관리자</option>
            </select>
          </div>
          {error && <div className="error-text">{error}</div>}
          <button className="btn" type="submit" disabled={loading} style={{ width: "100%", justifyContent: "center" }}>
            {loading ? "가입 중..." : "가입하기"}
          </button>
        </form>
        <div style={{ marginTop: 16, fontSize: 13 }} className="muted">
          이미 계정이 있으신가요? <Link to="/login">로그인</Link>
        </div>
      </div>
    </div>
  );
}
