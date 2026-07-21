import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";

const DEMO_ACCOUNTS = [
  { label: "강사 데모 계정", email: "instructor@demo.com", password: "instructor123" },
  { label: "학생 데모 계정", email: "student@demo.com", password: "student123" },
  { label: "관리자 데모 계정", email: "admin@demo.com", password: "admin123" },
];

export default function Login() {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const { doLogin } = useAuth();
  const navigate = useNavigate();

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      const user = await doLogin(email, password);
      navigate(`/${user.role}`);
    } catch (err) {
      setError(err.response?.data?.detail || "로그인에 실패했습니다.");
    } finally {
      setLoading(false);
    }
  };

  const fillDemo = (account) => {
    setEmail(account.email);
    setPassword(account.password);
  };

  return (
    <div className="auth-shell">
      <div className="auth-card">
        <h1>교재 기반 AI Agent</h1>
        <p className="muted" style={{ marginBottom: 20 }}>
          문제 생성 · 오답 코칭 학습 지원 시스템
        </p>
        <form onSubmit={handleSubmit}>
          <div className="field">
            <label>이메일</label>
            <input type="email" value={email} onChange={(e) => setEmail(e.target.value)} required />
          </div>
          <div className="field">
            <label>비밀번호</label>
            <input type="password" value={password} onChange={(e) => setPassword(e.target.value)} required />
          </div>
          {error && <div className="error-text">{error}</div>}
          <button className="btn" type="submit" disabled={loading} style={{ width: "100%", justifyContent: "center" }}>
            {loading ? "로그인 중..." : "로그인"}
          </button>
        </form>
        <div style={{ marginTop: 16, fontSize: 13 }} className="muted">
          계정이 없으신가요? <Link to="/register">회원가입</Link>
        </div>
        <div style={{ marginTop: 20, borderTop: "1px solid var(--border)", paddingTop: 16 }}>
          <div className="muted" style={{ marginBottom: 8 }}>
            데모 계정으로 빠르게 체험하기
          </div>
          <div className="row">
            {DEMO_ACCOUNTS.map((a) => (
              <button key={a.email} type="button" className="btn secondary small" onClick={() => fillDemo(a)}>
                {a.label}
              </button>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
