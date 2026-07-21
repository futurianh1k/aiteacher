import { NavLink, useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";

const ROLE_LABEL = { instructor: "강사", student: "학생", admin: "관리자" };

export default function Navbar() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  if (!user) return null;

  const handleLogout = () => {
    logout();
    navigate("/login");
  };

  const links = {
    instructor: [{ to: "/instructor", label: "프로젝트" }],
    student: [{ to: "/student", label: "학습" }],
    admin: [{ to: "/admin", label: "운영 관리" }],
  }[user.role];

  return (
    <div className="navbar">
      <div className="brand">
        교재 기반 AI Agent
        <small>문제 생성 · 오답 코칭</small>
      </div>
      <div className="nav-links">
        {links.map((l) => (
          <NavLink key={l.to} to={l.to} className={({ isActive }) => (isActive ? "active" : "")}>
            {l.label}
          </NavLink>
        ))}
      </div>
      <div className="user-chip">
        <span className="badge">{ROLE_LABEL[user.role]}</span>
        {user.display_name}
        <button className="linklike" onClick={handleLogout}>
          로그아웃
        </button>
      </div>
    </div>
  );
}
